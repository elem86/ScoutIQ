"""Registry-wide football vocabulary for the offline recruitment interpreter.

Every key is an existing ScoutIQ metric. No new calculated statistics are defined
here. Per-90 output is the default for unqualified output; totals and efficiency
are separate concepts. Aliases are deliberate, not approximate nearest matches.
"""

METRIC_TERMS = {
 'goals_p90': ('goal','goals','scoring','goal scoring','goalscoring','goalscoring rate','goal scoring rate','goal rate','scoring rate','scores regularly','scores a lot','scores frequently','goal threat','goals scored','scored goals','goal output'),
 'non_penalty_goals_p90': ('non penalty goal','non penalty goals','npg','non pen goals','non penalty scoring','goals excluding penalties','goals without penalties'),
 'xg_p90': ('xg','expected goal','expected goals','expected goal rate','expected goals rate','xg output','xg rate'),
 'npxg_p90': ('npxg','np xg','non pen xg','non penalty xg','non penalty expected goal','non penalty expected goals','expected goals excluding penalties','xg without penalties','xg excluding penalties'),
 'shots_p90': ('shot','shots','shot attempts','attempted shots','shooting frequency','shot rate','shoots a lot','shots attempted','shot volume','shooting volume'),
 'shots_on_target_p90': ('shot on target','shots on target','shots on goal','on target shots','on target shot volume','hits the target often'),
 'shots_inside_box_p90': ('shot inside the box','shots inside the box','shots inside box','shots from inside the box','shots in the penalty area','box shots','shots from close range'),
 'big_chances_p90': ('big chance','big chances','big scoring chances','clear cut chances','clear cut scoring chances'),
 'big_chances_missed_p90': ('big chance missed','big chances missed','misses big chances','missed big chances','wastes clear cut chances','big chance misses'),
 'assists_p90': ('assist','assists','assist rate','assist output','assisting','provides assists','sets up goals','assisted goals','goal assists provided'),
 'xa_p90': ('xa','expected assist','expected assists','expected assist rate','xa rate','expected assist output'),
 'key_passes_p90': ('key pass','key passes','key passing','key pass rate','chance creation','chance creating','creates chances','creates scoring opportunities','chances created','creates opportunities','sets up chances','chance creation rate','chance creator'),
 'big_chances_created_p90': ('big chance created','big chances created','creates big chances','creating big chances','big chance creation','clear cut chances created','creates clear cut chances'),
 'passes_into_box_p90': ('pass into box','passes into box','passes into the box','passes into penalty area','passes into the penalty area','passing into the box','penalty area passes','box entries by passing'),
 'crosses_completed_p90': ('completed cross','completed crosses','crosses completed','successful cross','successful crosses','crosses delivered successfully','crosses connected','crosses finding a teammate','accurate crosses per 90'),
 'through_balls_completed_p90': ('completed through ball','completed through balls','through balls completed','successful through balls','successful through passes','through passes completed','through ball output'),
 'touches_p90': ('touch','touches','ball touches','touches of the ball','touches on the ball','touch volume','touch frequency','gets on the ball a lot'),
 'passes_p90': ('pass attempts','passes attempted','attempted passes','passing volume','pass volume','number of passes','passes per 90','passes per ninety','passes p90','passes /90','passing rate per 90','passing rate p90','pass frequency','passes a lot'),
 'passes_completed_p90': ('completed pass','completed passes','passes completed','successful pass','successful passes','passes received by teammates','completes a lot of passes'),
 'progressive_passes_p90': ('progressive pass','progressive passes','progressive passing','ball progression by passing','progresses the ball','moves the ball forward','advances the ball by passing','line breaking passes','line breaking passing','progressive pass rate'),
 'passes_final_third_p90': ('pass into final third','passes into final third','passes into the final third','final third passes','passing into final third','passes to the final third','final third passing','final third entries by passing'),
 'long_balls_completed_p90': ('completed long ball','completed long balls','long balls completed','completed long passes','long passes completed','successful long passes','successful long balls','long ball output'),
 'dribbles_p90': ('dribble attempts','attempted dribbles','dribbles attempted','take on attempts','attempted take ons','take ons attempted','dribble volume','dribbling volume','dribble frequency','dribbles per 90','dribbles per ninety','dribbles p90','dribbles /90','dribbling rate per 90','dribble rate per 90','dribbling rate p90','dribble rate p90','takes on opponents frequently'),
 'dribbles_completed_p90': ('completed dribble','completed dribbles','dribbles completed','dribbles won','successful dribble','successful dribbles','completed take ons','successful take ons','take ons completed','beats his man','beats their man','beats a defender','beats defenders','beats opponents','beats players','gets past defenders','dribbles past opponents'),
 'fouls_won_p90': ('foul won','fouls won','wins fouls','draws fouls','fouls drawn','draws free kicks','fouled often'),
 'dispossessed_p90': ('dispossession','dispossessions','dispossessed','getting dispossessed','gets dispossessed','loses possession','loses the ball','losing possession','ball losses from dispossession','dispossession rate'),
 'miscontrols_p90': ('miscontrol','miscontrols','miscontrolled balls','miscontrolled touches','bad touch','bad touches','poor touch','poor touches','heavy touches','poor ball control'),
 'tackles_p90': ('tackle attempts','attempted tackles','tackles attempted','tackle volume','tackles per 90','tackles per ninety','tackles p90','tackles /90','tackling rate per 90','tackling rate p90','tackles frequently'),
 'tackles_won_p90': ('tackle won','tackles won','won tackles','wins tackles','winning tackles','successful tackle','successful tackles','tackles successfully','wins a lot of tackles','ball winning tackles'),
 'interceptions_p90': ('interception','interceptions','intercepts','intercepting','intercepts passes','intercepting passes','intercepts the ball','interception rate','reads passes','cuts out passes'),
 'clearances_p90': ('clearance','clearances','clears','clears the ball','clears danger','clearing the ball','clearance rate'),
 'shot_blocks_p90': ('shot block','shot blocks','blocks shots','blocking shots','blocked shots defensively','defensive shot blocks'),
 'pass_blocks_p90': ('pass block','pass blocks','blocks passes','blocking passes','blocked passes defensively','defensive pass blocks'),
 'ball_recoveries_p90': ('ball recovery','ball recoveries','recoveries','recovers the ball','recovers possession','regains possession','wins possession back','wins the ball back','ball regain','ball regains','possession recoveries','possession regains','recovery rate'),
 'aerials_p90': ('aerial duel attempts','aerial duels contested','aerial challenges contested','aerial contests','aerial duel volume','aerial battles','aerial duels per 90','aerial duels p90','aerial duels /90'),
 'aerials_won_p90': ('aerial duel won','aerial duels won','aerial wins','wins aerial duels','winning aerial duels','headers won','wins headers','winning headers','headed duels won','wins a lot of headers','aerial challenges won'),
 'dribbled_past_p90': ('dribbled past','gets dribbled past','is dribbled past','beaten by dribbles','beaten by attackers','beaten one on one','gets beaten by dribblers'),
 'fouls_committed_p90': ('foul committed','fouls committed','commits fouls','fouls conceded','concedes fouls','gives away fouls','foul rate','foul count'),
 'yellow_cards_p90': ('yellow card','yellow cards','booking','bookings','cautions','gets booked','booked frequently'),
 'red_cards_p90': ('red card','red cards','send off','send offs','dismissals','gets sent off'),
 'errors_leading_to_shot_p90': ('error leading to shot','errors leading to shots','errors leading to a shot','mistake leading to a shot','mistakes leading to shots','shot leading errors','mistakes that lead to shots','errors that lead to shots'),
 'errors_leading_to_goal_p90': ('error leading to goal','errors leading to goals','errors leading to a goal','mistake leading to a goal','mistakes leading to goals','goal leading errors','mistakes that lead to goals','errors that lead to goals','mistakes that cost goals','errors causing goals'),
 'saves_p90': ('save','saves','makes saves','shot saves','save volume','shot stopping','stops shots','saves per 90'),
 'claims_p90': ('claim','claims','successful claims','claims crosses','claiming crosses','high claims','cross claims'),
 'claims_failed_p90': ('failed claim','failed claims','claims failed','missed claims','unsuccessful claims','fails to claim crosses'),
 'punches_p90': ('punch','punches','punching crosses','punches the ball','punches crosses'),
 'keeper_sweeper_p90': ('sweeper actions','sweeping actions','keeper sweeper','goalkeeper sweeping','sweeps up','sweeper keeper actions'),
 'smothers_p90': ('smother','smothers','smothering','smothers the ball'),
 'keeper_pickups_p90': ('keeper pickup','keeper pickups','goalkeeper pickups','goalkeeper pick ups','keeper pick ups'),
 'goal_kicks_p90': ('goal kick','goal kicks','goal kick volume'),
 'keeper_throws_p90': ('keeper throw','keeper throws','goalkeeper throw','goalkeeper throws','throws from goal'),
 'pass_accuracy_pct_benchmark': ('pass accuracy','passing accuracy','pass completion','passing completion','pass success rate','passing success rate','passing rate','passing efficiency','accurate passer','accurate passing','completes passes accurately','completes most passes'),
 'cross_accuracy_pct_benchmark': ('cross accuracy','crossing accuracy','cross completion','crossing completion','crossing rate','crossing efficiency','accurate crosses','accurate deliveries','cross success rate','crossing success rate','accurate crossing','delivers accurate crosses'),
 'long_ball_accuracy_pct_benchmark': ('long ball accuracy','long passing accuracy','long pass accuracy','long ball completion','long pass completion','long ball success','long pass success','long ball success rate','long passing efficiency','accurate long passes','accurate long passing'),
 'through_ball_accuracy_pct_benchmark': ('through ball accuracy','through pass accuracy','through ball completion','through pass completion','through ball success rate','through pass success rate','accurate through balls','accurate through passes'),
 'dribble_success_pct_benchmark': ('dribble success','dribbling success','dribble completion','dribbling completion','dribble success rate','dribbling success rate','dribble rate','dribbling rate','dribbling accuracy','dribbling efficiency','dribble efficiency','take on success rate','take on win rate','dribbles won rate','successful dribbling rate','successful dribbling','dribbles success rate','completes most dribbles','wins most take ons'),
 'tackle_success_pct_benchmark': ('tackle success','tackling success','tackle success rate','tackling success rate','tackle win rate','tackles won rate','tackling rate','tackling efficiency','tackle accuracy','wins most tackles'),
 'aerial_success_pct_benchmark': ('aerial success','aerial dominance','aerial efficiency','aerial win rate','heading win rate','headers won rate','header win rate','heading success rate','aerial duel success rate','aerial duel win percentage','aerial duels won percentage','dominant in the air','wins most headers','wins most aerial duels'),
 'shot_on_target_pct_benchmark': ('shot accuracy','shooting accuracy','shot on target rate','shots on target rate','shot on target percentage','shots on target percentage','on target percentage','on target rate','hits the target consistently','hits the target with most shots'),
 'npg_minus_npxg_p90': ('npg minus npxg','non penalty goals minus non penalty xg','non penalty goals above expected','finishing overperformance','finishing above expected','outperforms non penalty xg','scores more non penalty goals than expected'),
 'assists_minus_xa_p90': ('assists minus xa','assists above expected','assist overperformance','outperforms xa','assists above expected assists'),
 'goal_assists_p90': ('goal contribution','goal contributions','goal involvement','goal involvements','goal involvement output','direct goal contribution','direct goal contributions','direct goal involvement','direct goal involvements','goal participation','goals contributed','goals and assists','goal and assist','assists and goals','assists plus goals','goals and assists combined','combined goals and assists','goals plus assists','goals assists','goals + assists','goal + assist','goals & assists','goal & assist','g+a','g/a','g and a','g plus a','goal contribution rate','goal involvement rate','g+a rate','g+a output','goal contribution output','scoring contribution','scoring contributions','attacking goal contribution','goal contributions rate','goal involvements rate','contributes goals and assists','contributes to goals','involved in goals','scores and assists','scoring and assisting'),
 'goals': ('total goals','goals total','season goals','goals this season','goals in the season','goals scored in total'),
 'assists': ('total assists','assists total','season assists','assists this season','assists in the season'),
 'xg': ('total xg','xg total','season xg','total expected goals','season expected goals'),
 'xa': ('total xa','xa total','season xa','total expected assists','season expected assists'),
 'goal_assists': ('total goal contributions','total goal contribution','total goal involvements','total goal involvement','total goals and assists','total goals plus assists','total g+a','season g+a','season goal contributions','season goal involvement','goal contributions total','goal contribution total','goal contribution per season','goal contributions per season','goal involvement per season','goal involvements per season','goal involvements total','g+a total','goals and assists in total','goals and assists this season'),
}
# Accuracy adjective + event family, including spoken adjective-after-noun
# constructions. Keep ratio semantics separate from explicit event volume.
ACCURACY_FAMILIES = {
    'pass_accuracy_pct_benchmark': ('pass','passes','passing'),
    'cross_accuracy_pct_benchmark': ('cross','crosses','crossing'),
    'long_ball_accuracy_pct_benchmark': ('long ball','long balls','long pass','long passes','long passing','long range pass','long range passes','long range passing'),
    'through_ball_accuracy_pct_benchmark': ('through ball','through balls','through pass','through passes'),
    'shot_on_target_pct_benchmark': ('shot','shots','shooting'),
}
for _metric,_nouns in ACCURACY_FAMILIES.items():
    _forms=[]
    for _noun in _nouns:
        for _adj in ('accurate','precise'):
            _forms.extend((f'{_adj} {_noun}',f'{_noun} accuracy',f'{_noun} precision'))
            for _copula in ('is','are'):
                _forms.extend((f'{_noun} {_copula} {_adj}',f'{_noun} {_copula} very {_adj}',f'{_noun} {_copula} consistently {_adj}'))
        for _verb in ('plays','hits','delivers','executes'):
            for _adverb in ('accurately','precisely'):
                _forms.append(f'{_verb} {_noun} {_adverb}')
        for _adverb in ('accurately','precisely'):
            _forms.append(f'{_noun} {_adverb}')
        for _adj in ('accurate','precise'):
            _forms.extend((f'consistently {_adj} {_noun}',f'highly {_adj} {_noun}'))
    METRIC_TERMS[_metric]=tuple(dict.fromkeys((*METRIC_TERMS[_metric],*_forms)))

# Bare rates are ambiguous: explicitly state the chosen interpretation in UI notes.
AMBIGUOUS_RATES = {'dribble rate','dribbling rate','passing rate','crossing rate','tackling rate'}
# Specific unsupported measures should never fall through to the broader metric.
UNSUPPORTED_TERMS = (
 'expected goal contribution','expected goal contributions','expected goal involvement','expected goal involvements','xg + xa','xg plus xa','xg and xa combined','xg+xa','xgi','expected goals and assists combined','expected goals plus expected assists','goal contribution percentage','goal contributions percentage','goal involvement percentage','goal involvements percentage','goal contribution %','goal contributions %','goal involvement %','goal involvements %','goal contribution share','share of team goals','goal involvement share','goal conversion rate','goal conversion percentage','goal conversion %','shot conversion rate','shot conversion percentage','finishing conversion rate','conversion rate','conversion percentage','goals per shot','goals per attempt','xg per shot','expected goals per shot','xa per pass','assists per pass','non penalty xg per shot','non penalty goals per shot','goals per minute','minutes per goal','goals per game','goals per match','assists per match','assists per game','crosses attempted','cross attempts','attempted crosses','crossing rate per 90','crossing rate p90','long balls attempted','long ball attempts','through balls attempted','through ball attempts','successful pressures','pressures','progressive carries','progressive runs','carry distance','tackles plus interceptions','tackles and interceptions combined','defensive duels won','defensive duel win rate','ground duel win rate','ground duels won','duel win rate','duels won percentage','duels won rate','open play goals','open play scoring','goals from open play','penalty goals','penalty conversion','penalty conversion rate','penalty success rate','free kick goals','free kicks scored','saves percentage','percentage of shots saved','shots saved percentage','save percentage','save rate','clean sheets','goals conceded','goals against','goals prevented','post shot xg','psxg','xgot','expected goals on target','expected threat','xt','possession adjusted tackles','possession adjusted interceptions','possession adjusted clearances','progressive pass completion rate','progressive pass accuracy','progressive passing accuracy','final third pass accuracy','final third pass completion rate','box pass accuracy','pass accuracy under pressure','press resistance','dribbling distance','dribble distance','dribbles into the box','touches in the box','touches in penalty area',
)

def metric_aliases():
    """Explicit semantic units, including natural spellings of per-90 output."""
    out=[]
    for metric, terms in METRIC_TERMS.items():
        out.extend((term,(metric,)) for term in terms)
        if metric.endswith('_p90'):
            # Only generate units for simple event nouns, not entire verbal clauses.
            noun=metric[:-4].replace('_',' ')
            if metric=='goal_assists_p90': noun='goals and assists'
            for term in (noun, *terms):
                if len(term.split())>5 or any(w in term.split() for w in ('rate','per','p90','often','regularly','frequently','most','a','than','his','their','who','the','90')): continue
                for unit in ('per 90','per ninety','p90','/90','per 90 minutes'):
                    out.append((f'{term} {unit}',(metric,)))
        elif metric in ('goals','assists','xg','xa','goal_assists'):
            base=METRIC_TERMS[metric+'_p90']
            for term in base:
                if len(term.split())<=4 and not any(w in term.split() for w in ('rate','per','often','regularly','frequently','to','involved','contributes','output')):
                    out.extend((f'{pre} {term}',(metric,)) for pre in ('total','season','season total','cumulative'))
                    out.extend((f'{term} {post}',(metric,)) for post in ('total','in total','for the season'))
    for goal in ('goal','goals'):
        for assist in ('assist','assists'):
            for connector in ('and','plus','+','&','/'):
                for phrase in (f'{goal} {connector} {assist}',f'{assist} {connector} {goal}'):
                    out.append((phrase,('goal_assists_p90',)))
                    for unit in ('per 90','per ninety','p90','/90','per 90 minutes'):
                        out.append((f'{phrase} {unit}',('goal_assists_p90',)))
                    for prefix in ('total','season','season total','combined total'):
                        out.append((f'{prefix} {phrase}',('goal_assists',)))
                    for suffix in ('in total','total','per season','for the season'):
                        out.append((f'{phrase} {suffix}',('goal_assists',)))
    return tuple(dict.fromkeys(out))

REGISTRY_ALIASES=metric_aliases()
