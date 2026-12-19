"""Cleaning rules extracted from the executed notebook 02, with additional fail-fast checks."""
from pathlib import Path
import pandas as pd
import numpy as np

MVP_COMPETITIONS = {
    "eng": "Premier League", "esp": "La Liga", "ita": "Serie A",
    "ger": "Bundesliga", "fra": "Ligue 1"
}
MVP_SEASONS = {f"{y % 100:02d}{(y + 1) % 100:02d}" for y in range(2014, 2026)}
MIN_MINUTES = 900
KEY = ["comp", "season", "player_id"]

REQUIRED = ["player_match_stats.parquet", "players.parquet", "matches.parquet",
            "lineups.parquet", "known_gaps.csv", "data_issues.csv"]

def transform(player_stats, players, matches, lineups, known_gaps, data_issues):
    """Return validated output frames without altering input data."""
    def in_scope(df):
        return df["comp"].astype("string").isin(MVP_COMPETITIONS) & df["season"].astype("string").isin(MVP_SEASONS)

    def flagged_ids(df):
        in_release = df["in_v1_scope"].astype("string").str.lower().isin(["true", "1"])
        return set(df.loc[in_scope(df) & in_release, "match_id"].dropna().astype(int))

    gap_ids = flagged_ids(known_gaps)
    issue_ids = flagged_ids(data_issues)
    log = []
    def record(step, before, after):
        log.append({"step": step, "rows_before": before, "rows_removed": before - after, "rows_after": after})

    clean = player_stats.loc[in_scope(player_stats)].copy()
    record("Restrict league and season scope", len(player_stats), len(clean))
    print("MVP before cleaning:", len(clean))
    print("Documented missing matches:", len(gap_ids))
    print("Documented problematic matches:", len(issue_ids))

    before = len(clean)
    clean = clean.drop_duplicates().copy()
    record("Remove exact duplicate rows", before, len(clean))

    def retain(mask, step):
        nonlocal clean
        before = len(clean)
        clean = clean.loc[mask.fillna(False)].copy()
        record(step, before, len(clean))

    retain(clean["player_id"].gt(0), "Exclude unidentified players")
    retain(clean["player"].astype("string").str.strip().fillna("").ne(""), "Exclude missing player names")
    retain(clean["minutes_played"].ge(0), "Exclude missing or negative minutes")
    retain(clean["played"].eq(True), "Exclude unused players")

    before = len(clean)
    clean = clean.loc[~clean["match_id"].isin(issue_ids | gap_ids)].copy()
    record("Exclude flagged and missing-event matches", before, len(clean))


    conflicts = clean.loc[clean.duplicated(["match_id", "player_id"], keep=False)]
    print("Remaining conflicting rows:", len(conflicts))
    assert conflicts.empty, "Unresolved match-player key conflicts; inspect conflicts before proceeding."
    assert clean["match_id"].notna().all()
    assert clean["team_id"].notna().all()
    assert clean["minutes_played"].ge(0).all()
    assert (clean["passes_completed"] <= clean["passes"]).all(), "Completed passes exceed attempts."
    assert clean[["passes", "passes_completed"]].ge(0).all().all()

    clean["pass_pct_original"] = clean["pass_pct"]
    clean["pass_pct"] = 100.0 * clean["passes_completed"].astype(float).div(
        clean["passes"].astype(float).where(clean["passes"].gt(0))
    )
    # Diagnose additional count and timing anomalies rather than silently clipping them.
    count_columns = [c for c in player_stats.columns[17:] if c not in {"pass_pct", "in_lineup"}]
    count_columns = [c for c in count_columns if pd.api.types.is_numeric_dtype(clean[c])]
    negative_counts = clean[count_columns].lt(0).sum()
    print("Negative performance values:", int(negative_counts.sum()))
    assert not negative_counts.any(), "Investigate negative performance values before export."

    for attempted, completed in [("passes", "passes_completed"), ("crosses", "crosses_completed"),
                                 ("long_balls", "long_balls_completed"), ("through_balls", "through_balls_completed"),
                                 ("dribbles", "dribbles_completed"), ("tackles", "tackles_won"), ("aerials", "aerials_won")]:
        violations = int(clean[completed].gt(clean[attempted]).sum())
        print(f"{completed} > {attempted}: {violations}")
        assert violations == 0, f"{completed} exceeds {attempted}"

    print("Minute arithmetic mismatches:", int((clean["minute_off"].astype("Int64") - clean["minute_on"].astype("Int64")).ne(clean["minutes_played"]).sum()))
    print("Provider pass percentages differing by > 0.1 points:", int((clean["pass_pct_original"] - clean["pass_pct"]).abs().gt(0.1).sum()))
    clean["zero_minutes_flag"] = clean["minutes_played"].eq(0)
    clean["date"] = pd.to_datetime(clean["date"], errors="raise")
    print("Zero-minute appearances retained:", int(clean["zero_minutes_flag"].sum()))
    print("Recalculated passing accuracy outside [0,100]:",
          int((clean["pass_pct"].notna() & ~clean["pass_pct"].between(0, 100)).sum()))
    assert (clean["minute_off"].astype("Int64") - clean["minute_on"].astype("Int64")).eq(clean["minutes_played"]).fillna(False).all(), "Minute arithmetic mismatch"

    POSITION_MAP = {
        "GK": "Goalkeeper", "DC": "Centre-back", "DL": "Full-back", "DR": "Full-back",
        "DMC": "Defensive midfielder", "DML": "Wide defensive role", "DMR": "Wide defensive role",
        "MC": "Central midfielder", "AMC": "Attacking midfielder", "ML": "Wide midfielder",
        "MR": "Wide midfielder", "AML": "Winger", "AMR": "Winger", "FWL": "Winger", "FWR": "Winger", "FW": "Striker"
    }
    clean["position_group_observed"] = clean["position"].astype("string").map(POSITION_MAP).astype("string")
    unknown_codes = set(clean["position"].dropna().astype(str)) - set(POSITION_MAP) - {"Sub"}
    print("Unmapped codes:", sorted(unknown_codes))
    assert not unknown_codes, "Review new position codes before proceeding."

    starts = clean.loc[clean["is_starter"] & clean["position_group_observed"].notna() & clean["minutes_played"].gt(0)]
    role_minutes = (starts.groupby(KEY + ["position_group_observed"], observed=True, as_index=False)
                    .agg(role_minutes=("minutes_played", "sum")))
    role_minutes["known_start_minutes"] = role_minutes.groupby(KEY, observed=True)["role_minutes"].transform("sum")
    role_minutes["max_role_minutes"] = role_minutes.groupby(KEY, observed=True)["role_minutes"].transform("max")
    winners = role_minutes.loc[role_minutes["role_minutes"].eq(role_minutes["max_role_minutes"])].copy()
    winners["role_tie"] = winners.duplicated(KEY, keep=False)
    primary = winners.sort_values(KEY + ["position_group_observed"]).drop_duplicates(KEY).copy()
    primary["primary_position"] = primary["position_group_observed"].mask(primary["role_tie"], "Unknown")
    primary["primary_role_share"] = primary["role_minutes"] / primary["known_start_minutes"]
    primary = primary[KEY + ["primary_position", "known_start_minutes", "primary_role_share", "role_tie"]]

    season_profiles = (clean.groupby(KEY, observed=True, as_index=False)
                       .agg(minutes=("minutes_played", "sum"), appearances=("match_id", "nunique"),
                            starts=("is_starter", "sum"), teams_played=("team_id", "nunique")))
    season_profiles = season_profiles.merge(primary, on=KEY, how="left", validate="one_to_one")
    season_profiles["primary_position"] = season_profiles["primary_position"].fillna("Unknown")
    season_profiles["known_start_minutes"] = season_profiles["known_start_minutes"].fillna(0).astype(int)
    season_profiles["role_tie"] = season_profiles["role_tie"].eq(True)
    season_profiles["eligible_minutes"] = season_profiles["minutes"].ge(MIN_MINUTES)
    season_profiles["eligible_for_positional_analysis"] = (season_profiles["eligible_minutes"] &
                                                           season_profiles["primary_position"].ne("Unknown"))
    print("Player-competition-season records:", len(season_profiles))
    print("900+ minutes:", int(season_profiles["eligible_minutes"].sum()))
    print("900+ minutes with known role:", int(season_profiles["eligible_for_positional_analysis"].sum()))


    assert players["player_id"].is_unique
    assert matches["match_id"].is_unique
    age_obs = lineups.loc[lineups["player_id"].gt(0).fillna(False), ["player_id", "match_id", "age"]].copy()
    age_obs["age"] = pd.to_numeric(age_obs["age"], errors="coerce")
    age_obs = age_obs.loc[age_obs["age"].between(10, 100)].copy()
    if "scraped_at" in matches.columns:
        scrape = matches[["match_id", "scraped_at"]].copy()
        scrape["scrape_year"] = pd.to_datetime(scrape["scraped_at"], errors="coerce", utc=True).dt.year
        age_obs = age_obs.merge(scrape[["match_id", "scrape_year"]], on="match_id", how="left", validate="many_to_one")
    else:
        age_obs["scrape_year"] = np.nan
    age_obs["release_year_assumed"] = age_obs["scrape_year"].isna()
    age_obs["scrape_year"] = age_obs["scrape_year"].fillna(2026)
    age_obs["birth_year_lower"] = age_obs["scrape_year"] - age_obs["age"] - 1
    age_obs["birth_year_upper"] = age_obs["scrape_year"] - age_obs["age"]

    age_bounds = age_obs.groupby("player_id", as_index=False, observed=True).agg(
        birth_year_lower=("birth_year_lower", "max"), birth_year_upper=("birth_year_upper", "min"),
        distinct_recorded_ages=("age", "nunique"), release_year_assumed=("release_year_assumed", "any")
    )
    conflict = age_bounds["birth_year_lower"].gt(age_bounds["birth_year_upper"])
    age_bounds["age_quality"] = np.where(conflict, "conflicting_estimates", np.where(
        age_bounds["release_year_assumed"], "estimated_release_year", "estimated_scrape_year"))
    age_bounds.loc[conflict, ["birth_year_lower", "birth_year_upper"]] = np.nan
    for col in ["birth_year_lower", "birth_year_upper"]:
        age_bounds[col] = age_bounds[col].astype("Int64")

    identities = (clean.sort_values(["date", "match_id"]).drop_duplicates("player_id", keep="last")
                  [["player_id", "player"]].copy())
    metadata = players[["player_id", "birth_year_est", "height_cm", "weight_kg"]].rename(columns={
        "birth_year_est": "birth_year_est_original", "height_cm": "provider_height_cm", "weight_kg": "provider_weight_kg"})
    clean_players = identities.merge(metadata, on="player_id", how="left", validate="one_to_one")
    clean_players = clean_players.merge(age_bounds, on="player_id", how="left", validate="one_to_one")
    clean_players["age_quality"] = clean_players["age_quality"].fillna("unknown")
    clean_players["birth_date_verified"] = pd.Series(pd.NaT, index=clean_players.index, dtype="datetime64[ns]")


    clean_matches = matches.loc[matches["match_id"].isin(clean["match_id"])].copy()
    assert clean_players["player_id"].is_unique
    assert clean_matches["match_id"].is_unique
    assert clean["player_id"].isin(clean_players["player_id"]).all()
    assert clean["match_id"].isin(clean_matches["match_id"]).all()
    assert not clean.duplicated(["match_id", "player_id"]).any()
    assert not season_profiles.duplicated(KEY).any()
    assert season_profiles["minutes"].sum() == clean["minutes_played"].sum()
    assert season_profiles["appearances"].sum() == len(clean)
    assert not clean["match_id"].isin(issue_ids | gap_ids).any()
    assert clean["pass_pct"].dropna().between(0, 100).all()
    assert clean.loc[clean["passes"].eq(0), "pass_pct"].isna().all()
    assert len(clean) == log[-1]["rows_after"]
    assert clean_players["birth_year_lower"].isna().equals(clean_players["birth_year_upper"].isna())
    known_age = clean_players["birth_year_lower"].notna()
    assert clean_players.loc[known_age, "birth_year_lower"].le(clean_players.loc[known_age, "birth_year_upper"]).all()

    summary = pd.DataFrame([{
        "clean_player_matches": len(clean), "clean_players": len(clean_players),
        "clean_matches": len(clean_matches), "player_seasons": len(season_profiles),
        "eligible_900": int(season_profiles["eligible_minutes"].sum()),
        "eligible_positional": int(season_profiles["eligible_for_positional_analysis"].sum()),
        "documented_gaps": len(gap_ids), "documented_flagged_matches": len(issue_ids)
    }])
    print("All integrity checks passed.")
    print(summary.to_string(index=False))
    print(pd.DataFrame(log).to_string(index=False))
    return {"player_match_clean.parquet": clean, "players_clean.parquet": clean_players,
            "matches_clean.parquet": clean_matches, "player_season_profiles.parquet": season_profiles,
            "cleaning_log.csv": pd.DataFrame(log), "cleaning_summary.csv": summary}


def clean_data(raw: Path, output: Path):
    missing = [name for name in REQUIRED if not (raw / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing raw files: {missing}. Run the download stage first.")
    inputs = [pd.read_parquet(raw / n) if n.endswith(".parquet") else pd.read_csv(raw / n) for n in REQUIRED]
    frames = transform(*inputs)
    output.mkdir(parents=True, exist_ok=True)
    # Write each file via a temporary file; summary is written last.
    for name, df in frames.items():
        dest = output / name
        temp = output / (name + ".tmp")
        try:
            if name.endswith(".parquet"):
                df.to_parquet(temp, index=False)
            else:
                df.to_csv(temp, index=False)
            temp.replace(dest)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Validated outputs written to {output}")
    return frames["cleaning_summary.csv"]
