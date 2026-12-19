"""Broad football attribute families, mapped to observable event proxies.

Only curated domain/attribute combinations are expanded; no unqualified
'good skills' or unmeasured physical/mental traits are inferred. Each concept
uses quality polarity rather than blindly applying high/low to every metric.
"""
DEFENDING = ('tackles_won_p90','interceptions_p90','ball_recoveries_p90')
RETENTION = ('pass_accuracy_pct_benchmark','dispossessed_p90','miscontrols_p90')
CREATION = ('key_passes_p90','xa_p90','big_chances_created_p90')
FINISHING = ('non_penalty_goals_p90','npg_minus_npxg_p90','shot_on_target_pct_benchmark')
PASSING = ('pass_accuracy_pct_benchmark','progressive_passes_p90')
DRIBBLING = ('dribbles_completed_p90','dribble_success_pct_benchmark')
AERIAL = ('aerials_won_p90','aerial_success_pct_benchmark')
TACKLING = ('tackles_won_p90','tackle_success_pct_benchmark')
CROSSING = ('crosses_completed_p90','cross_accuracy_pct_benchmark')
LONG_PASSING = ('long_balls_completed_p90','long_ball_accuracy_pct_benchmark')
DISCIPLINE = ('fouls_committed_p90','yellow_cards_p90','red_cards_p90')
CONTROL = ('miscontrols_p90','dispossessed_p90')
ATTACKING = ('goal_assists_p90','npxg_p90','key_passes_p90')
# Keep the vocabulary bounded: the descriptor must name a football domain,
# not a generic ability or a term such as defensive positioning or pace.
ATTRIBUTE_NOUNS = ('skill','skills','skillset','skill set','ability','abilities',
                   'quality','qualities','capability','capabilities','prowess',
                   'competence','proficiency','aptitude')
FAMILIES = (
    (DEFENDING, ('defensive','defending','defence','defense'), ('defence','defense','defending','defensive contribution','defensive performance','defensive presence','defensive actions','defensive stats','defensively capable','defensively sound','strong defensively','solid defensively','effective defensively','effective at defending','good at defending','strong at defending','solid in defence','solid in defense','good in defence','good in defense','defensive solidity','defensive effectiveness','breaks up play','breaks up attacks','disrupts opposition attacks','stops opposition attacks')),
    (RETENTION, ('ball retention','possession retention','ball security'), ('secure on the ball','secure with the ball','reliable in possession','safe in possession','takes care of the ball','keeps possession well','does not give the ball away easily','rarely gives the ball away','does not lose possession easily','retains possession well')),
    (CREATION, ('creative','chance creation','playmaking'), ('creativity','creative output','creative contribution','sets up attacks','good at creating chances','strong at creating chances')),
    (FINISHING, ('finishing','goal scoring','goalscoring'), ('clinical in front of goal','good in front of goal','strong finisher','effective finisher','finishes chances well','good at finishing')),
    (PASSING, ('passing','ball distribution','ball playing'), ('passing quality','good passer','strong passer','effective passer','distributes the ball well','good at passing')),
    (DRIBBLING, ('dribbling','take on'), ('good dribbler','strong dribbler','skilful dribbler','skillful dribbler','good at dribbling','effective at dribbling')),
    (AERIAL, ('aerial','heading'), ('aerial prowess','strong aerially','dominant aerially','effective in the air')),
    (TACKLING, ('tackling','tackle'), ('good tackler','strong tackler','effective tackler','good at tackling')),
    (CROSSING, ('crossing','wide delivery'), ('good crosser','effective crosser','good at crossing')),
    (LONG_PASSING, ('long passing','long ball distribution'), ('good long passer','good at long passing')),
    (DISCIPLINE, ('disciplinary','on field discipline'), ('discipline','low foul risk','avoids unnecessary fouls')),
    (CONTROL, ('ball control','first touch'), ('good first touch','clean first touch','controls the ball well','good at controlling the ball')),
    (ATTACKING, ('attacking','offensive'), ('attacking contribution','offensive contribution','attacking output','offensive output','attacking effectiveness')),
)

# ScoutIQ football idioms v1. Each entry is an explicit, editable event proxy.
# Do not equate technical or tactical qualities with observed ability.
FOOTBALL_IDIOMS = (
    (('pass_accuracy_pct_benchmark',), (
        'good feet', 'great feet', 'excellent feet', 'good with feet',
        'good with his feet', 'good with her feet', 'good with their feet',
        'comfortable with his feet', 'comfortable with her feet', 'comfortable with their feet',
        'comfortable with the ball at his feet', 'comfortable with the ball at her feet',
        'comfortable with the ball at their feet', 'good with the ball at his feet',
        'good with the ball at her feet', 'good with the ball at their feet',
        'good with the ball at feet', 'good with ball at feet', 'pass success',
        'passing success', 'ball playing goalkeeper', 'ball playing keeper', 'reliable distributor', 'finds teammates consistently',
        'finds a teammate consistently', 'keeps his passes accurate', 'keeps her passes accurate',
    )),
    (PASSING, (
        'plays out from the back', 'playing out from the back', 'builds from the back',
        'builds play from deep', 'progresses possession by passing',
    )),
    (('keeper_sweeper_p90','long_ball_accuracy_pct_benchmark'), (
        'sweeper goalkeeper', 'sweeper goalkeepers', 'sweeper goalie', 'sweeper goalies',
    )),
    (('keeper_sweeper_p90',), (
        'sweeps behind the defence', 'sweeps behind the defense', 'sweeps behind the back line',
        'sweeps up through balls', 'comes off his line to sweep', 'comes off her line to sweep',
    )),
    (('claims_p90','claims_failed_p90'), (
        'commands his box', 'commands her box', 'commands their box', 'commands the penalty area',
        'deals well with crosses into the box', 'collects crosses confidently',
    )),
    (('long_ball_accuracy_pct_benchmark',), (
        'switches play accurately', 'accurate switches of play', 'accurate diagonal balls',
        'accurate diagonal passes', 'hits accurate diagonals', 'picks out runners with long passes',
    )),
    (('long_balls_completed_p90',), (
        'pings diagonals', 'plays successful diagonal balls', 'finds teammates with long balls',
    )),
    (('progressive_passes_p90',), (
        'plays through the lines', 'passes through the lines', 'breaks lines with passes',
        'breaks the lines with passing', 'plays penetrative passes', 'advances play with passing',
    )),
    (RETENTION, (
        'comfortable on the ball', 'comfortable in possession', 'keeps it tidy in possession',
        'takes care of possession', 'protects possession', 'makes the ball stick',
        'holds the ball up', 'hold up play', 'hold up ability', 'holds up possession',
    )),
    (DEFENDING, (
        'disrupts attacks', 'breaks up opposition play',
    )),
    (('ball_recoveries_p90',), (
        'mops up loose balls', 'collects loose balls', 'recovers loose balls', 'picks up loose balls',
    )),
    (('tackles_won_p90',), (
        'gets a foot in', 'gets his foot in', 'gets her foot in', 'takes the ball off opponents',
    )),
    (('interceptions_p90',), (
        'cuts out passing lanes', 'cuts out opposition passes', 'picks off passes',
    )),
    (('dribbled_past_p90',), (
        'hard to dribble past', 'difficult to dribble past', 'tough to dribble past',
    )),
    (AERIAL, (
        'wins the aerial battle', 'commands the air', 'strong in aerial duels',
    )),
    (CROSSING, (
        'good delivery from wide areas', 'dangerous delivery from wide areas',
        'delivers dangerous balls from wide areas', 'puts quality balls into the box',
    )),
    (DRIBBLING, (
        'takes players on successfully', 'gets past his marker', 'gets past her marker',
        'beats his marker', 'beats her marker', 'beats a man one on one',
        'successful in attacking one on ones',
    )),
    (CREATION, (
        'unlocks defences', 'unlocks defenses', 'creates for others', 'puts chances on a plate',
        'provides the final ball', 'quality final ball', 'good final ball', 'makes chances for teammates',
    )),
    (FINISHING, (
        'puts chances away', 'takes chances well', 'ruthless in front of goal',
        'clinical in the box', 'finishes well in the box',
    )),
    (('npxg_p90','shots_inside_box_p90'), (
        'gets into scoring positions', 'gets into goalscoring positions',
    )),
)
# Compose natural scouting expressions instead of requiring a single exact
# wording. Only explicit technical descriptions are mapped; no bare "feet"
# or "headers", which could be about footedness or event volume.
_QUALITY = ('good', 'great', 'excellent', 'strong', 'very good', 'really good',
            'comfortable', 'decent', 'solid', 'reliable')
_FEET = tuple(f'{prefix}{owner}feet' for prefix in ('with ', 'on ')
              for owner in ('', 'the ', 'his ', 'her ', 'their ')) + tuple(
    f'with {article}ball at {owner}feet' for article in ('', 'the ')
    for owner in ('', 'his ', 'her ', 'their ', 'the '))
_HEADING = ('with headers', 'with his headers', 'with her headers', 'with their headers',
            'at heading', 'at heading the ball', 'at headers', 'in the air',
            'in aerial duels', 'at winning headers', 'in aerial battles',
            'with headed duels', 'with aerial duels')
_existing = {phrase for _, phrases in FOOTBALL_IDIOMS for phrase in phrases}
def _quality_forms(subjects):
    return tuple(dict.fromkeys(f'{quality} {subject}' for quality in _QUALITY
                               for subject in subjects if f'{quality} {subject}' not in _existing))
FOOTBALL_IDIOMS += (
    (('pass_accuracy_pct_benchmark',), _quality_forms(_FEET)),
    (('aerial_success_pct_benchmark',), _quality_forms(_HEADING)),
)
FAMILIES += tuple((metrics, (), phrases) for metrics, phrases in FOOTBALL_IDIOMS)
FOOTBALL_IDIOM_PHRASES = frozenset(phrase for _, phrases in FOOTBALL_IDIOMS for phrase in phrases)


def attribute_concepts():
    result = {}
    for metrics, domains, phrases in FAMILIES:
        for phrase in (*phrases, *(f'{domain} {noun}' for domain in domains for noun in ATTRIBUTE_NOUNS)):
            if phrase in result and result[phrase] != metrics:
                raise ValueError('Conflicting football concept: '+phrase)
            result[phrase] = metrics
    return result

# These require distinct, unavailable evidence. Do not let an embedded
# supported concept such as creativity become a substitute for them.
UNMEASURED_QUALIFIED_CONCEPTS = (
    'creativity under pressure','creative ability under pressure',
    'defensive positioning','defensive awareness','defensive intelligence',
    'defensive decision making','defensive work rate','defensive pace',
    'defensive physicality','defensive strength','defensive communication',
    'passing under pressure','passing accuracy under pressure',
    'ball retention under pressure','ball control under pressure',
    'finishing under pressure','dribbling under pressure','aerial positioning',
    'off ball movement','off ball awareness','attacking movement',
    'attacking positioning','tactical awareness','tactical intelligence',
)

# Do not downgrade qualified abilities to a more general statistical proxy.
UNMEASURED_QUALIFIED_CONCEPTS += tuple(
    phrase + suffix
    for phrase in sorted(FOOTBALL_IDIOM_PHRASES)
    for suffix in (' under pressure', ' in tight spaces', ' when pressed', ' under a high press')
) + ('good with both feet', 'comfortable with both feet', 'two footed',
     'safe hands', 'wins second balls', 'second ball recovery',
     'off the ball runs', 'runs in behind', 'press resistant on the ball')
