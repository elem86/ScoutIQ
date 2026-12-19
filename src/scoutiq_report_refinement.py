"""Qualitative offline refinement, independent of the deterministic source signature."""
import json
import re
import time
from src.scoutiq_report_batch import (SECTIONS, VIDEO, PAIRS, dump, balanced_sample,
                                     local_request)

PROMPT_VERSION = 'qualitative-v2'


def qualitative_context(record):
    """Send only relative categories; retain numerical evidence in the original store."""
    stats = []
    pcts = {}
    for e in record['evidence']:
        p = e['percentile']
        if p is None:
            continue
        pcts[e['metric']] = p
        label = re.sub(r'\s*/\s*90\b', ' per ninety minutes', e['label'])
        label = re.sub(r'\d+', '', label)
        raw = 'high' if p >= 80 else 'low' if p <= 20 else 'middle range'
        direction = e['direction']
        interpretation = ('context-dependent volume; not a strength or weakness' if direction == 'context'
                          else ('favorable extreme' if (p if direction == 'higher' else 100-p) >= 80
                                else 'unfavorable extreme' if (p if direction == 'higher' else 100-p) <= 20
                                else 'not an extreme'))
        stats.append(dict(metric=label, relative_value=raw, interpretation=interpretation))
    return dict(role=record['key'][3], sample=record['sample'],
                statistics=stats, limited_exposure=record['minutes'] < 900,
                combined_patterns=[s for a,b,s in PAIRS if pcts.get(a,-1)>=80 and pcts.get(b,-1)>=80],
                video_topics=VIDEO[record['key'][3]],
                caveat='Missing metrics are not zero. Event volumes depend on opportunities and team context.')


def validate_qualitative(result):
    if not isinstance(result,dict) or set(result)!=set(SECTIONS):
        raise ValueError('Unexpected report sections')
    for k,v in result.items():
        if not isinstance(v,str) or not v.strip():
            raise ValueError(f'{k}: empty or non-string draft')
        if len(v)>1600:
            raise ValueError(f'{k}: oversized draft ({len(v)} characters)')
        if re.search(r'\d',v):
            raise ValueError(f'{k}: numerical draft text')
    return {k:result[k].strip() for k in SECTIONS}


def refine(record, model, timeout):
    prompt = ('Write four short professional scouting paragraphs in English, one or two sentences per section. '
              'Use only the qualitative statistical evidence provided. Do not include digits, numbers written in words '
              'as statistical claims, player names, clubs, external knowledge, unsupported physical or mental traits, '
              'tactical certainty, future potential or transfer recommendations. Do not equate context-dependent volumes '
              'with ability. A high raw value can be unfavorable; follow the interpretation field. If evidence is missing '
              'or there is no clear extreme, explicitly say so rather than inventing findings. For limited exposure use '
              'cautious wording. Video topics are suggestions, not observations. Return only the four JSON fields.')
    schema = {'type':'object','properties':{k:{'type':'string'} for k in SECTIONS},
              'required':list(SECTIONS),'additionalProperties':False}
    result=local_request('chat', {'model':model,'stream':False,'format':schema,
        'options':{'temperature':0.1,'num_predict':450,'num_ctx':4096},'keep_alive':'5m',
        'messages':[{'role':'system','content':prompt},
                    {'role':'user','content':dump(qualitative_context(record))}]},timeout)
    if result.get('done_reason')=='length':
        raise ValueError('Model output truncated at token limit')
    try:
        draft=json.loads(result['message']['content'])
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('Model did not return a complete JSON object') from exc
    return validate_qualitative(draft)


def resume_refinement(db, model, digest, limit, budget_seconds, timeout=120):
    """Keep the actual model digest and record the refinement version separately."""
    marker='llm_prompt_version:'+model+':'+digest
    old=db.execute('SELECT v FROM meta WHERE k=?',(marker,)).fetchone()
    successes=db.execute("SELECT COUNT(*) FROM llm WHERE model=? AND digest=? AND status='needs_review'",(model,digest)).fetchone()[0]
    if successes and (not old or old[0]!=PROMPT_VERSION):
        raise ValueError('Existing successful drafts use a different prompt; preserve them before switching versions.')
    with db:
        db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(marker,PROMPT_VERSION))
    keys=balanced_sample(db.execute('SELECT k,role,sample FROM reports').fetchall(),limit)
    done={r[0] for r in db.execute("SELECT k FROM llm WHERE model=? AND digest=? AND status='needs_review'",(model,digest))}
    deadline=time.monotonic()+budget_seconds
    consecutive=0
    for i,k in enumerate(keys,1):
        if k in done:
            continue
        remaining=deadline-time.monotonic()
        if remaining<5:
            break
        record=json.loads(db.execute('SELECT evidence FROM reports WHERE k=?',(k,)).fetchone()[0])
        start=time.monotonic()
        try:
            payload=dump(refine(record,model,min(timeout,remaining)))
            status='needs_review'; error=None; consecutive=0
        except Exception as exc:
            status='error'; payload=None; error=f'{type(exc).__name__}: {str(exc)[:500]}'; consecutive+=1
        seconds=time.monotonic()-start
        with db:
            db.execute('INSERT OR REPLACE INTO llm VALUES(?,?,?,?,?,?,?)',(k,model,digest,status,payload,error,seconds))
        print(f'AI sample {i}/{len(keys)}: {status} ({seconds:.1f}s)' + (f' — {error}' if error else ''),flush=True)
        if consecutive>=3:
            print('Stopping after three consecutive errors; inspect the diagnostic above. Checkpoints retained.',flush=True)
            break
