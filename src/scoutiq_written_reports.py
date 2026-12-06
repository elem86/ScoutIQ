"""Read-only access to the precomputed v2.1 catalogue (no LLM at runtime)."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math
import sqlite3

VERSION = 'scouting-intelligence-2.1'
SECTIONS = (('overview','Player overview'), ('strengths','Statistical strengths'),
            ('investigate','Areas for further investigation'), ('context','Contextual observations'),
            ('video_review','Recommended video scouting focus'), ('limitations','Evidence limitations'))
NOTICE = ('Precomputed statistical assessment (ScoutIQ Intelligence v2.1), not a video-based scout report. '
          'Independent football validation remains outstanding. Same role and season; all covered leagues; '
          'benchmark peers have at least 900 positional minutes and at least 10 valid values per metric. '
          'Raw percentiles describe statistical ranks, not ability. Higher is not always better.')

class ReportUnavailable(ValueError):
    pass

@dataclass(frozen=True)
class WrittenAssessment:
    key: tuple
    minutes: float
    sample: str
    draft: dict
    evidence: tuple
    claims: tuple
    fingerprint: str


def _connect(path):
    path=Path(path).resolve()
    if not path.is_file(): raise ReportUnavailable('Written report catalogue is missing.')
    conn=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    conn.execute('PRAGMA query_only=ON')
    return conn


def latest_catalogue(root):
    base=Path(root)/'data/processed/scoutiq_report_preparation/intelligence_v21'
    candidates=sorted(base.glob('*/reports_v21_private.sqlite'),reverse=True)
    if not candidates: raise ReportUnavailable('No completed v2.1 catalogue found. Run python scripts/refine_scouting_intelligence.py.')
    return candidates[0]


def _number(x):
    try: return float(x) if x is not None and math.isfinite(float(x)) else None
    except (TypeError,ValueError): return None


def verify_identity(assessment,key,minutes):
    if tuple(assessment.key)!=tuple(key) or _number(minutes) is None or not math.isclose(assessment.minutes,float(minutes),rel_tol=0,abs_tol=1e-6):
        raise ReportUnavailable('Written report does not match the exact selected profile and playing time.')


def load_assessment(path,key,minutes,source_signature):
    """Only a completed, matching catalogue can supply prose. No name/role fallback."""
    key=(str(key[0]),str(key[1]),int(key[2]),str(key[3]))
    k=json.dumps(list(key),ensure_ascii=False,sort_keys=True,allow_nan=False)
    try:
        with closing(_connect(path)) as db:
            meta=dict(db.execute('SELECT k,v FROM meta'))
            if meta.get('version')!=VERSION or meta.get('complete')!='1':
                raise ReportUnavailable('The written report catalogue is incomplete or incompatible.')
            if not source_signature or meta.get('original_signature')!=source_signature:
                raise ReportUnavailable('Written catalogue does not match the current data/code signature. Rebuild or restore the matching source files.')
            row=db.execute('SELECT role,sample,evidence,draft,claims FROM reports WHERE k=?',(k,)).fetchone()
    except sqlite3.Error as exc:
        raise ReportUnavailable('Unable to read the local written report catalogue.') from exc
    if row is None: raise ReportUnavailable('No written assessment for this exact competition, season, player and role.')
    try:
        role,sample,e,d,c=row; rec=json.loads(e);draft=json.loads(d);claims=json.loads(c)
        if role!=key[3] or rec['key']!=list(key) or rec['sample']!=sample: raise ValueError('Profile metadata mismatch')
        if not isinstance(draft,dict) or any(not isinstance(draft.get(s),str) or not draft[s].strip() for s,_ in SECTIONS): raise ValueError('Missing report section')
        ev=rec['evidence'];by_metric={x['metric']:x for x in ev}
        if len(by_metric)!=len(ev) or not isinstance(claims,list): raise ValueError('Invalid evidence')
        for x in claims:
            if not x['metrics'] or x['section'] not in draft or x['text'] not in draft[x['section']] or not set(x['metrics'])<=set(by_metric): raise ValueError('Unlinked claim')
        if _number(rec['minutes']) is None: raise ValueError('Invalid minutes')
        if float(rec['minutes'])<900 and 'preliminary' not in draft['overview']: raise ValueError('Missing caution')
        used={m for x in claims for m in x['metrics']}
        result=WrittenAssessment(key,float(rec['minutes']),sample,draft,tuple(x for x in ev if x['metric'] in used),tuple(claims),hashlib.sha256((e+d+c).encode()).hexdigest())
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        raise ReportUnavailable('The saved written assessment failed integrity checks.') from exc
    verify_identity(result,key,minutes)
    return result


def evidence_rows(assessment):
    return [dict(Metric=x.get('label',x['metric']),Value=x.get('value'),**{'Raw percentile':x.get('percentile'),'Peer n':x.get('peers'),'Attempts':x.get('attempts'),'Successes':x.get('successes'),'Metric ID':x['metric']}) for x in assessment.evidence]
