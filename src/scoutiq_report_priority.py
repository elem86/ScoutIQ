"""Recruitment-oriented scheduling of existing private report evidence.
No changes to signed report inputs, prompt, model, or checkpoint schema.
"""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
import hashlib
import json
import math
import time
from urllib.error import URLError, HTTPError
from datetime import datetime

STRATEGIES = ('balanced', 'recruitment', 'latest', 'all')
TIER_NAMES = ('Latest season, 900+ minutes', 'Latest season, 450–899 minutes, age <=23',
              'Previous season, 900+ minutes', 'Earlier seasons, 900+ minutes',
              'Remaining 450–899 minutes', 'Below 450 minutes')


def season_start(value):
    s = str(value)
    if len(s) != 4 or not s.isascii() or not s.isdigit() or (int(s[:2])+1)%100 != int(s[2:]):
        raise ValueError(f'Unrecognized season code: {s}')
    return 2000+int(s[:2])


def finite(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class Profile:
    k: str
    role: str
    sample: str
    season: int
    minutes: float
    ml_ready: bool
    young: bool = False


def catalogue_ages(catalogue):
    """Conservative upper age bound and exact minutes; no name-based matching."""
    result = {}
    for row in catalogue.to_dict('records'):
        key = (str(row['comp']), str(row['season']), int(row['player_id']), str(row['position_group_observed']))
        if key in result:
            raise ValueError('Duplicate age catalogue profile key')
        mins = finite(row.get('minutes'))
        age = finite(row.get('age_accepted'))
        lo, hi = finite(row.get('age_estimated_lower')), finite(row.get('age_estimated_upper'))
        if age is not None:
            young = 0 < age <= 23
        else:
            young = lo is not None and hi is not None and 0 < lo <= hi <= 23
        result[key] = (mins, young)
    return result


def load_age_catalogue(root):
    from src.scoutiq_nine_role_similarity import NineRoleSimilarityEngine
    from src.scoutiq_nine_role_app_support import load_position_raw, scouting_catalog
    engine = NineRoleSimilarityEngine.from_project(root)
    return catalogue_ages(scouting_catalog(engine.profiles(), load_position_raw(root)))


def read_profiles(db, ages=None):
    """Read immutable checkpoint evidence; require exact keys and positive minutes."""
    profiles = []
    seen = set()
    for k, role, sample, evidence in db.execute('SELECT k,role,sample,evidence FROM reports'):
        key = json.loads(k)
        rec = json.loads(evidence)
        if (not isinstance(key, list) or len(key) != 4 or key != rec.get('key')
                or key[3] != role or rec.get('sample') != sample):
            raise ValueError('Checkpoint evidence identity mismatch')
        identity = (str(key[0]),str(key[1]),int(key[2]),str(key[3]))
        if identity in seen:
            raise ValueError('Duplicate checkpoint profile identity')
        seen.add(identity)
        mins = finite(rec.get('minutes'))
        if mins is None or mins <= 0:
            raise ValueError('Checkpoint has invalid positional minutes')
        young = False
        if ages is not None:
            entry = ages.get(identity)
            if entry is not None and entry[0] is not None and math.isclose(entry[0], mins, rel_tol=0, abs_tol=1e-6):
                young = bool(entry[1])
        profiles.append(Profile(k, role, sample, season_start(key[1]), mins, rec.get('ml_ready') is True, young))
    return profiles


def tier(profile, latest):
    if profile.minutes >= 900:
        return 0 if profile.season == latest else 2 if profile.season == latest-1 else 3
    if profile.minutes >= 450:
        return 1 if profile.season == latest and profile.young else 4
    return 5


def _hash(p):
    return hashlib.sha256(p.k.encode()).hexdigest()


def _round_robin(groups, key):
    queues = [deque(sorted(v, key=key)) for _,v in sorted(groups.items())]
    while queues:
        for q in queues:
            yield q.popleft()
        queues = [q for q in queues if q]


def select_profiles(profiles, strategy, limit, *, balanced_sampler=None):
    """Cumulative target within selected strategy; stable, nested prefixes.

    Recruitment: strict tier, newest season within tier, round robin by role,
    larger minutes first within role, SHA256 for ties. Latest restricts scope.
    All uses recruitment order but CLI defaults to the full catalogue.
    """
    if strategy not in STRATEGIES or (limit is not None and limit < 1):
        raise ValueError('Invalid strategy or target limit')
    if not profiles:
        return []
    if strategy == 'balanced':
        if balanced_sampler is None:
            from src.scoutiq_report_batch import balanced_sample as balanced_sampler
        by_key = {p.k:p for p in profiles}
        keys = balanced_sampler([(p.k,p.role,p.sample) for p in profiles], limit or len(profiles))
        return [by_key[k] for k in keys]
    latest = max(p.season for p in profiles)
    buckets = defaultdict(lambda: defaultdict(list))
    for p in profiles:
        if strategy == 'latest' and p.season != latest:
            continue
        buckets[(tier(p, latest), -p.season)][p.role].append(p)
    ordered = []
    for bucket in sorted(buckets):
        for p in _round_robin(buckets[bucket], lambda p:(-p.minutes,_hash(p))):
            ordered.append(p)
            if limit is not None and len(ordered) >= limit:
                return ordered
    return ordered


def completion(db, model, digest):
    rows = db.execute('SELECT k,status,seconds FROM llm WHERE model=? AND digest=?',(model,digest)).fetchall()
    done = {k for k,status,_ in rows if status=='needs_review'}
    durations = [t for _,status,s in rows if status=='needs_review' and (t:=finite(s)) is not None and t>0]
    errors = {k for k,status,_ in rows if status=='error'}
    return done, errors, sum(durations)/len(durations) if durations else None


def print_plan(db, profiles, selected, model, digest=None, *, printer=print):
    latest = max((p.season for p in profiles), default=None)
    selected_keys = {p.k for p in selected}
    printer(f'Catalogue: {len(profiles):,}; planned profiles: {len(selected):,}; latest season: {latest}/{str(latest+1)[-2:]}' if latest is not None else 'Catalogue empty.')
    printer('Priority tiers (planned profiles):')
    counts = Counter(tier(p,latest) for p in selected)
    for i,name in enumerate(TIER_NAMES):
        printer(f'  {name}: {counts[i]:,}')
    printer(f'900+ minutes: {sum(p.minutes>=900 for p in selected):,}; ML-ready: {sum(p.ml_ready for p in selected):,}')
    printer('Seasons: '+', '.join(f'{y}/{str(y+1)[-2:]}={n:,}' for y,n in sorted(Counter(p.season for p in selected).items(),reverse=True)))
    printer('Roles: '+', '.join(f'{r}={n:,}' for r,n in sorted(Counter(p.role for p in selected).items())))
    digests = [digest] if digest is not None else [r[0] for r in db.execute('SELECT DISTINCT digest FROM llm WHERE model=? ORDER BY digest',(model,))]
    if not digests:
        printer(f'No stored drafts for {model}; {len(selected):,} planned profiles remain. Model digest not checked in dry-run.')
    for d in digests:
        done,errors,seconds = completion(db,model,d)
        remaining = len(selected_keys-done)
        printer(f'Model {model}, digest {d}: successful drafts {len(done):,} overall; {len(done & selected_keys):,} in plan; {remaining:,} remaining; {len(errors & selected_keys):,} previous errors in plan.')
        if seconds is not None:
            printer(f'Average successful generation: {seconds:.2f}s; estimated remaining {remaining*seconds/3600:.2f} hours (excludes retries/overhead).')
    if digest is None and digests:
        printer('Dry-run: stored digest(s) only; live installed model will be checked when generating.')


def transient_connection_error(exc):
    # HTTP errors (including server/model errors) are not retried blindly.
    if isinstance(exc, HTTPError):
        return False
    if isinstance(exc, URLError):
        exc = exc.reason
    return isinstance(exc, (TimeoutError, ConnectionError))


def resume_selected(db, model, digest, selected, budget_seconds, timeout=120, *, refine_fn=None, prompt_version=None, timeout_retries=0):
    """Same qualitative refinement, marker, success state and commit per request.
    Never rewrite a successful draft. One generation process at a time.
    """
    if refine_fn is None or prompt_version is None:
        from src.scoutiq_report_refinement import refine, PROMPT_VERSION
        refine_fn = refine if refine_fn is None else refine_fn
        prompt_version = PROMPT_VERSION if prompt_version is None else prompt_version
    if not math.isfinite(timeout) or timeout <= 0 or timeout_retries not in (0,1,2):
        raise ValueError('Invalid request timeout or retry count')
    marker = 'llm_prompt_version:'+model+':'+digest
    old = db.execute('SELECT v FROM meta WHERE k=?',(marker,)).fetchone()
    done,_,_ = completion(db,model,digest)
    if done and (not old or old[0] != prompt_version):
        raise ValueError('Existing successful drafts use a different prompt; preserve them before switching versions.')
    with db:
        db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(marker,prompt_version))
    pending = [p for p in selected if p.k not in done]
    print(f'{len(pending):,} planned profiles still need refinement; existing drafts retained.',flush=True)
    deadline = time.monotonic()+budget_seconds
    consecutive = 0
    for i,p in enumerate(pending,1):
        remaining = deadline-time.monotonic()
        if remaining < 5:
            break
        row = db.execute('SELECT evidence FROM reports WHERE k=?',(p.k,)).fetchone()
        if row is None:
            raise ValueError('Selected report disappeared from checkpoint')
        record = json.loads(row[0])
        start = time.monotonic()
        for attempt in range(timeout_retries+1):
            remaining = deadline-time.monotonic()
            try:
                payload = json.dumps(refine_fn(record,model,min(timeout,remaining)),ensure_ascii=False,sort_keys=True,allow_nan=False)
                status,error,consecutive = 'needs_review',None,0
                break
            except Exception as exc:
                status,payload,error = 'error',None,f'{type(exc).__name__}: {str(exc)[:500]}'
                delay = 15*(attempt+1)
                if (attempt < timeout_retries and transient_connection_error(exc)
                        and deadline-time.monotonic() >= delay+5):
                    print(f'{datetime.now():%Y-%m-%d %H:%M:%S} | {error}; retrying same profile in {delay}s (retry {attempt+1}/{timeout_retries}).',flush=True)
                    time.sleep(delay)
                    # Avoid starting a new request if sleep or interruption exhausted the budget.
                    if deadline-time.monotonic() >= 5:
                        continue
                consecutive += 1
                break
        seconds = time.monotonic()-start
        with db:
            db.execute('''INSERT INTO llm VALUES(?,?,?,?,?,?,?) ON CONFLICT(k,model,digest) DO UPDATE SET
                status=excluded.status,draft=excluded.draft,error=excluded.error,seconds=excluded.seconds
                WHERE llm.status!='needs_review' ''',(p.k,model,digest,status,payload,error,seconds))
        print(f'{datetime.now():%Y-%m-%d %H:%M:%S} | AI pending {i}/{len(pending)}: {status} ({seconds:.1f}s)'+(f' — {error}' if error else ''),flush=True)
        if consecutive >= 3:
            print('Stopping after three consecutive errors; checkpoints retained.',flush=True)
            break
