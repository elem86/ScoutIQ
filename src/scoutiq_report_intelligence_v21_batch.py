"""Build v2.1 from a completed v2 catalogue, with exact evidence preservation."""
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from itertools import zip_longest
from pathlib import Path
from src.scoutiq_report_quality import open_readonly
from src.scoutiq_report_batch import dump
from src.scoutiq_report_intelligence_v21 import VERSION, build_report, usable, families, ADVERSE
from src.scoutiq_report_intelligence import finite


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def audit(record,draft,claims):
    ev={e['metric']:e for e in record['evidence']}
    seen=set(); overlap=0
    for c in claims:
        if not c['metrics'] or c['text'] not in draft[c['section']]: raise ValueError('Unlinked claim')
        for m in c['metrics']:
            if m not in ev: raise ValueError('Unknown evidence metric')
            if c['rule']=='context.gk.no_claim_activity' or c['rule'].startswith('video.') and m in ('claims_p90','claims_failed_p90'):
                if not usable(ev[m]) and not (finite(ev[m].get('value')) and ev[m]['value']==0): raise ValueError('Unavailable claim evidence')
            elif not usable(ev[m]): raise ValueError('Unavailable claim evidence')
            if record['minutes']<180 and m in ADVERSE and ev[m]['value']==0 and c['section'] in ('overview','strengths','investigate'):
                raise ValueError('Zero adverse event presented as finding in very limited sample')
        if c['section'] in ('overview','strengths','investigate'):
            f=families(c['metrics']); overlap+=len(f & seen);seen.update(f)
    if overlap: raise ValueError('Repeated narrative metric family')
    if record['minutes']<900 and 'preliminary' not in draft['overview']: raise ValueError('Missing sample caution')


def review_file(source,new,old,out):
    if not source.is_file(): return 0
    with source.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    fields=['review_id','cohort','profile_key','role','sample','minutes','evidence','v2_report','v21_report','v21_claims','accuracy_0_4','supported_claims_0_4','football_analysis_0_4','position_specificity_0_4','video_usefulness_0_4','writing_style_0_4','sample_awareness_0_4','critical_error','preferred_version','notes']
    seen=set()
    with out.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in rows:
            k=dump(json.loads(row['profile_key']))
            if k in seen: raise ValueError('Duplicate review key')
            seen.add(k)
            e,d,c=new.execute('SELECT evidence,draft,claims FROM reports WHERE k=?',(k,)).fetchone()
            prev=old.execute('SELECT draft FROM reports WHERE k=?',(k,)).fetchone()[0]
            rec=json.loads(e)
            if json.loads(row['evidence'])!=rec['evidence'] or json.loads(row['v2_report'])!=json.loads(prev): raise ValueError('Review data does not match source catalogue')
            w.writerow(dict(review_id=row['review_id'],cohort=row['cohort'],profile_key=k,role=rec['key'][3],sample=rec['sample'],minutes=rec['minutes'],evidence=dump(rec['evidence']),v2_report=prev,v21_report=d,v21_claims=c))
    return len(seen)


def evidence_mismatch_count(old, new):
    """Compare exact stored evidence and keys, using existing connections.

    Avoid ATTACH URI handling differences on Windows. Both cursors stream
    primary-key order; missing or extra rows are also counted as mismatches.
    """
    query = 'SELECT k, role, sample, evidence FROM reports ORDER BY k COLLATE BINARY'
    return sum(a != b for a, b in zip_longest(old.execute(query), new.execute(query)))


def regenerate(source,folder):
    source=Path(source);folder=Path(folder)
    before=file_hash(source);old=open_readonly(source);new=None
    try:
        meta=dict(old.execute('SELECT k,v FROM meta'))
        if meta.get('version')!='scouting-intelligence-2.0' or meta.get('complete')!='1': raise ValueError('A completed v2 database is required')
        expected=old.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
        if not expected: raise ValueError('Empty source catalogue')
        folder.mkdir(parents=True,exist_ok=False)
        tmp=folder/'reports_building_private.sqlite'; final=folder/'reports_v21_private.sqlite'
        new=sqlite3.connect(tmp)
        new.executescript('CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL); CREATE TABLE reports(k TEXT PRIMARY KEY,role TEXT,sample TEXT,evidence TEXT,draft TEXT,claims TEXT);')
        engine=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name('scoutiq_report_intelligence_v21.py').read_bytes()+Path(__file__).with_name('scoutiq_report_intelligence.py').read_bytes()).hexdigest()
        new.executemany('INSERT INTO meta VALUES (?,?)',[('version',VERSION),('engine_sha256',engine),('source_v2_sha256',before),('original_signature',meta.get('original_signature',''))])
        stats=Counter(); rules=Counter(); roles=Counter()
        for k,role,sample,e,d,c in old.execute('SELECT k,role,sample,evidence,draft,claims FROM reports ORDER BY k'):
            r=json.loads(e);v2=json.loads(d);old_claims=json.loads(c)
            if r['key']!=json.loads(k) or r['key'][3]!=role or r['sample']!=sample: raise ValueError('Source profile identity mismatch')
            draft,claims=build_report(r);audit(r,draft,claims)
            new.execute('INSERT INTO reports VALUES (?,?,?,?,?,?)',(k,role,sample,e,dump(draft),dump(claims)))
            stats['profiles']+=1;stats['evidence_records_preserved']+=len(r['evidence']);stats['claims']+=len(claims)
            stats['profiles_with_pair']+=int(any(x['rule'].startswith('pair.') for x in claims))
            stats['v2_profiles_with_pair']+=int(any(x['rule'].startswith('pair.') for x in old_claims))
            ev={x['metric']:x for x in r['evidence']}
            stats['secondary_contrast_profiles']+=int(any(x['rule'].startswith('pair.') and ('.lower.' in x['rule'] or x['rule'].endswith('.lower') or x['rule']=='pair.winger.dribbling_efficiency_turnovers' and 20<ev['dribble_success_pct_benchmark']['percentile']<=30) for x in claims))
            stats['winger_triple_profiles']+=int(any(x['rule']=='pair.winger.dribbling_efficiency_turnovers' for x in claims))
            stats['zero_event_context_profiles']+=int(any(x['rule']=='context.zero_adverse_limited' for x in claims))
            stats['limited_profiles']+=int(r['minutes']<900);stats['limited_with_caveat']+=int(r['minutes']<900 and 'preliminary' in draft['overview'])
            roles[role]+=1;rules.update(x['rule'] for x in claims)
            if stats['profiles']%5000==0: print(f"Refined {stats['profiles']:,} profiles",flush=True)
        if stats['profiles']!=expected: raise ValueError('Profile count mismatch')
        # Exact text equality for the stored evidence, not merely a rounded numerical comparison.
        new.commit()
        mismatch=evidence_mismatch_count(old,new)
        if mismatch: raise ValueError('Evidence changed')
        counts={}
        for cohort in ('original','unseen'):
            counts[cohort]=review_file(source.parent/f'{cohort}_review_v2_private.csv',new,old,folder/f'{cohort}_review_v21_private.csv')
        if before!=file_hash(source): raise ValueError('Source database changed during refinement')
        new.execute('INSERT INTO meta VALUES (?,?)',('complete','1'));new.commit();new.close();new=None
        tmp.replace(final)
        summary=dict(version=VERSION,engine_sha256=engine,source_v2_sha256=before,original_reports=expected,**stats,evidence_mismatches=mismatch,
                     narrative_family_overlaps=0,by_role=dict(sorted(roles.items())),review_counts=counts,semantic_validation_complete=False,
                     validation_scope='Exact stored evidence parity, narrative safeguards and rule references; not independent football validation')
        for k in ('secondary_contrast_profiles','winger_triple_profiles','zero_event_context_profiles','limited_profiles','limited_with_caveat'):summary.setdefault(k,0)
        (folder/'intelligence_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        print(json.dumps(summary,indent=2));print(f'Results: {folder}');return summary
    finally:
        if new is not None:new.close()
        old.close()


def run(root,source=None):
    base=Path(root)/'data/processed/scoutiq_report_preparation'
    if source is None:
        candidates=sorted((base/'intelligence_v2').glob('*/reports_v2_private.sqlite'),reverse=True)
        if not candidates: raise FileNotFoundError('No completed v2 catalogue found')
        source=candidates[0]
    folder=base/'intelligence_v21'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    return regenerate(source,folder)
