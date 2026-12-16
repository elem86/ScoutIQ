"""Versioned recruitment search settings and local SQLite persistence.

No player data, ranking outputs, model changes or analytical writes.
"""
import json
from pathlib import Path
from src.scoutiq_criteria_search import METRICS, Criterion, available_metrics
from src.scoutiq_recruitment_weights import Preference
from src.scoutiq_nine_role_similarity import ROLE
from src.scoutiq_watchlists import WatchlistStore, ROLES, nonblank, positive_int

MODES = ('Statistical leaderboard', 'Custom recruitment criteria', 'Weighted recruitment fit')
DIRECTIONS = ('highest', 'lowest')
LIMITS = (10, 20, 50, 100)
SCHEMA = Path(__file__).resolve().parents[1] / 'sql' / '03_create_recruitment_templates.sql'
FIELDS = {'version','role','season_policy','season','leagues','min_minutes','max_age',
          'exclude_ended','distinct_players','top_k','mode','criteria','preferences',
          'metric','direction','rank_by_fit'}


def integer(value, lo, hi=None):
    if type(value) is not int or value < lo or (hi is not None and value > hi):
        raise ValueError('Invalid integer search setting')
    return value


def validate_settings(s):
    """Validate exact schema and return a detached, JSON-compatible copy."""
    if not isinstance(s, dict) or set(s) != FIELDS or type(s['version']) is not int or s['version'] != 1:
        raise ValueError('Unsupported recruitment settings version or fields')
    if s['role'] not in ROLES or s['mode'] not in MODES or s['season_policy'] not in ('fixed','latest'):
        raise ValueError('Invalid position, search mode or season policy')
    if s['season_policy'] == 'fixed':
        nonblank(s['season'], 'Season', 100)
    elif s['season'] is not None:
        raise ValueError('Latest-season templates must not pin a season')
    if s['leagues'] is not None:
        if not isinstance(s['leagues'], list): raise ValueError('Invalid competition selection')
        for l in s['leagues']: nonblank(l, 'Competition')
        if len(set(s['leagues'])) != len(s['leagues']): raise ValueError('Duplicate competitions')
    integer(s['min_minutes'],1)
    if s['max_age'] is not None: integer(s['max_age'],15,50)
    if type(s['top_k']) is not int or s['top_k'] not in LIMITS: raise ValueError('Invalid result limit')
    for k in ('exclude_ended','distinct_players','rank_by_fit'):
        if type(s[k]) is not bool: raise ValueError('Invalid boolean search setting')
    if s['direction'] not in DIRECTIONS: raise ValueError('Invalid ranking direction')
    def metric(m):
        if not isinstance(m,str) or m not in METRICS or (s['role']!='Goalkeeper' and METRICS[m][0]=='goalkeeping'):
            raise ValueError(f'Unsupported metric for position: {m}')
    metric(s['metric'])
    cs,ps=s['criteria'],s['preferences']
    if not isinstance(cs,list) or not isinstance(ps,list) or len(cs)>8 or len(ps)>8:
        raise ValueError('Invalid requirement or preference count')
    for c in cs:
        if not isinstance(c,dict) or set(c)!={'metric','direction','percent'}: raise ValueError('Invalid requirement fields')
        metric(c['metric']); integer(c['percent'],1,100); Criterion(**c)
    for p in ps:
        if not isinstance(p,dict) or set(p)!={'metric','direction','weight','low','high'}: raise ValueError('Invalid preference fields')
        metric(p['metric']); integer(p['weight'],1,10); integer(p['low'],0,100); integer(p['high'],0,100); Preference(**p)
    if len({p['metric'] for p in ps})!=len(ps): raise ValueError('Duplicate weighted metrics')
    mode=s['mode']
    if mode==MODES[0] and (cs or ps or s['rank_by_fit']): raise ValueError('Leaderboard cannot contain active requirements or preferences')
    if mode==MODES[1] and (not cs or ps): raise ValueError('Criteria search requires requirements only')
    if mode==MODES[2] and (not ps or s['rank_by_fit']): raise ValueError('Weighted search requires preferences and cannot use mean criteria fit')
    return json.loads(json.dumps(s,allow_nan=False))


def capture_settings(*,role,season,leagues,min_minutes,max_age,exclude_ended,distinct_players,top_k,mode,criteria,preferences,metric,direction,rank_by_fit):
    return validate_settings(dict(version=1,role=str(role),season_policy='fixed',season=str(season),
        leagues=[str(l) for l in leagues],min_minutes=int(min_minutes),max_age=None if max_age is None else int(max_age),
        exclude_ended=bool(exclude_ended),distinct_players=bool(distinct_players),top_k=int(top_k),mode=mode,
        criteria=[dict(metric=c.metric,direction=c.direction,percent=int(c.percent)) for c in criteria],
        preferences=[dict(metric=p.metric,direction=p.direction,weight=int(p.weight),low=int(p.low),high=int(p.high)) for p in preferences],
        metric=metric,direction=direction,rank_by_fit=bool(rank_by_fit)))


def with_policy(s,policy):
    s=validate_settings(s)
    if policy not in ('fixed','latest'): raise ValueError('Invalid season policy')
    if policy=='fixed' and s['season'] is None: raise ValueError('Resolve a season before pinning it')
    s['season_policy']=policy
    if policy=='latest': s['season']=None
    return validate_settings(s)


def resolve_settings(s,profiles,raw):
    """Resolve latest only at load time; reject missing evidence before widget changes."""
    s=validate_settings(s)
    role_rows=profiles.loc[profiles[ROLE].eq(s['role'])]
    if role_rows.empty: raise ValueError('Saved position is unavailable in this catalogue')
    if s['season_policy']=='latest':
        rows=role_rows.loc[role_rows.season_start.eq(role_rows.season_start.max())]
    else:
        rows=role_rows.loc[role_rows.season.astype(str).eq(s['season'])]
    pairs=rows[['season','season_start']].drop_duplicates()
    if len(pairs)!=1: raise ValueError('Saved season is unavailable or ambiguous')
    season=str(pairs.iloc[0]['season']); year=int(pairs.iloc[0]['season_start'])
    # The existing search page resolves season from year across the catalogue.
    all_seasons=profiles.loc[profiles.season_start.eq(year),'season'].astype(str).unique()
    if len(all_seasons)!=1 or all_seasons[0]!=season: raise ValueError('Ambiguous catalogue season mapping')
    leagues=sorted(str(x) for x in profiles.comp.unique())
    if s['leagues'] is None: s['leagues']=leagues
    elif not set(s['leagues']).issubset(leagues): raise ValueError('Saved competitions unavailable: '+', '.join(sorted(set(s['leagues'])-set(leagues))))
    options=set(available_metrics(raw,s['role'],season))
    requested={s['metric'],*(c['metric'] for c in s['criteria']),*(p['metric'] for p in s['preferences'])}
    if requested-options: raise ValueError('Saved metrics unavailable in this season/position: '+', '.join(sorted(requested-options)))
    if len(s['preferences'])>min(8,len(options)): raise ValueError('Too many weighted metrics for this cohort')
    s.update(season_policy='fixed',season=season)
    return validate_settings(s),year


def widget_values(s,year):
    """Exact keys of the existing recruitment page; no writes to Streamlit here."""
    s=validate_settings(s)
    if s['season_policy']!='fixed' or s['leagues'] is None: raise ValueError('Resolve settings before applying')
    ctx=f"{s['role']}_{s['season']}"
    out={'criteria_role':s['role'],'criteria_year':year,'criteria_limit':s['top_k'],
         'criteria_leagues':s['leagues'],'criteria_mins':s['min_minutes'],
         'criteria_age_enabled':s['max_age'] is not None,'criteria_age':s['max_age'] or 23,
         'criteria_exclude':s['exclude_ended'],'criteria_distinct':s['distinct_players'],
         'criteria_mode':s['mode'],f'criteria_rank_{ctx}':s['metric'],
         f"criteria_rank_direction_{ctx}_{s['metric']}":s['direction'],'criteria_result':None}
    if s['mode']==MODES[1]:
        out['criteria_count']=len(s['criteria']); out['criteria_order']='Mean directional percentile' if s['rank_by_fit'] else 'Selected statistic'
    if s['mode']==MODES[2]:
        out['weighted_required_count']=len(s['criteria']); out[f'weighted_count_{ctx}']=len(s['preferences'])
    for i,c in enumerate(s['criteria']):
        out[f'criterion_metric_{ctx}_{i}']=c['metric']; out[f"criterion_dir_{ctx}_{i}_{c['metric']}"]=c['direction']; out[f'criterion_pct_{ctx}_{i}']=c['percent']
    for i,p in enumerate(s['preferences']):
        out[f'weighted_metric_{ctx}_{i}']=p['metric']; out[f"weighted_direction_{ctx}_{i}_{p['metric']}"]=p['direction']; out[f'weighted_importance_{ctx}_{i}']=p['weight']; out[f'weighted_range_{ctx}_{i}']=(p['low'],p['high'])
    return out


def _preset(role, specs, age=25, mins=900):
    return validate_settings(dict(version=1,role=role,season_policy='latest',season=None,leagues=None,min_minutes=mins,max_age=age,
        exclude_ended=True,distinct_players=True,top_k=20,mode=MODES[2],criteria=[],
        preferences=[dict(metric=m,direction=d,weight=w,low=40,high=60) for m,d,w in specs],metric=specs[0][0],direction='highest',rank_by_fit=False))


def built_in_templates():
    # Illustrative scouting priorities, not learned weights or validated talent scores.
    return {
      'Goalkeeper — distribution and activity': _preset('Goalkeeper',[('long_balls_completed_p90','highest',8),('pass_accuracy_pct_benchmark','highest',8),('keeper_sweeper_p90','highest',6),('errors_leading_to_goal_p90','lowest',10)],28),
      'Centre-back — ball-playing': _preset('Centre-back',[('progressive_passes_p90','highest',10),('pass_accuracy_pct_benchmark','highest',8),('aerials_won_p90','highest',7),('interceptions_p90','highest',6)]),
      'Full-back — two-way involvement': _preset('Full-back',[('crosses_completed_p90','highest',8),('xa_p90','highest',7),('tackles_won_p90','highest',8),('ball_recoveries_p90','highest',7)]),
      'Wide defensive role — wide progression': _preset('Wide defensive role',[('progressive_passes_p90','highest',8),('crosses_completed_p90','highest',9),('ball_recoveries_p90','highest',7),('interceptions_p90','highest',7)]),
      'Defensive midfielder — ball-winning': _preset('Defensive midfielder',[('interceptions_p90','highest',10),('tackles_won_p90','highest',9),('ball_recoveries_p90','highest',8),('progressive_passes_p90','highest',6),('pass_accuracy_pct_benchmark','highest',5)]),
      'Central midfielder — progression': _preset('Central midfielder',[('progressive_passes_p90','highest',10),('passes_final_third_p90','highest',8),('key_passes_p90','highest',7),('pass_accuracy_pct_benchmark','highest',7)]),
      'Attacking midfielder — chance creation': _preset('Attacking midfielder',[('xa_p90','highest',10),('key_passes_p90','highest',9),('big_chances_created_p90','highest',8),('passes_into_box_p90','highest',7)]),
      'Winger — young creator': _preset('Winger',[('xa_p90','highest',10),('dribbles_completed_p90','highest',9),('key_passes_p90','highest',8),('crosses_completed_p90','highest',6)],23,450),
      'Striker — scoring threat': _preset('Striker',[('npxg_p90','highest',10),('non_penalty_goals_p90','highest',9),('shots_inside_box_p90','highest',7),('shots_on_target_p90','highest',6)])}


from src.scoutiq_workspace import connect_workspace, initialize_workspace


class RecruitmentTemplateStore(WatchlistStore):
    def initialize(self):
        if self.connect is connect_workspace:
            return initialize_workspace()
        # Execute DDL without bound parameters (multi-statement SQL).
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SCHEMA.read_text(encoding='utf-8'))

    def lists(self):
        return self._run('SELECT id,name,settings,created_at,updated_at FROM scoutiq_recruitment.search_templates ORDER BY lower(name),id',fetch='all')

    def create(self,name,settings):
        return self._run('INSERT INTO scoutiq_recruitment.search_templates(name,settings) VALUES (%s,%s::jsonb) RETURNING id,name',
            (nonblank(name,'Search name'),json.dumps(validate_settings(settings),allow_nan=False)), 'one')

    def rename(self,template_id,name):
        return self._run('UPDATE scoutiq_recruitment.search_templates SET name=%s,updated_at=now() WHERE id=%s RETURNING id,name',
            (nonblank(name,'Search name'),positive_int(template_id)), 'one')

    def update_settings(self,template_id,settings):
        return self._run('UPDATE scoutiq_recruitment.search_templates SET settings=%s::jsonb,updated_at=now() WHERE id=%s RETURNING id,name',
            (json.dumps(validate_settings(settings),allow_nan=False),positive_int(template_id)), 'one')

    def duplicate(self,template_id,name):
        return self._run('INSERT INTO scoutiq_recruitment.search_templates(name,settings) SELECT %s,settings FROM scoutiq_recruitment.search_templates WHERE id=%s RETURNING id,name',
            (nonblank(name,'Search name'),positive_int(template_id)), 'one')

    def delete(self,template_id):
        return self._run('DELETE FROM scoutiq_recruitment.search_templates WHERE id=%s',(positive_int(template_id),))

# scoutiq-standalone-sqlite-v1
