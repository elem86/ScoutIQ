"""Offline report preparation; no Streamlit, model training or database changes.
All player-level outputs are private. AI drafts are never automatically approved.
"""
import hashlib
import json
import math
import re
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY, ROLE, RELEASE_SUBDIR
from src.scoutiq_nine_role_app_support import SCOUTING_METRICS_BY_ROLE, sample_label
from src.scoutiq_criteria_search import METRICS, metric_values, midrank, numeric
from src.scoutiq_app_support import feature_label

VERSION = 'report-prep-1'
BENCHMARK_MINUTES = 900
MIN_PEERS = 10
EXTRA = {
    'Goalkeeper': ('long_ball_accuracy_pct_benchmark', 'claims_failed_p90'),
    'Centre-back': ('aerial_success_pct_benchmark', 'dribbled_past_p90', 'long_ball_accuracy_pct_benchmark'),
    'Full-back': ('cross_accuracy_pct_benchmark', 'dribble_success_pct_benchmark', 'dispossessed_p90'),
    'Wide defensive role': ('cross_accuracy_pct_benchmark', 'dribble_success_pct_benchmark', 'dispossessed_p90'),
    'Defensive midfielder': ('tackle_success_pct_benchmark', 'dispossessed_p90', 'long_ball_accuracy_pct_benchmark'),
    'Central midfielder': ('pass_accuracy_pct_benchmark', 'key_passes_p90', 'dispossessed_p90'),
    'Attacking midfielder': ('dribble_success_pct_benchmark', 'dispossessed_p90', 'progressive_passes_p90'),
    'Winger': ('dribble_success_pct_benchmark', 'dispossessed_p90', 'crosses_completed_p90'),
    'Striker': ('aerial_success_pct_benchmark', 'shot_on_target_pct_benchmark', 'non_penalty_goals_p90'),
}
# Patterns are descriptive only, not player classifications or tactical claims.
PAIRS = (
    ('progressive_passes_p90','pass_accuracy_pct_benchmark','High recorded progression and pass completion coexist.'),
    ('xa_p90','key_passes_p90','Chance-creation indicators are jointly elevated.'),
    ('ball_recoveries_p90','interceptions_p90','Recovery and interception volumes are jointly elevated.'),
    ('dribbles_completed_p90','dribble_success_pct_benchmark','Completed dribbles and dribble success are jointly elevated.'),
    ('aerials_won_p90','aerial_success_pct_benchmark','Aerial wins and aerial success are jointly elevated.'),
    ('xg_p90','goals_p90','Expected and recorded scoring output are jointly elevated.'),
    ('crosses_completed_p90','cross_accuracy_pct_benchmark','Completed crossing volume and crossing accuracy are jointly elevated.'),
    ('saves_p90','claims_p90','Both save and claim volumes are elevated; workload and team context matter.'),
    ('progressive_passes_p90','ball_recoveries_p90','Both progressive passing and ball recovery volumes are elevated.'),
)
VIDEO = {
    'Goalkeeper':'Review shot difficulty, positioning, cross decisions and distribution under pressure.',
    'Centre-back':'Review defensive positioning, aerial duels, recovery runs and build-up under pressure.',
    'Full-back':'Review defensive positioning, overlap timing, crossing context and transition recovery.',
    'Wide defensive role':'Review width, defensive transitions, recovery runs and final-third delivery.',
    'Defensive midfielder':'Review screening, receiving under pressure, distribution and defensive positioning.',
    'Central midfielder':'Review scanning, receiving under pressure, progression choices and defensive transitions.',
    'Attacking midfielder':'Review movement between lines, receiving under pressure and final-pass decisions.',
    'Winger':'Review one-on-one context, off-ball movement, delivery choices and defensive transitions.',
    'Striker':'Review shot selection, movement, link-up play and pressing responsibilities.',
}

def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)


def evidence_rows(raw, catalog):
    """Compute same-season/role midranks once per metric, not once per player."""
    if not raw.index.is_unique or list(raw.index.names) != RKEY or catalog.duplicated(RKEY).any():
        raise ValueError('Exact, unique four-part keys required')
    meta = catalog.set_index(RKEY, verify_integrity=True)
    for (role, season), group in raw.groupby(level=[ROLE, 'season'], sort=True):
        if role not in SCOUTING_METRICS_BY_ROLE:
            continue
        group = group.loc[numeric(group, 'minutes').gt(0)]
        if group.empty:
            continue
        peer = numeric(group,'minutes').ge(BENCHMARK_MINUTES)
        metrics = tuple(dict.fromkeys(SCOUTING_METRICS_BY_ROLE[role] + EXTRA[role]))
        stats = {}
        for m in metrics:
            values = metric_values(group,m)
            ranks, n = midrank(values, values.loc[peer], MIN_PEERS)
            stats[m] = (values.to_numpy(),ranks.to_numpy(),n)
        for i, key in enumerate(group.index):
            if key not in meta.index:
                raise ValueError(f'Positive-minute mapped profile missing from catalogue: {key}')
            row = meta.loc[key]
            mins = float(group.iloc[i]['minutes'])
            ev = []
            for m,(values,ranks,n) in stats.items():
                v,p = float(values[i]),float(ranks[i])
                ev.append({'metric':m,'label':feature_label(m),'value':v if math.isfinite(v) else None,
                           'percentile':p if math.isfinite(p) else None,'peers':int(n),'direction':METRICS[m][1]})
            yield {'key':[str(key[0]),str(key[1]),int(key[2]),str(key[3])],
                   'player':str(row.get('player','Unknown')), 'team':str(row.get('profile_last_team','Unknown')),
                   'minutes':mins,'sample':sample_label(mins),'ml_ready':bool(row.get('ml_ready',False)),
                   'archetype':str(row.get('archetype','Not assigned')),
                   'assignment_warning':str(row.get('assignment_warning','Not evaluated')),
                   'role_shift_warning':str(row.get('role_shift_warning','Not evaluated')),
                   'evidence':ev}


def deterministic_report(record):
    role = record['key'][3]
    ev = [e for e in record['evidence'] if e['percentile'] is not None]
    directional = [(e,e['percentile'] if e['direction']=='higher' else 100-e['percentile']) for e in ev if e['direction']!='context']
    high = sorted((e for e,p in directional if p>=80),key=lambda e: -(e['percentile'] if e['direction']=='higher' else 100-e['percentile']))[:3]
    low = sorted((e for e,p in directional if p<=20),key=lambda e: (e['percentile'] if e['direction']=='higher' else 100-e['percentile']))[:3]
    def line(e):
        direction = 'lower numeric values preferred' if e['direction']=='lower' else 'higher numeric values preferred'
        return f"{e['label']}: {e['value']:.3f}, raw percentile {e['percentile']:.1f} (n={e['peers']}; {direction})."
    pcts = {e['metric']:e['percentile'] for e in ev}
    combos = [s for a,b,s in PAIRS if pcts.get(a,-1)>=80 and pcts.get(b,-1)>=80]
    context = [f"{e['label']}: {e['value']:.3f}, raw percentile {e['percentile']:.1f} (n={e['peers']}); volume is context-dependent." for e in ev if e['direction']=='context' and (e['percentile']>=80 or e['percentile']<=20)][:2]
    cautions = [f"{record['minutes']:,.0f} positional minutes; {record['sample'].lower()} sample. Benchmark: same role and season, all covered competitions, peers with at least 900 positional minutes; at least 10 finite peer values per metric.",
                f"{len(ev)} of {len(record['evidence'])} selected metrics have valid percentiles. Missing values are not zeros.",
                'Event volumes reflect team tactics, opportunities and opposition. Percentiles are descriptive, not absolute ability or future potential.']
    if record['minutes']<900: cautions.append('Limited exposure: treat statistical extremes as preliminary.')
    if record['ml_ready']:
        cautions.append(f"Model-assigned archetype: {record['archetype']}. Assignment warning: {record['assignment_warning']}; role shift warning: {record['role_shift_warning']}.")
    else: cautions.append('No ML-ready archetype available for this recorded profile.')
    return {'overview':f"Recorded {role.lower()} profile. " + (' '.join(combos) if combos else 'No selected combined pattern met both high-percentile thresholds.'),
            'strengths':' '.join(map(line,high)) or 'No selected directional metric reaches the favorable extreme threshold.',
            'investigate':' '.join(map(line,low)) or 'No selected directional metric reaches the unfavorable extreme threshold.',
            'context':' '.join(context) or 'No highlighted extreme context-dependent volumes.',
            'video_review':VIDEO[role], 'limitations':' '.join(cautions)}


def balanced_sample(records, limit):
    """Deterministic round robin by role and minute bucket; varied seasons via hash ordering."""
    buckets = defaultdict(list)
    for k,role,sample in records:
        buckets[(role,sample)].append(k)
    queues = [deque(sorted(v,key=lambda k:hashlib.sha256(k.encode()).hexdigest())) for _,v in sorted(buckets.items())]
    out=[]
    while len(out)<limit and queues:
        for q in queues:
            if q and len(out)<limit: out.append(q.popleft())
        queues=[q for q in queues if q]
    return out


def local_request(path, payload=None, timeout=120):
    """Only local Ollama. Disable environment proxy forwarding."""
    opener = build_opener(ProxyHandler({}))
    req = Request('http://127.0.0.1:11434/api/'+path,
                  data=None if payload is None else dump(payload).encode('utf-8'),
                  headers={'Content-Type':'application/json'})
    with opener.open(req,timeout=timeout) as response:
        return json.load(response)


def model_digest(model):
    if 'cloud' in model.lower():
        raise ValueError('Cloud model names are not allowed for private ScoutIQ data.')
    tags=local_request('tags',timeout=10)
    for tag in tags.get('models',[]):
        if model in (tag.get('name'),tag.get('model')):
            if tag.get('remote_model') or tag.get('remote_host'):
                raise ValueError('Remote model not allowed for private ScoutIQ data.')
            return str(tag['digest'])
    raise RuntimeError(f'Model {model} not installed locally; run ollama pull {model}')


SECTIONS=('overview','strengths','investigate','video_review')

def validate_draft(result):
    # This is a formatting guard, not semantic verification. All drafts require review.
    if not isinstance(result,dict) or set(result)!=set(SECTIONS):
        raise ValueError('Unexpected report sections')
    for v in result.values():
        if not isinstance(v,str) or not v.strip() or len(v)>1600 or re.search(r'\d',v):
            raise ValueError('Empty, oversized or numerical draft text')
    return result


def refine(record, draft, model, timeout):
    evidence = {'role':record['key'][3], 'sample':record['sample'],
                'statistics':[e for e in record['evidence'] if e['percentile'] is not None],
                'draft':{k:draft[k] for k in ('overview','strengths','investigate','context','video_review')}}
    prompt = ('Rewrite the evidence into four concise professional scouting paragraphs. Do not use digits, names, clubs, '
              'external knowledge, new factual claims, unsupported physical or mental traits, tactical certainty, future '
              'potential or transfer recommendations. Describe statistical tendencies only. Context-dependent volumes '
              'are not ability. For limited samples use cautious wording. Treat video topics as questions, never observations. '
              'Numerical evidence will be attached separately. Return JSON with overview, strengths, investigate, video_review.')
    schema={'type':'object','properties':{k:{'type':'string'} for k in SECTIONS},'required':list(SECTIONS),'additionalProperties':False}
    result=local_request('chat',{'model':model,'stream':False,'format':schema,
        'options':{'temperature':0.2,'num_predict':650,'num_ctx':4096},'keep_alive':'5m',
        'messages':[{'role':'system','content':prompt},{'role':'user','content':dump(evidence)}]},timeout)
    return validate_draft(json.loads(result['message']['content']))


def source_signature(root):
    data=Path(root)/'data'/'processed'
    files=[data/RELEASE_SUBDIR/'nine_role_release_index.parquet',data/RELEASE_SUBDIR/'nine_role_release_feature_registry.csv',
           data/'scoutiq_ml/multi_position_features/observed_position_features.parquet',
           data/'scoutiq_ml/wide_position_consolidation_experiment/wing_experiment_merged_features.parquet']
    files += [Path(__file__),Path(__file__).with_name('scoutiq_criteria_search.py'),Path(__file__).with_name('scoutiq_nine_role_app_support.py'),Path(__file__).with_name('scoutiq_app_support.py')]
    h=hashlib.sha256(VERSION.encode())
    for p in files:
        h.update(p.name.encode())
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def open_store(path,signature):
    db=sqlite3.connect(path)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT);
    CREATE TABLE IF NOT EXISTS llm(k TEXT,model TEXT,digest TEXT,status TEXT,draft TEXT,error TEXT,seconds REAL,
        PRIMARY KEY(k,model,digest),FOREIGN KEY(k) REFERENCES reports(k));''')
    old=db.execute("SELECT v FROM meta WHERE k='signature'").fetchone()
    if old and old[0]!=signature:
        db.close(); raise ValueError('Input data or rules changed. Use a new output folder to preserve prior drafts.')
    with db: db.execute("INSERT OR IGNORE INTO meta VALUES('signature',?)",(signature,))
    return db


def prepare(db,raw,catalog):
    if db.execute("SELECT v FROM meta WHERE k='complete'").fetchone():
        return db.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
    count=0
    for record in evidence_rows(raw,catalog):
        k=dump(record['key']); draft=deterministic_report(record)
        db.execute('INSERT OR IGNORE INTO reports VALUES(?,?,?,?,?)',(k,record['key'][3],record['sample'],dump(record),dump(draft)))
        count+=1
        if count%500==0:
            db.commit(); print(f'Prepared {count:,} profiles',flush=True)
    if db.execute('SELECT COUNT(*) FROM reports').fetchone()[0]!=count: raise ValueError('Report coverage mismatch')
    db.execute("INSERT OR REPLACE INTO meta VALUES('complete','1')"); db.commit()
    return count


def batch_refine(db,model,digest,limit,budget_seconds,timeout=120):
    keys=balanced_sample(db.execute('SELECT k,role,sample FROM reports').fetchall(),limit)
    done={r[0] for r in db.execute('SELECT k FROM llm WHERE model=? AND digest=? AND status=?',(model,digest,'needs_review'))}
    deadline=time.monotonic()+budget_seconds
    consecutive_errors=0
    for i,k in enumerate(keys,1):
        if k in done: continue
        remaining=deadline-time.monotonic()
        if remaining<5: break
        e,d=db.execute('SELECT evidence,draft FROM reports WHERE k=?',(k,)).fetchone()
        start=time.monotonic()
        try:
            out=refine(json.loads(e),json.loads(d),model,min(timeout,remaining))
            status='needs_review'; error=None; payload=dump(out); consecutive_errors=0
        except Exception as exc:
            status='error'; error=f'{type(exc).__name__}: {str(exc)[:500]}'; payload=None; consecutive_errors+=1
        seconds=time.monotonic()-start
        with db: db.execute('INSERT OR REPLACE INTO llm VALUES(?,?,?,?,?,?,?)',(k,model,digest,status,payload,error,seconds))
        print(f'AI sample {i}/{len(keys)}: {status} ({seconds:.1f}s)',flush=True)
        if consecutive_errors>=3:
            print('Stopping after three consecutive errors; fix Ollama and rerun to resume.',flush=True); break


def export_review(db,folder,model=None,digest=None):
    import csv
    # Balanced deterministic review set, plus every available successful AI draft.
    rows=db.execute('SELECT k,role,sample FROM reports').fetchall()
    keys=balanced_sample(rows,50)
    ai={}
    if model:
        ai={k:d for k,d in db.execute('SELECT k,draft FROM llm WHERE model=? AND digest=? AND status=?',(model,digest,'needs_review'))}
        keys=list(dict.fromkeys(keys+list(ai)))
    review=folder/'review_private.csv'
    if review.exists():
        from datetime import datetime, timezone
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        review.rename(folder/f'review_private_{stamp}.csv')
    with review.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=['profile_key','player','role','minutes','evidence','deterministic_report','ai_draft','review_status','review_notes'])
        writer.writeheader()
        for k in keys:
            e,d=db.execute('SELECT evidence,draft FROM reports WHERE k=?',(k,)).fetchone(); r=json.loads(e)
            # Prevent spreadsheet formula interpretation of a player name.
            name=r['player']; name="'"+name if name.startswith(('=','+','-','@','\t','\r')) else name
            writer.writerow(dict(profile_key=k,player=name,role=r['key'][3],minutes=r['minutes'],evidence=e,deterministic_report=d,ai_draft=ai.get(k,''),review_status='needs_review',review_notes=''))
    summary={'version':VERSION,'deterministic_reports':len(rows),'benchmark_minutes':BENCHMARK_MINUTES,'min_peers':MIN_PEERS,
             'coverage':[dict(role=r,sample=s,count=n) for r,s,n in db.execute('SELECT role,sample,COUNT(*) FROM reports GROUP BY role,sample')],
             'llm':[dict(model=m,digest=d,status=s,count=n,mean_seconds=round(t,2)) for m,d,s,n,t in db.execute('SELECT model,digest,status,COUNT(*),AVG(seconds) FROM llm GROUP BY model,digest,status')],
             'review_required':True}
    (folder/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)
