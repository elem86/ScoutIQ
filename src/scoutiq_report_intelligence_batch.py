"""Regenerate v2 from the original signed catalogue and recorded-position data.
All output is local; old database opened read-only. No LLM calls.
"""
import csv
import hashlib
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
from src.scoutiq_nine_role_similarity import RKEY, ROLE
from src.scoutiq_criteria_search import METRICS, RATIOS, metric_values, midrank, numeric
from src.scoutiq_report_batch import dump, balanced_sample, source_signature, BENCHMARK_MINUTES, MIN_PEERS, EXTRA
from src.scoutiq_nine_role_app_support import SCOUTING_METRICS_BY_ROLE, load_position_raw
from src.scoutiq_app_support import feature_label
from src.scoutiq_report_quality import open_readonly
from src.scoutiq_report_intelligence import VERSION, ROLE_METRICS, build_report, inventory, usable, finite


def nullable(v):
    v=float(v)
    return v if math.isfinite(v) else None


def same_number(a,b):
    return a is None and b is None or finite(a) and finite(b) and math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9)


def expanded_records(raw,old):
    if list(raw.index.names)!=RKEY or not raw.index.is_unique: raise ValueError('Invalid raw profile identity')
    for (role,season),group in raw.groupby(level=[ROLE,'season'],sort=True):
        if role not in ROLE_METRICS: continue
        group=group.loc[numeric(group,'minutes').gt(0)]
        if group.empty: continue
        peer=numeric(group,'minutes').ge(BENCHMARK_MINUTES)
        metrics=tuple(dict.fromkeys((*SCOUTING_METRICS_BY_ROLE[role],*EXTRA[role],*ROLE_METRICS[role])))
        stats={}
        for m in metrics:
            values=metric_values(group,m); ranks,n=midrank(values,values.loc[peer],MIN_PEERS)
            counts=None
            if m in RATIOS:
                a,b,_=RATIOS[m]; counts=(numeric(group,a).to_numpy(),numeric(group,b).to_numpy())
            stats[m]=(values.to_numpy(),ranks.to_numpy(),n,counts)
        minutes=numeric(group,'minutes').to_numpy()
        for i,k in enumerate(group.index):
            key=dump([str(k[0]),str(k[1]),int(k[2]),str(k[3])])
            row=old.execute('SELECT evidence,draft FROM reports WHERE k=?',(key,)).fetchone()
            if row is None: raise ValueError('Source catalogue missing a positive-minute raw profile')
            record=json.loads(row[0]); legacy=json.loads(row[1]); old_ev={e['metric']:e for e in record['evidence']}
            if record['key']!=json.loads(key) or not same_number(record['minutes'],nullable(minutes[i])): raise ValueError('Profile identity or minutes changed')
            ev=[]; compared=0
            for m,(values,ranks,n,counts) in stats.items():
                e=dict(metric=m,label=feature_label(m),value=nullable(values[i]),percentile=nullable(ranks[i]),peers=int(n),direction=METRICS[m][1])
                if counts is not None:
                    e['successes']=nullable(counts[0][i]); e['attempts']=nullable(counts[1][i])
                if m in old_ev:
                    prev=old_ev[m]
                    if not (same_number(e['value'],prev['value']) and same_number(e['percentile'],prev['percentile']) and e['peers']==prev['peers'] and e['direction']==prev['direction']):
                        raise ValueError(f'Original evidence mismatch for metric {m}; regenerate only after investigating source change')
                    compared+=1
                ev.append(e)
            if compared!=len(old_ev): raise ValueError('Legacy evidence missing from expanded record')
            record['evidence']=ev
            yield key,record,legacy,compared


def select_review(old,new,review_csv,limit=50):
    # Original diagnostic sample is optional; reserve unseen sample from all LLM rows.
    original=[]
    if review_csv:
        with Path(review_csv).open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                k=dump(json.loads(r['profile_key']))
                if new.execute('SELECT 1 FROM reports WHERE k=?',(k,)).fetchone() is None:
                    raise ValueError('Review key missing in regenerated catalogue')
                if k not in original: original.append(k)
    excluded=set(original)|{r[0] for r in old.execute('SELECT DISTINCT k FROM llm')}
    rows=[(k,r,s) for k,r,s in new.execute('SELECT k,role,sample FROM reports') if k not in excluded]
    unseen=balanced_sample(rows,limit)
    return original,unseen


def write_review(path,keys,old,new,cohort):
    fields=['review_id','cohort','profile_key','role','sample','minutes','evidence','original_report','v2_report','v2_claims','accuracy_0_4','supported_claims_0_4','football_analysis_0_4','position_specificity_0_4','video_usefulness_0_4','writing_style_0_4','sample_awareness_0_4','critical_error','preferred_version','notes']
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for i,k in enumerate(keys,1):
            _,r,s,e,d,c=new.execute('SELECT k,role,sample,evidence,draft,claims FROM reports WHERE k=?',(k,)).fetchone()
            v1=old.execute('SELECT draft FROM reports WHERE k=?',(k,)).fetchone()[0]
            rec=json.loads(e)
            w.writerow(dict(review_id=f'{cohort}-{i:03}',cohort=cohort,profile_key=k,role=r,sample=s,minutes=rec['minutes'],evidence=dump(rec['evidence']),original_report=v1,v2_report=d,v2_claims=c))


def regenerate(raw,old,folder,review_csv=None,unseen_limit=50,signature=None):
    if not old.execute("SELECT v FROM meta WHERE k='complete'").fetchone(): raise ValueError('Original catalogue not complete')
    expected=old.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
    if expected<=0: raise ValueError('Empty original catalogue')
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=False)
    tmp=folder/'reports_building_private.sqlite'; final=folder/'reports_v2_private.sqlite'
    rules=Counter(); roles=Counter(); pairs=Counter(); stats=Counter(); coverage=Counter()
    new=sqlite3.connect(tmp)
    try:
        new.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT,claims TEXT);')
        new.execute('INSERT INTO meta VALUES (?,?)',('version',VERSION))
        fingerprint=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name('scoutiq_report_intelligence.py').read_bytes()).hexdigest()
        new.execute('INSERT INTO meta VALUES (?,?)',('engine_sha256',fingerprint))
        if signature: new.execute('INSERT INTO meta VALUES (?,?)',('original_signature',signature))
        for key,r,v1,compared in expanded_records(raw,old):
            draft,claims=build_report(r)
            ev={e['metric']:e for e in r['evidence']}
            for c in claims:
                if not c['metrics'] or any(m not in ev for m in c['metrics']): raise ValueError('Unlinked claim')
                if not c['rule'].startswith('context.gk.no_claim') and any(not usable(ev[m]) for m in c['metrics']): raise ValueError('Claim uses unavailable evidence')
                if c['text'] not in draft[c['section']]: raise ValueError('Claim not included in rendered report')
                rules[c['rule']]+=1
            pc=sum(c['rule'].startswith('pair.') for c in claims)
            stats['profiles']+=1; stats['legacy_metric_checks']+=compared
            stats['profiles_with_pair']+=int(pc>0); stats['profiles_with_difference']+=int(any(c['rule'].startswith('difference.') for c in claims))
            stats['ratio_metrics_suppressed']+=sum(e['metric'] in RATIOS and e['percentile'] is not None and not usable(e) for e in r['evidence'])
            stats['profiles_with_linked_claims']+=int(bool(claims)); stats['total_claims']+=len(claims)
            stats['limited_profiles']+=int(r['minutes']<900); stats['limited_with_caveat']+=int(r['minutes']<900 and 'preliminary' in draft['overview'])
            stats['v1_profiles_with_pair']+=int('No selected combined pattern' not in v1['overview'])
            roles[r['key'][3]]+=1; coverage[(r['key'][3],r['sample'])]+=1
            pairs[r['key'][3]]+=int(pc>0)
            new.execute('INSERT INTO reports VALUES (?,?,?,?,?,?)',(key,r['key'][3],r['sample'],dump(r),dump(draft),dump(claims)))
            if stats['profiles']%5000==0: print(f"Regenerated {stats['profiles']:,} profiles",flush=True)
        if stats['profiles']!=expected: raise ValueError('Catalogue coverage differs from original')
        original,unseen=select_review(old,new,review_csv,unseen_limit)
        if original: write_review(folder/'original_review_v2_private.csv',original,old,new,'original')
        write_review(folder/'unseen_review_v2_private.csv',unseen,old,new,'unseen')
        new.execute('INSERT INTO meta VALUES (?,?)',('complete','1')); new.commit()
        summary=dict(version=VERSION,engine_sha256=fingerprint,original_reports=expected,**stats,library_inventory=inventory(),
            observed_rule_ids=len(rules),rule_usage=dict(sorted(rules.items())),
            by_role=[dict(role=r,profiles=n,with_pair=pairs[r]) for r,n in sorted(roles.items())],
            coverage=[dict(role=r,sample=s,count=n) for (r,s),n in sorted(coverage.items())],
            original_review_count=len(original),unseen_review_count=len(unseen),semantic_validation_complete=False,
            validation_scope='Legacy evidence parity, exact keys, rule references and sample caveats; not independent statistical or semantic validation')
    except BaseException:
        new.close(); raise
    new.close(); tmp.replace(final)
    (folder/'intelligence_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('rule_usage','coverage')},indent=2),flush=True)
    return summary


def run(root,review_csv=None,unseen_limit=50):
    base=Path(root)/'data/processed/scoutiq_report_preparation'
    old=open_readonly(base/'reports_private.sqlite')
    try:
        signature=source_signature(root)
        saved=old.execute("SELECT v FROM meta WHERE k='signature'").fetchone()
        if not saved or saved[0]!=signature: raise ValueError('Original data/code signature differs; do not overwrite existing reports. Investigate before regeneration.')
        if review_csv is None:
            candidates=sorted((base/'quality').glob('*/manual_review_private.csv'),key=lambda p:p.stat().st_mtime,reverse=True)
            review_csv=candidates[0] if candidates else None
        folder=base/'intelligence_v2'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        print('Verified original signature; loading recorded-position statistics.',flush=True)
        raw=load_position_raw(root)
        summary=regenerate(raw,old,folder,review_csv,unseen_limit,signature)
        print(f'Results: {folder}',flush=True)
        return summary
    finally: old.close()
