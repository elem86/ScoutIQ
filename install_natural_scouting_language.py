"""Install natural scouting phrase handling onto the baseline or prior language expansion."""
import argparse, hashlib, tempfile
from pathlib import Path

BASELINE = {'src/scoutiq_recruitment_assistant.py': {'637a08b72a2229278e47ab22398985bbf398fdcd60269c4482eb3beb67492e23',
                                          '74e9b45016750628a39dc71b293cbd3d01bad0319df971c6e5e2a33c30ee987e'},
 'src/scoutiq_recruitment_concepts.py': {'5120a2239ac16466f8488ead6271c2ac6d69cc8d1e02ff9297c89634b663be4a',
                                         '8146c42901101ee857fae39223b2f9a8c7f4ae829f9bcd7966745ec9fd66fe95'}}

PAYLOAD = {'src/scoutiq_recruitment_assistant.py': '"""Natural-language interpretation '
                                         'only; player retrieval remains in '
                                         'the existing engine."""\n'
                                         'from copy import deepcopy\n'
                                         'import unicodedata\n'
                                         'from difflib import '
                                         'get_close_matches\n'
                                         'from functools import lru_cache\n'
                                         'import math\n'
                                         'import re\n'
                                         'from '
                                         'src.scoutiq_recruitment_vocabulary '
                                         'import REGISTRY_ALIASES, '
                                         'METRIC_TERMS, AMBIGUOUS_RATES, '
                                         'UNSUPPORTED_TERMS\n'
                                         '\n'
                                         'from src.scoutiq_recruitment_context '
                                         'import contextual_roles\n'
                                         'from '
                                         'src.scoutiq_recruitment_concepts '
                                         'import attribute_concepts, '
                                         'UNMEASURED_QUALIFIED_CONCEPTS, '
                                         'FOOTBALL_IDIOM_PHRASES\n'
                                         'from '
                                         'src.scoutiq_recruitment_semantics '
                                         'import expand_coordination, '
                                         'default_direction, '
                                         'concept_direction\n'
                                         '\n'
                                         'DEFAULT_REQUIRED_PERCENT = 20\n'
                                         '\n'
                                         "ROLES=('Goalkeeper','Centre-back','Full-back','Wide "
                                         "defensive role','Defensive "
                                         "midfielder','Central "
                                         "midfielder','Attacking "
                                         "midfielder','Winger','Striker')\n"
                                         'ROLE_ALIASES={\n'
                                         ' '
                                         "'Goalkeeper':('goalkeeper','keeper','gk'), "
                                         "'Centre-back':('centre back','center "
                                         "back','central defender','cb'),\n"
                                         " 'Full-back':('full "
                                         "back','fullback','left back','right "
                                         "back','lb','rb'),\n"
                                         " 'Wide defensive role':('wing "
                                         "back','wingback','lwb','rwb','wide "
                                         "defensive role'),\n"
                                         " 'Defensive midfielder':('defensive "
                                         "midfielder','holding "
                                         "midfielder','cdm','dm','number "
                                         "six'),\n"
                                         " 'Central midfielder':('central "
                                         "midfielder','centre "
                                         "midfielder','center "
                                         "midfielder','cm','box to "
                                         "box','number eight'),\n"
                                         " 'Attacking midfielder':('attacking "
                                         "midfielder','cam','am','number "
                                         "ten'),\n"
                                         " 'Winger':('winger','wide "
                                         "forward','left wing','right "
                                         "wing','lw','rw'),\n"
                                         " 'Striker':('striker','centre "
                                         "forward','center "
                                         "forward','cf','st','number nine')}\n"
                                         '# Aliases are statistical proxies, '
                                         'never evidence of '
                                         'off-ball/mental/physical '
                                         'attributes.\n'
                                         'ALIASES={\n'
                                         ' '
                                         "'progressive_passes_p90':('progressive "
                                         "passing','progressive "
                                         "passes','progresses the ball','ball "
                                         "progression'),\n"
                                         " 'key_passes_p90':('chance "
                                         "creation','creates chances','key "
                                         "passes','creative','playmaker'),\n"
                                         " 'xa_p90':('expected assists','xa'), "
                                         "'assists_p90':('assists',),\n"
                                         " 'xg_p90':('expected goals','xg'), "
                                         "'npxg_p90':('non penalty xg','non "
                                         "penalty expected goals','npxg'),\n"
                                         " 'non_penalty_goals_p90':('non "
                                         "penalty goals',), 'goals_p90':('goal "
                                         "scoring','goalscorer','goal "
                                         "scorer','goals','scores goals'),\n"
                                         " 'shots_p90':('shooting "
                                         "volume','shots'), "
                                         "'shots_on_target_p90':('shots on "
                                         "target',),\n"
                                         " 'passes_p90':('passing "
                                         "volume','passes per 90'), "
                                         "'passes_final_third_p90':('final "
                                         "third passes','passes into final "
                                         "third'),\n"
                                         " 'passes_into_box_p90':('passes into "
                                         "box','passes into the box'),\n"
                                         ' '
                                         "'pass_accuracy_pct_benchmark':('pass "
                                         "accuracy','passing accuracy','pass "
                                         "completion','accurate "
                                         "passing','accurate with the "
                                         "ball','accurate on the ball','passes "
                                         "accurately'),\n"
                                         " 'crosses_completed_p90':('completed "
                                         "crosses','crossing','crosses'),\n"
                                         ' '
                                         "'cross_accuracy_pct_benchmark':('cross "
                                         "accuracy','crossing accuracy'),\n"
                                         " 'long_balls_completed_p90':('long "
                                         "balls','long passing','long ball "
                                         "distribution'),\n"
                                         ' '
                                         "'dribbles_completed_p90':('dribbling','dribbles','take "
                                         "ons','ball carrying'),\n"
                                         ' '
                                         "'dribble_success_pct_benchmark':('dribble "
                                         "success','dribbling success'),\n"
                                         " 'tackles_won_p90':('tackles "
                                         "won','tackling','wins "
                                         "tackles','defensive "
                                         "contribution','defensive work'),\n"
                                         ' '
                                         "'interceptions_p90':('interceptions','intercepting','reads "
                                         "passes'),\n"
                                         " 'ball_recoveries_p90':('ball "
                                         "recoveries','recoveries','winning "
                                         "the ball'),\n"
                                         ' '
                                         "'aerial_success_pct_benchmark':('aerial "
                                         "success','aerial win rate','aerial "
                                         "ability','good in the air'),\n"
                                         " 'aerials_won_p90':('aerials "
                                         "won','aerial duels won'),\n"
                                         ' '
                                         "'dispossessed_p90':('dispossessions','dispossessed','loses "
                                         "possession'),\n"
                                         ' '
                                         "'miscontrols_p90':('miscontrols','poor "
                                         "control'),\n"
                                         " 'fouls_committed_p90':('fouls "
                                         "committed','commits "
                                         "fouls','fouls'),\n"
                                         " 'saves_p90':('saves','shot "
                                         "stopping'), "
                                         "'claims_p90':('claims','claiming "
                                         "crosses'),\n"
                                         " 'keeper_sweeper_p90':('sweeper "
                                         "keeper','sweeping'),\n"
                                         ' '
                                         "'errors_leading_to_shot_p90':('errors "
                                         "leading to shots',),\n"
                                         ' '
                                         "'errors_leading_to_goal_p90':('errors "
                                         "leading to goals',)}\n"
                                         "DEFAULT_LOW={'dispossessed_p90','miscontrols_p90','fouls_committed_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90'}\n"
                                         "UNSUPPORTED=('pace','fast','speed','acceleration','sprint','strength','physical','height','tall','left "
                                         "foot','right foot','preferred "
                                         "foot','pressing','press "
                                         "resistant','press resistance','off "
                                         "ball','work "
                                         "rate','leadership','mentality','potential','transfer "
                                         "fee','salary','contract','availability','injury','injuries','market "
                                         "value','weak "
                                         "foot','nationality','homegrown','personality','aggression','stamina','creativity "
                                         "under pressure')\n"
                                         '\n'
                                         '\n'
                                         'def normalize(s):\n'
                                         '    '
                                         's=unicodedata.normalize(\'NFKC\',s).lower().replace(\'’\',"\'")\n'
                                         '    # Expand ordinary subject '
                                         'contractions, not negation or '
                                         'statistical abbreviations.\n'
                                         '    s=re.sub(r"\\bi\'m\\b", \'i '
                                         "am', s)\n"
                                         '    '
                                         's=re.sub(r"\\b(we|you|they)\'re\\b", '
                                         "r'\\1 are', s)\n"
                                         '    s=re.sub(r"\\b(i|we|you|they)\'d '
                                         'like\\b", r\'\\1 would like\', s)\n'
                                         '    '
                                         "s=re.sub(r'(?<!\\w)g\\s*[+/&]\\s*a(?!\\w)', "
                                         "'g+a', s)\n"
                                         "    s=re.sub(r'\\s*\\+\\s*', ' + ', "
                                         's)\n'
                                         "    s=re.sub(r'\\bper90\\b','per "
                                         "90',s)\n"
                                         "    return re.sub(r'\\s+',' "
                                         "',re.sub(r'[-–—/]', ' ',s)).strip()\n"
                                         '\n'
                                         '\n'
                                         '@lru_cache(maxsize=8192)\n'
                                         'def _phrase_pattern(phrase):\n'
                                         '    return '
                                         "re.compile(r'(?<!\\w)'+re.escape(normalize(phrase))+r'(?!\\w)')\n"
                                         '\n'
                                         '\n'
                                         'def _match(s,phrase):\n'
                                         '    return '
                                         '_phrase_pattern(phrase).search(s)\n'
                                         '\n'
                                         '\n'
                                         'def integer(x, lo, hi, label):\n'
                                         '    if type(x) is not int or not '
                                         'lo<=x<=hi:\n'
                                         "        raise ValueError(f'{label} "
                                         'must be an integer from {lo} to '
                                         "{hi}')\n"
                                         '    return x\n'
                                         '\n'
                                         '\n'
                                         'def validate_plan(plan, roles, '
                                         'seasons, leagues, metrics):\n'
                                         '    """Fail closed on '
                                         'malformed/unknown model output. No '
                                         'executable text accepted."""\n'
                                         '    '
                                         "fields={'role','season','leagues','max_age','min_minutes','top_k','features','warnings'}\n"
                                         '    if not isinstance(plan,dict) or '
                                         'set(plan)!=fields: raise '
                                         "ValueError('Unexpected search plan "
                                         "fields')\n"
                                         '    '
                                         "role,season=plan['role'],plan['season']\n"
                                         '    if role is not None and (not '
                                         'isinstance(role,str) or role not in '
                                         "roles): raise ValueError('Unknown "
                                         "recorded role')\n"
                                         '    if season is not None and (not '
                                         'isinstance(season,str) or season not '
                                         'in seasons): raise '
                                         "ValueError('Unknown season')\n"
                                         "    l=plan['leagues']\n"
                                         '    if not isinstance(l,list) or '
                                         'any(not isinstance(c,str) or c not '
                                         'in leagues for c in l) or '
                                         'len(l)!=len(set(l)): raise '
                                         "ValueError('Unknown or repeated "
                                         "competition')\n"
                                         "    age=plan['max_age']\n"
                                         '    if age is not None: '
                                         "integer(age,15,60,'Maximum age')\n"
                                         '    '
                                         "integer(plan['min_minutes'],1,10000,'Minimum "
                                         "minutes'); "
                                         "integer(plan['top_k'],1,100,'Result "
                                         "count')\n"
                                         "    fs=plan['features']; seen=set()\n"
                                         '    if not isinstance(fs,list) or '
                                         "len(fs)>8: raise ValueError('At most "
                                         "eight metrics')\n"
                                         '    for f in fs:\n'
                                         '        if not isinstance(f,dict) or '
                                         "set(f)!={'metric','direction','weight','required_percent'}: "
                                         "raise ValueError('Unexpected metric "
                                         "settings')\n"
                                         "        m=f['metric']; "
                                         "d=f['direction']; w=f['weight']; "
                                         "p=f['required_percent']\n"
                                         '        if not isinstance(m,str) or '
                                         'm not in metrics or m in seen: raise '
                                         "ValueError('Unknown or repeated "
                                         "metric')\n"
                                         '        if d not in '
                                         "('highest','lowest'): raise "
                                         "ValueError('Invalid direction')\n"
                                         '        if isinstance(w,bool) or not '
                                         'isinstance(w,(int,float)) or not '
                                         'math.isfinite(w) or not 1<=w<=10: '
                                         "raise ValueError('Importance must be "
                                         "1–10')\n"
                                         "        integer(p,0,100,'Mandatory "
                                         "top/bottom percent'); seen.add(m)\n"
                                         "    warnings=plan['warnings']\n"
                                         '    if not isinstance(warnings,list) '
                                         'or len(warnings)>15 or any(not '
                                         'isinstance(w,str) or not w.strip() '
                                         'or len(w)>300 for w in warnings): '
                                         "raise ValueError('Invalid "
                                         "interpretation notes')\n"
                                         '    return plan\n'
                                         '\n'
                                         '\n'
                                         '# Additional vocabulary: explicit '
                                         'aliases, not claims of tactical or '
                                         'physical ability.\n'
                                         'ROLE_EXTRA = {\n'
                                         " 'Goalkeeper':('goalie','goal "
                                         "keepers','goalkeepers','sweeper "
                                         "keeper','sweeper keepers','sweeper "
                                         "goalkeeper','sweeper "
                                         "goalkeepers','sweeper "
                                         "goalie','sweeper goalies','ball "
                                         "playing goalkeeper','ball playing "
                                         "keeper'),\n"
                                         " 'Centre-back':('centre "
                                         "backs','center "
                                         "backs','centreback','centerback','central "
                                         "defenders','ball playing "
                                         "defender','ball playing centre "
                                         "back','ball playing center "
                                         "back','stopper centre back'),\n"
                                         " 'Full-back':('full "
                                         "backs','fullbacks','left "
                                         "backs','right backs','inverted "
                                         "fullback','inverted full back'),\n"
                                         " 'Wide defensive role':('wing "
                                         "backs','wingbacks','wide "
                                         "defender','wide defenders'),\n"
                                         " 'Defensive midfielder':('defensive "
                                         "midfielders','holding "
                                         "midfielders','holding mid','anchor "
                                         "midfielder','anchor "
                                         "man','regista','number 6','no 6'),\n"
                                         " 'Central midfielder':('central "
                                         "midfielders','central mid','box to "
                                         "box midfielder','box to box "
                                         "midfielders','number 8','no "
                                         "8','mezzala'),\n"
                                         " 'Attacking midfielder':('attacking "
                                         "midfielders','attacking mid','number "
                                         "10','no 10','trequartista'),\n"
                                         " 'Winger':('wingers','wide "
                                         "forwards','inverted "
                                         "winger','inverted wingers','inside "
                                         "forward','inside forwards','wide "
                                         "attacker'),\n"
                                         " 'Striker':('strikers','centre "
                                         "forwards','center forwards','number "
                                         "9','no 9','false nine','false "
                                         "9','target man','target "
                                         "forward','poacher','pressing "
                                         "forward'),\n"
                                         '}\n'
                                         'EXTRA = {\n'
                                         ' '
                                         "'progressive_passes_p90':('progressive "
                                         "passer','forward progression','line "
                                         "breaking passes','line breaking "
                                         "passing'),\n"
                                         " 'key_passes_p90':('chance "
                                         "creator','chance creators','creative "
                                         "passing','creates "
                                         "opportunities','key passing','chance "
                                         "creating'),\n"
                                         " 'xa_p90':('expected "
                                         "assist','expected assists per 90'),\n"
                                         ' '
                                         "'assists_p90':('assisting','provides "
                                         "assists'),\n"
                                         " 'xg_p90':('expected goal "
                                         "output','expected goals per 90'),\n"
                                         " 'npxg_p90':('non penalty expected "
                                         "goal output','non penalty xg per "
                                         "90'),\n"
                                         " 'goals_p90':('scoring rate','goals "
                                         "per 90','goal output','scoring "
                                         "goals'),\n"
                                         " 'non_penalty_goals_p90':('open play "
                                         "scoring','non penalty scoring'),\n"
                                         " 'npg_minus_npxg_p90':('non penalty "
                                         "goals above expected','non penalty "
                                         'finishing '
                                         "overperformance','finishing above "
                                         "expected'),\n"
                                         " 'assists_minus_xa_p90':('assists "
                                         "above expected',),\n"
                                         " 'goal_assists_p90':('goal "
                                         "contributions','goals and "
                                         "assists','goals plus "
                                         "assists','g+a'),\n"
                                         " 'goals':('total goals','goals "
                                         "total','season goals'), "
                                         "'assists':('total assists','assists "
                                         "total','season assists'),\n"
                                         " 'xg':('total xg','season xg'), "
                                         "'xa':('total xa','season xa'), "
                                         "'goal_assists':('total goal "
                                         "contributions','season goal "
                                         "contributions'),\n"
                                         " 'shots_p90':('shot volume','shoots "
                                         "often','shooting frequency'),\n"
                                         " 'shots_on_target_p90':('on target "
                                         "shots',),\n"
                                         " 'shots_inside_box_p90':('shots in "
                                         "the box','box shots','shots inside "
                                         "the box'),\n"
                                         ' '
                                         "'shot_on_target_pct_benchmark':('shot "
                                         "accuracy','shooting accuracy','on "
                                         "target percentage','on target "
                                         "rate'),\n"
                                         " 'big_chances_p90':('big "
                                         "chances','big scoring chances'),\n"
                                         " 'big_chances_created_p90':('big "
                                         "chances created','creates big "
                                         "chances','clear cut chances "
                                         "created'),\n"
                                         " 'big_chances_missed_p90':('big "
                                         "chances missed','missed big "
                                         "chances'),\n"
                                         " 'passes_p90':('passing "
                                         "involvement','pass volume','high "
                                         "volume passing','pass attempts'),\n"
                                         " 'passes_completed_p90':('completed "
                                         "passes','successful passes'),\n"
                                         " 'touches_p90':('touches','touch "
                                         "volume','involvement on the ball'),\n"
                                         " 'passes_final_third_p90':('final "
                                         "third entries by passing','passing "
                                         "into the final third','passes into "
                                         "the final third'),\n"
                                         " 'passes_into_box_p90':('box entries "
                                         "by passing','penalty area "
                                         "passes','passes into penalty "
                                         "area'),\n"
                                         ' '
                                         "'pass_accuracy_pct_benchmark':('passing "
                                         "precision','passing "
                                         "completion','pass completion "
                                         "rate','pass completion "
                                         "percentage','passing percentage'),\n"
                                         ' '
                                         "'crosses_completed_p90':('successful "
                                         "crosses','cross delivery','accurate "
                                         "crosses'),\n"
                                         ' '
                                         "'cross_accuracy_pct_benchmark':('cross "
                                         "completion','cross success "
                                         "rate','crossing success'),\n"
                                         ' '
                                         "'through_balls_completed_p90':('through "
                                         "balls','through passes','successful "
                                         "through balls'),\n"
                                         ' '
                                         "'through_ball_accuracy_pct_benchmark':('through "
                                         "ball accuracy','through ball "
                                         "completion'),\n"
                                         ' '
                                         "'long_balls_completed_p90':('successful "
                                         "long passes','completed long "
                                         "balls','long pass volume','switches "
                                         "of play'),\n"
                                         ' '
                                         "'long_ball_accuracy_pct_benchmark':('accurate "
                                         "long passing','long passing "
                                         "accuracy','long pass accuracy','long "
                                         "ball accuracy','long ball "
                                         "completion'),\n"
                                         " 'dribbles_p90':('dribble "
                                         "attempts','attempted dribbles','take "
                                         "on attempts'),\n"
                                         ' '
                                         "'dribbles_completed_p90':('successful "
                                         "dribbles','completed "
                                         "dribbles','successful take "
                                         "ons','beats opponents','beats "
                                         "defenders'),\n"
                                         ' '
                                         "'dribble_success_pct_benchmark':('dribble "
                                         "success rate','take on "
                                         "success','dribbling efficiency','one "
                                         "on one dribbling'),\n"
                                         " 'fouls_won_p90':('fouls won','draws "
                                         "fouls','wins fouls'),\n"
                                         " 'dispossessed_p90':('losing the "
                                         "ball','loses the ball','times "
                                         "dispossessed','ball losses from "
                                         "dispossession'),\n"
                                         " 'miscontrols_p90':('bad "
                                         "touches','miscontrol','poor "
                                         "touches'),\n"
                                         " 'tackles_p90':('tackle "
                                         "volume','tackles attempted','tackle "
                                         "attempts'),\n"
                                         " 'tackles_won_p90':('successful "
                                         "tackles','won tackles','tackles "
                                         "successfully'),\n"
                                         ' '
                                         "'tackle_success_pct_benchmark':('tackle "
                                         "success','tackling success','tackle "
                                         "win rate','tackle efficiency'),\n"
                                         " 'interceptions_p90':('intercepts "
                                         "passes','pass interceptions'),\n"
                                         ' '
                                         "'clearances_p90':('clearances','clears "
                                         "the ball'),\n"
                                         " 'shot_blocks_p90':('shot "
                                         "blocks','blocks shots','blocked "
                                         "shots defensively'),\n"
                                         " 'pass_blocks_p90':('pass "
                                         "blocks','blocks passes'),\n"
                                         " 'ball_recoveries_p90':('recovers "
                                         "the ball','ball recovery','recovers "
                                         "possession','regains "
                                         "possession','regains'),\n"
                                         " 'aerials_p90':('aerial "
                                         "duels','aerial duel volume','aerial "
                                         "challenges'),\n"
                                         " 'aerials_won_p90':('wins aerial "
                                         "duels','won aerial "
                                         "challenges','aerial wins'),\n"
                                         ' '
                                         "'aerial_success_pct_benchmark':('aerial "
                                         "dominance','aerial duel "
                                         "success','aerial duel win "
                                         "rate','dominant in the "
                                         "air','aerially dominant','aerial win "
                                         "percentage'),\n"
                                         " 'dribbled_past_p90':('dribbled "
                                         "past','beaten by dribbles','beaten "
                                         "one on one'),\n"
                                         " 'fouls_committed_p90':('foul "
                                         "count','foul rate','concedes "
                                         "fouls'),\n"
                                         " 'yellow_cards_p90':('yellow "
                                         "cards','bookings','cautions'),\n"
                                         " 'red_cards_p90':('red cards','send "
                                         "offs','dismissals'),\n"
                                         " 'errors_leading_to_shot_p90':('shot "
                                         "leading errors','mistakes leading to "
                                         "shots'),\n"
                                         " 'errors_leading_to_goal_p90':('goal "
                                         "leading errors','mistakes leading to "
                                         "goals'),\n"
                                         " 'saves_p90':('save volume','makes "
                                         "saves','shot saves'),\n"
                                         " 'claims_p90':('cross claims','high "
                                         "claims','claims crosses'),\n"
                                         " 'claims_failed_p90':('failed "
                                         "claims','missed claims'),\n"
                                         " 'punches_p90':('punches','punching "
                                         "crosses'),\n"
                                         " 'keeper_sweeper_p90':('sweeper "
                                         "actions','sweeping "
                                         "actions','sweeping keeper'),\n"
                                         ' '
                                         "'smothers_p90':('smothers','smothering'),\n"
                                         " 'keeper_pickups_p90':('keeper "
                                         "pickups','goalkeeper pickups'),\n"
                                         " 'goal_kicks_p90':('goal kicks',), "
                                         "'keeper_throws_p90':('keeper "
                                         "throws','goalkeeper throws'),\n"
                                         '}\n'
                                         '# Multi-metric suggestions have '
                                         'equal weight unless explicitly '
                                         'emphasized.\n'
                                         'GROUPS = {\n'
                                         " 'ball playing "
                                         "defender':('progressive_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'ball playing centre "
                                         "back':('progressive_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'ball playing center "
                                         "back':('progressive_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'ball "
                                         "playing':('progressive_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'clinical "
                                         "striker':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),\n"
                                         " 'clinical "
                                         "finisher':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),\n"
                                         " 'clinical "
                                         "finishing':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),\n"
                                         " 'creative "
                                         "midfielder':('key_passes_p90','xa_p90','big_chances_created_p90'),\n"
                                         " 'creative "
                                         "playmaker':('key_passes_p90','xa_p90','big_chances_created_p90'),\n"
                                         " 'deep lying "
                                         "playmaker':('progressive_passes_p90','key_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         ' '
                                         "'regista':('progressive_passes_p90','pass_accuracy_pct_benchmark','long_balls_completed_p90'),\n"
                                         " 'box to "
                                         "box':('progressive_passes_p90','ball_recoveries_p90','tackles_won_p90'),\n"
                                         " 'ball "
                                         "winner':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'ball "
                                         "winning':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defensive "
                                         "contribution':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defensive "
                                         "work':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'can "
                                         "defend':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'good "
                                         "defensively':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defensively "
                                         "strong':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defends "
                                         "well':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'good "
                                         "defender':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defensive "
                                         "ability':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'defensive "
                                         "output':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),\n"
                                         " 'link up "
                                         "play':('key_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'link up "
                                         "passing':('key_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'one on one "
                                         "winger':('dribbles_completed_p90','dribble_success_pct_benchmark'),\n"
                                         " 'inverted "
                                         "winger':('dribbles_completed_p90','shots_inside_box_p90'),\n"
                                         " 'inside "
                                         "forward':('dribbles_completed_p90','shots_inside_box_p90'),\n"
                                         " 'target "
                                         "man':('aerials_won_p90','aerial_success_pct_benchmark'),\n"
                                         " 'target "
                                         "forward':('aerials_won_p90','aerial_success_pct_benchmark'),\n"
                                         ' '
                                         "'poacher':('non_penalty_goals_p90','shots_inside_box_p90','npxg_p90'),\n"
                                         " 'false "
                                         "nine':('key_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'false "
                                         "9':('key_passes_p90','pass_accuracy_pct_benchmark'),\n"
                                         " 'low risk "
                                         "defender':('errors_leading_to_shot_p90','errors_leading_to_goal_p90','dispossessed_p90'),\n"
                                         " 'ball "
                                         "retention':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'keeps "
                                         "possession':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'retains "
                                         "possession':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'retains the "
                                         "ball':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'keeps the "
                                         "ball':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'ball "
                                         "security':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'possession "
                                         "retention':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),\n"
                                         " 'protects the "
                                         "ball':('dispossessed_p90','miscontrols_p90'),\n"
                                         " 'ball "
                                         "control':('miscontrols_p90','dispossessed_p90'),\n"
                                         " 'ball "
                                         "losses':('dispossessed_p90','miscontrols_p90'),\n"
                                         ' '
                                         "'turnovers':('dispossessed_p90','miscontrols_p90'),\n"
                                         ' '
                                         "'errors':('errors_leading_to_shot_p90','errors_leading_to_goal_p90'),\n"
                                         ' '
                                         "'mistakes':('errors_leading_to_shot_p90','errors_leading_to_goal_p90'),\n"
                                         " 'secure in "
                                         "possession':('dispossessed_p90','miscontrols_p90'),\n"
                                         " 'avoids losing "
                                         "possession':('dispossessed_p90','miscontrols_p90'),\n"
                                         " 'rarely loses the "
                                         "ball':('dispossessed_p90','miscontrols_p90'),\n"
                                         ' '
                                         "'disciplined':('fouls_committed_p90','yellow_cards_p90','red_cards_p90'),\n"
                                         " 'sweeper "
                                         "keeper':('keeper_sweeper_p90','long_ball_accuracy_pct_benchmark'),\n"
                                         " 'distribution from "
                                         "goal':('long_ball_accuracy_pct_benchmark','pass_accuracy_pct_benchmark'),\n"
                                         '}\n'
                                         '# Broader natural-language attribute '
                                         'families reuse existing proxy '
                                         'semantics.\n'
                                         '# Keep established mappings '
                                         'authoritative if an alias already '
                                         'exists.\n'
                                         'for _phrase, _metrics in '
                                         'attribute_concepts().items():\n'
                                         '    GROUPS.setdefault(_phrase, '
                                         '_metrics)\n'
                                         '# Adverse named concepts use literal '
                                         'high/low meaning relative to '
                                         'losses,\n'
                                         '# not quality of retention. '
                                         'Unqualified recruitment still favors '
                                         'fewer.\n'
                                         "ADVERSE_CONCEPTS={'ball "
                                         "losses','turnovers','errors','mistakes'}\n"
                                         "DEFAULT_LOW.update(('big_chances_missed_p90','dribbled_past_p90','yellow_cards_p90','red_cards_p90','claims_failed_p90'))\n"
                                         'UNSUPPORTED += '
                                         "('quick','explosive','agile','agility','athletic','athleticism','physicality','short','strong "
                                         "in the tackle','composure','decision "
                                         "making','decision "
                                         "maker','vision','intelligence','positioning','anticipation','teamwork','experience','experienced','veteran','injury "
                                         "prone','injury free','free "
                                         "agent','free "
                                         "agents','wages','budget','cheap','affordable','release "
                                         "clause','contract expiry','current "
                                         "form','recent form','last five "
                                         "games','last 5 games','last "
                                         "season','this season','pressing "
                                         "forward','high press','counter "
                                         "pressing','press "
                                         "resistance','tracking "
                                         "back','defensive "
                                         "positioning','inverted "
                                         "fullback','inverted full "
                                         "back','weaknesses','home "
                                         "grown','homegrown','national','international "
                                         "caps','save percentage','save "
                                         "rate','clean sheets','goals "
                                         "prevented','post shot "
                                         "xg','psxg','minutes per goal','at "
                                         "home','away games','per "
                                         "match','minimum age','at least "
                                         "aged','older than','age between')\n"
                                         "LEAGUE_ALIASES = {'premier "
                                         "league':('epl','english premier "
                                         "league','english top flight'), "
                                         "'serie a':('italian serie "
                                         "a','italian top flight'), 'la "
                                         "liga':('laliga','spanish la "
                                         "liga','primera division'), "
                                         "'bundesliga':('german "
                                         "bundesliga','german top flight'), "
                                         "'ligue 1':('french ligue 1','ligue "
                                         "one','french top flight'), "
                                         "'eredivisie':('dutch eredivisie',), "
                                         "'primeira liga':('liga "
                                         "portugal','portuguese league'), "
                                         "'championship':('efl "
                                         "championship','english "
                                         "championship')}\n"
                                         '\n'
                                         '\n'
                                         '# Distinguish successful-event '
                                         'volume from success fractions. '
                                         'Generate surface\n'
                                         '# forms from small, explicit '
                                         'football noun/verb families instead '
                                         'of fuzzy matching\n'
                                         '# a short phrase to whichever metric '
                                         'happens to have a similar spelling.\n'
                                         'SPOKEN_ALIASES = {\n'
                                         "    'interceptions_p90': "
                                         "('interception', 'intercepts the "
                                         "ball', 'intercept passes', "
                                         "'intercept the ball', 'interception "
                                         "rate'),\n"
                                         "    'aerials_won_p90': ('headers "
                                         "won', 'header won', 'wins headers', "
                                         "'win headers', 'winning headers', "
                                         "'won headers', 'headed duels won', "
                                         "'headers won per 90', 'aerial "
                                         "battles won', 'wins a lot of "
                                         "headers'),\n"
                                         "    'aerials_p90': ('aerial "
                                         "contests', 'aerial battles', 'aerial "
                                         "duels contested'),\n"
                                         "    'tackles_won_p90': ('wins "
                                         "tackles', 'winning tackles', 'tackle "
                                         "won', 'won tackle'),\n"
                                         "    'tackles_p90': ('tackle', "
                                         "'tackling volume'),\n"
                                         "    'clearances_p90': ('clearance', "
                                         "'clears danger'),\n"
                                         "    'ball_recoveries_p90': "
                                         "('recovering possession', 'winning "
                                         "possession back', 'wins possession "
                                         "back', 'wins the ball back'),\n"
                                         "    'key_passes_p90': ('key pass', "
                                         "'creates scoring chances', 'sets up "
                                         "chances', 'sets up teammates'),\n"
                                         "    'progressive_passes_p90': "
                                         "('progressive pass', 'progresses "
                                         "possession', 'moves the ball "
                                         "forward', 'passes the ball forward "
                                         "progressively'),\n"
                                         "    'passes_into_box_p90': ('passes "
                                         "into the penalty area', 'passing "
                                         "into the box'),\n"
                                         "    'dribbles_completed_p90': "
                                         "('beats a man', 'beats his man', "
                                         "'beating defenders', 'completed take "
                                         "ons'),\n"
                                         "    'non_penalty_goals_p90': ('non "
                                         "penalty goal',),\n"
                                         "    'goals_p90': ('goal scoring "
                                         "output', 'finds the net'),\n"
                                         "    'errors_leading_to_goal_p90': "
                                         "('errors leading to a goal', "
                                         "'mistakes leading to a goal', 'error "
                                         "leading to goal'),\n"
                                         "    'errors_leading_to_shot_p90': "
                                         "('errors leading to a shot', 'error "
                                         "leading to shot'),\n"
                                         "    'pass_accuracy_pct_benchmark': "
                                         "('keeps passes accurate', 'completes "
                                         "most passes', 'completes most of his "
                                         "passes', 'completes most of their "
                                         "passes'),\n"
                                         "    'aerial_success_pct_benchmark': "
                                         "('wins most headers', 'wins most of "
                                         "his headers', 'wins most of their "
                                         "headers', 'wins most aerial duels', "
                                         "'wins most of his aerial duels', "
                                         "'wins most of their aerial duels', "
                                         "'wins a high percentage of headers', "
                                         "'wins a high percentage of his "
                                         "headers', 'wins a high percentage of "
                                         "their headers', 'wins a high "
                                         "percentage of aerial duels', 'wins a "
                                         'high percentage of his aerial '
                                         "duels', 'wins a high percentage of "
                                         "their aerial duels'),\n"
                                         "    'tackle_success_pct_benchmark': "
                                         "('wins most tackles', 'wins most of "
                                         "his tackles', 'wins most of their "
                                         "tackles'),\n"
                                         "    'dribble_success_pct_benchmark': "
                                         "('completes most dribbles', "
                                         "'completes most of his dribbles', "
                                         "'completes most of their "
                                         "dribbles'),\n"
                                         '}\n'
                                         '# Nouns, outcome terms and '
                                         'success-specific wording; rate alone '
                                         'is deliberately\n'
                                         '# not accepted for volumes where it '
                                         'could mean events per 90.\n'
                                         'RATE_FAMILIES = {\n'
                                         "    'aerial_success_pct_benchmark': "
                                         "(('header','headers','heading "
                                         "duel','heading duels','headed "
                                         "duel','headed "
                                         "duels','aerial','aerials','aerial "
                                         "duel','aerial duels','aerial "
                                         "challenge','aerial "
                                         "challenges','aerial battle','aerial "
                                         "battles'), "
                                         "('win','won','winning','success','successful'), "
                                         "('won','winning','successful')),\n"
                                         "    'tackle_success_pct_benchmark': "
                                         "(('tackle','tackles','tackling'), "
                                         "('win','won','winning','success','successful'), "
                                         "('won','successful')),\n"
                                         "    'dribble_success_pct_benchmark': "
                                         "(('dribble','dribbles','dribbling','take "
                                         "on','take ons'), "
                                         "('completion','completed','success','successful','win','won'), "
                                         "('completed','successful','won')),\n"
                                         "    'pass_accuracy_pct_benchmark': "
                                         "(('pass','passes','passing'), "
                                         "('completion','completed','success','successful','accuracy'), "
                                         "('completed','successful')),\n"
                                         "    'cross_accuracy_pct_benchmark': "
                                         "(('cross','crosses','crossing'), "
                                         "('completion','completed','success','successful','accuracy'), "
                                         "('completed','successful')),\n"
                                         '    '
                                         "'long_ball_accuracy_pct_benchmark': "
                                         "(('long pass','long passes','long "
                                         "passing','long ball','long balls'), "
                                         "('completion','completed','success','successful','accuracy'), "
                                         "('completed','successful')),\n"
                                         '    '
                                         "'through_ball_accuracy_pct_benchmark': "
                                         "(('through pass','through "
                                         "passes','through ball','through "
                                         "balls'), "
                                         "('completion','completed','success','successful','accuracy'), "
                                         "('completed','successful')),\n"
                                         "    'shot_on_target_pct_benchmark': "
                                         "(('shot','shots'), ('on target',), "
                                         "('on target',)),\n"
                                         '}\n'
                                         '\n'
                                         '\n'
                                         'def _rate_aliases():\n'
                                         '    # Every generated phrase has a '
                                         'metric-specific noun AND an outcome. '
                                         'A plain\n'
                                         "    # 'headers won' remains a "
                                         "volume; 'headers won %' becomes a "
                                         'ratio.\n'
                                         '    out=[]\n'
                                         '    for '
                                         'metric,(nouns,outcomes,qualifiers) '
                                         'in RATE_FAMILIES.items():\n'
                                         '        for noun in nouns:\n'
                                         '            for result in outcomes:\n'
                                         '                for unit in '
                                         "('rate','percentage','percent','%','ratio'):\n"
                                         '                    '
                                         "out.append((f'{noun} {result} "
                                         "{unit}',(metric,)))\n"
                                         '                    '
                                         "out.append((f'{result} {noun} "
                                         "{unit}',(metric,)))\n"
                                         '                    # Natural '
                                         'inverted phrasing, e.g. win rate in '
                                         'aerial duels.\n'
                                         '                    for prep in '
                                         "('in','on','for'):\n"
                                         '                        '
                                         "out.append((f'{result} {unit} {prep} "
                                         "{noun}',(metric,)))\n"
                                         '            for result in '
                                         'qualifiers:\n'
                                         '                for unit in '
                                         "('percentage','percent','proportion','%'):\n"
                                         '                    '
                                         "out.append((f'{unit} of {noun} "
                                         "{result}',(metric,)))\n"
                                         '                    '
                                         "out.append((f'{unit} of {result} "
                                         "{noun}',(metric,)))\n"
                                         '    # Compositional spoken success '
                                         'forms: explicitly require a success '
                                         'or\n'
                                         '    # proportion cue; a bare plural '
                                         'event is never promoted to a ratio.\n'
                                         '    for metric,nouns,verbs in (\n'
                                         '        '
                                         "('aerial_success_pct_benchmark',('headers','aerial "
                                         "duels','aerial "
                                         "challenges'),('wins','winning','win')),\n"
                                         '        '
                                         "('tackle_success_pct_benchmark',('tackles',),('wins','winning','win','completes')),\n"
                                         '        '
                                         "('dribble_success_pct_benchmark',('dribbles','take "
                                         "ons'),('completes','completing','wins','winning')),\n"
                                         '        '
                                         "('pass_accuracy_pct_benchmark',('passes',),('completes','completing','complete')),\n"
                                         '        '
                                         "('cross_accuracy_pct_benchmark',('crosses',),('completes','completing','complete')),\n"
                                         '        '
                                         "('long_ball_accuracy_pct_benchmark',('long "
                                         "balls','long "
                                         "passes'),('completes','completing','complete')),\n"
                                         '        '
                                         "('through_ball_accuracy_pct_benchmark',('through "
                                         "balls','through "
                                         "passes'),('completes','completing','complete')),\n"
                                         '    ):\n'
                                         '        for noun in nouns:\n'
                                         '            for verb in verbs:\n'
                                         '                for portion in '
                                         "('most','most of','a high percentage "
                                         "of','a high proportion of','the "
                                         "majority of'):\n"
                                         '                    for owner in '
                                         "('','his ','her ','their '):\n"
                                         '                        '
                                         "out.append((f'{verb} {portion} "
                                         "{owner}{noun}',(metric,)))\n"
                                         '    return '
                                         'tuple(dict.fromkeys(out))\n'
                                         '\n'
                                         '\n'
                                         'RATE_ALIASES=_rate_aliases()\n'
                                         '# Do not accidentally interpret an '
                                         'unsupported specialised metric as '
                                         'its broad\n'
                                         '# parent (e.g. headed goals as all '
                                         'goals, save rate as save volume).\n'
                                         'UNSUPPORTED_METRIC_PHRASES=(\n'
                                         "    'header goals','headed "
                                         "goals','goals from headers','headers "
                                         "on target','headed shots','header "
                                         "accuracy','heading "
                                         "accuracy','heading goals',\n"
                                         "    'save percentage','save "
                                         "rate','save success rate','save "
                                         "ratio','interception "
                                         "percentage','interceptions "
                                         "percentage','interception success "
                                         "rate','interceptions success rate',\n"
                                         "    'pressing success rate','pass "
                                         "speed','passing speed','goals "
                                         "prevented','post shot xg','post shot "
                                         "expected goals',\n"
                                         ')\n'
                                         '\n'
                                         '\n'
                                         'def _unparsed_fragments(q, hits, '
                                         'role_hits, league_hits):\n'
                                         '    """Conservative coverage aid, '
                                         'not full grammar or proof of '
                                         'understanding.\n'
                                         '\n'
                                         '    Mask recognized spans and common '
                                         'search syntax; surface remaining '
                                         'meaningful\n'
                                         '    words together in one compact '
                                         'note. Keep unknown attributes '
                                         'visible even\n'
                                         '    when another clause has '
                                         'successfully produced a metric.\n'
                                         '    """\n'
                                         '    chars=list(q)\n'
                                         '    for a,b,*_ in '
                                         '[*hits,*role_hits,*league_hits]:\n'
                                         "        chars[a:b]=' '*(b-a)\n"
                                         "    rest=''.join(chars)\n"
                                         "    syntax=(r'\\b(?:latest recorded "
                                         'season|latest available season|all '
                                         'leagues|all competitions|any '
                                         'league|any competition|no league '
                                         'restriction|no age limit|any '
                                         'age|minimum minutes|maximum '
                                         'minutes|result count|maximum '
                                         'age|minimum age|age limit|years? '
                                         'old|positional minutes|per 90|per '
                                         'ninety|at least|at most|younger '
                                         'than|older than|more than|less '
                                         'than|or younger|or under|and '
                                         'under|and younger|focus on|looking '
                                         'for|give me|find me|i am|i want|we '
                                         'need|would like|who can|who has|who '
                                         'is|who are|he can|she can|they '
                                         'can|known ended careers|season '
                                         "start|top flight)\\b')\n"
                                         "    rest=re.sub(syntax,' ',rest)\n"
                                         '    '
                                         "rest=re.sub(r'(?<!\\w)(?:u\\s*)?\\d[\\d,]*(?:\\.\\d+)?(?:\\s*%)?(?!\\w)',' "
                                         "',rest)\n"
                                         "    fillers=set('a an the of in on "
                                         'to for from with and or but plus as '
                                         'also well at is are be being been '
                                         'have has had can could should would '
                                         'who which that this those these i we '
                                         'you he she they his her their my our '
                                         'me us it player players candidate '
                                         'candidates target targets looking '
                                         'look search find show return give '
                                         'want need prefer please good great '
                                         'better best high higher highest low '
                                         'lower lowest few fewer most least '
                                         'strong poor weak bad limited '
                                         'excellent elite exceptional solid '
                                         'decent respectable effective very '
                                         'really quite especially only young '
                                         'wonderkid wonderkids youth prospect '
                                         'prospects under over below above max '
                                         'min minimum maximum age aged season '
                                         'seasons year years yo minutes mins '
                                         'played play playing recorded latest '
                                         'available top bottom percentage '
                                         'percent weight importance priority '
                                         'prioritise prioritize prioritising '
                                         'prioritizing emphasise emphasize '
                                         'remove drop ignore forget exclude '
                                         'include add switch change increase '
                                         'decrease reduce relax clear no not '
                                         'without avoid more less important '
                                         'different settings set limit '
                                         'requirement requirements filter '
                                         'filters restriction restrictions all '
                                         'any both match matches per ninety '
                                         "rate'.split())\n"
                                         '    pieces=[]\n'
                                         '    for clause in '
                                         "re.split(r'[,;.!?]|\\b(?:and|but|with|plus)\\b',rest):\n"
                                         '        '
                                         'words=re.findall(r"[a-z]+(?:\'[a-z]+)?",clause)\n'
                                         '        remaining=[w for w in words '
                                         'if w not in fillers]\n'
                                         '        if remaining: '
                                         "pieces.append(' '.join(remaining))\n"
                                         '    return '
                                         'list(dict.fromkeys(pieces))[:6]\n'
                                         '\n'
                                         '\n'
                                         '@lru_cache(maxsize=24)\n'
                                         'def _phrase_index(vocabulary):\n'
                                         '    """Index normalized phrases by '
                                         'their first token, preserving '
                                         'precedence."""\n'
                                         '    index={}; seen=set()\n'
                                         '    for phrase,value in vocabulary:\n'
                                         '        norm=normalize(phrase)\n'
                                         '        if not norm or norm in seen: '
                                         'continue\n'
                                         '        '
                                         "first=re.match(r'\\w+|[^\\w\\s]',norm)\n"
                                         '        if first is None: continue\n'
                                         '        seen.add(norm)\n'
                                         '        '
                                         'index.setdefault(first.group(),[]).append((norm,phrase,value))\n'
                                         '    return index\n'
                                         '\n'
                                         '\n'
                                         'def _all_hits(q, vocabulary):\n'
                                         '    hits=[]; '
                                         'index=_phrase_index(tuple(vocabulary))\n'
                                         '    # Visit only plausible starting '
                                         'tokens, instead of scanning the '
                                         'whole\n'
                                         '    # query separately with '
                                         'thousands of regex objects. Enforce '
                                         'the same\n'
                                         '    # word boundaries and exact '
                                         'normalized text as the original '
                                         'matcher.\n'
                                         '    for token in '
                                         "re.finditer(r'\\w+|[^\\w\\s]',q):\n"
                                         '        start=token.start()\n'
                                         '        if start and '
                                         "re.match(r'\\w',q[start-1]): "
                                         'continue\n'
                                         '        for norm,phrase,value in '
                                         'index.get(token.group(),()):\n'
                                         '            end=start+len(norm)\n'
                                         '            if '
                                         'q.startswith(norm,start) and '
                                         '(end==len(q) or not '
                                         "re.match(r'\\w',q[end])):\n"
                                         '                '
                                         'hits.append((start,end,phrase,value))\n'
                                         '    accepted=[]\n'
                                         '    for hit in '
                                         'sorted(hits,key=lambda '
                                         'h:(-(h[1]-h[0]),h[0])):\n'
                                         '        if not any(hit[0]<b and '
                                         'a<hit[1] for a,b,_,_ in accepted): '
                                         'accepted.append(hit)\n'
                                         '    return '
                                         'sorted(accepted,key=lambda h:h[0])\n'
                                         '\n'
                                         '\n'
                                         'def _warn(warnings, message):\n'
                                         '    if message not in warnings: '
                                         'warnings.append(message[:300])\n'
                                         '\n'
                                         '\n'
                                         '@lru_cache(maxsize=12)\n'
                                         'def '
                                         '_language_vocabulary(metric_labels):\n'
                                         '    vocabulary=[(a,r) for r in ROLES '
                                         'for a in '
                                         'ROLE_ALIASES[r]+ROLE_EXTRA[r]]\n'
                                         '    mv=[(a,(m,)) for m,aliases in '
                                         'ALIASES.items() for a in '
                                         'aliases]+[(a,(m,)) for m,aliases in '
                                         'EXTRA.items() for a in aliases]\n'
                                         '    mv=[(a,(m,)) for a,(m,) in mv if '
                                         'normalize(a) not in '
                                         'GROUPS]+list(GROUPS.items())\n'
                                         '    mv.extend((a,(m,)) for m,aliases '
                                         'in SPOKEN_ALIASES.items() for a in '
                                         'aliases)\n'
                                         '    mv.extend(RATE_ALIASES)\n'
                                         '    # Registry vocabulary takes '
                                         'priority over legacy aliases of '
                                         'identical text;\n'
                                         '    # preserve deliberately defined '
                                         'multi-metric archetypes and longer '
                                         'matching.\n'
                                         '    groups_normalized={normalize(a) '
                                         'for a in GROUPS}\n'
                                         '    new=[(a,ms) for a,ms in '
                                         'REGISTRY_ALIASES if normalize(a) not '
                                         'in groups_normalized]\n'
                                         '    mv=new+mv\n'
                                         '    # Include every available '
                                         "metric's readable label, except "
                                         'unsuffixed season totals\n'
                                         '    # which could collide with '
                                         "per-90 aliases. Explicit 'total' is "
                                         'always required.\n'
                                         '    if metric_labels:\n'
                                         '        for m,label in '
                                         'metric_labels:\n'
                                         '            if isinstance(label,str) '
                                         'and len(label)>2 and m not in '
                                         "('goals','assists','xg','xa','goal_assists'):\n"
                                         '                '
                                         'mv.append((label,(m,)))\n'
                                         '    words={normalize(a) for a,_ in '
                                         'vocabulary+mv if '
                                         'len(normalize(a))>=7 and '
                                         'normalize(a).isalpha()}\n'
                                         '    # Restrict corrections to one '
                                         'edit, unique match; never modify '
                                         'numbers or known words.\n'
                                         '    known={w for a,_ in '
                                         'vocabulary+mv for w in '
                                         'normalize(a).split()}\n'
                                         '    return tuple(vocabulary), '
                                         'tuple(mv), tuple(sorted(words)), '
                                         'frozenset(known)\n'
                                         '\n'
                                         '\n'
                                         'def offline_plan(query, roles, '
                                         'seasons, league_labels, metrics, *, '
                                         'previous=None):\n'
                                         '    """Local deterministic English '
                                         'interpreter. Only explicit follow-up '
                                         'changes replace settings."""\n'
                                         '    if not isinstance(query,str) or '
                                         'not 1<=len(query.strip())<=2000:\n'
                                         "        raise ValueError('Query must "
                                         "contain 1–2000 characters')\n"
                                         '    q=normalize(query); warnings=[]\n'
                                         '    if previous is not None:\n'
                                         '        '
                                         'plan=deepcopy(validate_plan(previous,roles,seasons,league_labels,metrics))\n'
                                         "        plan['warnings']=[]\n"
                                         '    else:\n'
                                         '        '
                                         'plan=dict(role=None,season=None,leagues=[],max_age=None,min_minutes=900,top_k=20,features=[],warnings=[])\n'
                                         '    def note(msg): '
                                         '_warn(warnings,msg)\n'
                                         '    # Modest typo tolerance: unique '
                                         'close spelling of a long single-word '
                                         'alias only.\n'
                                         '    labels=tuple(metrics.items()) if '
                                         "hasattr(metrics,'items') else ()\n"
                                         '    # Only actual text labels are '
                                         'relevant (callers may pass metric '
                                         'metadata).\n'
                                         '    '
                                         'vocabulary,mv,words,known=_language_vocabulary(tuple((m,label) '
                                         'for m,label in labels if '
                                         'isinstance(label,str)))\n'
                                         '    def fix(m):\n'
                                         '        word=m.group()\n'
                                         '        if word in known or word in '
                                         "{'looking','searching','something','anything','someone','somebody','football','recruitment','recruiting','finding','wanting','interesting','excellent','exceptional','preferably','preferred','available','availability','including','excluding','position','positions','requirements','minimum','maximum','defensive','attacking','creative','player','players','stronger','weaker','percentage','percentile','contribution','contributions','involvement','involvements'}: "
                                         'return word\n'
                                         '        '
                                         'candidates=get_close_matches(word,words,n=3,cutoff=.83)\n'
                                         '        def one_edit(a,b):\n'
                                         '            if len(a)==len(b): '
                                         'return sum(x!=y for x,y in '
                                         'zip(a,b))==1 or '
                                         'any(a[:i]+a[i+1]+a[i]+a[i+2:]==b for '
                                         'i in range(len(a)-1))\n'
                                         '            if '
                                         'abs(len(a)-len(b))!=1: return False\n'
                                         '            '
                                         'x,y=sorted((a,b),key=len); return '
                                         'any(y[:i]+y[i+1:]==x for i in '
                                         'range(len(y)))\n'
                                         '        matches=[c for c in '
                                         'candidates if one_edit(word,c)]\n'
                                         '        if word not in known and '
                                         'len(matches)==1:\n'
                                         "            note(f'Possible spelling "
                                         'correction: {word} → {matches[0]}. '
                                         "Verify the interpretation.'); return "
                                         'matches[0]\n'
                                         '        return word\n'
                                         '    '
                                         "q=re.sub(r'\\b[a-z]{7,}\\b',fix,q)\n"
                                         '    q, '
                                         'coordination_notes=expand_coordination(q)\n'
                                         '    for msg in coordination_notes: '
                                         'note(msg)\n'
                                         '    rh=[h for h in '
                                         '_all_hits(q,vocabulary) if not '
                                         "(h[2]=='am' and "
                                         "re.search(r'\\bi\\s*$',q[:h[0]]))]\n"
                                         '    rejected_roles=[h for h in rh if '
                                         "re.search(r'\\b(?:not|no|without|avoid|exclude|rather "
                                         'than|instead '
                                         "of)\\s+(?:(?:a|an|the)\\s+)?$',q[max(0,h[0]-55):h[0]])]\n"
                                         '    if rejected_roles:\n'
                                         "        note('Negated recorded "
                                         'position mentioned; confirm the '
                                         'intended position. No excluded role '
                                         "was selected.')\n"
                                         '        rh=[h for h in rh if h not '
                                         'in rejected_roles]\n'
                                         '    proposals=contextual_roles(q)\n'
                                         '    # A noun within a contextual '
                                         "predicate (e.g. 'striker' in 'behind "
                                         'the\n'
                                         "    # striker') is not itself the "
                                         'requested role. Never mask an '
                                         'explicit role\n'
                                         '    # outside that predicate. The '
                                         "noun in an explicit 'central "
                                         "midfielder'\n"
                                         '    # remains authoritative even '
                                         'when the player is described as '
                                         'sitting deep.\n'
                                         '    predicate_spans=[span for '
                                         '_,spans in proposals if len(spans)>1 '
                                         'for span in spans[1:]]\n'
                                         '    rh=[h for h in rh if not '
                                         'any(a<=h[0] and h[1]<=b for a,b,_,_ '
                                         'in predicate_spans)]\n'
                                         '    found=list(dict.fromkeys(r for '
                                         '_,_,_,r in rh))\n'
                                         '    inferred=list(dict.fromkeys(r '
                                         'for r,_ in proposals))\n'
                                         '    if found:\n'
                                         "        plan['role']=found[0] if "
                                         'len(found)==1 and found[0] in roles '
                                         'else None\n'
                                         "        if plan['role'] is None: "
                                         "note('Multiple or unavailable "
                                         'recorded roles mentioned; choose one '
                                         "manually.')\n"
                                         "        elif any(r!=plan['role'] for "
                                         'r in inferred):\n'
                                         '            '
                                         "independent=any(r!=plan['role'] and "
                                         'not any(a<h[1] and h[0]<b for h in '
                                         "rh if h[3]==plan['role']) for "
                                         'r,spans in proposals for a,b,_,_ in '
                                         'spans[:1])\n'
                                         '            if independent:\n'
                                         "                plan['role']=None\n"
                                         "                note('Explicit and "
                                         'contextual descriptions refer to '
                                         'different roles; choose a recorded '
                                         "role manually.')\n"
                                         '            else:\n'
                                         "                note('Tactical "
                                         "description suggests '+', "
                                         "'.join(inferred)+', but the explicit "
                                         'recorded role is retained. Review '
                                         'the intended role; positioning is '
                                         "not directly measured.')\n"
                                         '        elif inferred: '
                                         "note('Contextual role description "
                                         'matches the selected role; actual '
                                         'tactical positioning is not directly '
                                         "measured.')\n"
                                         '    elif inferred:\n'
                                         "        plan['role']=inferred[0] if "
                                         'len(inferred)==1 and inferred[0] in '
                                         'roles else None\n'
                                         "        if plan['role'] is None: "
                                         "note('Conflicting or unavailable "
                                         'contextual role suggestions; choose '
                                         "a recorded role manually.')\n"
                                         "        else: note(f'Contextual role "
                                         'suggestion: {plan["role"]}. The '
                                         'requested tactical positioning is '
                                         'not directly measured; confirm this '
                                         "recorded-role proxy.')\n"
                                         '    elif previous is None:\n'
                                         '        # Broad defender requests '
                                         'are common in scouting '
                                         'conversations. Suggest\n'
                                         '        # centre-back only for a '
                                         'leading target noun, not a defender '
                                         'mentioned\n'
                                         '        # inside a tactical '
                                         'predicate or a negated/alternative '
                                         'request.\n'
                                         '        generic = '
                                         're.match(r"^(?:(?:i am looking for|i '
                                         'need|i want|we need|we want|looking '
                                         'for|searching for|find me|find|give '
                                         'me|show me|need|want)\\s+)?(?:a |an '
                                         '|the )?(?P<role>defenders?)\\b", q)\n'
                                         '        if (generic and '
                                         "'Centre-back' in roles and not "
                                         'rejected_roles\n'
                                         '                and not '
                                         "re.search(r'\\b(?:or|either|rather "
                                         "than|instead of)\\b', q)):\n"
                                         '            '
                                         "plan['role']='Centre-back'\n"
                                         '            '
                                         "rh.append((generic.start('role'),generic.end('role'),generic['role'],'Centre-back'))\n"
                                         "            note('Assumed "
                                         'Centre-back for “defender”; change '
                                         'the position if you mean a full-back '
                                         "or wing-back.')\n"
                                         "        else: note('Choose exactly "
                                         'one recorded position; no unique '
                                         "role identified.')\n"
                                         '    rh.extend(rejected_roles)\n'
                                         '    rh.extend(span for _,spans in '
                                         'proposals for span in spans)\n'
                                         '    # Exact season notation, or '
                                         'explicit latest recorded season. '
                                         'Never infer current real season.\n'
                                         '    sh=[]\n'
                                         '    for m in '
                                         "re.finditer(r'(?<!\\w)(20\\d{2})\\s+(?:20)?(\\d{2})(?!\\w)',q):\n"
                                         '        if '
                                         '(int(m[1])+1)%100==int(m[2]): '
                                         'sh.append(m[1][-2:]+m[2])\n'
                                         '    for m in '
                                         "re.finditer(r'\\b(?:season\\s+)(\\d{4})\\b|\\b(\\d{2})(\\d{2})\\b',q):\n"
                                         '        code=m[1] or m[2]+m[3]\n'
                                         '        # Bare short codes must '
                                         'correspond to available season; do '
                                         'not confuse minutes.\n'
                                         '        if m[1] or (code in seasons '
                                         'and not '
                                         "re.match(r'\\s*(?:minutes|mins|m)\\b',q[m.end():])):\n"
                                         '            sh.append(code)\n'
                                         "    latest=_match(q,'latest recorded "
                                         "season') or _match(q,'latest "
                                         "available season')\n"
                                         '    if latest: '
                                         'sh.append(max(seasons) if seasons '
                                         "else '')\n"
                                         '    if sh:\n'
                                         '        unique=set(sh); '
                                         "plan['season']=next(iter(unique)) if "
                                         'len(unique)==1 and '
                                         'next(iter(unique)) in seasons else '
                                         'None\n'
                                         "        if plan['season'] is None: "
                                         "note('Requested season is "
                                         'unavailable or ambiguous; choose a '
                                         "recorded season.')\n"
                                         '    elif previous is None: '
                                         "note('Select the intended recorded "
                                         "season.')\n"
                                         '    lv=[]\n'
                                         '    for c,label in '
                                         'league_labels.items():\n'
                                         '        lv.extend((a,c) for a in '
                                         '(label,*LEAGUE_ALIASES.get(normalize(label),())))\n'
                                         '    lh=_all_hits(q,lv)\n'
                                         '    selected=list(dict.fromkeys(v '
                                         'for _,_,_,v in lh))\n'
                                         '    clear_leagues=next((_match(q,x) '
                                         "for x in ('all leagues','all "
                                         "competitions','any league','any "
                                         "competition','no league "
                                         "restriction') if _match(q,x)),None)\n"
                                         '    exclude_leagues=bool(lh) and '
                                         "all(re.search(r'\\b(?:exclude|remove|without|except|not)\\s+(?:the\\s+)?$',q[max(0,a-35):a]) "
                                         'for a,_,_,_ in lh)\n'
                                         '    if lh and not exclude_leagues '
                                         'and '
                                         "any(re.search(r'\\b(?:exclude|remove|without|except|not)\\s+(?:the\\s+)?$',q[max(0,a-35):a]) "
                                         'for a,_,_,_ in lh):\n'
                                         "        note('Mixed competition "
                                         'inclusion and exclusion; review the '
                                         "proposed competition filter.')\n"
                                         '        selected=[]\n'
                                         '    if clear_leagues:\n'
                                         "        plan['leagues']=[]\n"
                                         '    elif selected:\n'
                                         '        if exclude_leagues:\n'
                                         '            remaining=[c for c in '
                                         "(plan['leagues'] or "
                                         'list(league_labels)) if c not in '
                                         'selected]\n'
                                         '            if remaining: '
                                         "plan['leagues']=remaining\n"
                                         "            else: note('Removing "
                                         'these competitions would leave no '
                                         'candidate leagues. Scope unchanged; '
                                         "edit manually.')\n"
                                         '        elif previous is not None '
                                         'and '
                                         "re.search(r'\\b(?:add|include|also|as "
                                         "well)\\b',q) and not "
                                         "re.search(r'\\b(?:only|instead|switch)\\b',q):\n"
                                         '            '
                                         "plan['leagues']=list(dict.fromkeys(plan['leagues']+selected)) "
                                         "if plan['leagues'] else []\n"
                                         "            if not plan['leagues']: "
                                         "note('Previous scope already "
                                         'included all covered '
                                         "competitions.')\n"
                                         '        else: '
                                         "plan['leagues']=selected\n"
                                         "    elif previous is None: note('All "
                                         'covered competitions proposed; '
                                         "verify any requested competition.')\n"
                                         '    # Report known unsupported '
                                         'competitions explicitly even when '
                                         'not in the local catalogue.\n'
                                         '    all_aliases=[(a,label) for '
                                         'label,aliases in '
                                         'LEAGUE_ALIASES.items() for a in '
                                         '(label,*aliases)]\n'
                                         '    for a,b,phrase,label in '
                                         '_all_hits(q,all_aliases):\n'
                                         '        if not any(a<y and x<b for '
                                         "x,y,_,_ in lh): note(f'Competition "
                                         'not available: {phrase}. Review the '
                                         "competition filter.')\n"
                                         "    clear_age=re.search(r'\\b(?:any "
                                         'age|no age limit|remove (?:the '
                                         ')?(?:maximum )?age '
                                         '(?:limit|filter|restriction)|without '
                                         "(?:an? )?age limit)\\b',q)\n"
                                         '    '
                                         "strict_age=re.search(r'\\b(?:under|younger "
                                         'than|below|less '
                                         'than)\\s*(\\d{1,2})(?!\\d|,\\d)(?:\\s*(?:years? '
                                         "old|years?|yo))?(?!\\s*(?:minutes|mins|%))|\\bu\\s*(\\d{1,2})\\b',q)\n"
                                         '    '
                                         "inclusive=re.search(r'\\b(?:max(?:imum)? "
                                         'age|aged up to|age up to|age at '
                                         'most|age limit(?: to)?|at '
                                         'most)\\s*(\\d{1,2})(?!\\d|,\\d)(?:\\s*(?:years? '
                                         'old|years?|yo))?(?!\\s*(?:minutes|mins|%))|\\b(\\d{1,2})\\s*(?:or '
                                         'younger|and under|and younger|or '
                                         "under)\\b',q)\n"
                                         '    age_suggest=next((_match(q,x) '
                                         'for x in '
                                         "('wonderkid','wonderkids','young "
                                         "prospect','young "
                                         "player','young','youth','u21 "
                                         "talent') if _match(q,x)),None)\n"
                                         '    if clear_age: '
                                         "plan['max_age']=None\n"
                                         '    elif strict_age or inclusive:\n'
                                         '        m=strict_age or inclusive; '
                                         'v=int(next(x for x in m.groups() if '
                                         'x is not None))-(1 if strict_age '
                                         'else 0)\n'
                                         '        if 15<=v<=60: '
                                         "plan['max_age']=v\n"
                                         "        else: note('Age outside "
                                         "supported range; edit manually.')\n"
                                         '        if strict_age and inclusive: '
                                         "note('Multiple age constraints may "
                                         "conflict; review maximum age.')\n"
                                         '    elif age_suggest and previous is '
                                         'None:\n'
                                         "        plan['max_age']=21 if "
                                         "'wonderkid' in age_suggest.group() "
                                         'else 23\n'
                                         '        '
                                         "note(f'“{age_suggest.group()}” "
                                         'suggests age at most '
                                         '{plan["max_age"]}; editable '
                                         'convention, not a strict football '
                                         "definition.')\n"
                                         "    m=re.search(r'\\b(?:at "
                                         'least|min(?:imum)?(?: of)?|over|more '
                                         'than|minimum minutes(?: '
                                         'to)?|minutes(?: '
                                         'to)?|played)\\s*([\\d,]+)\\s*(?:positional '
                                         ')?(?:minutes|mins)\\b|\\b([\\d,]+)\\+\\s*(?:minutes|mins)\\b|\\b(?:minimum '
                                         'minutes|min '
                                         'minutes)\\s*(?:to|of|=|:)?\\s*([\\d,]+)\\b|\\b([\\d,]+)\\s*(?:positional '
                                         ")?(?:minutes|mins)\\b',q)\n"
                                         '    if m and not '
                                         "re.search(r'\\b(?:under|below|at "
                                         'most|less '
                                         "than|maximum)\\s*$',q[:m.start()]):\n"
                                         '        v=int(next(x for x in '
                                         'm.groups() if '
                                         "x).replace(',',''))+int(m.group().startswith(('over','more "
                                         "than')))\n"
                                         '        if 1<=v<=10000: '
                                         "plan['min_minutes']=v\n"
                                         "        else: note('Minutes outside "
                                         "supported range; review manually.')\n"
                                         '    elif previous is None: '
                                         "note('Default minimum is 900 "
                                         "recorded positional minutes.')\n"
                                         '    '
                                         "m=re.search(r'\\b(?:find|show|return|give "
                                         'me|limit '
                                         'to|top)\\s+(\\d{1,3})\\s+(?:players|candidates|results|targets)\\b|\\b(?:results|result '
                                         "count)\\s*(?:to|=|:)?\\s*(\\d{1,3})\\b',q)\n"
                                         '    if m:\n'
                                         '        v=int(next(x for x in '
                                         'm.groups() if x))\n'
                                         '        if 1<=v<=100: '
                                         "plan['top_k']=v\n"
                                         "        else: note('Result count "
                                         'outside supported range; review '
                                         "manually.')\n"
                                         '    # Explicitly handle unsupported '
                                         'age bounds and other numeric '
                                         'constraints.\n'
                                         "    if re.search(r'\\b(?:over|older "
                                         'than|at least aged|minimum age|aged '
                                         'between|age '
                                         "between)\\s*\\d{1,2}\\b',q): "
                                         "note('Minimum age and age intervals "
                                         'are not supported by the current '
                                         "search engine.')\n"
                                         '    if '
                                         "re.search(r'\\b(?:under|below|at "
                                         'most|less '
                                         "than|maximum)\\s*[\\d,]+\\s*(?:minutes|mins)\\b',q): "
                                         "note('Maximum playing time is not "
                                         "supported.')\n"
                                         '    # Metric labels and proxy '
                                         'phrases. Group thresholds are '
                                         'ambiguous; never apply one threshold '
                                         'to all proxies.\n'
                                         '    raw_hits=_all_hits(q,mv)\n'
                                         '    # Bare defence/defense/defending '
                                         'can describe a quality, but a '
                                         'reference\n'
                                         '    # to the defensive line (in '
                                         'front of the defence, links defence '
                                         'and attack)\n'
                                         '    # is contextual evidence about '
                                         'the role, not a request for extra '
                                         'metrics.\n'
                                         '    raw_hits=[h for h in raw_hits if '
                                         'not (\n'
                                         '        normalize(h[2]) in '
                                         "('defence','defense','defending') "
                                         'and (\n'
                                         '            any(a<=h[0] and h[1]<=b '
                                         'for a,b,_,_ in predicate_spans)\n'
                                         "            or re.search(r'\\b(?:in "
                                         'front '
                                         "of|behind|between|alongside|near|in|at|of|protects?|screens?|shields?|links?|connects?)\\s+(?:the\\s+)?$',q[:h[0]])\n"
                                         '        )\n'
                                         '    )]\n'
                                         '    blocked=_all_hits(q,[(a,a) for a '
                                         'in '
                                         '(*UNSUPPORTED_METRIC_PHRASES,*UNSUPPORTED_TERMS,*UNMEASURED_QUALIFIED_CONCEPTS)])\n'
                                         '    # Generic unsupported measures '
                                         "such as 'duels won rate' must not\n"
                                         '    # veto the more specific '
                                         "supported phrase 'aerial duels won "
                                         "rate'.\n"
                                         '    blocked=[h for h in blocked if '
                                         'not any(a<=h[0] and h[1]<=b and '
                                         '(b-a)>(h[1]-h[0]) for a,b,_,_ in '
                                         'raw_hits)]\n'
                                         '    for _,_,phrase,_ in blocked: '
                                         "note(f'“{phrase}” has no exact "
                                         'registered statistic; do not '
                                         "substitute a broader metric.')\n"
                                         '    hits=[h for h in raw_hits if not '
                                         'any(h[0]<b and a<h[1] for a,b,_,_ in '
                                         'blocked)]\n'
                                         '    '
                                         "by_metric={f['metric']:deepcopy(f) "
                                         "for f in plan['features']}; "
                                         'changed=False\n'
                                         '    interpreted_directions={}\n'
                                         '    for i,(a,b,phrase,group) in '
                                         'enumerate(hits):\n'
                                         '        before=q[max(0,a-65):a]; '
                                         'after=q[b:b+50]\n'
                                         '        is_concept=normalize(phrase) '
                                         'in GROUPS\n'
                                         '        # Stop modifier context at '
                                         'conjunctions, punctuation or a '
                                         'preceding metric.\n'
                                         '        if i: '
                                         'before=q[max(hits[i-1][1],a-65):a]\n'
                                         '        if i+1<len(hits): '
                                         'after=q[b:min(hits[i+1][0],b+50)]\n'
                                         '        '
                                         "before=re.split(r'[,;.!?]|\\b(?:and|but|with|plus)\\b',before)[-1]\n"
                                         '        '
                                         "after=re.split(r'[,;.!?]|\\b(?:and|but|with|plus)\\b',after)[0]\n"
                                         '        # A negated or removal '
                                         'phrase must not become a positive '
                                         'preference.\n'
                                         '        '
                                         "removal=bool(re.search(r'\\b(?:remove|drop|ignore|forget|exclude)\\s+(?:the\\s+)?(?:metric\\s+)?$',before))\n"
                                         '        '
                                         "negated=bool(re.search(r'\\b(?:not|no|without|avoid|don.t "
                                         "want)\\s+(?:(?:good|high|low|strong|excellent)\\s+)?$',before))\n"
                                         '        # Explicit negative verb '
                                         'constructions must not turn a '
                                         'football idiom\n'
                                         '        # into a positive preference '
                                         '(e.g. does not have good feet).\n'
                                         '        if normalize(phrase) in '
                                         'FOOTBALL_IDIOM_PHRASES:\n'
                                         '            negated = negated or '
                                         'bool(re.search(\n'
                                         '                '
                                         'r"\\b(?:not|never|doesn.t|don.t|didn.t|isn.t|aren.t|can.t|cannot|won.t)\\s+(?:(?:have|has|be|want|need|show|display|demonstrate)\\s+)?$", '
                                         'before))\n'
                                         '        if negated and not removal:\n'
                                         "            note(f'Negated phrase "
                                         '“{phrase}” needs manual review; no '
                                         "new preference added.'); continue\n"
                                         '        missing=[m for m in group if '
                                         'm not in metrics]; group=tuple(m for '
                                         'm in group if m in metrics)\n'
                                         "        if missing: note(f'Some "
                                         'mapped statistics for “{phrase}” are '
                                         "not in this catalogue.')\n"
                                         '        if not group: continue\n'
                                         '        if removal:\n'
                                         '            for metric in group: '
                                         'by_metric.pop(metric,None)\n'
                                         '            changed=True; continue\n'
                                         '        '
                                         "p=re.search(r'\\b(top|bottom)\\s*(\\d{1,3})\\s*%\\s*(?:for|in|of|at)?\\s*$',before) "
                                         'or '
                                         "re.match(r'^\\s*(?:(?:in|among|at|to|must "
                                         "be)\\s*)?(?:the\\s*)?(top|bottom)\\s*(\\d{1,3})\\s*%',after)\n"
                                         '        '
                                         "lower=bool(re.search(r'\\b(?:low|lower|few|fewer|least|minimi[sz]e|reduce|rarely)\\s*(?:(?:number|amount|volume|rate) "
                                         "of\\s+)?$',before)) or "
                                         "bool(re.match(r'^\\s*(?:should "
                                         'be|must '
                                         "be|is|are)?\\s*(?:low|lower|minimal|few|rare)\\b',after))\n"
                                         '        if is_concept and '
                                         "(re.search(r'\\b(?:poor|weak|bad|limited)\\s*$',before) "
                                         "or re.match(r'^\\s*(?:is|are|should "
                                         'be|must '
                                         "be)?\\s*(?:poor|weak|bad|limited)\\b',after)):\n"
                                         '            lower=True\n'
                                         '        '
                                         "higher=bool(re.search(r'\\b(?:high|higher|more|most|maximi[sz]e)\\s*(?:(?:number|amount|volume|rate) "
                                         "of\\s+)?$',before)) or "
                                         "bool(re.match(r'^\\s*(?:should "
                                         'be|must '
                                         "be|is|are)?\\s*(?:high|higher|maximum)\\b',after))\n"
                                         '        '
                                         "emph=bool(re.search(r'\\b(?:excellent|elite|exceptional|especially|prioriti[sz]e|prioriti[sz]ing|emphasi[sz]e|focus "
                                         "on|strong)\\s*(?:at|in)?\\s*$',before))\n"
                                         '        '
                                         "less=bool(re.search(r'\\b(?:less "
                                         'important|deprioriti[sz]e|lower '
                                         "priority for)\\s*$',before) or "
                                         "re.match(r'^\\s*(?:less "
                                         "important|lower priority)',after))\n"
                                         '        '
                                         "weight_match=re.match(r'^\\s*(?:weight|importance)\\s*(?:to|=|:)?\\s*(\\d{1,2})\\b',after)\n"
                                         '        '
                                         "clear_threshold=bool(re.search(r'\\b(?:relax|clear|remove)\\s+(?:the\\s+)?(?:threshold|requirement)\\s+(?:for|on)\\s*$',before))\n"
                                         '        if '
                                         'len(group)+len(missing)>1:\n'
                                         "            note(f'“{phrase}” maps "
                                         'to multiple statistical proxies; it '
                                         'does not establish tactical '
                                         "suitability or ability.')\n"
                                         "            if p: note(f'Percentile "
                                         'threshold for “{phrase}” is '
                                         'ambiguous; new metrics use the '
                                         'default 20% per metric; review '
                                         "individual thresholds manually.'); "
                                         'p=None\n'
                                         '        elif normalize(phrase) in '
                                         'FOOTBALL_IDIOM_PHRASES:\n'
                                         '            if '
                                         "group==('aerial_success_pct_benchmark',) "
                                         'and '
                                         "re.search(r'\\b(?:headers?|heading|headed)\\b',normalize(phrase)):\n"
                                         "                note(f'“{phrase}” "
                                         'uses aerial-duel success as a proxy, '
                                         "not a header-only statistic.')\n"
                                         "            else: note(f'“{phrase}” "
                                         'uses a recorded statistical proxy, '
                                         'not a direct measure of technical or '
                                         "tactical ability.')\n"
                                         '        elif len(group)==1 and '
                                         'group[0] in '
                                         "('aerial_success_pct_benchmark','aerials_won_p90') "
                                         'and any(w in phrase for w in '
                                         "('header','head')):\n"
                                         "            note(f'“{phrase}” uses "
                                         'aerial-duel evidence as a proxy, not '
                                         "a header-only statistic.')\n"
                                         '        elif normalize(phrase) in '
                                         'AMBIGUOUS_RATES:\n'
                                         "            note(f'“{phrase}” "
                                         'interpreted as success percentage; '
                                         'if you meant event volume per 90, '
                                         "edit the metric.')\n"
                                         "        elif phrase in ('shot "
                                         "stopping','ball carrying','aerial "
                                         "ability','reads passes','switches of "
                                         "play','line breaking passing','line "
                                         "breaking passes','beats "
                                         "opponents','beats defenders'):\n"
                                         "            note(f'“{phrase}” uses a "
                                         'recorded event proxy, not a direct '
                                         "measure of ability.')\n"
                                         '        for metric in group:\n'
                                         '            '
                                         'f=by_metric.get(metric,dict(metric=metric,direction=default_direction(metric,DEFAULT_LOW),weight=1,required_percent=DEFAULT_REQUIRED_PERCENT))\n'
                                         '            # Quality descriptors on '
                                         'a concept use its proxy-specific '
                                         'polarity.\n'
                                         '            # Direct numeric metric '
                                         'requests keep literal high/low '
                                         'semantics.\n'
                                         '            if is_concept and (lower '
                                         'or higher):\n'
                                         '                '
                                         "f['direction']=concept_direction(metric,DEFAULT_LOW,lower=lower,higher=higher,adverse=normalize(phrase) "
                                         'in ADVERSE_CONCEPTS)\n'
                                         '            if lower and higher: '
                                         "note(f'Conflicting direction "
                                         'modifiers for “{phrase}”; confirm '
                                         "manually.')\n"
                                         '            if p:\n'
                                         '                n=int(p[2]);\n'
                                         '                if 1<=n<=100: '
                                         "f['direction']='highest' if "
                                         "p[1]=='top' else 'lowest'; "
                                         "f['required_percent']=n\n"
                                         "                else: note(f'Invalid "
                                         'percentile threshold for “{phrase}”; '
                                         "review manually.')\n"
                                         '            elif (lower or higher) '
                                         'and not is_concept: '
                                         "f['direction']='lowest' if lower "
                                         "else 'highest'\n"
                                         '            # Flag conflicting '
                                         'repeated requirements, rather than '
                                         'silently hiding\n'
                                         '            # the fact that the user '
                                         'asked for opposite directions.\n'
                                         '            '
                                         'prior_direction=interpreted_directions.get(metric)\n'
                                         '            direct_explicit=not '
                                         'is_concept and bool(p or lower or '
                                         'higher)\n'
                                         '            if prior_direction and '
                                         "prior_direction[0]!=f['direction']:\n"
                                         "                note(f'Conflicting "
                                         'directions requested for {metric}; '
                                         'review manually. Explicit numeric '
                                         'direction takes priority over a '
                                         "proxy.')\n"
                                         '                if '
                                         'prior_direction[1] and not '
                                         'direct_explicit:\n'
                                         '                    '
                                         "f['direction']=prior_direction[0]\n"
                                         '                    '
                                         'direct_explicit=True\n'
                                         '            '
                                         "interpreted_directions[metric]=(f['direction'],direct_explicit "
                                         'or bool(prior_direction and '
                                         'prior_direction[1]))\n'
                                         '            if clear_threshold: '
                                         "f['required_percent']=0\n"
                                         "            if emph: f['weight']=3\n"
                                         "            if less: f['weight']=1\n"
                                         '            if weight_match:\n'
                                         '                '
                                         'w=int(weight_match[1]);\n'
                                         '                if 1<=w<=10: '
                                         "f['weight']=w\n"
                                         "                else: note(f'Weight "
                                         "outside 1–10 for “{phrase}”.')\n"
                                         '            by_metric[metric]=f; '
                                         'changed=True\n'
                                         '    '
                                         "plan['features']=list(by_metric.values())[:8]\n"
                                         "    if len(by_metric)>8: note('More "
                                         'than eight metrics requested; only '
                                         'eight retained. Edit the list '
                                         "manually.')\n"
                                         "    if not plan['features']: "
                                         "note('Choose at least one supported "
                                         "statistical metric.')\n"
                                         "    if plan['role'] and "
                                         "plan['role']!='Goalkeeper' and "
                                         "any(f['metric'] in "
                                         "{'saves_p90','claims_p90','claims_failed_p90','punches_p90','keeper_sweeper_p90','smothers_p90','keeper_pickups_p90','goal_kicks_p90','keeper_throws_p90'} "
                                         "for f in plan['features']):\n"
                                         "        note('Goalkeeping statistics "
                                         'require a goalkeeper profile; remove '
                                         'incompatible metrics or change the '
                                         "role.')\n"
                                         '    # Flag possible unsupported or '
                                         'compound constraints. Approval '
                                         'always requires original query '
                                         'review.\n'
                                         '    unsupported=[a for a in '
                                         'UNSUPPORTED if _match(q,a)]\n'
                                         '    if unsupported: '
                                         "note('Unsupported or not directly "
                                         "measured: '+', "
                                         "'.join(unsupported)[:250]+'.')\n"
                                         '    if '
                                         "re.search(r'\\b(?:either|or(?!\\s+(?:younger|under))|unless|except "
                                         "when|rather than|instead of)\\b',q): "
                                         "note('Alternative/conditional logic "
                                         'is not supported; metric '
                                         'requirements are ANDed. Review '
                                         "manually.')\n"
                                         "    if re.search(r'\\b(?:at "
                                         'least|over|above|below|under|more '
                                         'than|less '
                                         "than|minimum|maximum)\\s*\\d+(?:\\.\\d+)?\\s*(?:goals|assists|shots|tackles|passes|xg|xa|percent\\b|%)(?!\\w)',q) "
                                         'or '
                                         "re.search(r'\\d+(?:\\.\\d+)?\\s*%',re.sub(r'\\b(?:top|bottom)\\s*\\d{1,3}\\s*%',' "
                                         "',q)):\n"
                                         "        note('Absolute statistical "
                                         'thresholds are not represented; use '
                                         'numeric percentile requirements or '
                                         "inspect raw values.')\n"
                                         '    if previous is not None:\n'
                                         "        note('Follow-up keeps "
                                         'unmentioned settings from the last '
                                         'edited search. Review the complete '
                                         "plan and earlier requests.')\n"
                                         '        if not changed and '
                                         'all(plan[k]==previous[k] for k in '
                                         "('role','season','leagues','max_age','min_minutes','top_k')): "
                                         "note('No supported change detected. "
                                         "Edit manually if needed.')\n"
                                         '    '
                                         'fragments=_unparsed_fragments(q,[*hits,*blocked],rh,lh)\n'
                                         '    if fragments:\n'
                                         '        # Put coverage warnings '
                                         'first so they cannot be hidden by '
                                         'note truncation.\n'
                                         "        warnings.insert(0,('Not "
                                         'fully interpreted (check manually): '
                                         "'+ '; '.join(fragments)+'.')[:300])\n"
                                         "    note('Review the full request "
                                         'for omitted conditions. Statistical '
                                         'proxies are suggestions; approval is '
                                         "required.')\n"
                                         "    plan['warnings']=warnings[:15]\n"
                                         '    return '
                                         'validate_plan(plan,roles,seasons,league_labels,metrics)\n'
                                         '\n'
                                         '\n'
                                         'def run_plan(plan, raw, profiles, '
                                         'available, *, search=None, '
                                         'criterion=None, preference=None, '
                                         'exclude_ended=True):\n'
                                         '    """No LLM involvement in '
                                         'retrieval, score calculation or '
                                         'player identity."""\n'
                                         "    if not plan['role'] or not "
                                         "plan['season'] or not "
                                         "plan['features']: raise "
                                         "ValueError('Choose a role, season "
                                         'and at least one statistical '
                                         "metric')\n"
                                         "    if any(f['metric'] not in "
                                         'available for f in '
                                         "plan['features']): raise "
                                         "ValueError('A metric is unavailable "
                                         "in this role/season')\n"
                                         '    if search is None or criterion '
                                         'is None or preference is None:\n'
                                         '        from '
                                         'src.scoutiq_weighted_search import '
                                         'search_profiles\n'
                                         '        from '
                                         'src.scoutiq_criteria_search import '
                                         'Criterion\n'
                                         '        from '
                                         'src.scoutiq_recruitment_weights '
                                         'import Preference\n'
                                         '        search=search or '
                                         'search_profiles; criterion=criterion '
                                         'or Criterion; preference=preference '
                                         'or Preference\n'
                                         "    features=plan['features']; "
                                         'first=features[0]\n'
                                         '    return '
                                         "search(raw,profiles,role=plan['role'],season=plan['season'],metric=first['metric'],direction=first['direction'],\n"
                                         '      '
                                         "criteria=tuple(criterion(f['metric'],f['direction'],f['required_percent']) "
                                         'for f in features if '
                                         "f['required_percent']),\n"
                                         '      '
                                         "preferences=tuple(preference(f['metric'],f['direction'],f['weight']) "
                                         'for f in '
                                         "features),leagues=plan['leagues'] or "
                                         'None,\n'
                                         '      '
                                         "min_minutes=plan['min_minutes'],max_age=plan['max_age'],top_k=plan['top_k'],distinct_players=True,exclude_ended=exclude_ended)\n",
 'src/scoutiq_recruitment_concepts.py': '"""Broad football attribute families, '
                                        'mapped to observable event proxies.\n'
                                        '\n'
                                        'Only curated domain/attribute '
                                        'combinations are expanded; no '
                                        'unqualified\n'
                                        "'good skills' or unmeasured "
                                        'physical/mental traits are inferred. '
                                        'Each concept\n'
                                        'uses quality polarity rather than '
                                        'blindly applying high/low to every '
                                        'metric.\n'
                                        '"""\n'
                                        'DEFENDING = '
                                        "('tackles_won_p90','interceptions_p90','ball_recoveries_p90')\n"
                                        'RETENTION = '
                                        "('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90')\n"
                                        'CREATION = '
                                        "('key_passes_p90','xa_p90','big_chances_created_p90')\n"
                                        'FINISHING = '
                                        "('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark')\n"
                                        'PASSING = '
                                        "('pass_accuracy_pct_benchmark','progressive_passes_p90')\n"
                                        'DRIBBLING = '
                                        "('dribbles_completed_p90','dribble_success_pct_benchmark')\n"
                                        'AERIAL = '
                                        "('aerials_won_p90','aerial_success_pct_benchmark')\n"
                                        'TACKLING = '
                                        "('tackles_won_p90','tackle_success_pct_benchmark')\n"
                                        'CROSSING = '
                                        "('crosses_completed_p90','cross_accuracy_pct_benchmark')\n"
                                        'LONG_PASSING = '
                                        "('long_balls_completed_p90','long_ball_accuracy_pct_benchmark')\n"
                                        'DISCIPLINE = '
                                        "('fouls_committed_p90','yellow_cards_p90','red_cards_p90')\n"
                                        'CONTROL = '
                                        "('miscontrols_p90','dispossessed_p90')\n"
                                        'ATTACKING = '
                                        "('goal_assists_p90','npxg_p90','key_passes_p90')\n"
                                        '# Keep the vocabulary bounded: the '
                                        'descriptor must name a football '
                                        'domain,\n'
                                        '# not a generic ability or a term '
                                        'such as defensive positioning or '
                                        'pace.\n'
                                        'ATTRIBUTE_NOUNS = '
                                        "('skill','skills','skillset','skill "
                                        "set','ability','abilities',\n"
                                        '                   '
                                        "'quality','qualities','capability','capabilities','prowess',\n"
                                        '                   '
                                        "'competence','proficiency','aptitude')\n"
                                        'FAMILIES = (\n'
                                        '    (DEFENDING, '
                                        "('defensive','defending','defence','defense'), "
                                        "('defence','defense','defending','defensive "
                                        "contribution','defensive "
                                        "performance','defensive "
                                        "presence','defensive "
                                        "actions','defensive "
                                        "stats','defensively "
                                        "capable','defensively sound','strong "
                                        "defensively','solid "
                                        "defensively','effective "
                                        "defensively','effective at "
                                        "defending','good at "
                                        "defending','strong at "
                                        "defending','solid in defence','solid "
                                        "in defense','good in defence','good "
                                        "in defense','defensive "
                                        "solidity','defensive "
                                        "effectiveness','breaks up "
                                        "play','breaks up attacks','disrupts "
                                        "opposition attacks','stops opposition "
                                        "attacks')),\n"
                                        "    (RETENTION, ('ball "
                                        "retention','possession "
                                        "retention','ball security'), ('secure "
                                        "on the ball','secure with the "
                                        "ball','reliable in possession','safe "
                                        "in possession','takes care of the "
                                        "ball','keeps possession well','does "
                                        'not give the ball away '
                                        "easily','rarely gives the ball "
                                        "away','does not lose possession "
                                        "easily','retains possession well')),\n"
                                        "    (CREATION, ('creative','chance "
                                        "creation','playmaking'), "
                                        "('creativity','creative "
                                        "output','creative contribution','sets "
                                        "up attacks','good at creating "
                                        "chances','strong at creating "
                                        "chances')),\n"
                                        "    (FINISHING, ('finishing','goal "
                                        "scoring','goalscoring'), ('clinical "
                                        "in front of goal','good in front of "
                                        "goal','strong finisher','effective "
                                        "finisher','finishes chances "
                                        "well','good at finishing')),\n"
                                        "    (PASSING, ('passing','ball "
                                        "distribution','ball playing'), "
                                        "('passing quality','good "
                                        "passer','strong passer','effective "
                                        "passer','distributes the ball "
                                        "well','good at passing')),\n"
                                        "    (DRIBBLING, ('dribbling','take "
                                        "on'), ('good dribbler','strong "
                                        "dribbler','skilful "
                                        "dribbler','skillful dribbler','good "
                                        "at dribbling','effective at "
                                        "dribbling')),\n"
                                        "    (AERIAL, ('aerial','heading'), "
                                        "('aerial prowess','strong "
                                        "aerially','dominant "
                                        "aerially','effective in the air')),\n"
                                        "    (TACKLING, ('tackling','tackle'), "
                                        "('good tackler','strong "
                                        "tackler','effective tackler','good at "
                                        "tackling')),\n"
                                        "    (CROSSING, ('crossing','wide "
                                        "delivery'), ('good "
                                        "crosser','effective crosser','good at "
                                        "crossing')),\n"
                                        "    (LONG_PASSING, ('long "
                                        "passing','long ball distribution'), "
                                        "('good long passer','good at long "
                                        "passing')),\n"
                                        "    (DISCIPLINE, ('disciplinary','on "
                                        "field discipline'), "
                                        "('discipline','low foul risk','avoids "
                                        "unnecessary fouls')),\n"
                                        "    (CONTROL, ('ball control','first "
                                        "touch'), ('good first touch','clean "
                                        "first touch','controls the ball "
                                        "well','good at controlling the "
                                        "ball')),\n"
                                        '    (ATTACKING, '
                                        "('attacking','offensive'), "
                                        "('attacking contribution','offensive "
                                        "contribution','attacking "
                                        "output','offensive output','attacking "
                                        "effectiveness')),\n"
                                        ')\n'
                                        '\n'
                                        '# ScoutIQ football idioms v1. Each '
                                        'entry is an explicit, editable event '
                                        'proxy.\n'
                                        '# Do not equate technical or tactical '
                                        'qualities with observed ability.\n'
                                        'FOOTBALL_IDIOMS = (\n'
                                        '    '
                                        "(('pass_accuracy_pct_benchmark',), (\n"
                                        "        'good feet', 'great feet', "
                                        "'excellent feet', 'good with feet',\n"
                                        "        'good with his feet', 'good "
                                        "with her feet', 'good with their "
                                        "feet',\n"
                                        "        'comfortable with his feet', "
                                        "'comfortable with her feet', "
                                        "'comfortable with their feet',\n"
                                        "        'comfortable with the ball at "
                                        "his feet', 'comfortable with the ball "
                                        "at her feet',\n"
                                        "        'comfortable with the ball at "
                                        "their feet', 'good with the ball at "
                                        "his feet',\n"
                                        "        'good with the ball at her "
                                        "feet', 'good with the ball at their "
                                        "feet',\n"
                                        "        'good with the ball at feet', "
                                        "'good with ball at feet', 'pass "
                                        "success',\n"
                                        "        'passing success', 'ball "
                                        "playing goalkeeper', 'ball playing "
                                        "keeper', 'reliable distributor', "
                                        "'finds teammates consistently',\n"
                                        "        'finds a teammate "
                                        "consistently', 'keeps his passes "
                                        "accurate', 'keeps her passes "
                                        "accurate',\n"
                                        '    )),\n'
                                        '    (PASSING, (\n'
                                        "        'plays out from the back', "
                                        "'playing out from the back', 'builds "
                                        "from the back',\n"
                                        "        'builds play from deep', "
                                        "'progresses possession by passing',\n"
                                        '    )),\n'
                                        '    '
                                        "(('keeper_sweeper_p90','long_ball_accuracy_pct_benchmark'), "
                                        '(\n'
                                        "        'sweeper goalkeeper', "
                                        "'sweeper goalkeepers', 'sweeper "
                                        "goalie', 'sweeper goalies',\n"
                                        '    )),\n'
                                        "    (('keeper_sweeper_p90',), (\n"
                                        "        'sweeps behind the defence', "
                                        "'sweeps behind the defense', 'sweeps "
                                        "behind the back line',\n"
                                        "        'sweeps up through balls', "
                                        "'comes off his line to sweep', 'comes "
                                        "off her line to sweep',\n"
                                        '    )),\n'
                                        '    '
                                        "(('claims_p90','claims_failed_p90'), "
                                        '(\n'
                                        "        'commands his box', 'commands "
                                        "her box', 'commands their box', "
                                        "'commands the penalty area',\n"
                                        "        'deals well with crosses into "
                                        "the box', 'collects crosses "
                                        "confidently',\n"
                                        '    )),\n'
                                        '    '
                                        "(('long_ball_accuracy_pct_benchmark',), "
                                        '(\n'
                                        "        'switches play accurately', "
                                        "'accurate switches of play', "
                                        "'accurate diagonal balls',\n"
                                        "        'accurate diagonal passes', "
                                        "'hits accurate diagonals', 'picks out "
                                        "runners with long passes',\n"
                                        '    )),\n'
                                        "    (('long_balls_completed_p90',), "
                                        '(\n'
                                        "        'pings diagonals', 'plays "
                                        "successful diagonal balls', 'finds "
                                        "teammates with long balls',\n"
                                        '    )),\n'
                                        "    (('progressive_passes_p90',), (\n"
                                        "        'plays through the lines', "
                                        "'passes through the lines', 'breaks "
                                        "lines with passes',\n"
                                        "        'breaks the lines with "
                                        "passing', 'plays penetrative passes', "
                                        "'advances play with passing',\n"
                                        '    )),\n'
                                        '    (RETENTION, (\n'
                                        "        'comfortable on the ball', "
                                        "'comfortable in possession', 'keeps "
                                        "it tidy in possession',\n"
                                        "        'takes care of possession', "
                                        "'protects possession', 'makes the "
                                        "ball stick',\n"
                                        "        'holds the ball up', 'hold up "
                                        "play', 'hold up ability', 'holds up "
                                        "possession',\n"
                                        '    )),\n'
                                        '    (DEFENDING, (\n'
                                        "        'disrupts attacks', 'breaks "
                                        "up opposition play',\n"
                                        '    )),\n'
                                        "    (('ball_recoveries_p90',), (\n"
                                        "        'mops up loose balls', "
                                        "'collects loose balls', 'recovers "
                                        "loose balls', 'picks up loose "
                                        "balls',\n"
                                        '    )),\n'
                                        "    (('tackles_won_p90',), (\n"
                                        "        'gets a foot in', 'gets his "
                                        "foot in', 'gets her foot in', 'takes "
                                        "the ball off opponents',\n"
                                        '    )),\n'
                                        "    (('interceptions_p90',), (\n"
                                        "        'cuts out passing lanes', "
                                        "'cuts out opposition passes', 'picks "
                                        "off passes',\n"
                                        '    )),\n'
                                        "    (('dribbled_past_p90',), (\n"
                                        "        'hard to dribble past', "
                                        "'difficult to dribble past', 'tough "
                                        "to dribble past',\n"
                                        '    )),\n'
                                        '    (AERIAL, (\n'
                                        "        'wins the aerial battle', "
                                        "'commands the air', 'strong in aerial "
                                        "duels',\n"
                                        '    )),\n'
                                        '    (CROSSING, (\n'
                                        "        'good delivery from wide "
                                        "areas', 'dangerous delivery from wide "
                                        "areas',\n"
                                        "        'delivers dangerous balls "
                                        "from wide areas', 'puts quality balls "
                                        "into the box',\n"
                                        '    )),\n'
                                        '    (DRIBBLING, (\n'
                                        "        'takes players on "
                                        "successfully', 'gets past his "
                                        "marker', 'gets past her marker',\n"
                                        "        'beats his marker', 'beats "
                                        "her marker', 'beats a man one on "
                                        "one',\n"
                                        "        'successful in attacking one "
                                        "on ones',\n"
                                        '    )),\n'
                                        '    (CREATION, (\n'
                                        "        'unlocks defences', 'unlocks "
                                        "defenses', 'creates for others', "
                                        "'puts chances on a plate',\n"
                                        "        'provides the final ball', "
                                        "'quality final ball', 'good final "
                                        "ball', 'makes chances for "
                                        "teammates',\n"
                                        '    )),\n'
                                        '    (FINISHING, (\n'
                                        "        'puts chances away', 'takes "
                                        "chances well', 'ruthless in front of "
                                        "goal',\n"
                                        "        'clinical in the box', "
                                        "'finishes well in the box',\n"
                                        '    )),\n'
                                        '    '
                                        "(('npxg_p90','shots_inside_box_p90'), "
                                        '(\n'
                                        "        'gets into scoring "
                                        "positions', 'gets into goalscoring "
                                        "positions',\n"
                                        '    )),\n'
                                        ')\n'
                                        '# Compose natural scouting '
                                        'expressions instead of requiring a '
                                        'single exact\n'
                                        '# wording. Only explicit technical '
                                        'descriptions are mapped; no bare '
                                        '"feet"\n'
                                        '# or "headers", which could be about '
                                        'footedness or event volume.\n'
                                        "_QUALITY = ('good', 'great', "
                                        "'excellent', 'strong', 'very good', "
                                        "'really good',\n"
                                        "            'comfortable', 'decent', "
                                        "'solid', 'reliable')\n"
                                        "_FEET = tuple(f'{prefix}{owner}feet' "
                                        "for prefix in ('with ', 'on ')\n"
                                        "              for owner in ('', 'the "
                                        "', 'his ', 'her ', 'their ')) + "
                                        'tuple(\n'
                                        "    f'with {article}ball at "
                                        "{owner}feet' for article in ('', 'the "
                                        "')\n"
                                        "    for owner in ('', 'his ', 'her ', "
                                        "'their ', 'the '))\n"
                                        "_HEADING = ('with headers', 'with his "
                                        "headers', 'with her headers', 'with "
                                        "their headers',\n"
                                        "            'at heading', 'at heading "
                                        "the ball', 'at headers', 'in the "
                                        "air',\n"
                                        "            'in aerial duels', 'at "
                                        "winning headers', 'in aerial "
                                        "battles',\n"
                                        "            'with headed duels', "
                                        "'with aerial duels')\n"
                                        '_existing = {phrase for _, phrases in '
                                        'FOOTBALL_IDIOMS for phrase in '
                                        'phrases}\n'
                                        'def _quality_forms(subjects):\n'
                                        '    return '
                                        "tuple(dict.fromkeys(f'{quality} "
                                        "{subject}' for quality in _QUALITY\n"
                                        '                               for '
                                        "subject in subjects if f'{quality} "
                                        "{subject}' not in _existing))\n"
                                        'FOOTBALL_IDIOMS += (\n'
                                        '    '
                                        "(('pass_accuracy_pct_benchmark',), "
                                        '_quality_forms(_FEET)),\n'
                                        '    '
                                        "(('aerial_success_pct_benchmark',), "
                                        '_quality_forms(_HEADING)),\n'
                                        ')\n'
                                        'FAMILIES += tuple((metrics, (), '
                                        'phrases) for metrics, phrases in '
                                        'FOOTBALL_IDIOMS)\n'
                                        'FOOTBALL_IDIOM_PHRASES = '
                                        'frozenset(phrase for _, phrases in '
                                        'FOOTBALL_IDIOMS for phrase in '
                                        'phrases)\n'
                                        '\n'
                                        '\n'
                                        'def attribute_concepts():\n'
                                        '    result = {}\n'
                                        '    for metrics, domains, phrases in '
                                        'FAMILIES:\n'
                                        '        for phrase in (*phrases, '
                                        "*(f'{domain} {noun}' for domain in "
                                        'domains for noun in '
                                        'ATTRIBUTE_NOUNS)):\n'
                                        '            if phrase in result and '
                                        'result[phrase] != metrics:\n'
                                        '                raise '
                                        "ValueError('Conflicting football "
                                        "concept: '+phrase)\n"
                                        '            result[phrase] = metrics\n'
                                        '    return result\n'
                                        '\n'
                                        '# These require distinct, unavailable '
                                        'evidence. Do not let an embedded\n'
                                        '# supported concept such as '
                                        'creativity become a substitute for '
                                        'them.\n'
                                        'UNMEASURED_QUALIFIED_CONCEPTS = (\n'
                                        "    'creativity under "
                                        "pressure','creative ability under "
                                        "pressure',\n"
                                        "    'defensive "
                                        "positioning','defensive "
                                        "awareness','defensive intelligence',\n"
                                        "    'defensive decision "
                                        "making','defensive work "
                                        "rate','defensive pace',\n"
                                        "    'defensive "
                                        "physicality','defensive "
                                        "strength','defensive communication',\n"
                                        "    'passing under pressure','passing "
                                        "accuracy under pressure',\n"
                                        "    'ball retention under "
                                        "pressure','ball control under "
                                        "pressure',\n"
                                        "    'finishing under "
                                        "pressure','dribbling under "
                                        "pressure','aerial positioning',\n"
                                        "    'off ball movement','off ball "
                                        "awareness','attacking movement',\n"
                                        "    'attacking positioning','tactical "
                                        "awareness','tactical intelligence',\n"
                                        ')\n'
                                        '\n'
                                        '# Do not downgrade qualified '
                                        'abilities to a more general '
                                        'statistical proxy.\n'
                                        'UNMEASURED_QUALIFIED_CONCEPTS += '
                                        'tuple(\n'
                                        '    phrase + suffix\n'
                                        '    for phrase in '
                                        'sorted(FOOTBALL_IDIOM_PHRASES)\n'
                                        "    for suffix in (' under pressure', "
                                        "' in tight spaces', ' when pressed', "
                                        "' under a high press')\n"
                                        ") + ('good with both feet', "
                                        "'comfortable with both feet', 'two "
                                        "footed',\n"
                                        "     'safe hands', 'wins second "
                                        "balls', 'second ball recovery',\n"
                                        "     'off the ball runs', 'runs in "
                                        "behind', 'press resistant on the "
                                        "ball')\n",
 'tests/test_scoutiq_recruitment_football_idioms.py': '"""Regression coverage '
                                                      'for everyday football '
                                                      'scouting language."""\n'
                                                      'import unittest\n'
                                                      'from '
                                                      'test_scoutiq_recruitment_full_vocabulary '
                                                      'import parse, METRICS\n'
                                                      'from '
                                                      'src.scoutiq_recruitment_concepts '
                                                      'import FOOTBALL_IDIOMS, '
                                                      'FOOTBALL_IDIOM_PHRASES\n'
                                                      "P='pass_accuracy_pct_benchmark'; "
                                                      "L='long_ball_accuracy_pct_benchmark'; "
                                                      "SW='keeper_sweeper_p90'\n"
                                                      '\n'
                                                      'def directions(plan):\n'
                                                      '    return '
                                                      "{f['metric']:f['direction'] "
                                                      'for f in '
                                                      "plan['features']}\n"
                                                      '\n'
                                                      'class '
                                                      'FootballIdiomTests(unittest.TestCase):\n'
                                                      '    def '
                                                      'test_exact_user_request(self):\n'
                                                      "        p=parse('I need "
                                                      'sweeper keeper with '
                                                      "good feet')\n"
                                                      '        '
                                                      "self.assertEqual(p['role'],'Goalkeeper')\n"
                                                      '        '
                                                      "self.assertEqual(directions(p),{SW:'highest',L:'highest',P:'highest'})\n"
                                                      '        '
                                                      "self.assertTrue(all(f['required_percent']==20 "
                                                      'for f in '
                                                      "p['features']))\n"
                                                      '        '
                                                      "self.assertFalse(any('Not "
                                                      "fully interpreted' in w "
                                                      'for w in '
                                                      "p['warnings']))\n"
                                                      '        '
                                                      "self.assertTrue(any('good "
                                                      "feet' in w and 'proxy' "
                                                      'in w for w in '
                                                      "p['warnings']))\n"
                                                      '    def '
                                                      'test_keeper_variants(self):\n'
                                                      '        for term in '
                                                      "('good feet','great "
                                                      "feet','excellent "
                                                      "feet','good with his "
                                                      "feet','good with her "
                                                      "feet','good with their "
                                                      "feet','comfortable with "
                                                      'the ball at his '
                                                      "feet','good with ball "
                                                      "at feet','pass "
                                                      "success','passing "
                                                      "success'):\n"
                                                      '            with '
                                                      'self.subTest(term=term):\n'
                                                      '                '
                                                      "self.assertEqual(directions(parse('GK "
                                                      'with '
                                                      "'+term)),{P:'highest'})\n"
                                                      '        for term in '
                                                      "('sweeper "
                                                      "goalkeeper','sweeper "
                                                      "goalie'):\n"
                                                      "            p=parse('I "
                                                      "need a '+term+' with "
                                                      "good feet')\n"
                                                      '            '
                                                      "self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(directions(p),{SW:'highest',L:'highest',P:'highest'})\n"
                                                      '        for term in '
                                                      "('ball playing "
                                                      "goalkeeper','ball "
                                                      "playing keeper'):\n"
                                                      "            p=parse('I "
                                                      'need a '
                                                      "'+term);self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(directions(p),{P:'highest'})\n"
                                                      '    def '
                                                      'test_realistic_outfield_requests(self):\n'
                                                      '        cases=(\n'
                                                      "            ('CB who "
                                                      'plays through the '
                                                      "lines', "
                                                      "'Centre-back',{'progressive_passes_p90':'highest'}),\n"
                                                      "            ('fullback "
                                                      'with good delivery from '
                                                      'wide '
                                                      "areas','Full-back',{'crosses_completed_p90':'highest','cross_accuracy_pct_benchmark':'highest'}),\n"
                                                      "            ('wingback "
                                                      'who pings '
                                                      "diagonals','Wide "
                                                      'defensive '
                                                      "role',{'long_balls_completed_p90':'highest'}),\n"
                                                      "            ('DM who "
                                                      'mops up loose '
                                                      "balls','Defensive "
                                                      "midfielder',{'ball_recoveries_p90':'highest'}),\n"
                                                      "            ('CM who "
                                                      'switches play '
                                                      "accurately','Central "
                                                      "midfielder',{L:'highest'}),\n"
                                                      "            ('AM who "
                                                      'provides the final '
                                                      "ball','Attacking "
                                                      "midfielder',{'key_passes_p90':'highest','xa_p90':'highest','big_chances_created_p90':'highest'}),\n"
                                                      "            ('winger "
                                                      'who beats a man one on '
                                                      "one','Winger',{'dribbles_completed_p90':'highest','dribble_success_pct_benchmark':'highest'}),\n"
                                                      "            ('striker "
                                                      'who holds the ball up '
                                                      'and puts chances '
                                                      "away','Striker',{P:'highest','miscontrols_p90':'lowest','dispossessed_p90':'lowest','non_penalty_goals_p90':'highest','npg_minus_npxg_p90':'highest','shot_on_target_pct_benchmark':'highest'}),\n"
                                                      '        )\n'
                                                      '        for '
                                                      'q,role,expected in '
                                                      'cases:\n'
                                                      '            with '
                                                      'self.subTest(q=q):\n'
                                                      '                '
                                                      "p=parse(q);self.assertEqual(p['role'],role);self.assertEqual(directions(p),expected)\n"
                                                      '                '
                                                      "self.assertFalse(any('Not "
                                                      "fully interpreted' in w "
                                                      'for w in '
                                                      "p['warnings']))\n"
                                                      '    def '
                                                      'test_negation(self):\n'
                                                      "        for q in ('GK "
                                                      "without good feet','GK "
                                                      'who is not good with '
                                                      "his feet','GK who does "
                                                      'not have good '
                                                      'feet\',"GK who doesn\'t '
                                                      'have good feet",\'GK '
                                                      'who is never '
                                                      'comfortable with his '
                                                      "feet'):\n"
                                                      '            with '
                                                      'self.subTest(q=q):\n'
                                                      '                '
                                                      "p=parse(q);self.assertNotIn(P,directions(p));self.assertTrue(any('Negated "
                                                      "phrase' in w for w in "
                                                      "p['warnings']))\n"
                                                      '    def '
                                                      'test_unmeasured_quality_not_substituted(self):\n'
                                                      '        for phrase in '
                                                      "('good feet under "
                                                      "pressure','good feet in "
                                                      "tight spaces','good "
                                                      "with both feet','safe "
                                                      "hands','wins second "
                                                      "balls','runs in "
                                                      "behind','good feet when "
                                                      "pressed'):\n"
                                                      '            with '
                                                      'self.subTest(phrase=phrase):\n'
                                                      '                '
                                                      "p=parse('GK with "
                                                      "'+phrase);self.assertFalse(p['features']);self.assertTrue(any('no "
                                                      'exact registered '
                                                      "statistic' in w for w "
                                                      "in p['warnings']))\n"
                                                      "        p=parse('GK "
                                                      'with good feet and high '
                                                      'save '
                                                      "percentage');self.assertEqual(directions(p),{P:'highest'});self.assertTrue(any('save "
                                                      "percentage' in w for w "
                                                      "in p['warnings']))\n"
                                                      '    def '
                                                      'test_scope_and_followup(self):\n'
                                                      "        p=parse('GK in "
                                                      'Serie A 2025/26 under '
                                                      '24 with good feet and '
                                                      'top 10% long pass '
                                                      "accuracy')\n"
                                                      '        '
                                                      "self.assertEqual(p['role'],'Goalkeeper');self.assertEqual(p['season'],'2526');self.assertEqual(p['leagues'],['ita']);self.assertEqual(p['max_age'],23)\n"
                                                      '        '
                                                      "self.assertEqual({f['metric']:f['required_percent'] "
                                                      'for f in '
                                                      "p['features']},{P:20,L:10})\n"
                                                      '        '
                                                      "follow=parse('also "
                                                      'sweeper '
                                                      "actions',previous=p)\n"
                                                      '        '
                                                      "self.assertEqual(directions(follow),{P:'highest',L:'highest',SW:'highest'})\n"
                                                      '        '
                                                      "self.assertEqual(follow['season'],p['season']);self.assertEqual(follow['max_age'],p['max_age'])\n"
                                                      '    def '
                                                      'test_registry_and_missing_metric(self):\n'
                                                      '        '
                                                      'self.assertEqual(len(FOOTBALL_IDIOM_PHRASES),sum(len(phrases) '
                                                      'for _,phrases in '
                                                      'FOOTBALL_IDIOMS))\n'
                                                      '        '
                                                      'self.assertTrue(all(set(metrics)<=set(METRICS) '
                                                      'for metrics,_ in '
                                                      'FOOTBALL_IDIOMS))\n'
                                                      "        p=parse('GK "
                                                      'with good '
                                                      "feet',metrics={m:m for "
                                                      'm in METRICS if m!=P})\n'
                                                      '        '
                                                      "self.assertFalse(p['features']);self.assertTrue(any('not "
                                                      "in this catalogue' in w "
                                                      'for w in '
                                                      "p['warnings']))\n"
                                                      '    def '
                                                      'test_pass_accuracy_not_pass_volume(self):\n'
                                                      "        p=parse('GK "
                                                      'with good feet and high '
                                                      'successful passes per '
                                                      "90')\n"
                                                      '        '
                                                      "self.assertEqual(directions(p),{P:'highest','passes_completed_p90':'highest'})\n"
                                                      "        p=parse('GK "
                                                      'with good feet but low '
                                                      "pass accuracy')\n"
                                                      '        '
                                                      "self.assertEqual(directions(p),{P:'lowest'});self.assertTrue(any('Conflicting "
                                                      "directions' in w for w "
                                                      "in p['warnings']))\n"
                                                      '\n'
                                                      'if '
                                                      "__name__=='__main__':unittest.main()\n",
 'tests/test_scoutiq_recruitment_natural_scouting.py': '"""Natural scouting '
                                                       'phrasing: literal user '
                                                       'report, grammar and '
                                                       'safe defaults."""\n'
                                                       'import unittest\n'
                                                       'from '
                                                       'test_scoutiq_recruitment_full_vocabulary '
                                                       'import parse\n'
                                                       "P='pass_accuracy_pct_benchmark'; "
                                                       "A='aerial_success_pct_benchmark'\n"
                                                       'def metrics(plan):\n'
                                                       '    return '
                                                       "{f['metric']:(f['direction'],f['required_percent']) "
                                                       'for f in '
                                                       "plan['features']}\n"
                                                       'class '
                                                       'NaturalScoutingTests(unittest.TestCase):\n'
                                                       '    def '
                                                       'test_exact_user_request(self):\n'
                                                       '        '
                                                       "p=parse('Defender good "
                                                       'with the feet who is '
                                                       'also physical good '
                                                       "with headers')\n"
                                                       '        '
                                                       "self.assertEqual(p['role'],'Centre-back')\n"
                                                       '        '
                                                       "self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20)})\n"
                                                       '        '
                                                       "self.assertTrue(any('Assumed "
                                                       "Centre-back' in w for "
                                                       "w in p['warnings']))\n"
                                                       '        '
                                                       "self.assertTrue(any('physical' "
                                                       "in w and 'not directly "
                                                       "measured' in w for w "
                                                       "in p['warnings']))\n"
                                                       '        '
                                                       "self.assertTrue(any('not "
                                                       'a header-only '
                                                       "statistic' in w for w "
                                                       "in p['warnings']))\n"
                                                       '    def '
                                                       'test_passing_and_heading_variants(self):\n'
                                                       '        for q in '
                                                       "('defender good with "
                                                       'the feet and good with '
                                                       "headers',\n"
                                                       '                  '
                                                       "'Find me a defender "
                                                       'who is comfortable '
                                                       'with the ball at his '
                                                       'feet and excellent at '
                                                       "heading',\n"
                                                       "                  'I "
                                                       'need a defender who is '
                                                       'very good with their '
                                                       'feet and strong with '
                                                       "headers'):\n"
                                                       '            with '
                                                       'self.subTest(q=q):\n'
                                                       '                '
                                                       "p=parse(q);self.assertEqual(p['role'],'Centre-back');self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20)})\n"
                                                       '                '
                                                       "self.assertFalse(any('Not "
                                                       "fully interpreted' in "
                                                       'w for w in '
                                                       "p['warnings']))\n"
                                                       '    def '
                                                       'test_existing_aerial_bundle_preserved(self):\n'
                                                       "        p=parse('I "
                                                       'need a defender who is '
                                                       'very good with their '
                                                       'feet and strong in '
                                                       "aerial duels')\n"
                                                       '        '
                                                       "self.assertEqual(metrics(p),{P:('highest',20),A:('highest',20),'aerials_won_p90':('highest',20)})\n"
                                                       '    def '
                                                       'test_explicit_positions_remain_authoritative(self):\n'
                                                       '        for q,r in '
                                                       "[('full-back good with "
                                                       'the feet and good with '
                                                       "headers','Full-back'),('wing-back "
                                                       'good with the '
                                                       "feet','Wide defensive "
                                                       "role'),('GK good with "
                                                       'the '
                                                       "feet','Goalkeeper'),('defender "
                                                       'who plays in the '
                                                       'middle of the back '
                                                       'line and good with '
                                                       "headers','Centre-back')]:\n"
                                                       '            with '
                                                       'self.subTest(q=q):\n'
                                                       '                '
                                                       "p=parse(q);self.assertEqual(p['role'],r);self.assertFalse(any('Assumed "
                                                       "Centre-back' in w for "
                                                       "w in p['warnings']))\n"
                                                       '    def '
                                                       'test_no_guess_for_negation_or_ambiguous_roles(self):\n'
                                                       "        for q in ('not "
                                                       'a defender with good '
                                                       "feet','defender or "
                                                       'winger with good '
                                                       "feet','defender rather "
                                                       'than full-back with '
                                                       "good feet'):\n"
                                                       '            '
                                                       "self.assertFalse(any('Assumed "
                                                       "Centre-back' in w for "
                                                       'w in '
                                                       "parse(q)['warnings']))\n"
                                                       "        for q in ('CB "
                                                       'without good with the '
                                                       "feet','CB who is not "
                                                       'good with the '
                                                       "feet','CB who is never "
                                                       "good with headers','CB "
                                                       'with poor with '
                                                       "headers'):\n"
                                                       '            '
                                                       'self.assertFalse(metrics(parse(q)))\n'
                                                       '    def '
                                                       'test_qualified_unmeasured_not_substituted(self):\n'
                                                       "        for q in ('CB "
                                                       'who is good with the '
                                                       'feet under '
                                                       "pressure','CB good "
                                                       "with both feet','CB "
                                                       'with good with headers '
                                                       "in tight spaces'):\n"
                                                       '            '
                                                       'self.assertFalse(metrics(parse(q)))\n'
                                                       '    def '
                                                       'test_existing_threshold_and_followup(self):\n'
                                                       '        '
                                                       "p=parse('defender in "
                                                       'Serie A 2025/26 under '
                                                       '24 with good with the '
                                                       'feet and top 10% '
                                                       "headers won rate')\n"
                                                       '        '
                                                       "self.assertEqual(metrics(p),{P:('highest',20),A:('highest',10)})\n"
                                                       '        '
                                                       "self.assertEqual((p['season'],p['leagues'],p['max_age']),('2526',['ita'],23))\n"
                                                       "        f=parse('also "
                                                       "interceptions',previous=p);self.assertEqual(f['role'],'Centre-back');self.assertEqual(metrics(f)[A],('highest',10))\n"
                                                       '    def '
                                                       'test_generic_defender_not_inferred_from_other_context(self):\n'
                                                       '        for q in '
                                                       "('midfielder with good "
                                                       "with the feet','player "
                                                       'who beats a '
                                                       "defender','winger who "
                                                       "beats a defender'):\n"
                                                       '            '
                                                       "self.assertFalse(any('Assumed "
                                                       "Centre-back' in w for "
                                                       'w in '
                                                       "parse(q)['warnings']))\n"
                                                       'if '
                                                       "__name__=='__main__':unittest.main()\n"}

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def install(root, dry_run=False):
    root=Path(root).resolve()
    if not (root/'streamlit_app_v4.py').is_file():
        raise SystemExit('Run this from the ScoutIQ project root.')
    changes=[]
    for name, text in PAYLOAD.items():
        p=root/name
        if not p.parent.is_dir(): raise SystemExit(f'Missing directory: {p.parent}')
        compile(text,name,'exec')
        raw=p.read_bytes() if p.exists() else None
        if raw is not None:
            current=raw.decode('utf-8-sig').replace('\r\n','\n')
            if current==text: continue
            if name not in BASELINE or digest(current) not in BASELINE[name]:
                raise SystemExit(f'Unexpected local edits in {name}; no files changed.')
        elif name in BASELINE:
            raise SystemExit(f'Missing baseline {name}; no files changed.')
        rendered=text.replace('\n','\r\n') if raw and b'\r\n' in raw else text
        encoded=rendered.encode('utf-8-sig' if raw and raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
        changes.append((p,name,raw,encoded))
    if not changes:
        print('Already installed.');return
    for _,name,_,_ in changes: print('Would update:' if dry_run else 'Updating:',name)
    if dry_run: return
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_natural_scouting_backup_'))
    for _,name,raw,_ in changes:
        if raw is not None:
            dst=backup/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
    applied=[]
    try:
        for p,name,raw,encoded in changes:
            tmp=p.with_name(p.name+'.idiom-tmp')
            try:
                tmp.write_bytes(encoded);tmp.replace(p)
                applied.append((p,raw))
            finally:
                if tmp.exists():tmp.unlink()
    except Exception:
        for p,raw in reversed(applied):
            if raw is None:p.unlink(missing_ok=True)
            else:p.write_bytes(raw)
        raise
    print('Installed. Backup:',backup)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();install(Path(__file__).resolve().parent,args.dry_run)
