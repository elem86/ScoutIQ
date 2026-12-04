"""Synthetic unit tests; no network, real football data or database required."""
import hashlib
import pandas as pd
import pytest
from src.pipeline.clean import transform, MVP_COMPETITIONS
from src.pipeline.database import prepare_frames, TABLE_SPEC
from src.pipeline.download import FILES, parse_manifest, sha256


def sample_inputs():
    rows, matches, lineups = [], [], []
    for i, comp in enumerate(MVP_COMPETITIONS, 1):
        for j in range(10 if i == 1 else 1):
            mid = i * 100 + j
            date = pd.Timestamp('2025-08-01') + pd.Timedelta(days=j)
            home, away = i * 10, i * 10 + 1
            match = dict(match_id=mid, comp=comp, season='2526', date=date,
                         home_team_id=home, away_team_id=away, home_team=f'Club {home}', away_team=f'Club {away}',
                         home_country='Country', away_country='Country', home_score=1, away_score=0,
                         home_ht_score=0, away_ht_score=0, home_formation='433', away_formation='433',
                         venue='Ground', attendance=1000, expanded_max_minute=90,
                         scraped_at='2026-11-01T00:00:00Z', xg_model='synthetic')
            matches.append(match)
            row = dict(match_id=mid, comp=comp, season='2526', date=date, team_id=home,
                       team=f'Club {home}', opponent_id=away, opponent=f'Club {away}', side='home',
                       player_id=i, player=f'Player {i}', position='MC', is_starter=True, played=True,
                       minute_on=0, minute_off=90, minutes_played=90)
            for name, dtype in TABLE_SPEC['player_match_stats']:
                if name not in row and name not in {'zero_minutes_flag','position_group_observed','pass_pct_original'}:
                    row[name] = True if dtype == 'boolean' else 0
            row.update(passes=10, passes_completed=8, pass_pct=80.0)
            rows.append(row)
            lineups.append(dict(player_id=i, match_id=mid, age=25))
    players = pd.DataFrame([dict(player_id=i, birth_year_est=1990, height_cm=180, weight_kg=75) for i in range(1,6)])
    # A duplicate, an unidentified row, and a separate flagged match.
    rows.append(rows[0].copy())
    rows.append(dict(rows[0], player_id=0, player=''))
    flagged = dict(rows[0], match_id=999)
    rows.append(flagged)
    issues = pd.DataFrame([dict(comp='eng', season='2526', match_id=999, in_v1_scope=True)])
    gaps = pd.DataFrame(columns=issues.columns)
    return pd.DataFrame(rows), players, pd.DataFrame(matches), pd.DataFrame(lineups), gaps, issues


def test_transform_and_relational_preparation():
    args = sample_inputs()
    result = transform(*args)
    clean, players, matches, profiles = [result[n] for n in ('player_match_clean.parquet','players_clean.parquet','matches_clean.parquet','player_season_profiles.parquet')]
    assert len(args[0]) == 17  # Input unchanged
    assert len(clean) == 14
    assert clean['pass_pct'].eq(80).all()
    assert players['birth_year_lower'].eq(2000).all()
    assert players['birth_year_upper'].eq(2001).all()
    assert profiles['eligible_minutes'].sum() == 1
    assert profiles['primary_position'].eq('Central midfielder').all()
    assert result['cleaning_log.csv']['rows_removed'].sum() == 3
    frames = prepare_frames(clean, players, matches, profiles)
    assert list(frames) == list(TABLE_SPEC)
    assert len(frames['teams']) == 10
    assert len(frames['player_match_stats']) == 14


def test_conflicting_key_fails():
    args = list(sample_inputs())
    args[0] = pd.concat([args[0], args[0].iloc[[0]].assign(goals=2)], ignore_index=True)
    with pytest.raises(AssertionError, match='key conflicts'):
        transform(*args)


def test_invalid_completed_counts_fail():
    args = list(sample_inputs())
    args[0].loc[0, 'tackles_won'] = 5
    # The exact duplicate of this row must receive the same modification.
    args[0].loc[14, 'tackles_won'] = 5
    with pytest.raises(AssertionError, match='tackles_won exceeds'):
        transform(*args)


def test_manifest_and_hash(tmp_path):
    data = b'ScoutIQ test'
    digest = hashlib.sha256(data).hexdigest()
    path = tmp_path / 'test.bin'
    path.write_bytes(data)
    assert sha256(path) == digest
    manifest = tmp_path / 'SHA256SUMS.txt'
    manifest.write_text('\n'.join(f'{digest}  {name}' for name in FILES))
    assert parse_manifest(manifest) == dict.fromkeys(FILES, digest)
    manifest.write_text('')
    with pytest.raises(ValueError, match='missing entries'):
        parse_manifest(manifest)
