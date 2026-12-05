"""Presentation helpers for the local ScoutIQ UI. No IO or model changes."""
import pandas as pd
from src.scoutiq_similarity import distances


def season_label(start):
    start = int(start)
    return f'{start}/{str(start + 1)[-2:]}'


def age_label(row):
    exact, lo, hi = (row.get(k) for k in ('age_accepted', 'age_estimated_lower', 'age_estimated_upper'))
    if pd.notna(exact):
        return f'{float(exact):g} (accepted)'
    if pd.notna(lo) and pd.notna(hi) and lo <= hi:
        return f'{float(lo):g}–{float(hi):g} (estimated)'
    return 'Unknown'


def profile_key(row):
    return (str(row['comp']), str(row['season']), row['player_id'])


def profile_label(row):
    return (f"{row['player']} | {row['profile_last_team']} | "
            f"{row['comp']} | {season_label(row['season_start'])} | "
            f"{row['primary_position']} | ID {row['player_id']}")


def discover(profiles, name='', roles=None, seasons=None, leagues=None, min_minutes=450):
    """Explorer filters, not recruitment eligibility; no deduplication."""
    p = profiles
    if name.strip():
        p = p.loc[p.player.astype('string').str.contains(name.strip(), case=False, regex=False, na=False)]
    for col, values in [('primary_position', roles), ('season_start', seasons), ('comp', leagues)]:
        if values is not None:
            p = p.loc[p[col].isin(values)]
    p = p.loc[p.minutes.ge(min_minutes)].copy()
    return p.sort_values(['season_start', 'minutes', 'player', 'comp', 'player_id'],
                         ascending=[False, False, True, True, True], kind='stable')


def compare_profiles(engine, left_key, right_key):
    a, b = engine.reference(*left_key), engine.reference(*right_key)
    if a.primary_position != b.primary_position:
        raise ValueError('Compare profiles within the same positional feature space.')
    cols = engine.features(a.primary_position)
    table = pd.DataFrame({'Feature': [c.removeprefix('z__') for c in cols],
                          'Reference z': [float(a[c]) for c in cols],
                          'Comparison z': [float(b[c]) for c in cols]})
    table['Absolute gap'] = (table['Reference z'] - table['Comparison z']).abs()
    return table, float(distances(a, b.to_frame().T, cols)[0])


def display_table(frame):
    """Whitelist player metadata, never expose internal standardized columns by default."""
    labels = {'rank':'Rank', 'player':'Player', 'profile_last_team':'Last observed club',
              'comp':'Competition', 'primary_position':'Position', 'minutes':'Minutes',
              'archetype':'Archetype', 'distance':'RMS distance', 'career_status':'Career status',
              'assignment_warning':'Assignment warning', 'role_shift_warning':'Role shift warning',
              'closest_features':'Closest features', 'largest_gaps':'Largest gaps',
              'same_archetype':'Same archetype'}
    out = frame[[c for c in labels if c in frame]].rename(columns=labels).copy()
    if 'season_start' in frame:
        out.insert(min(4, len(out.columns)), 'Season', frame.season_start.map(season_label))
    if 'age_accepted' in frame:
        out['Season-start age'] = frame.apply(age_label, axis=1)
    if 'RMS distance' in out:
        out['RMS distance'] = out['RMS distance'].round(4)
    return out
