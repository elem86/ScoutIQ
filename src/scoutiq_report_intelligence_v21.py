"""Evidence-preserving narrative refinement; no model inference or data writes."""
import math
from src.scoutiq_report_intelligence import (ROLE_METRICS, LEXICON, PAIRS, DIFFS,
    METRICS, RATIOS, VIDEO, BENCHMARK_MINUTES, MIN_PEERS, sample_label,
    finite, usable, direction, band, claim, build_report as build_v2)

VERSION = 'scouting-intelligence-2.1'
# Only suppress overlapping measurement families, not volume vs efficiency.
FAMILIES = (('goals_p90','non_penalty_goals_p90'), ('xg_p90','npxg_p90'),
            ('progressive_passes_p90','passes_final_third_p90'))
FAMILY = {m: group[0] for group in FAMILIES for m in group}
def family(m): return FAMILY.get(m,m)
def families(ms): return {family(m) for m in ms}

# Secondary thresholds ONLY for these curated volume/efficiency pairs.
CONTRASTS = {('dribbles_completed_p90','dribble_success_pct_benchmark'),
             ('tackles_won_p90','tackle_success_pct_benchmark'),
             ('aerials_won_p90','aerial_success_pct_benchmark'),
             ('crosses_completed_p90','cross_accuracy_pct_benchmark'),
             ('long_balls_completed_p90','long_ball_accuracy_pct_benchmark'),
             ('passes_p90','pass_accuracy_pct_benchmark'),
             ('shots_p90','shot_on_target_pct_benchmark'),
             ('through_balls_completed_p90','through_ball_accuracy_pct_benchmark')}

def pair_bands(a,b):
    ba,bb=band(a),band(b)
    if ba in ('high','low') and bb in ('high','low'): return ba,bb,False
    if (a['metric'],b['metric']) in CONTRASTS:
        if ba=='high' and b['percentile']<=30: return 'high','lower',True
        if bb=='high' and a['percentile']<=30: return 'lower','high',True
    return None

def rank(e):
    p=e['percentile']
    return 'high' if p>=80 else 'low' if p<=20 else 'mid-range'

def phrase(e):
    return f"{rank(e)} {LEXICON[e['metric']][1]}"

def pair_text(a,b,topic,bands):
    ma,mb=a['metric'],b['metric']; ba,bb,secondary=bands
    # 'lower' is below 30th percentile, not an extreme.
    pa=phrase(a) if ba!='lower' else 'below-median '+LEXICON[ma][1]
    pb=phrase(b) if bb!='lower' else 'below-median '+LEXICON[mb][1]
    if ba==bb:
        text=f'For {topic}, both indicators rank {ba} among positional peers: {LEXICON[ma][1]} and {LEXICON[mb][1]}.'
    else:
        text=f'For {topic}, {pa} coexists with {pb}.'
    if (ma,mb) in CONTRASTS:
        text+=' Output and the share of recorded attempts completed describe different aspects of the observed actions.'
    elif ma=='progressive_passes_p90' and mb=='pass_accuracy_pct_benchmark':
        text+=' Overall completion is not the success rate of progressive passes.'
    elif ma in ('xg_p90','npxg_p90') or ma=='xa_p90' and mb=='assists_p90':
        text+=' Relative ranks alone do not establish an actual-versus-expected output gap.'
    elif mb=='dispossessed_p90':
        text+=' These counts do not establish which actions caused turnovers.'
    elif ma in ('saves_p90','keeper_sweeper_p90'):
        text+=' These are activity measures, not evidence of goals prevented.'
    return text

# Explicit adverse events: zero counts in <180 minutes do not establish strengths.
ADVERSE = {m for m in LEXICON if METRICS[m][1]=='lower'} | {'claims_failed_p90'}

def build_report(record):
    # Reuse v2's validation and unchanged sample/benchmark/model caveats.
    previous,_=build_v2(record)
    role=record['key'][3]; minutes=record['minutes']; priorities=ROLE_METRICS[role]
    ev={e['metric']:e for e in record['evidence']}
    valid={m:ev[m] for m in priorities if m in ev and usable(ev[m])}
    zeros={m for m,e in valid.items() if minutes<180 and m in ADVERSE and e['value']==0}
    eligible={m:e for m,e in valid.items() if m not in zeros}
    def priority(m): return len(priorities)-priorities.index(m)
    def oriented(e): return e['percentile'] if direction(e)=='higher' else 100-e['percentile']
    def good(e): return direction(e)!='context' and oriented(e)>=80
    def bad(e): return direction(e)!='context' and oriented(e)<=20
    claims=[]; used=set(); used_families=set()
    def add(c):
        claims.append(c); used.update(c['metrics']); used_families.update(families(c['metrics']))
    candidates=[]
    for a,b,topic in PAIRS:
        if a not in eligible or b not in eligible: continue
        ea,eb=eligible[a],eligible[b]; bands=pair_bands(ea,eb)
        if not bands or ea['value']==eb['value']==0: continue
        score=priority(a)+priority(b)+(6 if bands[0]!=bands[1] else 0)
        candidates.append((score,a,b,topic,bands))
    # Explicit three-way contrast, if supported, takes precedence for winger.
    triple=('dribbles_completed_p90','dribble_success_pct_benchmark','dispossessed_p90')
    if role=='Winger' and all(m in eligible for m in triple):
        a,b,c=(eligible[m] for m in triple)
        if a['percentile']>=80 and b['percentile']<=30 and c['percentile']>=80:
            add(claim('pair.winger.dribbling_efficiency_turnovers','overview',triple,
                'Completed dribbling volume ranks high, while dribble success is below the positional median and dispossession frequency is high. The combination warrants reviewing attempt difficulty, passing alternatives and the circumstances of turnovers; it does not establish that dribbles caused those losses.'))
    for _,a,b,topic,bands in sorted(candidates,key=lambda x:(-x[0],x[1],x[2])):
        if sum(c['section']=='overview' for c in claims)>=2: break
        if families((a,b)) & used_families: continue
        add(claim(f'pair.{a}.{b}.{bands[0]}.{bands[1]}','overview',[a,b],pair_text(eligible[a],eligible[b],topic,bands)))
    # Add a useful overview only if no pair; avoid spending the only extreme on an overview.
    if not claims:
        middle=next((e for e in eligible.values() if band(e)=='middle' and direction(e)!='context'),None)
        if middle:
            m=middle['metric']; add(claim('metric.'+m+'.middle','overview',[m],f'{LEXICON[m][1].capitalize()} falls within the middle range of positional peers.'))
    for section,predicate in [('strengths',good),('investigate',bad)]:
        selected=[]
        for m,e in eligible.items():
            if family(m) in used_families or not predicate(e): continue
            selected.append(e); used_families.add(family(m))
            if len(selected)>=3: break
        if selected:
            # One evidence-linked paragraph rather than repeated metric-by-metric boilerplate.
            ms=[e['metric'] for e in selected]; phrases=[phrase(e) for e in selected]
            joined=phrases[0] if len(phrases)==1 else ', '.join(phrases[:-1])+' and '+phrases[-1]
            text=(f'Additional favorable statistical indicators include {joined}.' if section=='strengths' else f'Further review should examine {joined}.')
            add(claim('group.'+section+'.'+'.'.join(ms),section,ms,text))
    # A difference supplies new information, even when the pair is already described.
    if minutes>=450:
        for a,b,label in DIFFS:
            if a not in eligible or b not in eligible: continue
            ea,eb=eligible[a],eligible[b]; delta=ea['value']-eb['value']
            if abs(delta)>=.10:
                add(claim('difference.'+a+'.'+('above' if delta>0 else 'below'),'context',[a,b],
                    f'{label}: {delta:+.3f} per 90 ({ea["value"]:.3f} versus {eb["value"]:.3f}). This observed gap is not proof of individual finishing or creation skill.'))
    if zeros:
        ms=[m for m in priorities if m in zeros]
        add(claim('context.zero_adverse_limited','context',ms,
            'Zero events were recorded for '+', '.join(LEXICON[m][0].removesuffix(' per 90') for m in ms)+'. With fewer than 180 positional minutes, these counts cannot establish reliability or a statistical strength.'))
    if role=='Goalkeeper':
        a,b=ev.get('claims_p90',{}),ev.get('claims_failed_p90',{})
        if finite(a.get('value')) and finite(b.get('value')) and a['value']==b['value']==0:
            add(claim('context.gk.no_claim_activity','context',['claims_p90','claims_failed_p90'],'No successful or failed claims were recorded; claiming ability cannot be assessed from these counts.'))
        if 'saves_p90' in eligible and band(eligible['saves_p90'])=='high':
            add(claim('context.gk.save_workload','context',['saves_p90'],'High save volume reflects workload; shot difficulty and goals prevented are not established.'))
    for m,e in eligible.items():
        if direction(e)=='context' and band(e)=='high' and e['value']>0 and family(m) not in used_families:
            add(claim('metric.'+m+'.high','context',[m],f'{LEXICON[m][1].capitalize()} ranks high among positional peers. This reflects recorded activity, not ability.'))
    focus=[]
    for c in sorted(claims,key=lambda c: {'investigate':0,'overview':1,'context':2,'strengths':3}[c['section']]):
        for m in c['metrics']:
            if m in LEXICON and m not in focus: focus.append(m)
    for m in focus[:4]: claims.append(claim('video.'+m,'video_review',[m],LEXICON[m][2]))
    def texts(s): return ' '.join(c['text'] for c in claims if c['section']==s)
    overview=f'Recorded {role.lower()} profile. '
    if minutes<900: overview+='Limited positional exposure makes the findings preliminary. '
    overview+=texts('overview') or ('The selected evidence supports individual findings below.' if used else 'Insufficient usable benchmark evidence for a distinctive finding.')
    def fallback(predicate,which):
        return (f'Relevant {which} indicators are already represented by selected findings; no additional non-overlapping extremes are highlighted.' if any(predicate(e) for e in eligible.values()) else f'No selected directional metric meets the {which} extreme threshold; this is not an assessment of absolute ability.')
    draft=dict(overview=overview,strengths=texts('strengths') or fallback(good,'favorable'),
        investigate=texts('investigate') or fallback(bad,'unfavorable'),context=texts('context') or 'No additional context-dependent findings highlighted.',
        video_review=texts('video_review') or VIDEO[role],limitations=previous['limitations'])
    return draft,claims
