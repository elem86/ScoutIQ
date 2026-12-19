"""Read-only Streamlit v4 helpers for nine-role ScoutIQ profiles.

No model training or writes. The UI never tries to resolve a 4-key reference
from name or the legacy 3-key index. Preserve v3 helpers and API unchanged.
"""
from pathlib import Path
import numpy as np
import pandas as pd

from src.scoutiq_nine_role_similarity import ROLE, RKEY
from src.scoutiq_similarity import distances
from src.scoutiq_app_support import (
    age_label, season_label, league_label, feature_label, discover,
    percentile_profile, metric_direction, portrait_for, radar_figure,
    horizontal_figure, PLAYER_COLORS,
)


def profile_key(row):
    """Four-part key; role is not optional, even if a player has one role."""
    return (str(row['comp']), str(row['season']), int(row['player_id']), str(row[ROLE]))


def profile_label(row):
    """Show exact recorded role, avoiding ambiguous same-season selector entries."""
    return (f"{row['player']} | {row['profile_last_team']} | "
            f"{league_label(row['comp'])} | {season_label(row['season_start'])} | "
            f"{row[ROLE]} · {int(row['minutes']):,} min | ID {row['player_id']}")


def role_options(profiles, reference, raw=None):
    """All recorded mapped roles for this player/competition/season.

    The ML index deliberately excludes many <450-minute and incomplete-case
    profiles. This selector is for viewing recorded statistics, not a list of
    profiles eligible for similarity searches. The raw four-key source includes
    consolidated Winger totals and does not include unclassified substitutes.
    """
    comp, season, pid = str(reference['comp']), str(reference['season']), str(reference['player_id'])
    rows = profiles.loc[
        profiles.comp.astype(str).eq(comp)
        & profiles.season.astype(str).eq(season)
        & profiles.player_id.astype(str).eq(pid)
    ]
    if rows.duplicated(RKEY).any():
        raise ValueError('Duplicate four-part role identity in player selection')
    options = {profile_key(r): float(r['minutes']) for _,r in rows.iterrows()}
    if raw is not None:
        if not isinstance(raw.index, pd.MultiIndex) or raw.index.nlevels != 4:
            raise ValueError('Position-level raw data requires a unique four-part index')
        if not raw.index.is_unique:
            raise ValueError('Duplicate recorded-position profile identity')
        for key in raw.index:
            if (str(key[0]),str(key[1]),str(key[2])) != (comp,season,pid):
                continue
            role = str(key[3])
            if role in ('__UNMAPPED__','Unknown','Wide midfielder'):
                continue
            record = raw.loc[key]
            mins = pd.to_numeric(record.get('minutes'), errors='coerce')
            if pd.isna(mins) or not np.isfinite(float(mins)) or mins <= 0:
                continue
            options[(comp,season,int(pid),role)] = float(mins)
    return sorted(options, key=lambda k: (-options[k], k[3]))


def resolve_display_profile(engine, profiles, raw, key):
    """Return (role profile, ML-ready bool) without fabricating model fields.

    If a recorded role is absent from the ML index, its raw statistical row is
    still viewable using the *exact* four-part identity. Only season-level
    metadata can be inherited from the same player/competition/season.
    """
    comp,season,pid,role = key
    same = profiles.loc[
        profiles.comp.astype(str).eq(str(comp))
        & profiles.season.astype(str).eq(str(season))
        & profiles.player_id.astype(str).eq(str(pid))
    ]
    exact = same.loc[same[ROLE].eq(role)]
    if len(exact) > 1:
        raise ValueError('Duplicate ML role identity')
    if len(exact) == 1:
        return engine.reference(*key), True
    if raw is None:
        raise KeyError('Cannot inspect a non-ML role without its recorded-position statistics')
    source = exact_position_record(raw, pd.Series(dict(comp=comp, season=season, player_id=pid, **{ROLE:role})))
    if source is None:
        raise KeyError(f'Recorded position not found in source: {key!r}')
    mins = pd.to_numeric(source.get('minutes'), errors='coerce')
    if pd.isna(mins) or not np.isfinite(float(mins)) or mins <= 0:
        raise ValueError('Recorded role must have positive minutes')
    base = source.copy()
    # Only player-season metadata may be inherited from another role.
    if not same.empty:
        metadata = same.iloc[0]
        for c in SEASON_METADATA:
            if c in metadata and (c not in base or pd.isna(base[c])):
                base[c] = metadata[c]
    base = base.drop(labels=[c for c in base.index if str(c).startswith('z__')])
    base['comp'],base['season'],base['player_id'] = str(comp),str(season),int(pid)
    base[ROLE] = role
    base['primary_position'] = role
    base['minutes'] = float(mins)
    base['archetype'] = 'Not assigned — no ML-ready profile'
    base['assignment_warning'] = 'No ML cluster assignment'
    base['role_shift_warning'] = 'Not evaluated'
    base['archetype_review_required'] = False
    base['season_start'] = 2000 + int(str(season)[:2])
    for c, default in DISPLAY_DEFAULTS.items():
        if c not in base or pd.isna(base[c]):
            base[c] = default if c != 'player' else f'Player ID {pid}'
    return base, False


def compare_profiles(engine, left_key, right_key):
    a, b = engine.reference(*left_key), engine.reference(*right_key)
    if a[ROLE] != b[ROLE]:
        raise ValueError('Only compare players within the same recorded positional group.')
    cols = engine.features(a[ROLE])
    table = pd.DataFrame({'Feature':[c.removeprefix('z__') for c in cols],
                          'Reference z':[float(a[c]) for c in cols],
                          'Comparison z':[float(b[c]) for c in cols]})
    table['Absolute gap']=(table['Reference z']-table['Comparison z']).abs()
    return table, float(distances(a, b.to_frame().T, cols)[0])


def comparison_names(a, b):
    names=[str(a.player),str(b.player)]
    if names[0] == names[1] or str(a.player_id)==str(b.player_id):
        names=[f'{r.player} · {r[ROLE]} · {season_label(r.season_start)} · {league_label(r.comp)}'
               for r in (a,b)]
    if names[0]==names[1]:
        names=[f'{s} · ID {r.player_id}' for s,r in zip(names,(a,b))]
    return names


def display_table(frame):
    """Whitelisted columns; only published profile and retrieval metadata."""
    labels={'rank':'Rank','player':'Player','profile_last_team':'Last observed club',
            'comp':'Competition',ROLE:'Position','minutes':'Minutes',
            'archetype':'Archetype','distance':'RMS distance','career_status':'Career status',
            'assignment_warning':'Assignment warning','role_shift_warning':'Role shift warning',
            'closest_features':'Closest features','largest_gaps':'Largest gaps',
            'same_archetype':'Same archetype','similarity_feature_set':'Similarity feature set',
            'sample_size':'Sample size','ml_ready':'ML-ready'}
    out=frame[[c for c in labels if c in frame]].rename(columns=labels).copy()
    if 'season_start' in frame:
        out.insert(min(4,len(out.columns)),'Season',frame.season_start.map(season_label))
    if 'age_accepted' in frame:
        out['Season-start age']=frame.apply(age_label,axis=1)
    if 'Competition' in out:
        out['Competition']=out['Competition'].map(league_label)
    for c in ('Closest features','Largest gaps'):
        if c in out:
            out[c]=out[c].map(lambda v: '; '.join(feature_label(y.strip()) for y in v.split(';'))
                              if isinstance(v,str) and v else v)
    if 'RMS distance' in out:
        out['RMS distance']=out['RMS distance'].round(4)
    return out


def prepare_raw_feature_table(position_raw, merged_winger_raw):
    """Exact position-scoped source values; no guessed 3-key overall fallback.

    Merged Winger source statistics are *reaggregated* from ML/MR/AML/AMR/FWL/FWR,
    not copied from either one of the former separate source roles.
    """
    required=set(RKEY)
    for label,frame in [('positions',position_raw),('merged winger',merged_winger_raw)]:
        if not required<=set(frame):
            raise ValueError(f'{label} missing required identity: {sorted(required-set(frame))}')
    position = position_raw.loc[
        ~position_raw[ROLE].isin(['Winger','Wide midfielder','__UNMAPPED__'])
    ].copy()
    wing=merged_winger_raw.copy()
    # 18C exports merged totals plus selected model features, not all metadata.
    # Retrieve the latest observed wide-role club, never the overall season club.
    keys = RKEY[:-1]
    old_wide = position_raw.loc[position_raw[ROLE].isin(['Winger','Wide midfielder'])].copy()
    metadata = [c for c in SEASON_METADATA + ('profile_last_team','profile_last_appearance','profile_last_team_id') if c in old_wide]
    if metadata and len(old_wide):
        if 'profile_last_appearance' in old_wide:
            old_wide = old_wide.sort_values('profile_last_appearance',kind='stable',na_position='first')
        else:
            # Without dates, the latest wide-role club cannot be established.
            metadata = [c for c in metadata if not c.startswith('profile_last_')]
        latest = old_wide.drop_duplicates(keys,keep='last')[keys+metadata]
        wing = wing.merge(latest,on=keys,how='left',validate='one_to_one',suffixes=('','__source'))
        for c in metadata:
            src=c+'__source'
            if src in wing:
                wing[c]=wing[c].combine_first(wing[src]); wing=wing.drop(columns=src)
    # Broader Winger scouting metrics are not necessarily in the 18C registry.
    for metric in SCOUTING_METRICS_BY_ROLE['Winger']:
        if metric.endswith('_p90') and metric[:-4] in wing:
            computed=90.0*pd.to_numeric(wing[metric[:-4]],errors='coerce').astype(float).div(
                pd.to_numeric(wing.minutes,errors='coerce').astype(float).where(wing.minutes.gt(0)))
            wing[metric]=wing[metric].combine_first(computed) if metric in wing else computed
    if not wing[ROLE].eq('Winger').all():
        raise ValueError('Merged winger source contains other positions')
    out=pd.concat([position,wing],ignore_index=True,sort=False)
    for c in ['comp','season']:
        out[c]=out[c].astype(str)
    out['player_id']=pd.to_numeric(out.player_id,errors='raise').astype('int64')
    if out[RKEY].isna().any().any() or out.duplicated(RKEY).any():
        raise ValueError('Ambiguous four-part raw feature source')
    return out.set_index(RKEY,verify_integrity=True).sort_index()


def load_position_raw(root):
    root=Path(root)/'data'/'processed'/'scoutiq_ml'
    old=pd.read_parquet(root/'multi_position_features'/'observed_position_features.parquet')
    merged=pd.read_parquet(root/'wide_position_consolidation_experiment'/'wing_experiment_merged_features.parquet')
    return prepare_raw_feature_table(old,merged)


def raw_values(raw,row,features):
    if raw is None:
        return [float('nan')]*len(features)
    key=profile_key(row)
    try:
        record=raw.loc[key]
    except KeyError:
        return [float('nan')]*len(features)
    if isinstance(record,pd.DataFrame):
        raise ValueError('Duplicate four-part raw profile key')
    return [pd.to_numeric(record.get(f,float('nan')),errors='coerce') for f in features]


def position_usage_table(usage, reference):
    """All positive-minute recorded role buckets, not only ML-ready profiles.

    Unknown substitute minutes are shown explicitly. A recorded match role is
    not the player's exact interval-by-interval position in that match.
    """
    keys=['comp','season','player_id',ROLE,'minutes']
    if not set(keys)<=set(usage):
        raise ValueError('Position-usage source missing columns')
    mask=(usage.comp.astype(str).eq(str(reference['comp']))
          & usage.season.astype(str).eq(str(reference['season']))
          & usage.player_id.astype(str).eq(str(reference['player_id'])))
    rows=usage.loc[mask,keys].copy()
    if rows.empty:
        return pd.DataFrame(columns=['Position','Minutes','Share (%)'])
    rows['Position']=rows[ROLE].replace({
        'Wide midfielder':'Winger', '__UNMAPPED__':'Unclassified substitute',
    })
    rows['minutes']=pd.to_numeric(rows.minutes,errors='raise')
    if rows.minutes.isna().any() or rows.minutes.lt(0).any():
        raise ValueError('Invalid recorded positional minutes')
    agg=(rows.groupby('Position',as_index=False).minutes.sum()
          .rename(columns={'minutes':'Minutes'})
          .sort_values(['Minutes','Position'],ascending=[False,True],kind='stable'))
    total=agg.Minutes.sum()
    if total<=0:
        raise ValueError('No positive minutes for selected season')
    agg['Share (%)']=(100*agg.Minutes/total).round(1)
    return agg.reset_index(drop=True)


def load_usage(root):
    path=(Path(root)/'data'/'processed'/'scoutiq_ml'/'multi_position_foundation'
          /'observed_position_foundation.parquet')
    frame=pd.read_parquet(path,columns=['comp','season','player_id',ROLE,'minutes'])
    if frame.duplicated(RKEY).any():
        raise ValueError('Duplicate four-part usage bucket')
    return frame


def usage_total(table):
    return int(table['Minutes'].sum()) if len(table) else 0




# Presentation-only scouting views. These ARE NOT the positional similarity
# feature registries and never alter RMS distances, scalers or PCA/clusters.
# Non-model statistics remain available even when the selected role's model
# does not use them. Profile and reference cohort are always role/season scoped.
SCOUTING_METRICS_BY_ROLE = {
    'Goalkeeper': (
        'saves_p90', 'claims_p90', 'keeper_sweeper_p90',
        'pass_accuracy_pct_benchmark', 'long_ball_accuracy_pct_benchmark',
        'errors_leading_to_goal_p90',
    ),
    'Centre-back': (
        'interceptions_p90', 'tackles_won_p90', 'aerials_won_p90',
        'clearances_p90', 'progressive_passes_p90', 'pass_accuracy_pct_benchmark',
        'xg_p90',
    ),
    'Full-back': (
        'tackles_won_p90', 'interceptions_p90', 'ball_recoveries_p90',
        'progressive_passes_p90', 'crosses_completed_p90', 'xa_p90', 'xg_p90',
    ),
    'Wide defensive role': (
        'tackles_won_p90', 'interceptions_p90', 'ball_recoveries_p90',
        'progressive_passes_p90', 'crosses_completed_p90', 'xa_p90', 'xg_p90',
    ),
    'Defensive midfielder': (
        'interceptions_p90', 'tackles_won_p90', 'ball_recoveries_p90',
        'progressive_passes_p90', 'pass_accuracy_pct_benchmark', 'xa_p90', 'xg_p90',
    ),
    'Central midfielder': (
        'progressive_passes_p90', 'passes_final_third_p90',
        'ball_recoveries_p90', 'interceptions_p90',
        'xg_p90', 'xa_p90', 'goals_p90', 'assists_p90',
    ),
    'Attacking midfielder': (
        'xg_p90', 'xa_p90', 'goals_p90', 'assists_p90',
        'key_passes_p90', 'passes_into_box_p90', 'dribbles_completed_p90',
    ),
    'Winger': (
        'xg_p90', 'xa_p90', 'goals_p90', 'assists_p90',
        'shots_p90', 'dribbles_completed_p90', 'passes_into_box_p90',
        'progressive_passes_p90',
    ),
    'Striker': (
        'xg_p90', 'npxg_p90', 'goals_p90', 'shots_p90',
        'shots_on_target_p90', 'xa_p90', 'aerials_won_p90',
    ),
}
OUTPUT_TOTAL_FIELDS = ('goals', 'assists', 'xg', 'xa')


def exact_position_record(raw, row):
    """Retrieve only the four-part recorded-role source; never use season totals."""
    if raw is None:
        return None
    key = profile_key(row)
    try:
        record = raw.loc[key]
    except KeyError:
        return None
    if isinstance(record, pd.DataFrame):
        raise ValueError('Duplicate four-part raw profile key')
    return record


def position_attacking_totals(raw, row):
    """Position-only goals, assists, xG and xA; missing stays None (not zero)."""
    record = exact_position_record(raw, row)
    result = {}
    for field in OUTPUT_TOTAL_FIELDS:
        val = pd.to_numeric(record.get(field), errors='coerce') if record is not None else float('nan')
        result[field] = float(val) if pd.notna(val) and np.isfinite(float(val)) else None
    return result


def role_scouting_percentiles(engine, row, raw, *, min_minutes=900):
    """Role-specific descriptive percentiles, separate from the model radar.

    Eligible peer cohort: *same position and season*, >=min_minutes, same
    ML-ready profile population as the original percentile view. Raw metric
    values are obtained by exact four-part identity. Missing values are
    excluded per metric, never substituted with another role or season.
    """
    columns = ['Feature ID','Feature','Source feature value','Percentile',
               'Benchmark n','Interpretation']
    role = str(row[ROLE])
    if role not in SCOUTING_METRICS_BY_ROLE:
        raise ValueError(f'Unknown scouting role: {role}')
    if raw is None:
        return pd.DataFrame(columns=columns), 0
    ref = exact_position_record(raw, row)
    if ref is None:
        return pd.DataFrame(columns=columns), 0
    cohort = engine.role_table(role)
    cohort = cohort.loc[cohort.season_start.eq(row.season_start) & cohort.minutes.ge(min_minutes)]
    n_profiles = len(cohort)
    if n_profiles == 0:
        return pd.DataFrame(columns=columns), 0
    # Align the source to the engine's approved peer cohort, preserving role.
    peer_keys = pd.MultiIndex.from_frame(cohort[RKEY])
    peer_raw = raw.reindex(peer_keys)
    results = []
    for metric in SCOUTING_METRICS_BY_ROLE[role]:
        if metric not in raw.columns:
            continue
        value = pd.to_numeric(ref.get(metric), errors='coerce')
        if pd.isna(value) or not np.isfinite(float(value)):
            continue
        vals = pd.to_numeric(peer_raw[metric], errors='coerce').to_numpy(dtype=float)
        vals = vals[np.isfinite(vals)]
        if not len(vals):
            continue
        score = 100.0 * (np.count_nonzero(vals < value) + 0.5 * np.count_nonzero(vals == value)) / len(vals)
        results.append({'Feature ID':metric, 'Feature':feature_label(metric),
                        'Source feature value':float(value), 'Percentile':float(score),
                        'Benchmark n':len(vals), 'Interpretation':metric_direction(metric)})
    return pd.DataFrame(results,columns=columns), n_profiles


# Metadata that is shared across recorded roles, not performance or club fields.
SEASON_METADATA = ('player','competition_name','career_status','recruitment_excluded',
                   'age_accepted','age_candidate','age_estimated_lower','age_estimated_upper',
                   'birth_date_status')
DISPLAY_DEFAULTS = {'player':'Unknown','profile_last_team':'Unknown recorded club',
                    'career_status':'Unknown','birth_date_status':'Unknown'}


def sample_label(minutes):
    m=float(minutes)
    if m < 180: return 'Very limited'
    if m < 450: return 'Limited'
    if m < 900: return 'Emerging'
    if m < 1800: return 'Standard'
    return 'Established'


def scouting_catalog(profiles, raw):
    """All positive-minute mapped rows, even if the player has no ML profile."""
    ml=profiles.copy()
    if ml.duplicated(RKEY).any(): raise ValueError('Duplicate ML identity')
    ml['ml_ready']=True
    if raw is None:
        out=ml
    else:
        source=raw.reset_index()
        source=source.loc[source[ROLE].isin(SCOUTING_METRICS_BY_ROLE) & source.minutes.gt(0)].copy()
        if source.duplicated(RKEY).any(): raise ValueError('Duplicate scouting identity')
        source['season_start']=2000+source.season.astype(str).str[:2].astype(int)
        source['primary_position']=source[ROLE]
        # Slim catalogue: do not load every raw feature into dropdown operations.
        fields=list(dict.fromkeys(RKEY+['minutes','season_start','primary_position','profile_last_team']+list(SEASON_METADATA)))
        source=source.reindex(columns=fields)
        source['ml_ready']=False
        source['archetype']='Not assigned — no ML-ready profile'
        source['assignment_warning']='No ML cluster assignment'
        source['role_shift_warning']='Not evaluated'
        source['archetype_review_required']=False
        only=source.merge(ml[RKEY],on=RKEY,how='left',indicator=True,validate='one_to_one')
        only=only.loc[only._merge.eq('left_only')].drop(columns='_merge')
        out=pd.concat([ml,only],ignore_index=True,sort=False)
    for c,default in DISPLAY_DEFAULTS.items():
        if c not in out: out[c]=default
        out[c]=out[c].fillna(default)
    out['sample_size']=out.minutes.map(sample_label)
    if out.duplicated(RKEY).any(): raise ValueError('Duplicate catalogue identity')
    return out


def descriptive_percentiles(row, raw, *, min_minutes=900, min_peers=10):
    """Raw per-metric midranks using all same-role/season >=900-minute peers.

    The selected row need not qualify for ML or meet the peer minute threshold.
    A missing target or insufficient finite peers yields a missing percentile,
    not a zero. min_peers is an editorial guardrail, not calibrated reliability.
    """
    columns=['Feature ID','Feature','Source feature value','Percentile','Benchmark n','Interpretation']
    ref=exact_position_record(raw,row)
    if ref is None: return pd.DataFrame(columns=columns),0
    role=str(row[ROLE]); season=str(row['season'])
    mask=(raw.index.get_level_values(ROLE)==role)&(raw.index.get_level_values('season')==season)&raw.minutes.ge(min_minutes).to_numpy()
    cohort=raw.loc[mask]
    result=[]
    for metric in SCOUTING_METRICS_BY_ROLE[role]:
        value=pd.to_numeric(ref.get(metric,np.nan),errors='coerce')
        values=pd.to_numeric(cohort[metric],errors='coerce').to_numpy(dtype=float,na_value=np.nan) if metric in cohort else np.array([])
        values=values[np.isfinite(values)]
        score=np.nan
        if pd.notna(value) and np.isfinite(float(value)) and len(values)>=min_peers:
            score=100*(np.count_nonzero(values<value)+.5*np.count_nonzero(values==value))/len(values)
        result.append({'Feature ID':metric,'Feature':feature_label(metric),
            'Source feature value':float(value) if pd.notna(value) and np.isfinite(float(value)) else np.nan,
            'Percentile':score,'Benchmark n':len(values),'Interpretation':metric_direction(metric)})
    return pd.DataFrame(result,columns=columns),len(cohort)


def shared_radar_tables(left, right):
    """Align axes by feature ID; retain only finite percentiles on both sides.

    Do not interpret an unavailable metric as zero or pair values by row order.
    The caller should show a radar only when at least three shared axes remain.
    """
    columns = ['Feature ID', 'Feature', 'Percentile']
    a = left[columns].set_index('Feature ID', verify_integrity=True)
    b = right[columns].set_index('Feature ID', verify_integrity=True).reindex(a.index)
    av = pd.to_numeric(a.Percentile, errors='coerce').to_numpy(dtype=float, na_value=np.nan)
    bv = pd.to_numeric(b.Percentile, errors='coerce').to_numpy(dtype=float, na_value=np.nan)
    shared = np.isfinite(av) & np.isfinite(bv) & (av >= 0) & (av <= 100) & (bv >= 0) & (bv <= 100)
    a, b = a.loc[shared].copy(), b.loc[shared].copy()
    a['Percentile'], b['Percentile'] = av[shared], bv[shared]
    b['Feature'] = a['Feature']
    return a.reset_index(), b.reset_index()


__all__=['age_label','season_label','profile_key','profile_label','discover',
         'compare_profiles','display_table','league_label','feature_label',
         'percentile_profile','raw_values','portrait_for','comparison_names',
         'metric_direction','radar_figure','horizontal_figure','role_options','resolve_display_profile',
         'load_position_raw','load_usage','position_usage_table','usage_total',
         'prepare_raw_feature_table','PLAYER_COLORS',
         'SCOUTING_METRICS_BY_ROLE','OUTPUT_TOTAL_FIELDS','exact_position_record',
         'position_attacking_totals','role_scouting_percentiles']
