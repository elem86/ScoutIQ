"""Read-only quality screening for report-prep-1 / qualitative-v2. No AI calls."""
import collections
import csv
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path

SECTIONS = ('overview','strengths','investigate','video_review')
DET_SECTIONS = (*SECTIONS,'context','limitations')
WEIGHTS = {'accuracy':30,'supported_claims':25,'football_analysis':15,'position_specificity':10,
           'video_usefulness':10,'writing_style':5,'sample_awareness':5}
RISK = {
    'mental_or_personality_language': r'\b(?:leadership|leader|work ethic|mentality|mental strength|composure|determination|intelligence|discipline|decision.making)\b',
    'physical_or_injury_language': r'\b(?:pace|speed|acceleration|stamina|endurance|physical strength|physicality|athleticism|injur\w+|fitness)\b',
    'tactical_observation_language': r'\b(?:off.ball movement|positioning|scanning|pressing|movement between|tactical awareness|anticipation|under pressure|defensive transitions)\b',
    'future_or_transfer_language': r'\b(?:potential|ceiling|future|transfer|signing|recruitment target|will develop|ready for)\b',
    'absolute_ability_language': r'\b(?:elite|world.class|exceptional|excellent|outstanding|guarantee\w*|proves?|dominant|superior)\b',
}
CAVEAT = re.compile(r'\b(?:limited|small|preliminary|caution|sample|exposure|uncertain|insufficient|tentative|few|more data)\b',re.I)
# Explicit phrases only; aliases are intentionally conservative and do not cover every synonym.
ALIASES = {
    'dispossessed_p90': r'\b(?:dispossessions?|dispossessed)\b',
    'dribbled_past_p90': r'\bdribbled past\b',
    'claims_failed_p90': r'\b(?:failed claims|unsuccessful claims)\b',
    'progressive_passes_p90': r'\bprogressive pass(?:es|ing)?\b',
    'ball_recoveries_p90': r'\b(?:ball )?recoveries\b',
    'interceptions_p90': r'\binterceptions?\b',
    'key_passes_p90': r'\bkey passes?\b',
    'aerial_success_pct_benchmark': r'\baerial (?:success|win rate)\b',
    'pass_accuracy_pct_benchmark': r'\bpass(?:ing)? (?:accuracy|completion)\b',
    'dribble_success_pct_benchmark': r'\bdribbl(?:e|ing) success\b',
    'xa_p90': r'\b(?:expected assists|xA)\b',
    'xg_p90': r'\b(?:expected goals|xG)\b',
    'saves_p90': r'\bsaves\b',
}

def open_readonly(path):
    path=Path(path).resolve()
    if not path.is_file(): raise FileNotFoundError(path)
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    db.execute('PRAGMA query_only=ON')
    return db


def finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)


def direction_score(e):
    p=e.get('percentile')
    if not finite(p): return None
    if e.get('direction')=='higher': return p
    if e.get('direction')=='lower': return 100-p
    return None


def evidence_flags(k,role,sample,r,d):
    flags=set()
    if r.get('key')!=json.loads(k) or len(r.get('key',[]))!=4 or r['key'][3]!=role or r.get('sample')!=sample:
        flags.add('profile_identity_mismatch')
    m=r.get('minutes')
    if not finite(m) or m<=0: flags.add('invalid_minutes')
    else:
        expected='Very limited' if m<180 else 'Limited' if m<450 else 'Emerging' if m<900 else 'Standard' if m<1800 else 'Established'
        if sample!=expected: flags.add('sample_label_mismatch')
    if not isinstance(d,dict) or set(d)!=set(DET_SECTIONS) or any(not isinstance(v,str) or not v.strip() for v in d.values()):
        flags.add('invalid_deterministic_sections')
    seen=set()
    for e in r.get('evidence',[]):
        name=e.get('metric'); p=e.get('percentile'); v=e.get('value'); n=e.get('peers')
        if not name or name in seen: flags.add('missing_or_duplicate_metric')
        seen.add(name)
        if e.get('direction') not in ('higher','lower','context'): flags.add('invalid_metric_direction')
        if not isinstance(n,int) or isinstance(n,bool) or n<0: flags.add('invalid_peer_count')
        if v is not None and not finite(v): flags.add('invalid_metric_value')
        if p is not None and (not finite(p) or not 0<=p<=100 or not finite(v) or not finite(n) or n<10):
            flags.add('invalid_percentile_evidence')
    if not seen: flags.add('no_metrics')
    return flags


def normalize(text):
    return ' '.join(re.findall(r"[\w]+",text.casefold()))


def screen(r,a):
    flags=set()
    if not isinstance(a,dict) or set(a)!=set(SECTIONS): return {'invalid_ai_sections'}
    if any(not isinstance(v,str) or not v.strip() or len(v)>1600 or re.search(r'\d',v) for v in a.values()):
        return {'invalid_ai_text'}
    claims=' '.join(a[s] for s in SECTIONS if s!='video_review')
    for name,pattern in RISK.items():
        if re.search(pattern,claims,re.I): flags.add(name)
    if r['minutes']<900 and not CAVEAT.search(claims): flags.add('limited_sample_caveat_not_detected')
    ev=r['evidence']; scores=[direction_score(e) for e in ev]
    if not any(p is not None for p in scores): flags.add('no_directional_percentile_evidence')
    if not any(p is not None and p>=80 for p in scores): flags.add('no_favorable_extreme_available')
    if not any(p is not None and p<=20 for p in scores): flags.add('no_unfavorable_extreme_available')
    for e in ev:
        pat=ALIASES.get(e['metric'])
        if not pat: continue
        for section in ('strengths','investigate'):
            if not re.search(pat,a[section],re.I): continue
            p=direction_score(e)
            if e['percentile'] is None: flags.add(f'{section}_mentions_unbenchmarked_metric')
            elif e['direction']=='context' and section=='strengths': flags.add('strengths_mentions_context_volume')
            elif p is not None and ((section=='strengths' and p<=20) or (section=='investigate' and p>=80)):
                flags.add(f'{section}_mentions_opposite_extreme')
    return flags


def stable(k): return hashlib.sha256(('scoutiq-quality-v1|'+k).encode()).hexdigest()


def select_sample(rows,limit=50):
    """One per available role/sample stratum, then risk-prioritized extras; deterministic."""
    buckets=collections.defaultdict(list)
    for row in rows: buckets[(row['role'],row['sample'])].append(row)
    selected=[]; used=set()
    for _,group in sorted(buckets.items()):
        if len(selected)>=limit: break
        row=min(group,key=lambda x:stable(x['k'])); selected.append((row,'stratified')); used.add(row['k'])
    # No-extreme context flags alone are not suspected errors.
    def risk(x): return sum(not f.startswith('no_') for f in x['flags'])
    for row in sorted((x for x in rows if x['k'] not in used),key=lambda x:(-risk(x),stable(x['k']))):
        if len(selected)>=limit: break
        selected.append((row,'targeted' if risk(row) else 'additional')); used.add(row['k'])
    return selected


def safe_cell(x):
    x=str(x)
    return "'"+x if x.lstrip().startswith(('=','+','-','@')) or x.startswith(('\t','\r','\n')) else x


def evidence_text(r):
    lines=[]
    for e in r['evidence']:
        p=direction_score(e)
        interpretation=('not benchmarked' if e['percentile'] is None else 'context-dependent volume' if e['direction']=='context'
                        else 'favorable extreme' if p is not None and p>=80 else 'unfavorable extreme' if p is not None and p<=20 else 'middle range')
        value='missing' if e['value'] is None else f"{e['value']:.3f}"
        pct='missing' if e['percentile'] is None else f"{e['percentile']:.1f}"
        lines.append(f"{e['label']}: {value}; raw percentile {pct}; peers {e['peers']}; {e['direction']}; {interpretation}")
    return '\n'.join(lines)


def write_csv(path,rows,fields):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for row in rows: w.writerow({k:safe_cell(row.get(k,'')) for k in fields})


def evaluate(db, model, digest, folder, reproduce):
    """reproduce is the original deterministic report function; checks reproducibility, not truth."""
    meta=dict(db.execute('SELECT k,v FROM meta'))
    if meta.get('complete')!='1': raise ValueError('Catalogue is not marked complete')
    marker=meta.get(f'llm_prompt_version:{model}:{digest}')
    if marker!='qualitative-v2': raise ValueError(f'Unexpected refinement marker: {marker!r}')
    det_counts=collections.Counter(); det_total=0; det_flagged=0
    for k,role,sample,e,d in db.execute('SELECT k,role,sample,evidence,draft FROM reports'):
        det_total+=1
        try:
            r=json.loads(e); draft=json.loads(d); flags=evidence_flags(k,role,sample,r,draft)
            if reproduce(r)!=draft: flags.add('deterministic_reproduction_mismatch')
        except (TypeError,ValueError,KeyError,IndexError,AttributeError): flags={'unreadable_or_invalid_record'}
        det_counts.update(flags); det_flagged+=bool(flags)
    ai_counts=collections.Counter(); coverage=collections.Counter(); texts=collections.defaultdict(collections.Counter); rows=[]; malformed=0
    q='''SELECT l.k,r.role,r.sample,r.evidence,r.draft,l.draft,l.seconds FROM llm l LEFT JOIN reports r ON l.k=r.k WHERE l.model=? AND l.digest=? AND l.status='needs_review' ORDER BY l.k'''
    for k,role,sample,e,d,a,seconds in db.execute(q,(model,digest)):
        try:
            r=json.loads(e); draft=json.loads(d); ai=json.loads(a)
            flags=screen(r,ai)
            if flags & {'invalid_ai_sections','invalid_ai_text'}: raise ValueError('invalid AI draft')
            coverage[(role,sample)]+=1
            for section in SECTIONS: texts[section][normalize(ai[section])]+=1
            rows.append(dict(k=k,role=role,sample=sample,r=r,d=draft,a=ai,flags=sorted(flags)))
            ai_counts.update(flags)
        except (TypeError,ValueError,KeyError,AttributeError): malformed+=1; ai_counts['unreadable_or_invalid_ai_record']+=1
    if not rows: raise ValueError('No readable successful drafts to evaluate')
    sample=select_sample(rows)
    folder.mkdir(parents=True,exist_ok=False)
    audit=[]; review=[]
    for row in rows:
        audit.append(dict(profile_key=row['k'],role=row['role'],sample=row['sample'],flag_count=len(row['flags']),flags='; '.join(row['flags'])))
    for i,(row,kind) in enumerate(sample,1):
        r=row['r']; item=dict(review_id=f'R{i:03}',selection=kind,profile_key=row['k'],player=r['player'],club=r['team'],role=row['role'],sample=row['sample'],minutes=r['minutes'],flags='; '.join(row['flags']),evidence=evidence_text(r))
        # Alternate A/B to reduce systematic first-position preference. Source labels remain in a private manifest.
        ai_side='A' if int(stable(row['k'])[:8],16)%2==0 else 'B'
        for side,report in ((ai_side,row['a']),('B' if ai_side=='A' else 'A',row['d'])):
            for section in SECTIONS: item[f'{side}_{section}']=report[section]
        item['shared_context']=row['d']['context']; item['shared_limitations']=row['d']['limitations']
        review.append(item)
        row['review_id']=item['review_id']; row['ai_side']=ai_side
    fields=['review_id','selection','profile_key','player','club','role','sample','minutes','flags','evidence','shared_context','shared_limitations']+[f'{side}_{s}' for side in ('A','B') for s in SECTIONS]+[f'{side}_{w}' for side in ('A','B') for w in WEIGHTS]+['A_critical_error','B_critical_error','preferred','review_notes']
    write_csv(folder/'manual_review_private.csv',review,fields)
    write_csv(folder/'screening_private.csv',audit,['profile_key','role','sample','flag_count','flags'])
    manifest={row['review_id']:{'ai_side':row['ai_side'],'selection':kind,'profile_key':row['k']} for row,kind in sample}
    (folder/'review_manifest_private.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    statuses=[dict(status=s,count=n,mean_seconds=round(t,2) if t is not None else None) for s,n,t in db.execute('SELECT status,COUNT(*),AVG(seconds) FROM llm WHERE model=? AND digest=? GROUP BY status',(model,digest))]
    summary=dict(version='quality-v1',model=model,digest=digest,prompt_version=marker,deterministic_reports=det_total,deterministic_flagged=det_flagged,deterministic_flags=dict(det_counts),llm_statuses=statuses,ai_drafts_screened=len(rows),ai_unreadable=malformed,ai_flagged=sum(bool(x['flags']) for x in rows),ai_flags=dict(ai_counts),coverage=[dict(role=r,sample=s,count=n) for (r,s),n in sorted(coverage.items())],text_repetition={s:dict(unique_normalized_paragraphs=len(c),most_common_count=max(c.values()),duplicate_excess=sum(c.values())-len(c)) for s,c in texts.items()},manual_sample_size=len(sample),manual_sample_coverage=[dict(role=r,sample=s,count=n) for (r,s),n in sorted(collections.Counter((x['role'],x['sample']) for x,_ in sample).items())],manual_selection=dict(collections.Counter(kind for _,kind in sample)),semantic_validation_complete=False)
    (folder/'quality_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary


def score_review(path):
    path=Path(path); manifest=json.loads((path.parent/'review_manifest_private.json').read_text(encoding='utf-8'))
    seen=set(); pending=0; results=[]
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            i=row['review_id']; m=manifest.get(i)
            if not m or i in seen or row['profile_key']!=m['profile_key']: raise ValueError(f'Review identity mismatch: {i}')
            seen.add(i)
            required=[f'{side}_{w}' for side in ('A','B') for w in WEIGHTS]+['A_critical_error','B_critical_error','preferred']
            if any(not row.get(k,'').strip() for k in required): pending+=1; continue
            scores={}; critical={}; criterion_scores={}
            for side in ('A','B'):
                vals={w:int(row[f'{side}_{w}']) for w in WEIGHTS}
                if any(not 0<=v<=4 for v in vals.values()): raise ValueError(f'{i}: scores must be 0–4')
                criterion_scores[side]=vals
                scores[side]=sum(WEIGHTS[w]*v/4 for w,v in vals.items())
                critical[side]=row[f'{side}_critical_error'].strip().lower()
                if critical[side] not in ('yes','no'): raise ValueError(f'{i}: critical error must be yes/no')
            pref=row['preferred'].strip().upper()
            if pref not in ('A','B','TIE','NEITHER'): raise ValueError(f'{i}: preference must be A/B/TIE/NEITHER')
            a=m['ai_side']; b='B' if a=='A' else 'A'
            results.append(dict(selection=m['selection'],ai_score=scores[a],det_score=scores[b],ai_criteria=criterion_scores[a],det_criteria=criterion_scores[b],ai_critical=critical[a]=='yes',det_critical=critical[b]=='yes',preferred='ai' if pref==a else 'deterministic' if pref==b else pref.lower()))
    if seen!=set(manifest): raise ValueError('Review CSV rows missing')
    def aggregate(rr):
        n=len(rr)
        return dict(completed=n,mean_ai_score=round(sum(r['ai_score'] for r in rr)/n,2) if n else None,mean_deterministic_score=round(sum(r['det_score'] for r in rr)/n,2) if n else None,ai_critical_errors=sum(r['ai_critical'] for r in rr),deterministic_critical_errors=sum(r['det_critical'] for r in rr),preferences=dict(collections.Counter(r['preferred'] for r in rr)),criterion_means={w:{'ai':round(sum(r['ai_criteria'][w] for r in rr)/n,2) if n else None,'deterministic':round(sum(r['det_criteria'][w] for r in rr)/n,2) if n else None} for w in WEIGHTS})
    out=dict(total=len(manifest),pending=pending,overall=aggregate(results),by_selection={k:aggregate([r for r in results if r['selection']==k]) for k in sorted({r['selection'] for r in results})},automatic_approval=False)
    (path.parent/'manual_review_summary.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    return out
