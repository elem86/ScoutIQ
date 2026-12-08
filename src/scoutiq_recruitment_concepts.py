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
