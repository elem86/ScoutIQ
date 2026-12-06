"""Versioned evidence-grounded scouting narrative. No LLM, no runtime data writes.
Rules describe observed statistics, not player ability. Every rendered claim carries
its metric IDs. Percentiles are raw midranks, not probability or quality grades.
"""
from collections import Counter
from dataclasses import dataclass
import math
from src.scoutiq_criteria_search import METRICS, RATIOS
from src.scoutiq_report_batch import VIDEO, BENCHMARK_MINUTES, MIN_PEERS
from src.scoutiq_nine_role_app_support import sample_label

VERSION = 'scouting-intelligence-2.0'
# label, description of observed measure, individualized video-review prompt
# Every phrase deliberately distinguishes observed frequency from ability.
LEXICON = {
 'goals_p90': ('goals per 90', 'recorded scoring output', 'Review shot selection and the situations leading to goals.'),
 'non_penalty_goals_p90': ('non-penalty goals per 90','non-penalty scoring output','Review open-play finishing and chance locations.'),
 'xg_p90': ('xG per 90','expected scoring output from recorded chances','Review the locations and circumstances of shooting opportunities.'),
 'npxg_p90': ('non-penalty xG per 90','expected non-penalty scoring output','Review non-penalty chance locations and shot selection.'),
 'shots_p90': ('shots per 90','shooting frequency','Review shooting opportunities and alternatives to shooting.'),
 'shots_on_target_p90': ('shots on target per 90','frequency of on-target shots','Review shot placement and difficulty.'),
 'shots_inside_box_p90': ('shots inside the box per 90','frequency of shots from inside the penalty area','Review how shooting opportunities inside the box arise.'),
 'big_chances_p90': ('big chances per 90','recorded big-chance frequency','Review how the player receives or creates shooting opportunities.'),
 'big_chances_missed_p90': ('big chances missed per 90','recorded missed big-chance frequency','Review the circumstances and total opportunities behind missed chances.'),
 'assists_p90': ('assists per 90','recorded assist output','Review the passes and teammate finishing behind assists.'),
 'xa_p90': ('xA per 90','expected assist output','Review the chance quality associated with final passes.'),
 'key_passes_p90': ('key passes per 90','frequency of passes leading to shots','Review final-pass selection and the resulting shots.'),
 'big_chances_created_p90': ('big chances created per 90','recorded big-chance creation frequency','Review the build-up and delivery behind created chances.'),
 'passes_into_box_p90': ('passes into the box per 90','frequency of passes into the penalty area','Review entry passes, available targets and outcomes.'),
 'crosses_completed_p90': ('completed crosses per 90','completed crossing volume','Review delivery locations, targets and defensive pressure.'),
 'through_balls_completed_p90': ('completed through balls per 90','completed through-ball volume','Review passing lanes and the runs of receiving players.'),
 'touches_p90': ('touches per 90','recorded touch volume','Review involvement, receiving zones and available passing options.'),
 'passes_p90': ('passes per 90','passing volume','Review the role of passing opportunities and team possession.'),
 'passes_completed_p90': ('completed passes per 90','completed passing volume','Review passing distance, direction and opposition pressure.'),
 'progressive_passes_p90': ('progressive passes per 90','recorded progressive passing volume','Review progression choices, passing lanes and pressure.'),
 'passes_final_third_p90': ('passes into the final third per 90','final-third passing volume','Review how passes into advanced areas are created.'),
 'long_balls_completed_p90': ('completed long balls per 90','completed long-ball volume','Review long distribution targets and alternatives.'),
 'dribbles_p90': ('dribbles attempted per 90','dribble attempt frequency','Review one-on-one opportunities and alternative actions.'),
 'dribbles_completed_p90': ('completed dribbles per 90','completed dribble volume','Review one-on-one situations and progression after dribbles.'),
 'fouls_won_p90': ('fouls won per 90','frequency of fouls won','Review the contact situations and field locations.'),
 'dispossessed_p90': ('dispossessions per 90','recorded possession-loss frequency from dispossessions','Review receiving situations, pressure and the circumstances of dispossessions.'),
 'miscontrols_p90': ('miscontrols per 90','recorded miscontrol frequency','Review first-touch situations and the difficulty of receiving passes.'),
 'tackles_p90': ('tackles attempted per 90','tackle attempt volume','Review tackle opportunities and the choice to challenge or contain.'),
 'tackles_won_p90': ('tackles won per 90','successful tackle volume','Review tackle opportunities, timing and defensive responsibilities.'),
 'interceptions_p90': ('interceptions per 90','recorded interception volume','Review passing lanes, defensive assignments and interception opportunities.'),
 'clearances_p90': ('clearances per 90','clearance workload','Review defensive pressure and options before clearing.'),
 'shot_blocks_p90': ('shot blocks per 90','shot-blocking workload','Review shot-blocking situations and defensive positioning.'),
 'pass_blocks_p90': ('pass blocks per 90','pass-blocking workload','Review passing-lane coverage and team defensive structure.'),
 'ball_recoveries_p90': ('ball recoveries per 90','recorded ball-recovery volume','Review where recoveries occur and the situations that create them.'),
 'aerials_p90': ('aerial contests per 90','aerial contest volume','Review aerial opportunities, opponents and types of delivery.'),
 'aerials_won_p90': ('aerials won per 90','recorded aerial-win volume','Review aerial contests, delivery types and opposition.'),
 'dribbled_past_p90': ('times dribbled past per 90','frequency of being dribbled past','Review isolation, cover and one-on-one defending.'),
 'fouls_committed_p90': ('fouls committed per 90','recorded foul frequency','Review challenge context and locations of fouls.'),
 'yellow_cards_p90': ('yellow cards per 90','recorded caution frequency','Review the situations resulting in cautions.'),
 'red_cards_p90': ('red cards per 90','recorded dismissal frequency','Review the incidents; rare events require particular caution.'),
 'errors_leading_to_shot_p90': ('errors leading to a shot per 90','recorded shot-producing error frequency','Review the actual error incidents and pressure around them.'),
 'errors_leading_to_goal_p90': ('errors leading to a goal per 90','recorded goal-producing error frequency','Review the actual error incidents rather than inferring reliability.'),
 'saves_p90': ('saves per 90','recorded save workload','Review shot quality, positioning and the difficulty of saves.'),
 'claims_p90': ('claims per 90','recorded claim volume','Review cross opportunities, traffic and the choice to claim or stay.'),
 'claims_failed_p90': ('failed claims per 90','recorded failed-claim frequency','Review actual attempted claims and cross difficulty.'),
 'punches_p90': ('punches per 90','recorded punching volume','Review cross difficulty and the choice to punch or catch.'),
 'keeper_sweeper_p90': ('sweeper actions per 90','recorded goalkeeper sweeping activity','Review starting positions, through balls and the choice to intervene.'),
 'smothers_p90': ('smothers per 90','recorded smothering activity','Review one-on-one situations and goalkeeper interventions.'),
 'keeper_pickups_p90': ('goalkeeper pickups per 90','recorded pickup volume','Review the situations leading to pickups.'),
 'goal_kicks_p90': ('goal kicks per 90','goal-kick volume','Review distribution options and team build-up structure.'),
 'keeper_throws_p90': ('goalkeeper throws per 90','recorded throwing volume','Review distribution targets and transition opportunities.'),
 'pass_accuracy_pct_benchmark': ('pass completion percentage','recorded pass completion percentage','Review passing difficulty, distance, direction and pressure.'),
 'cross_accuracy_pct_benchmark': ('cross completion percentage','recorded crossing completion percentage','Review delivery difficulty, targets and defending context.'),
 'long_ball_accuracy_pct_benchmark': ('long-ball completion percentage','recorded long-ball completion percentage','Review length, targets and pressure on long distribution.'),
 'through_ball_accuracy_pct_benchmark': ('through-ball completion percentage','recorded through-ball completion percentage','Review the difficulty of attempts and receiving runs.'),
 'dribble_success_pct_benchmark': ('dribble success percentage','recorded dribble success percentage','Review the difficulty of dribbles and available alternatives.'),
 'tackle_success_pct_benchmark': ('tackle success percentage','recorded tackle success percentage','Review challenge difficulty and defensive cover.'),
 'aerial_success_pct_benchmark': ('aerial success percentage','recorded aerial success percentage','Review aerial contest difficulty and the type of delivery.'),
 'shot_on_target_pct_benchmark': ('shots on target percentage','recorded on-target shooting percentage','Review shot location, pressure and shot selection.'),
}
# Higher volume is not automatically desirable, nor does a low adverse event count prove ability.
CONTEXT_ONLY = {'claims_failed_p90','fouls_committed_p90','yellow_cards_p90','red_cards_p90',
                'errors_leading_to_shot_p90','errors_leading_to_goal_p90','fouls_won_p90'}
# Ordered relevance: primary role tasks first; peripheral metrics are omitted from narrative.
ROLE_METRICS = {
 'Goalkeeper': ('saves_p90','claims_p90','claims_failed_p90','keeper_sweeper_p90','pass_accuracy_pct_benchmark','long_ball_accuracy_pct_benchmark','long_balls_completed_p90','punches_p90','smothers_p90','keeper_pickups_p90','goal_kicks_p90','keeper_throws_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90'),
 'Centre-back': ('aerials_won_p90','aerial_success_pct_benchmark','interceptions_p90','tackles_won_p90','tackle_success_pct_benchmark','dribbled_past_p90','clearances_p90','shot_blocks_p90','pass_blocks_p90','ball_recoveries_p90','progressive_passes_p90','pass_accuracy_pct_benchmark','long_balls_completed_p90','long_ball_accuracy_pct_benchmark','passes_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90','fouls_committed_p90'),
 'Full-back': ('tackles_won_p90','tackle_success_pct_benchmark','interceptions_p90','ball_recoveries_p90','dribbled_past_p90','progressive_passes_p90','pass_accuracy_pct_benchmark','crosses_completed_p90','cross_accuracy_pct_benchmark','xa_p90','passes_final_third_p90','dribbles_completed_p90','dribble_success_pct_benchmark','dispossessed_p90','aerials_won_p90','aerial_success_pct_benchmark'),
 'Wide defensive role': ('crosses_completed_p90','cross_accuracy_pct_benchmark','xa_p90','progressive_passes_p90','passes_final_third_p90','dribbles_completed_p90','dribble_success_pct_benchmark','dispossessed_p90','ball_recoveries_p90','interceptions_p90','tackles_won_p90','tackle_success_pct_benchmark','dribbled_past_p90','pass_accuracy_pct_benchmark','passes_into_box_p90'),
 'Defensive midfielder': ('interceptions_p90','ball_recoveries_p90','tackles_won_p90','tackle_success_pct_benchmark','dribbled_past_p90','progressive_passes_p90','pass_accuracy_pct_benchmark','dispossessed_p90','long_balls_completed_p90','long_ball_accuracy_pct_benchmark','aerials_won_p90','aerial_success_pct_benchmark','passes_p90','passes_final_third_p90','fouls_committed_p90'),
 'Central midfielder': ('progressive_passes_p90','passes_final_third_p90','pass_accuracy_pct_benchmark','ball_recoveries_p90','interceptions_p90','key_passes_p90','xa_p90','dispossessed_p90','tackles_won_p90','tackle_success_pct_benchmark','dribbles_completed_p90','dribble_success_pct_benchmark','passes_into_box_p90','passes_p90','xg_p90','goals_p90','assists_p90','long_balls_completed_p90','long_ball_accuracy_pct_benchmark'),
 'Attacking midfielder': ('xa_p90','key_passes_p90','passes_into_box_p90','xg_p90','goals_p90','assists_p90','dribbles_completed_p90','dribble_success_pct_benchmark','dispossessed_p90','progressive_passes_p90','pass_accuracy_pct_benchmark','through_balls_completed_p90','through_ball_accuracy_pct_benchmark','shots_on_target_p90','npxg_p90','non_penalty_goals_p90','big_chances_created_p90'),
 'Winger': ('dribbles_completed_p90','dribble_success_pct_benchmark','dispossessed_p90','xa_p90','key_passes_p90','xg_p90','goals_p90','passes_into_box_p90','crosses_completed_p90','cross_accuracy_pct_benchmark','progressive_passes_p90','shots_on_target_p90','shot_on_target_pct_benchmark','shots_p90','npxg_p90','non_penalty_goals_p90','assists_p90','miscontrols_p90'),
 'Striker': ('non_penalty_goals_p90','npxg_p90','goals_p90','xg_p90','shots_on_target_p90','shot_on_target_pct_benchmark','shots_inside_box_p90','shots_p90','aerials_won_p90','aerial_success_pct_benchmark','xa_p90','key_passes_p90','dispossessed_p90','miscontrols_p90','assists_p90','big_chances_p90','big_chances_missed_p90'),
}
# Curated pairs; four explicit high/low configurations supported. Pairs are role-gated.
# Pair phrasing is grounded in the specific measure, never an inferred tactical label.
PAIRS = (
 ('progressive_passes_p90','pass_accuracy_pct_benchmark','progression and completion'),
 ('progressive_passes_p90','passes_final_third_p90','progression and advanced distribution'),
 ('progressive_passes_p90','ball_recoveries_p90','progression and recovery involvement'),
 ('progressive_passes_p90','dispossessed_p90','progression and possession-loss frequency'),
 ('long_balls_completed_p90','long_ball_accuracy_pct_benchmark','long-ball volume and completion'),
 ('passes_p90','pass_accuracy_pct_benchmark','passing involvement and completion'),
 ('xa_p90','key_passes_p90','expected and recorded chance-creation indicators'),
 ('xa_p90','assists_p90','expected and recorded assist output'),
 ('xa_p90','passes_into_box_p90','chance creation and penalty-area distribution'),
 ('crosses_completed_p90','cross_accuracy_pct_benchmark','crossing output and completion'),
 ('crosses_completed_p90','xa_p90','crossing and expected assist output'),
 ('dribbles_completed_p90','dribble_success_pct_benchmark','dribbling volume and efficiency'),
 ('dribbles_completed_p90','dispossessed_p90','dribbling output and possession-loss frequency'),
 ('dribbles_completed_p90','xa_p90','dribbling and expected assist output'),
 ('tackles_won_p90','tackle_success_pct_benchmark','tackle output and efficiency'),
 ('interceptions_p90','tackles_won_p90','interception and tackle involvement'),
 ('interceptions_p90','ball_recoveries_p90','interception and recovery involvement'),
 ('aerials_won_p90','aerial_success_pct_benchmark','aerial output and efficiency'),
 ('xg_p90','goals_p90','expected and recorded scoring output'),
 ('npxg_p90','non_penalty_goals_p90','expected and recorded non-penalty scoring output'),
 ('shots_p90','shot_on_target_pct_benchmark','shooting frequency and on-target share'),
 ('shots_on_target_p90','xg_p90','on-target shots and expected scoring output'),
 ('shots_inside_box_p90','npxg_p90','box shooting and expected non-penalty scoring output'),
 ('saves_p90','claims_p90','save and claim workload'),
 ('saves_p90','keeper_sweeper_p90','save and sweeping activity'),
 ('keeper_sweeper_p90','claims_p90','sweeping and claim activity'),
 ('through_balls_completed_p90','through_ball_accuracy_pct_benchmark','through-ball volume and completion'),
 ('dribbled_past_p90','tackles_won_p90','times bypassed and successful tackles'),
)
DIFFS = (('non_penalty_goals_p90','npxg_p90','Non-penalty goals minus non-penalty xG'),
         ('assists_p90','xa_p90','Assists minus xA'))

def finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def valid(e):
    return finite(e.get('value')) and finite(e.get('percentile')) and 0<=e['percentile']<=100 and isinstance(e.get('peers'),int) and e['peers']>=MIN_PEERS

def usable(e):
    # Unknown opportunity counts invalidate ratio-based interpretation, even if an old derived value exists.
    if not valid(e): return False
    m=e['metric']
    if m in RATIOS:
        den=e.get('attempts'); num=e.get('successes')
        return finite(den) and finite(num) and den>=RATIOS[m][2] and 0<=num<=den and math.isclose(e['value'],100*num/den,rel_tol=1e-8,abs_tol=1e-8)
    return True

def band(e):
    if not usable(e): return None
    return 'high' if e['percentile']>=80 else 'low' if e['percentile']<=20 else 'middle'

def description(e):
    p=e['percentile']; label=LEXICON[e['metric']][0]; val=e['value']
    unit='%' if e['metric'] in RATIOS else ''
    return f'{label}: {val:.3f}{unit}, raw percentile {p:.1f} (n={e["peers"]})'

def direction(e):
    return 'context' if e['metric'] in CONTEXT_ONLY else METRICS[e['metric']][1]

def claim(rule,section,metrics,text):
    return dict(rule=rule,section=section,metrics=list(metrics),text=text)

def fact(e,section):
    m=e['metric']; b=band(e); phrase=LEXICON[m][1]
    rank={'high':'relatively high','low':'relatively low','middle':'within the middle range'}[b]
    text=f'The profile shows {rank} {phrase} relative to positional peers ({description(e)}).' if b!='middle' else f'The {phrase} lies within the middle range of positional peers ({description(e)}).'
    if direction(e)=='context': text+=' This measures recorded activity, not ability.'
    elif m in ('dispossessed_p90','miscontrols_p90','dribbled_past_p90'): text+=' Opportunity volume and team context affect this rate.'
    elif m in RATIOS: text+=f' The rate is based on {e["attempts"]:g} recorded attempts; difficulty is not controlled.'
    return claim('metric.'+m+'.'+b,section,[m],text)

def pair_claim(a,b,topic):
    ma,mb=a['metric'],b['metric']; ba,bb=band(a),band(b)
    relation='Both indicators lie toward the upper end of the benchmark' if ba==bb=='high' else 'Both indicators lie toward the lower end of the benchmark' if ba==bb=='low' else 'The indicators show a contrast in their relative levels'
    text=f'For {topic}, {relation.lower()}: {description(a)}; {description(b)}.'
    if ma in ('xg_p90','npxg_p90') and mb in ('goals_p90','non_penalty_goals_p90'):
        text+=' Relative ranks alone do not establish finishing overperformance.'
    elif ma=='xa_p90' and mb=='assists_p90': text+=' Relative ranks alone do not establish a gap between actual and expected assists.'
    elif ma=='dribbles_completed_p90' and mb=='dribble_success_pct_benchmark':
        if ba=='high' and bb=='low': text+=' Frequent successful actions coexist with a low share of attempts completed; review attempt difficulty and choices in one-on-one situations.'
        elif ba=='low' and bb=='high': text+=' A high completion share coexists with low completed volume; opportunity and attempt frequency need context.'
        else: text+=' Completed volume and completion share measure different aspects of the observed dribbles.'
    elif mb=='dispossessed_p90':
        if ba==bb=='high': text+=' High activity is accompanied by frequent dispossessions. Review the circumstances of the turnovers rather than assuming that the first action caused them.'
        elif ba=='high' and bb=='low': text+=' High activity coexists with relatively few recorded dispossessions; other types of turnovers and opportunity volume still matter.'
        else: text+=' Dispossession frequency is not a complete measure of possession retention.'
    elif ma=='tackles_won_p90' and mb=='tackle_success_pct_benchmark':
        text+=' Tackle output and success share are distinct; challenge frequency, difficulty and defensive cover require video context.'
    elif ma=='aerials_won_p90' and mb=='aerial_success_pct_benchmark':
        text+=' Aerial wins measure output, while aerial success measures the share of recorded contests won. Neither alone establishes physical superiority.'
    elif ma=='progressive_passes_p90' and mb=='pass_accuracy_pct_benchmark':
        text+=' Overall pass completion is not the completion rate of progressive passes. Review the difficulty and direction of passes before inferring distribution quality.'
    elif ma=='saves_p90' or ma=='keeper_sweeper_p90':
        text+=' These are workload indicators, not a measure of goals prevented or positioning quality.'
    elif ma=='interceptions_p90' and mb=='tackles_won_p90':
        text+=' The balance of recorded interventions may reflect defensive assignments and opportunities rather than anticipation or tackling ability.'
    else: text+=' The comparison describes recorded output; differences in opportunities and role may explain the pattern.'
    return claim(f'pair.{ma}.{mb}.{ba}.{bb}','overview',[ma,mb],text)

def build_report(record):
    role=record['key'][3]; priorities=ROLE_METRICS[role]; mins=record['minutes']
    if not finite(mins) or mins<=0 or record['sample']!=sample_label(mins): raise ValueError('Invalid playing time or sample')
    ev={e['metric']:e for e in record['evidence']}
    if len(ev)!=len(record['evidence']): raise ValueError('Duplicate evidence metrics')
    # A mismatch in direction is an upstream issue, not an invitation to reinterpret it.
    for m,e in ev.items():
        if m not in METRICS or e['direction']!=METRICS[m][1]: raise ValueError('Evidence direction mismatch: '+m)
    eligible={m:ev[m] for m in priorities if m in ev and usable(ev[m])}
    def relevance(m): return len(priorities)-priorities.index(m)
    def oriented(e): return e['percentile'] if direction(e)=='higher' else 100-e['percentile']
    good=[e for e in eligible.values() if direction(e)!='context' and oriented(e)>=80]
    bad=[e for e in eligible.values() if direction(e)!='context' and oriented(e)<=20]
    # Rank role relevance first, then extremeness. Low minutes still get caveated findings.
    good.sort(key=lambda e:(-relevance(e['metric']),-oriented(e)))
    bad.sort(key=lambda e:(-relevance(e['metric']),oriented(e)))
    candidates=[]
    for ma,mb,topic in PAIRS:
        if ma in eligible and mb in eligible:
            a,b=eligible[ma],eligible[mb]; ba,bb=band(a),band(b)
            if ba in ('high','low') and bb in ('high','low'):
                # Avoid claiming joint strength from two zero-volume low counts.
                if a['value']==0 and b['value']==0: continue
                score=relevance(ma)+relevance(mb)+(4 if ba!=bb else 0)
                candidates.append((score,pair_claim(a,b,topic)))
    candidates.sort(key=lambda x:(-x[0],x[1]['rule']))
    selected=[]; used=set()
    for _,c in candidates:
        if set(c['metrics']) & used: continue
        selected.append(c); used.update(c['metrics'])
        if len(selected)==2: break
    # Matched units and actual values, not percentile differences. Descriptive only.
    if mins>=450:
        for a,b,label in DIFFS:
            if a not in eligible or b not in eligible: continue
            ea,eb=eligible[a],eligible[b]; delta=ea['value']-eb['value']
            if abs(delta)<0.10: continue
            selected.append(claim('difference.'+a+'.'+('above' if delta>0 else 'below'),'context',[a,b],
                f'{label} is {delta:+.3f} per 90 in the observed sample ({ea["value"]:.3f} versus {eb["value"]:.3f}). This is an observed output difference, not proof of finishing or creation skill.'))
    claims=selected+[fact(e,'strengths') for e in good[:3]]+[fact(e,'investigate') for e in bad[:3]]
    contexts=[e for e in eligible.values() if direction(e)=='context' and band(e)=='high' and e['value']>0 and e['metric'] not in used]
    claims.extend(fact(e,'context') for e in contexts[:2])
    # No assertion of reliable claims when no claim activity exists.
    if role=='Goalkeeper':
        a,b=ev.get('claims_p90',{}),ev.get('claims_failed_p90',{})
        if finite(a.get('value')) and finite(b.get('value')) and a['value']==0 and b['value']==0:
            claims.append(claim('context.gk.no_claim_activity','context',['claims_p90','claims_failed_p90'], 'No successful or failed claims were recorded; claiming ability cannot be assessed from these counts.'))
        saves=eligible.get('saves_p90')
        if saves and band(saves)=='high': claims.append(claim('context.gk.save_workload','context',['saves_p90'],'High save volume reflects recorded workload; shot difficulty and goals prevented are not established by the save count.'))
    # If no joint pattern, use an observed middle/extreme anchor instead of empty boilerplate.
    if not any(c['section']=='overview' for c in claims) and eligible:
        anchor=next(iter(good or bad or list(eligible.values())))
        claims.insert(0,fact(anchor,'overview'))
    # Video prompts are questions to investigate, not claims about actual behavior.
    focus=[]
    for c in [x for x in claims if x['section'] in ('overview','investigate','strengths','context')]:
        for m in c['metrics']:
            if m in LEXICON and m not in focus: focus.append(m)
            if len(focus)>=3: break
        if len(focus)>=3: break
    for m in focus:
        claims.append(claim('video.'+m,'video_review',[m],LEXICON[m][2]))
    def texts(section): return ' '.join(c['text'] for c in claims if c['section']==section)
    overview=f'Recorded {role.lower()} profile. '
    if mins<900: overview+='Limited positional exposure makes the findings preliminary. '
    overview+=texts('overview') or 'There is insufficient benchmark evidence for a distinctive statistical finding.'
    draft={'overview':overview,'strengths':texts('strengths') or 'No selected role-relevant directional metric meets the favorable extreme threshold; this does not establish an absence of strengths.',
           'investigate':texts('investigate') or 'No selected role-relevant directional metric meets the unfavorable extreme threshold; this does not rule out areas for further scouting.',
           'context':texts('context') or 'No additional highlighted context-dependent findings.',
           'video_review':texts('video_review') or VIDEO[role],
           'limitations':f'{mins:,.0f} positional minutes; {record["sample"].lower()} sample. Benchmark: same recorded role and season, all covered competitions, at least {BENCHMARK_MINUTES} positional minutes and {MIN_PEERS} valid peer values per metric. {len(eligible)} of {len(priorities)} prioritized metrics have usable evidence. Missing evidence is not zero. Event volumes depend on opportunities, team tactics and opposition; relative ranks are descriptive, not absolute ability or predictions.'}
    if mins<900: draft['limitations']+=' Treat extremes as preliminary; more playing time and video review are needed.'
    if record.get('ml_ready'):
        draft['limitations']+=f' Model-assigned archetype: {record.get("archetype","Not assigned")}. Assignment warning: {record.get("assignment_warning","Not evaluated")}; role shift warning: {record.get("role_shift_warning","Not evaluated")}.'
    else: draft['limitations']+=' No ML-ready archetype available for this profile.'
    return draft,claims


def inventory():
    # Counts rule families and reachable branches separately; not a count of hand-written reports.
    active=set().union(*ROLE_METRICS.values())
    return dict(roles=len(ROLE_METRICS),metric_definitions=len(LEXICON),active_role_metrics=len(active),metric_band_branches=3*len(active),
                pair_definitions=len(PAIRS),pair_band_branches=4*len(PAIRS),video_prompts=len(active),
                difference_branches=2*len(DIFFS),special_context_rules=2)
