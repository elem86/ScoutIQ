"""Relational preparation, transactional COPY and read-only reconciliation."""
from pathlib import Path
from io import StringIO
import pandas as pd
from .clean import MVP_COMPETITIONS

TABLE_SPEC = {'competitions': [('comp', 'text'), ('competition_name', 'text')],
 'teams': [('team_id', 'integer'), ('team_name', 'text'), ('country', 'text')],
 'players': [('player_id', 'integer'),
             ('player', 'text'),
             ('birth_year_est_original', 'integer'),
             ('provider_height_cm', 'integer'),
             ('provider_weight_kg', 'integer'),
             ('birth_year_lower', 'integer'),
             ('birth_year_upper', 'integer'),
             ('distinct_recorded_ages', 'integer'),
             ('release_year_assumed', 'boolean'),
             ('age_quality', 'text'),
             ('birth_date_verified', 'date')],
 'matches': [('match_id', 'integer'),
             ('comp', 'text'),
             ('season', 'text'),
             ('date', 'date'),
             ('home_team_id', 'integer'),
             ('away_team_id', 'integer'),
             ('home_score', 'integer'),
             ('away_score', 'integer'),
             ('home_ht_score', 'integer'),
             ('away_ht_score', 'integer'),
             ('home_formation', 'text'),
             ('away_formation', 'text'),
             ('venue', 'text'),
             ('attendance', 'integer'),
             ('expanded_max_minute', 'integer'),
             ('scraped_at', 'text'),
             ('xg_model', 'text')],
 'player_match_stats': [('match_id', 'integer'),
                        ('player_id', 'integer'),
                        ('team_id', 'integer'),
                        ('side', 'text'),
                        ('position', 'text'),
                        ('is_starter', 'boolean'),
                        ('played', 'boolean'),
                        ('minute_on', 'integer'),
                        ('minute_off', 'integer'),
                        ('minutes_played', 'integer'),
                        ('in_lineup', 'boolean'),
                        ('zero_minutes_flag', 'boolean'),
                        ('position_group_observed', 'text'),
                        ('pass_pct', 'double precision'),
                        ('pass_pct_original', 'double precision'),
                        ('touches', 'integer'),
                        ('passes', 'integer'),
                        ('passes_completed', 'integer'),
                        ('passes_final_third', 'integer'),
                        ('passes_into_box', 'integer'),
                        ('progressive_passes', 'integer'),
                        ('crosses', 'integer'),
                        ('crosses_completed', 'integer'),
                        ('long_balls', 'integer'),
                        ('long_balls_completed', 'integer'),
                        ('through_balls', 'integer'),
                        ('through_balls_completed', 'integer'),
                        ('headed_passes', 'integer'),
                        ('chipped_passes', 'integer'),
                        ('layoffs', 'integer'),
                        ('key_passes', 'integer'),
                        ('assists', 'integer'),
                        ('xa', 'double precision'),
                        ('big_chances_created', 'integer'),
                        ('corners_taken', 'integer'),
                        ('free_kicks_taken', 'integer'),
                        ('throw_ins', 'integer'),
                        ('goal_kicks', 'integer'),
                        ('keeper_throws', 'integer'),
                        ('shots', 'integer'),
                        ('shots_on_target', 'integer'),
                        ('shots_off_target', 'integer'),
                        ('shots_blocked', 'integer'),
                        ('shots_on_post', 'integer'),
                        ('shots_inside_box', 'integer'),
                        ('shots_outside_box', 'integer'),
                        ('headed_shots', 'integer'),
                        ('goals', 'integer'),
                        ('headed_goals', 'integer'),
                        ('penalty_goals', 'integer'),
                        ('penalties_taken', 'integer'),
                        ('penalties_missed', 'integer'),
                        ('own_goals', 'integer'),
                        ('non_penalty_goals', 'integer'),
                        ('xg', 'double precision'),
                        ('npxg', 'double precision'),
                        ('big_chances', 'integer'),
                        ('big_chances_missed', 'integer'),
                        ('goals_disallowed', 'integer'),
                        ('dribbles', 'integer'),
                        ('dribbles_completed', 'integer'),
                        ('dribbled_past', 'integer'),
                        ('miscontrols', 'integer'),
                        ('dispossessed', 'integer'),
                        ('tackles', 'integer'),
                        ('tackles_won', 'integer'),
                        ('interceptions', 'integer'),
                        ('clearances', 'integer'),
                        ('shot_blocks', 'integer'),
                        ('pass_blocks', 'integer'),
                        ('ball_recoveries', 'integer'),
                        ('aerials', 'integer'),
                        ('aerials_won', 'integer'),
                        ('fouls_committed', 'integer'),
                        ('fouls_won', 'integer'),
                        ('offsides', 'integer'),
                        ('offsides_provoked', 'integer'),
                        ('errors', 'integer'),
                        ('errors_leading_to_shot', 'integer'),
                        ('errors_leading_to_goal', 'integer'),
                        ('saves', 'integer'),
                        ('claims', 'integer'),
                        ('claims_failed', 'integer'),
                        ('punches', 'integer'),
                        ('keeper_sweeper', 'integer'),
                        ('smothers', 'integer'),
                        ('keeper_pickups', 'integer'),
                        ('shootout_penalties_taken', 'integer'),
                        ('shootout_penalties_scored', 'integer'),
                        ('yellow_cards', 'integer'),
                        ('second_yellows', 'integer'),
                        ('red_cards', 'integer')],
 'player_season_profiles': [('comp', 'text'),
                            ('season', 'text'),
                            ('player_id', 'integer'),
                            ('minutes', 'integer'),
                            ('appearances', 'integer'),
                            ('starts', 'integer'),
                            ('teams_played', 'integer'),
                            ('primary_position', 'text'),
                            ('known_start_minutes', 'integer'),
                            ('primary_role_share', 'double precision'),
                            ('role_tie', 'boolean'),
                            ('eligible_minutes', 'boolean'),
                            ('eligible_for_positional_analysis', 'boolean')]}


def prepare_frames(clean, players, matches, profiles):
    competition_names = MVP_COMPETITIONS
    competitions = pd.DataFrame(list(competition_names.items()), columns=["comp", "competition_name"])
    assert set(matches["comp"].astype(str)) == set(competition_names)

    team_frames = []
    for side in ["home", "away"]:
        team_frames.append(matches[[f"{side}_team_id", f"{side}_team", f"{side}_country", "date", "match_id"]].rename(columns={
            f"{side}_team_id":"team_id", f"{side}_team":"team_name", f"{side}_country":"country"}))
    team_history = pd.concat(team_frames, ignore_index=True)
    teams = (team_history.sort_values(["date", "match_id"]).drop_duplicates("team_id", keep="last")
             [["team_id", "team_name", "country"]].reset_index(drop=True))
    print("Unique teams:", len(teams))
    print("IDs with more than one historical team name:", int(team_history.groupby("team_id")["team_name"].nunique().gt(1).sum()))

    sources = {"competitions":competitions, "teams":teams, "players":players, "matches":matches,
               "player_match_stats":clean, "player_season_profiles":profiles}
    frames = {}
    for table, fields in TABLE_SPEC.items():
        source = sources[table]
        names = [name for name, dtype in fields]
        missing = set(names) - set(source.columns)
        assert not missing, f"{table}: missing columns {missing}"
        df = source[names].copy()
        for name, dtype in fields:
            if dtype == "integer":
                df[name] = pd.to_numeric(df[name], errors="raise").astype("Int64")
            elif dtype == "double precision":
                df[name] = pd.to_numeric(df[name], errors="raise").astype("float64")
            elif dtype == "date":
                df[name] = pd.to_datetime(df[name], errors="raise").dt.date
            elif dtype == "boolean":
                df[name] = df[name].astype("boolean")
            else:
                df[name] = df[name].astype("string")
                assert not df[name].eq(r"\N").fillna(False).any(), "Reserved CSV null marker found"
        frames[table] = df
        print(f"{table}: {len(df):,} rows × {len(df.columns)} columns")

    keys = {"competitions":["comp"], "teams":["team_id"], "players":["player_id"], "matches":["match_id"],
            "player_match_stats":["match_id","player_id"], "player_season_profiles":["comp","season","player_id"]}
    for table, key in keys.items():
        assert not frames[table][key].isna().any().any(), f"Missing primary key: {table}"
        assert not frames[table].duplicated(key).any(), f"Duplicate key: {table}"
    assert clean["player_id"].isin(players["player_id"]).all()
    assert profiles["player_id"].isin(players["player_id"]).all()
    assert clean["match_id"].isin(matches["match_id"]).all()
    assert clean["team_id"].isin(teams["team_id"]).all()
    check = clean[["match_id","team_id","side","comp","season"]].merge(
        matches[["match_id","home_team_id","away_team_id","comp","season"]], on="match_id", validate="many_to_one", suffixes=("_stats","_match"))
    assert len(check) == len(clean)
    assert check["comp_stats"].astype(str).eq(check["comp_match"].astype(str)).all()
    assert check["season_stats"].astype(str).eq(check["season_match"].astype(str)).all()
    assert check["side"].isin(["home","away"]).all()
    assert ((check["side"].eq("home") & check["team_id"].eq(check["home_team_id"])) |
            (check["side"].eq("away") & check["team_id"].eq(check["away_team_id"]))).all(), "Team membership mismatch"
    print("All pre-import checks passed.")
    return frames


def read_frames(data: Path):
    return prepare_frames(*(pd.read_parquet(data / n) for n in (
        "player_match_clean.parquet", "players_clean.parquet", "matches_clean.parquet", "player_season_profiles.parquet")))

def copy_dataframe(cur, table, df, chunk_size=20_000):
    from psycopg import sql
    stmt = sql.SQL("COPY {}.{} ({}) FROM STDIN WITH (FORMAT CSV, NULL {})").format(
        sql.Identifier("scoutiq"), sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, df.columns)), sql.Literal(r"\N"))
    with cur.copy(stmt) as copy:
        for start in range(0, len(df), chunk_size):
            buffer = StringIO()
            df.iloc[start:start+chunk_size].to_csv(buffer, index=False, header=False, na_rep=r"\N", lineterminator="\n")
            copy.write(buffer.getvalue())
    print(f"Staged {table}: {len(df):,} rows")


def reconcile(cur, frames):
    """Compare row counts, selected totals and per-profile minutes/appearances."""
    from psycopg import sql
    for table, df in frames.items():
        cur.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier("scoutiq", table)))
        assert cur.fetchone()[0] == len(df), f"Row-count mismatch in {table}"
    cur.execute("SELECT SUM(minutes_played), SUM(goals), SUM(passes) FROM scoutiq.player_match_stats")
    assert tuple(cur.fetchone()) == tuple(int(frames["player_match_stats"][c].sum()) for c in ["minutes_played","goals","passes"])
    cur.execute("SELECT SUM(minutes), SUM(appearances), COUNT(*) FILTER (WHERE eligible_for_positional_analysis) FROM scoutiq.player_season_profiles")
    assert tuple(cur.fetchone()) == (int(frames["player_season_profiles"]["minutes"].sum()), int(frames["player_season_profiles"]["appearances"].sum()), int(frames["player_season_profiles"]["eligible_for_positional_analysis"].sum()))
    cur.execute("""WITH actual AS (
        SELECT m.comp, m.season, s.player_id, SUM(s.minutes_played) AS minutes, COUNT(*) AS appearances
        FROM scoutiq.player_match_stats s JOIN scoutiq.matches m USING (match_id)
        GROUP BY m.comp, m.season, s.player_id
    ) SELECT COUNT(*) FROM actual a FULL JOIN scoutiq.player_season_profiles p USING (comp,season,player_id)
    WHERE a.minutes IS DISTINCT FROM p.minutes OR a.appearances IS DISTINCT FROM p.appearances""")
    assert cur.fetchone()[0] == 0, "Per-profile aggregation mismatch"
    print("Database reconciliation passed (row counts, selected totals and profile aggregates).")

def load_database(conn, frames, schema_file: Path):
    """Import only into empty project tables. All writes are one transaction."""
    from psycopg import sql
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(schema_file.read_text(encoding="utf-8"))
            cur.execute(sql.SQL("LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE").format(
                sql.SQL(", ").join(sql.Identifier("scoutiq", t) for t in frames)))
            for table in frames:
                cur.execute(sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(sql.Identifier("scoutiq", table)))
                if cur.fetchone()[0]:
                    raise RuntimeError(f"{table} already contains data; no tables were overwritten.")
            for table, df in frames.items():
                copy_dataframe(cur, table, df)
            reconcile(cur, frames)
    print("Database import committed successfully.")

def verify_database(conn, frames):
    """Run reconciliation in a read-only transaction; never modify the database."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            reconcile(cur, frames)
