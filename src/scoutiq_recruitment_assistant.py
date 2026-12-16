"""Natural-language interpretation only; player retrieval remains in the existing engine."""
from copy import deepcopy
import unicodedata
from difflib import get_close_matches
from functools import lru_cache
import math
import re
from src.scoutiq_recruitment_vocabulary import REGISTRY_ALIASES, METRIC_TERMS, AMBIGUOUS_RATES, UNSUPPORTED_TERMS

from src.scoutiq_recruitment_context import contextual_roles
from src.scoutiq_recruitment_concepts import attribute_concepts, UNMEASURED_QUALIFIED_CONCEPTS, FOOTBALL_IDIOM_PHRASES
from src.scoutiq_recruitment_semantics import expand_coordination, default_direction, concept_direction

DEFAULT_REQUIRED_PERCENT = 20

ROLES=('Goalkeeper','Centre-back','Full-back','Wide defensive role','Defensive midfielder','Central midfielder','Attacking midfielder','Winger','Striker')
ROLE_ALIASES={
 'Goalkeeper':('goalkeeper','keeper','gk'), 'Centre-back':('centre back','center back','central defender','cb'),
 'Full-back':('full back','fullback','left back','right back','lb','rb'),
 'Wide defensive role':('wing back','wingback','lwb','rwb','wide defensive role'),
 'Defensive midfielder':('defensive midfielder','holding midfielder','cdm','dm','number six'),
 'Central midfielder':('central midfielder','centre midfielder','center midfielder','cm','box to box','number eight'),
 'Attacking midfielder':('attacking midfielder','cam','am','number ten'),
 'Winger':('winger','wide forward','left wing','right wing','lw','rw'),
 'Striker':('striker','centre forward','center forward','cf','st','number nine')}
# Aliases are statistical proxies, never evidence of off-ball/mental/physical attributes.
ALIASES={
 'progressive_passes_p90':('progressive passing','progressive passes','progresses the ball','ball progression'),
 'key_passes_p90':('chance creation','creates chances','key passes','creative','playmaker'),
 'xa_p90':('expected assists','xa'), 'assists_p90':('assists',),
 'xg_p90':('expected goals','xg'), 'npxg_p90':('non penalty xg','non penalty expected goals','npxg'),
 'non_penalty_goals_p90':('non penalty goals',), 'goals_p90':('goal scoring','goalscorer','goal scorer','goals','scores goals'),
 'shots_p90':('shooting volume','shots'), 'shots_on_target_p90':('shots on target',),
 'passes_p90':('passing volume','passes per 90'), 'passes_final_third_p90':('final third passes','passes into final third'),
 'passes_into_box_p90':('passes into box','passes into the box'),
 'pass_accuracy_pct_benchmark':('pass accuracy','passing accuracy','pass completion','accurate passing','accurate with the ball','accurate on the ball','passes accurately'),
 'crosses_completed_p90':('completed crosses','crossing','crosses'),
 'cross_accuracy_pct_benchmark':('cross accuracy','crossing accuracy'),
 'long_balls_completed_p90':('long balls','long passing','long ball distribution'),
 'dribbles_completed_p90':('dribbling','dribbles','take ons','ball carrying'),
 'dribble_success_pct_benchmark':('dribble success','dribbling success'),
 'tackles_won_p90':('tackles won','tackling','wins tackles','defensive contribution','defensive work'),
 'interceptions_p90':('interceptions','intercepting','reads passes'),
 'ball_recoveries_p90':('ball recoveries','recoveries','winning the ball'),
 'aerial_success_pct_benchmark':('aerial success','aerial win rate','aerial ability','good in the air'),
 'aerials_won_p90':('aerials won','aerial duels won'),
 'dispossessed_p90':('dispossessions','dispossessed','loses possession'),
 'miscontrols_p90':('miscontrols','poor control'),
 'fouls_committed_p90':('fouls committed','commits fouls','fouls'),
 'saves_p90':('saves','shot stopping'), 'claims_p90':('claims','claiming crosses'),
 'keeper_sweeper_p90':('sweeper keeper','sweeping'),
 'errors_leading_to_shot_p90':('errors leading to shots',),
 'errors_leading_to_goal_p90':('errors leading to goals',)}
DEFAULT_LOW={'dispossessed_p90','miscontrols_p90','fouls_committed_p90','errors_leading_to_shot_p90','errors_leading_to_goal_p90'}
UNSUPPORTED=('pace','fast','speed','acceleration','sprint','strength','physical','height','tall','left foot','right foot','preferred foot','pressing','press resistant','press resistance','off ball','work rate','leadership','mentality','potential','transfer fee','salary','contract','availability','injury','injuries','market value','weak foot','nationality','homegrown','personality','aggression','stamina','creativity under pressure')


def normalize(s):
    s=unicodedata.normalize('NFKC',s).lower().replace('’',"'")
    # Expand ordinary subject contractions, not negation or statistical abbreviations.
    s=re.sub(r"\bi'm\b", 'i am', s)
    s=re.sub(r"\b(we|you|they)'re\b", r'\1 are', s)
    s=re.sub(r"\b(i|we|you|they)'d like\b", r'\1 would like', s)
    s=re.sub(r'(?<!\w)g\s*[+/&]\s*a(?!\w)', 'g+a', s)
    s=re.sub(r'\s*\+\s*', ' + ', s)
    s=re.sub(r'\bper90\b','per 90',s)
    return re.sub(r'\s+',' ',re.sub(r'[-–—/]', ' ',s)).strip()


@lru_cache(maxsize=8192)
def _phrase_pattern(phrase):
    return re.compile(r'(?<!\w)'+re.escape(normalize(phrase))+r'(?!\w)')


def _match(s,phrase):
    return _phrase_pattern(phrase).search(s)


def integer(x, lo, hi, label):
    if type(x) is not int or not lo<=x<=hi:
        raise ValueError(f'{label} must be an integer from {lo} to {hi}')
    return x


def validate_plan(plan, roles, seasons, leagues, metrics):
    """Fail closed on malformed/unknown model output. No executable text accepted."""
    fields={'role','season','leagues','max_age','min_minutes','top_k','features','warnings'}
    if not isinstance(plan,dict) or set(plan)!=fields: raise ValueError('Unexpected search plan fields')
    role,season=plan['role'],plan['season']
    if role is not None and (not isinstance(role,str) or role not in roles): raise ValueError('Unknown recorded role')
    if season is not None and (not isinstance(season,str) or season not in seasons): raise ValueError('Unknown season')
    l=plan['leagues']
    if not isinstance(l,list) or any(not isinstance(c,str) or c not in leagues for c in l) or len(l)!=len(set(l)): raise ValueError('Unknown or repeated competition')
    age=plan['max_age']
    if age is not None: integer(age,15,60,'Maximum age')
    integer(plan['min_minutes'],1,10000,'Minimum minutes'); integer(plan['top_k'],1,100,'Result count')
    fs=plan['features']; seen=set()
    if not isinstance(fs,list) or len(fs)>8: raise ValueError('At most eight metrics')
    for f in fs:
        if not isinstance(f,dict) or set(f)!={'metric','direction','weight','required_percent'}: raise ValueError('Unexpected metric settings')
        m=f['metric']; d=f['direction']; w=f['weight']; p=f['required_percent']
        if not isinstance(m,str) or m not in metrics or m in seen: raise ValueError('Unknown or repeated metric')
        if d not in ('highest','lowest'): raise ValueError('Invalid direction')
        if isinstance(w,bool) or not isinstance(w,(int,float)) or not math.isfinite(w) or not 1<=w<=10: raise ValueError('Importance must be 1–10')
        integer(p,0,100,'Mandatory top/bottom percent'); seen.add(m)
    warnings=plan['warnings']
    if not isinstance(warnings,list) or len(warnings)>15 or any(not isinstance(w,str) or not w.strip() or len(w)>300 for w in warnings): raise ValueError('Invalid interpretation notes')
    return plan


# Additional vocabulary: explicit aliases, not claims of tactical or physical ability.
ROLE_EXTRA = {
 'Goalkeeper':('goalie','goal keepers','goalkeepers','sweeper keeper','sweeper keepers','sweeper goalkeeper','sweeper goalkeepers','sweeper goalie','sweeper goalies','ball playing goalkeeper','ball playing keeper'),
 'Centre-back':('centre backs','center backs','centreback','centerback','central defenders','ball playing defender','ball playing centre back','ball playing center back','stopper centre back'),
 'Full-back':('full backs','fullbacks','left backs','right backs','inverted fullback','inverted full back'),
 'Wide defensive role':('wing backs','wingbacks','wide defender','wide defenders'),
 'Defensive midfielder':('defensive midfielders','holding midfielders','holding mid','anchor midfielder','anchor man','regista','number 6','no 6'),
 'Central midfielder':('central midfielders','central mid','box to box midfielder','box to box midfielders','number 8','no 8','mezzala'),
 'Attacking midfielder':('attacking midfielders','attacking mid','number 10','no 10','trequartista'),
 'Winger':('wingers','wide forwards','inverted winger','inverted wingers','inside forward','inside forwards','wide attacker'),
 'Striker':('strikers','centre forwards','center forwards','number 9','no 9','false nine','false 9','target man','target forward','poacher','pressing forward'),
}
EXTRA = {
 'progressive_passes_p90':('progressive passer','forward progression','line breaking passes','line breaking passing'),
 'key_passes_p90':('chance creator','chance creators','creative passing','creates opportunities','key passing','chance creating'),
 'xa_p90':('expected assist','expected assists per 90'),
 'assists_p90':('assisting','provides assists'),
 'xg_p90':('expected goal output','expected goals per 90'),
 'npxg_p90':('non penalty expected goal output','non penalty xg per 90'),
 'goals_p90':('scoring rate','goals per 90','goal output','scoring goals'),
 'non_penalty_goals_p90':('open play scoring','non penalty scoring'),
 'npg_minus_npxg_p90':('non penalty goals above expected','non penalty finishing overperformance','finishing above expected'),
 'assists_minus_xa_p90':('assists above expected',),
 'goal_assists_p90':('goal contributions','goals and assists','goals plus assists','g+a'),
 'goals':('total goals','goals total','season goals'), 'assists':('total assists','assists total','season assists'),
 'xg':('total xg','season xg'), 'xa':('total xa','season xa'), 'goal_assists':('total goal contributions','season goal contributions'),
 'shots_p90':('shot volume','shoots often','shooting frequency'),
 'shots_on_target_p90':('on target shots',),
 'shots_inside_box_p90':('shots in the box','box shots','shots inside the box'),
 'shot_on_target_pct_benchmark':('shot accuracy','shooting accuracy','on target percentage','on target rate'),
 'big_chances_p90':('big chances','big scoring chances'),
 'big_chances_created_p90':('big chances created','creates big chances','clear cut chances created'),
 'big_chances_missed_p90':('big chances missed','missed big chances'),
 'passes_p90':('passing involvement','pass volume','high volume passing','pass attempts'),
 'passes_completed_p90':('completed passes','successful passes'),
 'touches_p90':('touches','touch volume','involvement on the ball'),
 'passes_final_third_p90':('final third entries by passing','passing into the final third','passes into the final third'),
 'passes_into_box_p90':('box entries by passing','penalty area passes','passes into penalty area'),
 'pass_accuracy_pct_benchmark':('passing precision','passing completion','pass completion rate','pass completion percentage','passing percentage'),
 'crosses_completed_p90':('successful crosses','cross delivery','accurate crosses'),
 'cross_accuracy_pct_benchmark':('cross completion','cross success rate','crossing success'),
 'through_balls_completed_p90':('through balls','through passes','successful through balls'),
 'through_ball_accuracy_pct_benchmark':('through ball accuracy','through ball completion'),
 'long_balls_completed_p90':('successful long passes','completed long balls','long pass volume','switches of play'),
 'long_ball_accuracy_pct_benchmark':('accurate long passing','long passing accuracy','long pass accuracy','long ball accuracy','long ball completion'),
 'dribbles_p90':('dribble attempts','attempted dribbles','take on attempts'),
 'dribbles_completed_p90':('successful dribbles','completed dribbles','successful take ons','beats opponents','beats defenders'),
 'dribble_success_pct_benchmark':('dribble success rate','take on success','dribbling efficiency','one on one dribbling'),
 'fouls_won_p90':('fouls won','draws fouls','wins fouls'),
 'dispossessed_p90':('losing the ball','loses the ball','times dispossessed','ball losses from dispossession'),
 'miscontrols_p90':('bad touches','miscontrol','poor touches'),
 'tackles_p90':('tackle volume','tackles attempted','tackle attempts'),
 'tackles_won_p90':('successful tackles','won tackles','tackles successfully'),
 'tackle_success_pct_benchmark':('tackle success','tackling success','tackle win rate','tackle efficiency'),
 'interceptions_p90':('intercepts passes','pass interceptions'),
 'clearances_p90':('clearances','clears the ball'),
 'shot_blocks_p90':('shot blocks','blocks shots','blocked shots defensively'),
 'pass_blocks_p90':('pass blocks','blocks passes'),
 'ball_recoveries_p90':('recovers the ball','ball recovery','recovers possession','regains possession','regains'),
 'aerials_p90':('aerial duels','aerial duel volume','aerial challenges'),
 'aerials_won_p90':('wins aerial duels','won aerial challenges','aerial wins'),
 'aerial_success_pct_benchmark':('aerial dominance','aerial duel success','aerial duel win rate','dominant in the air','aerially dominant','aerial win percentage'),
 'dribbled_past_p90':('dribbled past','beaten by dribbles','beaten one on one'),
 'fouls_committed_p90':('foul count','foul rate','concedes fouls'),
 'yellow_cards_p90':('yellow cards','bookings','cautions'),
 'red_cards_p90':('red cards','send offs','dismissals'),
 'errors_leading_to_shot_p90':('shot leading errors','mistakes leading to shots'),
 'errors_leading_to_goal_p90':('goal leading errors','mistakes leading to goals'),
 'saves_p90':('save volume','makes saves','shot saves'),
 'claims_p90':('cross claims','high claims','claims crosses'),
 'claims_failed_p90':('failed claims','missed claims'),
 'punches_p90':('punches','punching crosses'),
 'keeper_sweeper_p90':('sweeper actions','sweeping actions','sweeping keeper'),
 'smothers_p90':('smothers','smothering'),
 'keeper_pickups_p90':('keeper pickups','goalkeeper pickups'),
 'goal_kicks_p90':('goal kicks',), 'keeper_throws_p90':('keeper throws','goalkeeper throws'),
}
# Multi-metric suggestions have equal weight unless explicitly emphasized.
GROUPS = {
 'ball playing defender':('progressive_passes_p90','pass_accuracy_pct_benchmark'),
 'ball playing centre back':('progressive_passes_p90','pass_accuracy_pct_benchmark'),
 'ball playing center back':('progressive_passes_p90','pass_accuracy_pct_benchmark'),
 'ball playing':('progressive_passes_p90','pass_accuracy_pct_benchmark'),
 'clinical striker':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),
 'clinical finisher':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),
 'clinical finishing':('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark'),
 'creative midfielder':('key_passes_p90','xa_p90','big_chances_created_p90'),
 'creative playmaker':('key_passes_p90','xa_p90','big_chances_created_p90'),
 'deep lying playmaker':('progressive_passes_p90','key_passes_p90','pass_accuracy_pct_benchmark'),
 'regista':('progressive_passes_p90','pass_accuracy_pct_benchmark','long_balls_completed_p90'),
 'box to box':('progressive_passes_p90','ball_recoveries_p90','tackles_won_p90'),
 'ball winner':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'ball winning':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defensive contribution':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defensive work':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'can defend':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'good defensively':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defensively strong':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defends well':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'good defender':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defensive ability':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'defensive output':('tackles_won_p90','interceptions_p90','ball_recoveries_p90'),
 'link up play':('key_passes_p90','pass_accuracy_pct_benchmark'),
 'link up passing':('key_passes_p90','pass_accuracy_pct_benchmark'),
 'one on one winger':('dribbles_completed_p90','dribble_success_pct_benchmark'),
 'inverted winger':('dribbles_completed_p90','shots_inside_box_p90'),
 'inside forward':('dribbles_completed_p90','shots_inside_box_p90'),
 'target man':('aerials_won_p90','aerial_success_pct_benchmark'),
 'target forward':('aerials_won_p90','aerial_success_pct_benchmark'),
 'poacher':('non_penalty_goals_p90','shots_inside_box_p90','npxg_p90'),
 'false nine':('key_passes_p90','pass_accuracy_pct_benchmark'),
 'false 9':('key_passes_p90','pass_accuracy_pct_benchmark'),
 'low risk defender':('errors_leading_to_shot_p90','errors_leading_to_goal_p90','dispossessed_p90'),
 'ball retention':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'keeps possession':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'retains possession':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'retains the ball':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'keeps the ball':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'ball security':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'possession retention':('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90'),
 'protects the ball':('dispossessed_p90','miscontrols_p90'),
 'ball control':('miscontrols_p90','dispossessed_p90'),
 'ball losses':('dispossessed_p90','miscontrols_p90'),
 'turnovers':('dispossessed_p90','miscontrols_p90'),
 'errors':('errors_leading_to_shot_p90','errors_leading_to_goal_p90'),
 'mistakes':('errors_leading_to_shot_p90','errors_leading_to_goal_p90'),
 'secure in possession':('dispossessed_p90','miscontrols_p90'),
 'avoids losing possession':('dispossessed_p90','miscontrols_p90'),
 'rarely loses the ball':('dispossessed_p90','miscontrols_p90'),
 'disciplined':('fouls_committed_p90','yellow_cards_p90','red_cards_p90'),
 'sweeper keeper':('keeper_sweeper_p90','long_ball_accuracy_pct_benchmark'),
 'distribution from goal':('long_ball_accuracy_pct_benchmark','pass_accuracy_pct_benchmark'),
}
# Broader natural-language attribute families reuse existing proxy semantics.
# Keep established mappings authoritative if an alias already exists.
for _phrase, _metrics in attribute_concepts().items():
    GROUPS.setdefault(_phrase, _metrics)
# Adverse named concepts use literal high/low meaning relative to losses,
# not quality of retention. Unqualified recruitment still favors fewer.
ADVERSE_CONCEPTS={'ball losses','turnovers','errors','mistakes'}
DEFAULT_LOW.update(('big_chances_missed_p90','dribbled_past_p90','yellow_cards_p90','red_cards_p90','claims_failed_p90'))
UNSUPPORTED += ('quick','explosive','agile','agility','athletic','athleticism','physicality','short','strong in the tackle','composure','decision making','decision maker','vision','intelligence','positioning','anticipation','teamwork','experience','experienced','veteran','injury prone','injury free','free agent','free agents','wages','budget','cheap','affordable','release clause','contract expiry','current form','recent form','last five games','last 5 games','last season','this season','pressing forward','high press','counter pressing','press resistance','tracking back','defensive positioning','inverted fullback','inverted full back','weaknesses','home grown','homegrown','national','international caps','save percentage','save rate','clean sheets','goals prevented','post shot xg','psxg','minutes per goal','at home','away games','per match','minimum age','at least aged','older than','age between')
LEAGUE_ALIASES = {'premier league':('epl','english premier league','english top flight'), 'serie a':('italian serie a','italian top flight'), 'la liga':('laliga','spanish la liga','primera division'), 'bundesliga':('german bundesliga','german top flight'), 'ligue 1':('french ligue 1','ligue one','french top flight'), 'eredivisie':('dutch eredivisie',), 'primeira liga':('liga portugal','portuguese league'), 'championship':('efl championship','english championship')}


# Distinguish successful-event volume from success fractions. Generate surface
# forms from small, explicit football noun/verb families instead of fuzzy matching
# a short phrase to whichever metric happens to have a similar spelling.
SPOKEN_ALIASES = {
    'interceptions_p90': ('interception', 'intercepts the ball', 'intercept passes', 'intercept the ball', 'interception rate'),
    'aerials_won_p90': ('headers won', 'header won', 'wins headers', 'win headers', 'winning headers', 'won headers', 'headed duels won', 'headers won per 90', 'aerial battles won', 'wins a lot of headers'),
    'aerials_p90': ('aerial contests', 'aerial battles', 'aerial duels contested'),
    'tackles_won_p90': ('wins tackles', 'winning tackles', 'tackle won', 'won tackle'),
    'tackles_p90': ('tackle', 'tackling volume'),
    'clearances_p90': ('clearance', 'clears danger'),
    'ball_recoveries_p90': ('recovering possession', 'winning possession back', 'wins possession back', 'wins the ball back'),
    'key_passes_p90': ('key pass', 'creates scoring chances', 'sets up chances', 'sets up teammates'),
    'progressive_passes_p90': ('progressive pass', 'progresses possession', 'moves the ball forward', 'passes the ball forward progressively'),
    'passes_into_box_p90': ('passes into the penalty area', 'passing into the box'),
    'dribbles_completed_p90': ('beats a man', 'beats his man', 'beating defenders', 'completed take ons'),
    'non_penalty_goals_p90': ('non penalty goal',),
    'goals_p90': ('goal scoring output', 'finds the net'),
    'errors_leading_to_goal_p90': ('errors leading to a goal', 'mistakes leading to a goal', 'error leading to goal'),
    'errors_leading_to_shot_p90': ('errors leading to a shot', 'error leading to shot'),
    'pass_accuracy_pct_benchmark': ('keeps passes accurate', 'completes most passes', 'completes most of his passes', 'completes most of their passes'),
    'aerial_success_pct_benchmark': ('wins most headers', 'wins most of his headers', 'wins most of their headers', 'wins most aerial duels', 'wins most of his aerial duels', 'wins most of their aerial duels', 'wins a high percentage of headers', 'wins a high percentage of his headers', 'wins a high percentage of their headers', 'wins a high percentage of aerial duels', 'wins a high percentage of his aerial duels', 'wins a high percentage of their aerial duels'),
    'tackle_success_pct_benchmark': ('wins most tackles', 'wins most of his tackles', 'wins most of their tackles'),
    'dribble_success_pct_benchmark': ('completes most dribbles', 'completes most of his dribbles', 'completes most of their dribbles'),
}
# Nouns, outcome terms and success-specific wording; rate alone is deliberately
# not accepted for volumes where it could mean events per 90.
RATE_FAMILIES = {
    'aerial_success_pct_benchmark': (('header','headers','heading duel','heading duels','headed duel','headed duels','aerial','aerials','aerial duel','aerial duels','aerial challenge','aerial challenges','aerial battle','aerial battles'), ('win','won','winning','success','successful'), ('won','winning','successful')),
    'tackle_success_pct_benchmark': (('tackle','tackles','tackling'), ('win','won','winning','success','successful'), ('won','successful')),
    'dribble_success_pct_benchmark': (('dribble','dribbles','dribbling','take on','take ons'), ('completion','completed','success','successful','win','won'), ('completed','successful','won')),
    'pass_accuracy_pct_benchmark': (('pass','passes','passing'), ('completion','completed','success','successful','accuracy'), ('completed','successful')),
    'cross_accuracy_pct_benchmark': (('cross','crosses','crossing'), ('completion','completed','success','successful','accuracy'), ('completed','successful')),
    'long_ball_accuracy_pct_benchmark': (('long pass','long passes','long passing','long ball','long balls'), ('completion','completed','success','successful','accuracy'), ('completed','successful')),
    'through_ball_accuracy_pct_benchmark': (('through pass','through passes','through ball','through balls'), ('completion','completed','success','successful','accuracy'), ('completed','successful')),
    'shot_on_target_pct_benchmark': (('shot','shots'), ('on target',), ('on target',)),
}


def _rate_aliases():
    # Every generated phrase has a metric-specific noun AND an outcome. A plain
    # 'headers won' remains a volume; 'headers won %' becomes a ratio.
    out=[]
    for metric,(nouns,outcomes,qualifiers) in RATE_FAMILIES.items():
        for noun in nouns:
            for result in outcomes:
                for unit in ('rate','percentage','percent','%','ratio'):
                    out.append((f'{noun} {result} {unit}',(metric,)))
                    out.append((f'{result} {noun} {unit}',(metric,)))
                    # Natural inverted phrasing, e.g. win rate in aerial duels.
                    for prep in ('in','on','for'):
                        out.append((f'{result} {unit} {prep} {noun}',(metric,)))
            for result in qualifiers:
                for unit in ('percentage','percent','proportion','%'):
                    out.append((f'{unit} of {noun} {result}',(metric,)))
                    out.append((f'{unit} of {result} {noun}',(metric,)))
    # Compositional spoken success forms: explicitly require a success or
    # proportion cue; a bare plural event is never promoted to a ratio.
    for metric,nouns,verbs in (
        ('aerial_success_pct_benchmark',('headers','aerial duels','aerial challenges'),('wins','winning','win')),
        ('tackle_success_pct_benchmark',('tackles',),('wins','winning','win','completes')),
        ('dribble_success_pct_benchmark',('dribbles','take ons'),('completes','completing','wins','winning')),
        ('pass_accuracy_pct_benchmark',('passes',),('completes','completing','complete')),
        ('cross_accuracy_pct_benchmark',('crosses',),('completes','completing','complete')),
        ('long_ball_accuracy_pct_benchmark',('long balls','long passes'),('completes','completing','complete')),
        ('through_ball_accuracy_pct_benchmark',('through balls','through passes'),('completes','completing','complete')),
    ):
        for noun in nouns:
            for verb in verbs:
                for portion in ('most','most of','a high percentage of','a high proportion of','the majority of'):
                    for owner in ('','his ','her ','their '):
                        out.append((f'{verb} {portion} {owner}{noun}',(metric,)))
    return tuple(dict.fromkeys(out))


RATE_ALIASES=_rate_aliases()
# Do not accidentally interpret an unsupported specialised metric as its broad
# parent (e.g. headed goals as all goals, save rate as save volume).
UNSUPPORTED_METRIC_PHRASES=(
    'header goals','headed goals','goals from headers','headers on target','headed shots','header accuracy','heading accuracy','heading goals',
    'save percentage','save rate','save success rate','save ratio','interception percentage','interceptions percentage','interception success rate','interceptions success rate',
    'pressing success rate','pass speed','passing speed','goals prevented','post shot xg','post shot expected goals',
)


def _unparsed_fragments(q, hits, role_hits, league_hits):
    """Conservative coverage aid, not full grammar or proof of understanding.

    Mask recognized spans and common search syntax; surface remaining meaningful
    words together in one compact note. Keep unknown attributes visible even
    when another clause has successfully produced a metric.
    """
    chars=list(q)
    for a,b,*_ in [*hits,*role_hits,*league_hits]:
        chars[a:b]=' '*(b-a)
    rest=''.join(chars)
    syntax=(r'\b(?:latest recorded season|latest available season|all leagues|all competitions|any league|any competition|no league restriction|no age limit|any age|minimum minutes|maximum minutes|result count|maximum age|minimum age|age limit|years? old|positional minutes|per 90|per ninety|at least|at most|younger than|older than|more than|less than|or younger|or under|and under|and younger|focus on|looking for|give me|find me|i am|i want|we need|would like|who can|who has|who is|who are|he can|she can|they can|known ended careers|season start|top flight)\b')
    rest=re.sub(syntax,' ',rest)
    rest=re.sub(r'(?<!\w)(?:u\s*)?\d[\d,]*(?:\.\d+)?(?:\s*%)?(?!\w)',' ',rest)
    fillers=set('a an the of in on to for from with and or but plus as also well at is are be being been have has had can could should would who which that this those these i we you he she they his her their my our me us it player players candidate candidates target targets looking look search find show return give want need prefer please good great better best high higher highest low lower lowest few fewer most least strong poor weak bad limited excellent elite exceptional solid decent respectable effective very really quite especially only young wonderkid wonderkids youth prospect prospects under over below above max min minimum maximum age aged season seasons year years yo minutes mins played play playing recorded latest available top bottom percentage percent weight importance priority prioritise prioritize prioritising prioritizing emphasise emphasize remove drop ignore forget exclude include add switch change increase decrease reduce relax clear no not without avoid more less important different settings set limit requirement requirements filter filters restriction restrictions all any both match matches per ninety rate'.split())
    pieces=[]
    for clause in re.split(r'[,;.!?]|\b(?:and|but|with|plus)\b',rest):
        words=re.findall(r"[a-z]+(?:'[a-z]+)?",clause)
        remaining=[w for w in words if w not in fillers]
        if remaining: pieces.append(' '.join(remaining))
    return list(dict.fromkeys(pieces))[:6]


@lru_cache(maxsize=24)
def _phrase_index(vocabulary):
    """Index normalized phrases by their first token, preserving precedence."""
    index={}; seen=set()
    for phrase,value in vocabulary:
        norm=normalize(phrase)
        if not norm or norm in seen: continue
        first=re.match(r'\w+|[^\w\s]',norm)
        if first is None: continue
        seen.add(norm)
        index.setdefault(first.group(),[]).append((norm,phrase,value))
    return index


def _all_hits(q, vocabulary):
    hits=[]; index=_phrase_index(tuple(vocabulary))
    # Visit only plausible starting tokens, instead of scanning the whole
    # query separately with thousands of regex objects. Enforce the same
    # word boundaries and exact normalized text as the original matcher.
    for token in re.finditer(r'\w+|[^\w\s]',q):
        start=token.start()
        if start and re.match(r'\w',q[start-1]): continue
        for norm,phrase,value in index.get(token.group(),()):
            end=start+len(norm)
            if q.startswith(norm,start) and (end==len(q) or not re.match(r'\w',q[end])):
                hits.append((start,end,phrase,value))
    accepted=[]
    for hit in sorted(hits,key=lambda h:(-(h[1]-h[0]),h[0])):
        if not any(hit[0]<b and a<hit[1] for a,b,_,_ in accepted): accepted.append(hit)
    return sorted(accepted,key=lambda h:h[0])


def _warn(warnings, message):
    if message not in warnings: warnings.append(message[:300])


@lru_cache(maxsize=12)
def _language_vocabulary(metric_labels):
    vocabulary=[(a,r) for r in ROLES for a in ROLE_ALIASES[r]+ROLE_EXTRA[r]]
    mv=[(a,(m,)) for m,aliases in ALIASES.items() for a in aliases]+[(a,(m,)) for m,aliases in EXTRA.items() for a in aliases]
    mv=[(a,(m,)) for a,(m,) in mv if normalize(a) not in GROUPS]+list(GROUPS.items())
    mv.extend((a,(m,)) for m,aliases in SPOKEN_ALIASES.items() for a in aliases)
    mv.extend(RATE_ALIASES)
    # Registry vocabulary takes priority over legacy aliases of identical text;
    # preserve deliberately defined multi-metric archetypes and longer matching.
    groups_normalized={normalize(a) for a in GROUPS}
    new=[(a,ms) for a,ms in REGISTRY_ALIASES if normalize(a) not in groups_normalized]
    mv=new+mv
    # Include every available metric's readable label, except unsuffixed season totals
    # which could collide with per-90 aliases. Explicit 'total' is always required.
    if metric_labels:
        for m,label in metric_labels:
            if isinstance(label,str) and len(label)>2 and m not in ('goals','assists','xg','xa','goal_assists'):
                mv.append((label,(m,)))
    words={normalize(a) for a,_ in vocabulary+mv if len(normalize(a))>=7 and normalize(a).isalpha()}
    # Restrict corrections to one edit, unique match; never modify numbers or known words.
    known={w for a,_ in vocabulary+mv for w in normalize(a).split()}
    return tuple(vocabulary), tuple(mv), tuple(sorted(words)), frozenset(known)


def offline_plan(query, roles, seasons, league_labels, metrics, *, previous=None):
    """Local deterministic English interpreter. Only explicit follow-up changes replace settings."""
    if not isinstance(query,str) or not 1<=len(query.strip())<=2000:
        raise ValueError('Query must contain 1–2000 characters')
    q=normalize(query); warnings=[]
    if previous is not None:
        plan=deepcopy(validate_plan(previous,roles,seasons,league_labels,metrics))
        plan['warnings']=[]
    else:
        plan=dict(role=None,season=None,leagues=[],max_age=None,min_minutes=900,top_k=20,features=[],warnings=[])
    def note(msg): _warn(warnings,msg)
    # Modest typo tolerance: unique close spelling of a long single-word alias only.
    labels=tuple(metrics.items()) if hasattr(metrics,'items') else ()
    # Only actual text labels are relevant (callers may pass metric metadata).
    vocabulary,mv,words,known=_language_vocabulary(tuple((m,label) for m,label in labels if isinstance(label,str)))
    def fix(m):
        word=m.group()
        if word in known or word in {'looking','searching','something','anything','someone','somebody','football','recruitment','recruiting','finding','wanting','interesting','excellent','exceptional','preferably','preferred','available','availability','including','excluding','position','positions','requirements','minimum','maximum','defensive','attacking','creative','player','players','stronger','weaker','percentage','percentile','contribution','contributions','involvement','involvements'}: return word
        candidates=get_close_matches(word,words,n=3,cutoff=.83)
        def one_edit(a,b):
            if len(a)==len(b): return sum(x!=y for x,y in zip(a,b))==1 or any(a[:i]+a[i+1]+a[i]+a[i+2:]==b for i in range(len(a)-1))
            if abs(len(a)-len(b))!=1: return False
            x,y=sorted((a,b),key=len); return any(y[:i]+y[i+1:]==x for i in range(len(y)))
        matches=[c for c in candidates if one_edit(word,c)]
        if word not in known and len(matches)==1:
            note(f'Possible spelling correction: {word} → {matches[0]}. Verify the interpretation.'); return matches[0]
        return word
    q=re.sub(r'\b[a-z]{7,}\b',fix,q)
    q, coordination_notes=expand_coordination(q)
    for msg in coordination_notes: note(msg)
    rh=[h for h in _all_hits(q,vocabulary) if not (h[2]=='am' and re.search(r'\bi\s*$',q[:h[0]]))]
    rejected_roles=[h for h in rh if re.search(r'\b(?:not|no|without|avoid|exclude|rather than|instead of)\s+(?:(?:a|an|the)\s+)?$',q[max(0,h[0]-55):h[0]])]
    if rejected_roles:
        note('Negated recorded position mentioned; confirm the intended position. No excluded role was selected.')
        rh=[h for h in rh if h not in rejected_roles]
    proposals=contextual_roles(q)
    # A noun within a contextual predicate (e.g. 'striker' in 'behind the
    # striker') is not itself the requested role. Never mask an explicit role
    # outside that predicate. The noun in an explicit 'central midfielder'
    # remains authoritative even when the player is described as sitting deep.
    predicate_spans=[span for _,spans in proposals if len(spans)>1 for span in spans[1:]]
    rh=[h for h in rh if not any(a<=h[0] and h[1]<=b for a,b,_,_ in predicate_spans)]
    found=list(dict.fromkeys(r for _,_,_,r in rh))
    inferred=list(dict.fromkeys(r for r,_ in proposals))
    if found:
        plan['role']=found[0] if len(found)==1 and found[0] in roles else None
        if plan['role'] is None: note('Multiple or unavailable recorded roles mentioned; choose one manually.')
        elif any(r!=plan['role'] for r in inferred):
            independent=any(r!=plan['role'] and not any(a<h[1] and h[0]<b for h in rh if h[3]==plan['role']) for r,spans in proposals for a,b,_,_ in spans[:1])
            if independent:
                plan['role']=None
                note('Explicit and contextual descriptions refer to different roles; choose a recorded role manually.')
            else:
                note('Tactical description suggests '+', '.join(inferred)+', but the explicit recorded role is retained. Review the intended role; positioning is not directly measured.')
        elif inferred: note('Contextual role description matches the selected role; actual tactical positioning is not directly measured.')
    elif inferred:
        plan['role']=inferred[0] if len(inferred)==1 and inferred[0] in roles else None
        if plan['role'] is None: note('Conflicting or unavailable contextual role suggestions; choose a recorded role manually.')
        else: note(f'Contextual role suggestion: {plan["role"]}. The requested tactical positioning is not directly measured; confirm this recorded-role proxy.')
    elif previous is None:
        # Broad defender requests are common in scouting conversations. Suggest
        # centre-back only for a leading target noun, not a defender mentioned
        # inside a tactical predicate or a negated/alternative request.
        generic = re.match(r"^(?:(?:i am looking for|i need|i want|we need|we want|looking for|searching for|find me|find|give me|show me|need|want)\s+)?(?:a |an |the )?(?P<role>defenders?)\b", q)
        if (generic and 'Centre-back' in roles and not rejected_roles
                and not re.search(r'\b(?:or|either|rather than|instead of)\b', q)):
            plan['role']='Centre-back'
            rh.append((generic.start('role'),generic.end('role'),generic['role'],'Centre-back'))
            note('Assumed Centre-back for “defender”; change the position if you mean a full-back or wing-back.')
        else: note('Choose exactly one recorded position; no unique role identified.')
    rh.extend(rejected_roles)
    rh.extend(span for _,spans in proposals for span in spans)
    # Exact season notation, or explicit latest recorded season. Never infer current real season.
    sh=[]
    for m in re.finditer(r'(?<!\w)(20\d{2})\s+(?:20)?(\d{2})(?!\w)',q):
        if (int(m[1])+1)%100==int(m[2]): sh.append(m[1][-2:]+m[2])
    for m in re.finditer(r'\b(?:season\s+)(\d{4})\b|\b(\d{2})(\d{2})\b',q):
        code=m[1] or m[2]+m[3]
        # Bare short codes must correspond to available season; do not confuse minutes.
        if m[1] or (code in seasons and not re.match(r'\s*(?:minutes|mins|m)\b',q[m.end():])):
            sh.append(code)
    latest=_match(q,'latest recorded season') or _match(q,'latest available season')
    if latest: sh.append(max(seasons) if seasons else '')
    if sh:
        unique=set(sh); plan['season']=next(iter(unique)) if len(unique)==1 and next(iter(unique)) in seasons else None
        if plan['season'] is None: note('Requested season is unavailable or ambiguous; choose a recorded season.')
    elif previous is None: note('Select the intended recorded season.')
    lv=[]
    for c,label in league_labels.items():
        lv.extend((a,c) for a in (label,*LEAGUE_ALIASES.get(normalize(label),())))
    lh=_all_hits(q,lv)
    selected=list(dict.fromkeys(v for _,_,_,v in lh))
    clear_leagues=next((_match(q,x) for x in ('all leagues','all competitions','any league','any competition','no league restriction') if _match(q,x)),None)
    exclude_leagues=bool(lh) and all(re.search(r'\b(?:exclude|remove|without|except|not)\s+(?:the\s+)?$',q[max(0,a-35):a]) for a,_,_,_ in lh)
    if lh and not exclude_leagues and any(re.search(r'\b(?:exclude|remove|without|except|not)\s+(?:the\s+)?$',q[max(0,a-35):a]) for a,_,_,_ in lh):
        note('Mixed competition inclusion and exclusion; review the proposed competition filter.')
        selected=[]
    if clear_leagues:
        plan['leagues']=[]
    elif selected:
        if exclude_leagues:
            remaining=[c for c in (plan['leagues'] or list(league_labels)) if c not in selected]
            if remaining: plan['leagues']=remaining
            else: note('Removing these competitions would leave no candidate leagues. Scope unchanged; edit manually.')
        elif previous is not None and re.search(r'\b(?:add|include|also|as well)\b',q) and not re.search(r'\b(?:only|instead|switch)\b',q):
            plan['leagues']=list(dict.fromkeys(plan['leagues']+selected)) if plan['leagues'] else []
            if not plan['leagues']: note('Previous scope already included all covered competitions.')
        else: plan['leagues']=selected
    elif previous is None: note('All covered competitions proposed; verify any requested competition.')
    # Report known unsupported competitions explicitly even when not in the local catalogue.
    all_aliases=[(a,label) for label,aliases in LEAGUE_ALIASES.items() for a in (label,*aliases)]
    for a,b,phrase,label in _all_hits(q,all_aliases):
        if not any(a<y and x<b for x,y,_,_ in lh): note(f'Competition not available: {phrase}. Review the competition filter.')
    clear_age=re.search(r'\b(?:any age|no age limit|remove (?:the )?(?:maximum )?age (?:limit|filter|restriction)|without (?:an? )?age limit)\b',q)
    strict_age=re.search(r'\b(?:under|younger than|below|less than)\s*(\d{1,2})(?!\d|,\d)(?:\s*(?:years? old|years?|yo))?(?!\s*(?:minutes|mins|%))|\bu\s*(\d{1,2})\b',q)
    inclusive=re.search(r'\b(?:max(?:imum)? age|aged up to|age up to|age at most|age limit(?: to)?|at most)\s*(\d{1,2})(?!\d|,\d)(?:\s*(?:years? old|years?|yo))?(?!\s*(?:minutes|mins|%))|\b(\d{1,2})\s*(?:or younger|and under|and younger|or under)\b',q)
    age_suggest=next((_match(q,x) for x in ('wonderkid','wonderkids','young prospect','young player','young','youth','u21 talent') if _match(q,x)),None)
    if clear_age: plan['max_age']=None
    elif strict_age or inclusive:
        m=strict_age or inclusive; v=int(next(x for x in m.groups() if x is not None))-(1 if strict_age else 0)
        if 15<=v<=60: plan['max_age']=v
        else: note('Age outside supported range; edit manually.')
        if strict_age and inclusive: note('Multiple age constraints may conflict; review maximum age.')
    elif age_suggest and previous is None:
        plan['max_age']=21 if 'wonderkid' in age_suggest.group() else 23
        note(f'“{age_suggest.group()}” suggests age at most {plan["max_age"]}; editable convention, not a strict football definition.')
    m=re.search(r'\b(?:at least|min(?:imum)?(?: of)?|over|more than|minimum minutes(?: to)?|minutes(?: to)?|played)\s*([\d,]+)\s*(?:positional )?(?:minutes|mins)\b|\b([\d,]+)\+\s*(?:minutes|mins)\b|\b(?:minimum minutes|min minutes)\s*(?:to|of|=|:)?\s*([\d,]+)\b|\b([\d,]+)\s*(?:positional )?(?:minutes|mins)\b',q)
    if m and not re.search(r'\b(?:under|below|at most|less than|maximum)\s*$',q[:m.start()]):
        v=int(next(x for x in m.groups() if x).replace(',',''))+int(m.group().startswith(('over','more than')))
        if 1<=v<=10000: plan['min_minutes']=v
        else: note('Minutes outside supported range; review manually.')
    elif previous is None: note('Default minimum is 900 recorded positional minutes.')
    m=re.search(r'\b(?:find|show|return|give me|limit to|top)\s+(\d{1,3})\s+(?:players|candidates|results|targets)\b|\b(?:results|result count)\s*(?:to|=|:)?\s*(\d{1,3})\b',q)
    if m:
        v=int(next(x for x in m.groups() if x))
        if 1<=v<=100: plan['top_k']=v
        else: note('Result count outside supported range; review manually.')
    # Explicitly handle unsupported age bounds and other numeric constraints.
    if re.search(r'\b(?:over|older than|at least aged|minimum age|aged between|age between)\s*\d{1,2}\b',q): note('Minimum age and age intervals are not supported by the current search engine.')
    if re.search(r'\b(?:under|below|at most|less than|maximum)\s*[\d,]+\s*(?:minutes|mins)\b',q): note('Maximum playing time is not supported.')
    # Metric labels and proxy phrases. Group thresholds are ambiguous; never apply one threshold to all proxies.
    raw_hits=_all_hits(q,mv)
    # Bare defence/defense/defending can describe a quality, but a reference
    # to the defensive line (in front of the defence, links defence and attack)
    # is contextual evidence about the role, not a request for extra metrics.
    raw_hits=[h for h in raw_hits if not (
        normalize(h[2]) in ('defence','defense','defending') and (
            any(a<=h[0] and h[1]<=b for a,b,_,_ in predicate_spans)
            or re.search(r'\b(?:in front of|behind|between|alongside|near|in|at|of|protects?|screens?|shields?|links?|connects?)\s+(?:the\s+)?$',q[:h[0]])
        )
    )]
    blocked=_all_hits(q,[(a,a) for a in (*UNSUPPORTED_METRIC_PHRASES,*UNSUPPORTED_TERMS,*UNMEASURED_QUALIFIED_CONCEPTS)])
    # Generic unsupported measures such as 'duels won rate' must not
    # veto the more specific supported phrase 'aerial duels won rate'.
    blocked=[h for h in blocked if not any(a<=h[0] and h[1]<=b and (b-a)>(h[1]-h[0]) for a,b,_,_ in raw_hits)]
    for _,_,phrase,_ in blocked: note(f'“{phrase}” has no exact registered statistic; do not substitute a broader metric.')
    hits=[h for h in raw_hits if not any(h[0]<b and a<h[1] for a,b,_,_ in blocked)]
    by_metric={f['metric']:deepcopy(f) for f in plan['features']}; changed=False
    interpreted_directions={}
    for i,(a,b,phrase,group) in enumerate(hits):
        before=q[max(0,a-65):a]; after=q[b:b+50]
        is_concept=normalize(phrase) in GROUPS
        # Stop modifier context at conjunctions, punctuation or a preceding metric.
        if i: before=q[max(hits[i-1][1],a-65):a]
        if i+1<len(hits): after=q[b:min(hits[i+1][0],b+50)]
        before=re.split(r'[,;.!?]|\b(?:and|but|with|plus)\b',before)[-1]
        after=re.split(r'[,;.!?]|\b(?:and|but|with|plus)\b',after)[0]
        # A negated or removal phrase must not become a positive preference.
        removal=bool(re.search(r'\b(?:remove|drop|ignore|forget|exclude)\s+(?:the\s+)?(?:metric\s+)?$',before))
        negated=bool(re.search(r'\b(?:not|no|without|avoid|don.t want)\s+(?:(?:good|high|low|strong|excellent)\s+)?$',before))
        # Explicit negative verb constructions must not turn a football idiom
        # into a positive preference (e.g. does not have good feet).
        if normalize(phrase) in FOOTBALL_IDIOM_PHRASES:
            negated = negated or bool(re.search(
                r"\b(?:not|never|doesn.t|don.t|didn.t|isn.t|aren.t|can.t|cannot|won.t)\s+(?:(?:have|has|be|want|need|show|display|demonstrate)\s+)?$", before))
        if negated and not removal:
            note(f'Negated phrase “{phrase}” needs manual review; no new preference added.'); continue
        missing=[m for m in group if m not in metrics]; group=tuple(m for m in group if m in metrics)
        if missing: note(f'Some mapped statistics for “{phrase}” are not in this catalogue.')
        if not group: continue
        if removal:
            for metric in group: by_metric.pop(metric,None)
            changed=True; continue
        p=re.search(r'\b(top|bottom)\s*(\d{1,3})\s*%\s*(?:for|in|of|at)?\s*$',before) or re.match(r'^\s*(?:(?:in|among|at|to|must be)\s*)?(?:the\s*)?(top|bottom)\s*(\d{1,3})\s*%',after)
        lower=bool(re.search(r'\b(?:low|lower|few|fewer|least|minimi[sz]e|reduce|rarely)\s*(?:(?:number|amount|volume|rate) of\s+)?$',before)) or bool(re.match(r'^\s*(?:should be|must be|is|are)?\s*(?:low|lower|minimal|few|rare)\b',after))
        if is_concept and (re.search(r'\b(?:poor|weak|bad|limited)\s*$',before) or re.match(r'^\s*(?:is|are|should be|must be)?\s*(?:poor|weak|bad|limited)\b',after)):
            lower=True
        higher=bool(re.search(r'\b(?:high|higher|more|most|maximi[sz]e)\s*(?:(?:number|amount|volume|rate) of\s+)?$',before)) or bool(re.match(r'^\s*(?:should be|must be|is|are)?\s*(?:high|higher|maximum)\b',after))
        emph=bool(re.search(r'\b(?:excellent|elite|exceptional|especially|prioriti[sz]e|prioriti[sz]ing|emphasi[sz]e|focus on|strong)\s*(?:at|in)?\s*$',before))
        less=bool(re.search(r'\b(?:less important|deprioriti[sz]e|lower priority for)\s*$',before) or re.match(r'^\s*(?:less important|lower priority)',after))
        weight_match=re.match(r'^\s*(?:weight|importance)\s*(?:to|=|:)?\s*(\d{1,2})\b',after)
        clear_threshold=bool(re.search(r'\b(?:relax|clear|remove)\s+(?:the\s+)?(?:threshold|requirement)\s+(?:for|on)\s*$',before))
        if len(group)+len(missing)>1:
            note(f'“{phrase}” maps to multiple statistical proxies; it does not establish tactical suitability or ability.')
            if p: note(f'Percentile threshold for “{phrase}” is ambiguous; new metrics use the default 20% per metric; review individual thresholds manually.'); p=None
        elif normalize(phrase) in FOOTBALL_IDIOM_PHRASES:
            if group==('aerial_success_pct_benchmark',) and re.search(r'\b(?:headers?|heading|headed)\b',normalize(phrase)):
                note(f'“{phrase}” uses aerial-duel success as a proxy, not a header-only statistic.')
            else: note(f'“{phrase}” uses a recorded statistical proxy, not a direct measure of technical or tactical ability.')
        elif len(group)==1 and group[0] in ('aerial_success_pct_benchmark','aerials_won_p90') and any(w in phrase for w in ('header','head')):
            note(f'“{phrase}” uses aerial-duel evidence as a proxy, not a header-only statistic.')
        elif normalize(phrase) in AMBIGUOUS_RATES:
            note(f'“{phrase}” interpreted as success percentage; if you meant event volume per 90, edit the metric.')
        elif phrase in ('shot stopping','ball carrying','aerial ability','reads passes','switches of play','line breaking passing','line breaking passes','beats opponents','beats defenders'):
            note(f'“{phrase}” uses a recorded event proxy, not a direct measure of ability.')
        for metric in group:
            f=by_metric.get(metric,dict(metric=metric,direction=default_direction(metric,DEFAULT_LOW),weight=1,required_percent=DEFAULT_REQUIRED_PERCENT))
            # Quality descriptors on a concept use its proxy-specific polarity.
            # Direct numeric metric requests keep literal high/low semantics.
            if is_concept and (lower or higher):
                f['direction']=concept_direction(metric,DEFAULT_LOW,lower=lower,higher=higher,adverse=normalize(phrase) in ADVERSE_CONCEPTS)
            if lower and higher: note(f'Conflicting direction modifiers for “{phrase}”; confirm manually.')
            if p:
                n=int(p[2]);
                if 1<=n<=100: f['direction']='highest' if p[1]=='top' else 'lowest'; f['required_percent']=n
                else: note(f'Invalid percentile threshold for “{phrase}”; review manually.')
            elif (lower or higher) and not is_concept: f['direction']='lowest' if lower else 'highest'
            # Flag conflicting repeated requirements, rather than silently hiding
            # the fact that the user asked for opposite directions.
            prior_direction=interpreted_directions.get(metric)
            direct_explicit=not is_concept and bool(p or lower or higher)
            if prior_direction and prior_direction[0]!=f['direction']:
                note(f'Conflicting directions requested for {metric}; review manually. Explicit numeric direction takes priority over a proxy.')
                if prior_direction[1] and not direct_explicit:
                    f['direction']=prior_direction[0]
                    direct_explicit=True
            interpreted_directions[metric]=(f['direction'],direct_explicit or bool(prior_direction and prior_direction[1]))
            if clear_threshold: f['required_percent']=0
            if emph: f['weight']=3
            if less: f['weight']=1
            if weight_match:
                w=int(weight_match[1]);
                if 1<=w<=10: f['weight']=w
                else: note(f'Weight outside 1–10 for “{phrase}”.')
            by_metric[metric]=f; changed=True
    plan['features']=list(by_metric.values())[:8]
    if len(by_metric)>8: note('More than eight metrics requested; only eight retained. Edit the list manually.')
    if not plan['features']: note('Choose at least one supported statistical metric.')
    if plan['role'] and plan['role']!='Goalkeeper' and any(f['metric'] in {'saves_p90','claims_p90','claims_failed_p90','punches_p90','keeper_sweeper_p90','smothers_p90','keeper_pickups_p90','goal_kicks_p90','keeper_throws_p90'} for f in plan['features']):
        note('Goalkeeping statistics require a goalkeeper profile; remove incompatible metrics or change the role.')
    # Flag possible unsupported or compound constraints. Approval always requires original query review.
    unsupported=[a for a in UNSUPPORTED if _match(q,a)]
    if unsupported: note('Unsupported or not directly measured: '+', '.join(unsupported)[:250]+'.')
    if re.search(r'\b(?:either|or(?!\s+(?:younger|under))|unless|except when|rather than|instead of)\b',q): note('Alternative/conditional logic is not supported; metric requirements are ANDed. Review manually.')
    if re.search(r'\b(?:at least|over|above|below|under|more than|less than|minimum|maximum)\s*\d+(?:\.\d+)?\s*(?:goals|assists|shots|tackles|passes|xg|xa|percent\b|%)(?!\w)',q) or re.search(r'\d+(?:\.\d+)?\s*%',re.sub(r'\b(?:top|bottom)\s*\d{1,3}\s*%',' ',q)):
        note('Absolute statistical thresholds are not represented; use numeric percentile requirements or inspect raw values.')
    if previous is not None:
        note('Follow-up keeps unmentioned settings from the last edited search. Review the complete plan and earlier requests.')
        if not changed and all(plan[k]==previous[k] for k in ('role','season','leagues','max_age','min_minutes','top_k')): note('No supported change detected. Edit manually if needed.')
    fragments=_unparsed_fragments(q,[*hits,*blocked],rh,lh)
    if fragments:
        # Put coverage warnings first so they cannot be hidden by note truncation.
        warnings.insert(0,('Not fully interpreted (check manually): '+ '; '.join(fragments)+'.')[:300])
    note('Review the full request for omitted conditions. Statistical proxies are suggestions; approval is required.')
    plan['warnings']=warnings[:15]
    return validate_plan(plan,roles,seasons,league_labels,metrics)


def run_plan(plan, raw, profiles, available, *, search=None, criterion=None, preference=None, exclude_ended=True):
    """No LLM involvement in retrieval, score calculation or player identity."""
    if not plan['role'] or not plan['season'] or not plan['features']: raise ValueError('Choose a role, season and at least one statistical metric')
    if any(f['metric'] not in available for f in plan['features']): raise ValueError('A metric is unavailable in this role/season')
    if search is None or criterion is None or preference is None:
        from src.scoutiq_weighted_search import search_profiles
        from src.scoutiq_criteria_search import Criterion
        from src.scoutiq_recruitment_weights import Preference
        search=search or search_profiles; criterion=criterion or Criterion; preference=preference or Preference
    features=plan['features']; first=features[0]
    return search(raw,profiles,role=plan['role'],season=plan['season'],metric=first['metric'],direction=first['direction'],
      criteria=tuple(criterion(f['metric'],f['direction'],f['required_percent']) for f in features if f['required_percent']),
      preferences=tuple(preference(f['metric'],f['direction'],f['weight']) for f in features),leagues=plan['leagues'] or None,
      min_minutes=plan['min_minutes'],max_age=plan['max_age'],top_k=plan['top_k'],distinct_players=True,exclude_ended=exclude_ended)
