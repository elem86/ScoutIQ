"""Install ScoutIQ presentation-only changes on the merged recruitment baseline.
Run in a separate branch. Never modify report-signature inputs or player data.
"""
import argparse
import ast
import re
import textwrap
from pathlib import Path
from datetime import datetime
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
MAIN='streamlit_app_v4.py'
SIGNED={'src/scoutiq_report_batch.py','src/scoutiq_criteria_search.py','src/scoutiq_nine_role_app_support.py','src/scoutiq_app_support.py'}


def replace_once(s,old,new):
    if s.count(old)!=1: raise ValueError(f'Expected one exact integration anchor: {old[:100]!r}')
    return s.replace(old,new,1)


def func_span(source,name):
    tree=ast.parse(source)
    found=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    if len(found)!=1: raise ValueError(f'Expected function {name}')
    node=found[0]; lines=source.splitlines(keepends=True)
    return sum(map(len,lines[:node.lineno-1])),sum(map(len,lines[:node.end_lineno]))


def edit_main(s):
    if 'spatial_maps' in s or 'spatial_profile_panel' in s or 'scoutiq_spatial' in s:
        raise ValueError('Start from develop without the abandoned spatial maps integration.')
    if 'from src.scoutiq_navigation_ui import sidebar_navigation' in s:
        if 'page = sidebar_navigation()' not in s or 'positions_played_panel(row, ROOT' not in s or 'profile_sections = st.tabs(' not in s:
            raise ValueError('Partial UI installation detected; inspect changes before retrying.')
        return s
    for required in ('assistant_page','pca_page','team_page','shadow_page','def full_profile'):
        if required not in s: raise ValueError(f'Latest merged develop required; missing {required}')
    s=replace_once(s,'from src.scoutiq_match_ui import match_profile_panel\n','from src.scoutiq_match_ui import match_profile_panel\nfrom src.scoutiq_positions_played_ui import positions_played_panel\nfrom src.scoutiq_navigation_ui import sidebar_navigation\n')
    start,end=func_span(s,'show_recorded_position_usage')
    s=s[:start]+'''def show_recorded_position_usage(row):
    positions_played_panel(row, ROOT, lambda: load_position_usage(str(ROOT)))
'''+s[end:]
    # Preserve the real profile functions and calls; re-home their existing code in tabs.
    start,end=func_span(s,'full_profile'); p=s[start:end]
    history_anchor='    historical_profile_panel(q, raw, profiles, lambda: load_position_usage(str(ROOT)), open_profile)\n'
    editorial='    # Editorial scouting view:'
    written='    assessment=written_report_panel(ROOT,q)\n'
    extended='    extended_profile_panel(q, raw, profiles)\n'
    report='    profile_report_panel(engine,q,raw,scouting,ml_ready,lambda: load_position_usage(str(ROOT)),assessment=assessment)\n'
    similar='    similar_players_preview(engine, q, raw, ml_ready)\n'
    advanced='    if ml_ready:\n        with st.expander(f\'Advanced · Similarity-model feature radar'
    history_end="    st.subheader('Observed career history')\n"
    anchors=[history_anchor,editorial,written,extended,report,similar,advanced,history_end]
    for a in anchors:
        if p.count(a)!=1: raise ValueError(f'Profile integration anchor missing or ambiguous: {a[:90]}')
    a,b,c,d,e,f,g,h=[p.index(x) for x in anchors]
    if [a,b,c,d,e,f,g,h]!=sorted([a,b,c,d,e,f,g,h]): raise ValueError('Unexpected profile section order')
    prefix=p[:a]; career=p[a:b]+p[h:]; performance=p[b:c]+p[d:e]; reports=p[c:d]+p[e:f]; sim=p[f:g]; model=p[g:h]
    def block(section,body): return f'    with profile_sections[{section}]:\n'+textwrap.indent(body.rstrip()+'\n','    ')
    p=prefix+"    profile_sections = st.tabs(['Performance', 'Career & matches', 'Scouting report', 'Similar players', 'Model details'])\n"+block(0,performance)+block(1,career)+block(2,reports)+block(3,sim)+block(4,model)
    s=s[:start]+p+s[end:]
    pattern=r"(?m)^    apply_requested_navigation\(st\.session_state\)\n    page = st\.sidebar\.radio\('Navigation', .*key='nav'\)\n"
    s,n=re.subn(pattern,'    page = sidebar_navigation()\n',s)
    if n!=1: raise ValueError('Expected one original sidebar navigation block')
    s=replace_once(s,"    st.caption(NOTICE)\n","    with st.expander('Data coverage & important notes'):\n        st.caption(NOTICE)\n")
    s=s.replace('Football intelligence · v4.5.3 Custom similarity weights','Football scouting & recruitment')
    s=s.replace('    # The radio\'s widget-owned key must only be updated before instantiation.\n    # open_profile() records a request rather than mutating \'nav\' mid-run.\n','    # Resolve queued profile and watchlist links before rendering grouped navigation.\n')
    return s

# Deliberately curated UI-only replacements; do not edit feature registry, model code,
# metric IDs, report prompts or export schemas. Retain important limitations.
COPY={
MAIN:[
('Recruitment overview','ScoutIQ overview'),
('Choose any recorded position, including roles with fewer than 450 minutes or incomplete ML features.','Choose a position the player has played.'),
('Changing position updates the recorded-role statistics immediately. Unclassified substitute minutes remain in the season breakdown below.','Changing position updates the performance statistics. The pitch shows all recorded roles for its selected period.'),
('Observed career history','Player career history'),
('Exact position-level statistics or a suitable same-role benchmark are unavailable for this selection.','Not enough comparable statistics for this position.'),
('Fewer than three comparable features are available; showing the individual statistics without a radar.','Not enough comparable statistics for a radar. The table is still available.'),
('Percentiles describe relative volume or efficiency, not talent or role suitability. Higher is not always better (for example, errors). These scouting metrics do not modify similarity rankings.','Percentiles show how the player compares with peers. Higher is not always better, especially for errors.'),
('ML-ready','Model available'),
('Same recorded position · All covered competitions. Known ended careers are excluded. Smaller RMS distance means closer statistical style, not better ability.','Same position · All covered leagues. Known retired players excluded. A closer match means a more similar statistical style, not a better player.'),
('Fewer than three shared percentiles are available. Rankings and profile links remain available.','Not enough shared statistics for a chart. Rankings and player links are still available.'),
('Custom similarity weights','Choose what matters'),
('Importance 0–10: higher means a gap matters more; zero ignores that feature. Weights are normalized. This ranks closeness, not higher performance.','Choose how important each statistic is (0–10). Zero ignores it. This finds similar players, not necessarily better players.'),
('Full recommendation details — archetypes, warnings and feature gaps','Detailed recommendation evidence'),
('Exploratory weighted RMS on the verified standardized features. The default validated model, archetypes, written reports and PDF exports are unchanged. Distances from different weight settings are not directly comparable.','These custom weights affect this search only. Similarity scores from different weight settings cannot be directly compared.'),
('Distance contributions describe squared statistical gaps, not causal importance. Exact matches have zero contribution. Smaller feature gaps indicate closer values, not necessarily stronger performance.','See which statistics differ most. Smaller gaps mean more similar play, not necessarily better performance.'),
('Raw per-metric midrank against the same role and each player’s own season: {n1:,} and {n2:,} recorded profiles with ≥900 minutes across covered leagues. Minimum 10 finite peers per metric. Missing statistics and insufficient peer cohorts stay blank. Higher is not always better.','Compared with same-position peers in each player’s season: {n1:,} and {n2:,} profiles with 900+ minutes. At least 10 peers per statistic; missing comparisons stay blank. Higher is not always better.'),
('Compare any recorded profiles in the same position, including different seasons or limited-minute samples. ML eligibility is not required.','Compare players in the same position, including different seasons and players with limited minutes.'),
('Explorer includes historical and ended careers. One player may have multiple position profiles in one season. Winger includes former wide-midfielder roles; full-backs and wing-backs remain separate. This is not an eligibility shortlist.','Explore current and historical players. A player can appear in more than one position per season. This is not a list of currently available players.'),
('Nine-role release candidate validated locally in Notebook 20. Technical parity is not recruitment accuracy. Structured independent football/film review remains deferred; source rights remain unresolved.','Nine positional models tested locally. Independent video scouting validation is deferred; source rights remain unresolved.'),
],
'src/scoutiq_pca_maps_ui.py':[
("st.title('PCA player maps')","st.title('Playing-style map')"),
('Saved positional PCA coordinates and archetypes. Each point is an exact competition–season–player–position profile. PCA is a descriptive projection, not a talent or recruitment ranking.','Explore patterns in playing style. Each point is one player, position, league and season. Closer points can have similar statistical styles; this is not a player rating.'),
('Choose which statistical patterns to explore. Names show the two largest absolute PCA feature coefficients; each dimension also combines other statistics. Neither end means better performance.','Choose which football traits to explore. Axis names describe the strongest statistical influences; neither end means better performance.'),
('Archetype distribution in the displayed map','Playing styles in this view'),
('Original PCA variance and feature weights','Technical details · PCA and feature weights'),
],
'src/scoutiq_visual_ui.py':[
("st.title('Visual analysis')","st.title('Compare statistics')"),
('Explore statistical relationships by recorded position and season. Each point is one competition-season-player-position profile, not a distinct player.','See how football statistics relate. Each point represents a player in a position, league and season.'),
('Complete percentile report & custom charts','More statistics & custom charts'),
('Additional descriptive metrics; the existing scouting radar and similarity model remain unchanged. Higher numeric percentiles do not always indicate better performance.','Explore more football statistics. Higher percentiles are not always better.'),
],
'src/scoutiq_advanced_comparison_ui.py':[
('Advanced player comparison','Compare several players'),
('Compare 2–5 exact recorded profiles in one position. Each uses its own season benchmark; ML eligibility is not required.','Compare 2–5 players in the same position, against peers from their own seasons.'),
('Shared percentile charts','Performance charts'),('Shared percentile bars','Performance by statistic'),
('Raw values, percentiles and peer counts','Statistics and peer comparisons'),('Statistical differences from reference','Key differences'),
('Existing validated, equal-weight standardized RMS for ML-ready pairs. Lower means more similar style, not higher quality. Custom descriptive metrics and benchmark choice do not change RMS.','Lower similarity distance means closer statistical style, not higher quality. Changing the comparison statistics does not change the underlying similarity model.'),
],
'src/scoutiq_team_profiles_ui.py':[
("st.title('Team statistical profiles')","st.title('Club profiles')"),
('Explore how clubs play in recorded league matches. Team statistics use match evidence, not averages of player-season profiles.','Explore how clubs play, using recorded league matches.'),
('Numeric league percentiles, not ratings. A high value for tackles, clearances or long balls may reflect context or style, not superior performance.','Compare with league peers. More tackles, clearances or long balls can reflect playing style rather than quality.'),
('A descriptive summary of observed match statistics. It does not infer formation in possession, pressing intensity, tactical instructions, or recruitment fit.','These statistics describe recorded play, not tactical instructions or pressing intensity.'),
],
'src/scoutiq_history_ui.py':[
('Career history & seasonal development','Career & development'),
('Explore recorded seasons, positions, archetypes and statistical changes for this player.','Explore the player’s seasons, positions and changes in performance.'),
('Signed changes are later minus earlier; percentage-point changes are not percentage growth. No prediction of future development is made.','Changes compare the later season with the earlier one. They describe past performance, not future potential.'),
],
'src/scoutiq_match_ui.py':[
('Match logs & recent form','Matches & recent form'),
('Explore individual appearances, trailing performance and match-to-match variation.','Explore individual matches and recent form.'),
('Recent form & rolling performance','Recent form'),
('Trailing appearance window','Recent matches'),
('Minimum minutes per appearance for consistency','Minimum minutes per match'),
],
'src/scoutiq_overview_launcher.py':[
('Explore player statistics, positions and career history.','Explore player performance, positions and career history.'),
('Find statistical alternatives to a reference player.','Find players with a similar playing style.'),
('Start with a task, or use the sidebar to explore all ScoutIQ features.','Choose a task or use the sidebar to explore ScoutIQ.'),
],
}
COPY[MAIN] += [
    ("st.caption(f'Archetype: {row.archetype}')", "st.caption(f'Playing style: {row.archetype}')"),
    ('Profile metadata and warnings','Data & profile notes'),
    ('Archetype describes a historical cluster, not every individual metric.','Playing style describes a statistical group, not every part of the player’s game.'),
    ('This position has recorded statistics but no validated similarity-model cluster assignment.','Performance statistics are available, but no playing-style group has been assigned.'),
    ('Descriptive profile only; similarity-model features are not assigned.','Performance statistics only; no similarity model is available.'),
    ('Standardized values are not percentiles or ability grades.','Technical model values are not player ratings.'),
    ('Advanced · Similarity-model feature radar','Similarity model radar'),
]
COPY['src/scoutiq_recruitment_assistant_ui.py'] = [
    ('Natural-language recruitment assistant','Describe your recruitment target'),
    ('Describe your recruitment requirements. Review and edit the interpreted search before ScoutIQ calculates candidates with its existing statistical engine.','Describe the player you need. Review the suggested criteria, then find matching players.'),
    ('Fully offline football-language interpreter. No Ollama, API, model download or internet connection is needed. Review all proposed filters before searching.','Works offline. Check the proposed criteria before searching.'),
    ('Statistical criteria and ranking preferences','Player requirements & preferences'),
    ('New metrics default to the best 20% in the selected direction. All positive requirements must be met (AND). Set Required % to 0 to rank by a metric without filtering on it. Weighted fit ranks the matching candidates. Higher numeric values are not always better.','By default, players must be in the best 20% for each requirement. Set Required % to 0 to make it a preference instead. Higher values are not always better.'),
    ('Fit is the weighted average of directional percentile utilities, not player ability, an AI prediction or a guarantee of suitability.','Fit shows how closely players meet your statistical preferences. It is not an ability rating or a transfer recommendation.'),
]
COPY['src/scoutiq_criteria_ui.py'] = [
    ("st.title('Recruitment search')","st.title('Search by statistics')"),
    ('Discover players by statistical performance, without choosing a reference player. All recorded positions are eligible for descriptive scouting.','Find players who meet your football requirements, without choosing a reference player.'),
    ('Required statistical characteristics','Must-have qualities'),
    ('Weighted preferences','Preferred qualities'),
    ('All requirements must be met (AND). Choose highest or lowest numeric values explicitly; a high percentile is not always better.','Players must meet every requirement. Choose whether high or low values are desirable.'),
    ('Requirements above are mandatory. Preferences rank the remaining candidates. Importance is relative and normalized automatically. Choose direction explicitly; event volume is not ability.','Rank the matching players by the qualities you prefer. Give more important qualities a higher weight.'),
    ('Mean directional percentile is an equal-weight descriptive ranking of your requirements, not a validated ability score or similarity distance.','The ranking reflects your selected requirements equally. It is not an ability rating.'),
    ('Recruitment fit explanation','Why this player fits'),
]
# Do not change arbitrary string data/keys. 'ML-ready' can occur in identifiers/messages
# used for filtering in other code; only replace explicit display phrases here.
COPY[MAIN]=[(a,b) for a,b in COPY[MAIN] if a!='ML-ready']

# Second pass: reviewed football-first wording, keeping internal values unchanged.
MORE_COPY = {'streamlit_app_v4.py': [("st.title('Player explorer')", "st.title('Find a player')"),
                         ('Switch recorded position', 'Switch playing position'),
                         ('Open another recorded historical profile', 'Open another season or position'),
                         ('Descriptive totals and exploratory percentiles are available, but this role is below the 450-minute ML '
                          'candidate threshold. No similarity ranking or archetype is assigned.',
                          'Performance statistics are available, but at least 450 minutes are needed for the similarity model. No playing '
                          'style or similar-player ranking is assigned.'),
                         ('but this role is absent from the complete-case ML index. Descriptive statistics are available; model benchmarks '
                          'and similarity rankings are not assigned to this player-position profile.',
                          'but there is not enough complete data for the similarity model. Performance statistics are still available.'),
                         ('Descriptive statistics recorded as {q.primary_position} only. Compared with {n_scout:,} recorded profiles in '
                          'the same position and season (at least 900 minutes; ML eligibility not required). Each metric requires at least '
                          '10 finite peer values; missing values remain missing.',
                          'As {q.primary_position}: compared with {n_scout:,} same-position players in that season across the covered '
                          'leagues (900+ minutes). Each statistic needs at least 10 valid peers; unavailable values stay blank.'),
                         ('This recorded position has no ML-ready reference profile. You can still inspect its statistics and compare it '
                          'with other recorded players using Player comparison.',
                          'Similar-player search is not available for this position. You can still compare the player under Compare '
                          'players.'),
                         ('No benchmark cohort available for this selection.', 'Not enough comparable players for this selection.'),
                         ('Open the full player profile for percentiles, radar and career history.',
                          'Open the player profile for performance charts and career history.'),
                         ('Candidate seasons extend beyond the reference season. This is a retrospective comparison, not an as-of '
                          'forecast.',
                          'Some candidates played in later seasons than the reference. This compares past performances, not a prediction.'),
                         ('Known ended careers may appear. Current availability is not verified.',
                          'Retired players may appear. Current availability is not verified.'),
                         ('Select at least one feature with positive importance.', 'Give at least one statistic a weight above zero.'),
                         ('Inspect recommendation', 'View recommended player'),
                         ('Reference vs. recommendation — radar comparison', 'How the players compare'),
                         ('Fewer than three shared scouting percentiles are available. Try the similarity-model features tab for a '
                          'model-based comparison.',
                          'Not enough shared statistics for a performance chart. Try the model comparison tab.'),
                         ('Fewer than three shared model percentiles are available for these seasons.',
                          'Not enough shared model statistics for these seasons.'),
                         ('Similarity distance and model radar are unavailable because one or both profiles lack ML eligibility. This does '
                          'not restrict the scouting comparison.',
                          'The similarity model is unavailable for at least one player. Their performance can still be compared.'),
                         ('Fewer than three shared benchmarked metrics; the descriptive table remains available.',
                          'Not enough shared statistics for a chart. See the table below.'),
                         ('Exact recorded-position source statistics are unavailable for at least one profile.',
                          'Position-specific statistics are unavailable for at least one player.'),
                         ('Similarity-model comparison (both profiles ML-ready)', 'Similarity model comparison'),
                         ("st.metric('RMS distance (same position)'", "st.metric('Similarity distance (same position)'"),
                         ('At least one player has fewer than 900 minutes in this role. Per-90 rates may be less representative of '
                          'long-term performance; compare totals and exposure as well.',
                          'At least one player has fewer than 900 minutes in this position. Compare totals and playing time as well as '
                          'per-90 statistics.'),
                         ('Archetype label has not been validated with independent film review.',
                          'Playing style has not been independently checked against match footage.'),
                         ('Season primary recorded position before taxonomy consolidation:', 'Original main position that season:'),
                         ('Exact position-level feature values unavailable; standardized percentiles remain available.',
                          'Original position statistics are unavailable; model comparisons are still available.'),
                         ('Similarity-model radar is not available for this recorded position because it has no complete-case ML profile. '
                          'The scouting statistics above use exact recorded-role observations.',
                          'The similarity model is unavailable for this position. Recorded performance statistics are still available.'),
                         ('Full scouting catalogue unavailable; only indexed profiles can be selected until source artifacts are restored.',
                          'Full player data is unavailable. Only players covered by the similarity model can be selected.')],
 'src/scoutiq_recruitment_assistant_ui.py': [("a.selectbox('Recorded position'", "a.selectbox('Position'"),
                                             ('Candidate competitions (empty = all)', 'Leagues (leave empty for all)'),
                                             ('Apply maximum season-start age', 'Set maximum age at season start'),
                                             ('Minimum recorded positional minutes', 'Minimum minutes in position'),
                                             ('Age is season-start age; unknown or insufficiently bounded ages are excluded when an age '
                                              'limit is applied. One result per player. The search is historical, not a live availability '
                                              'check.',
                                              'Age is at season start; uncertain ages are excluded when an age limit is set. One result '
                                              'per player. Current availability is not checked.'),
                                             ("st.subheader('Review interpreted search')", "st.subheader('Review player requirements')"),
                                             ("a.button('Interpret recruitment request'", "a.button('Understand my request'"),
                                             ("st.checkbox('Refine the last valid edited search'", "st.checkbox('Refine previous search'"),
                                             ('One recorded position and season per search. Descriptive phrases map to editable '
                                              'event-based proxies, not direct assessments of ability.',
                                              'Search one position and season at a time. Football qualities are translated into editable '
                                              'statistics, not direct ability ratings.'),
                                             ('The interpreter accepts natural phrases; these are examples, not required exact wording. '
                                              'Unqualified output normally uses per-90 rates. Explicit totals are different. Bare '
                                              'dribbling rate is interpreted as success percentage, not volume; check the proposed metric.',
                                              'Use your own football wording. By default, counts are per 90 minutes. Dribbling rate means '
                                              'success percentage unless you specify volume or totals.'),
                                             ('Attribute proxies: ', 'Suggested statistics: '),
                                             ('Confirm that all requested conditions are represented. The interpreter can misunderstand a '
                                              'phrase or omit a condition; unsupported requirements must be checked outside ScoutIQ. No '
                                              'player is selected by the interpreter.',
                                              'Check that all your requirements are included. ScoutIQ may misunderstand wording; assess '
                                              'qualities that are not measured through other scouting evidence.'),
                                             ('Approve criteria and search players', 'Find matching players'),
                                             ('Calculating validated statistical search…', 'Finding matching players…'),
                                             ('Approve the current settings to calculate results. Edited criteria invalidate previous '
                                              'results.',
                                              'Select Find matching players to run this search. Changes require a new search.'),
                                             ("a.metric('Candidate profiles'", "a.metric('Players considered'"),
                                             ("b.metric('Mandatory matches'", "b.metric('Meet requirements'"),
                                             ("c.metric('Ranked population'", "c.metric('Ranked profiles'"),
                                             ("{audit['missing_weighted']} profiles lacked complete weighted evidence. Benchmarks use the "
                                              'same role and season, all covered competitions, and 900+ minutes. At least ten valid peers '
                                              'per metric are required.',
                                              "{audit['missing_weighted']} profiles lack statistics needed for ranking. Compared with "
                                              'same-position peers that season (900+ minutes across covered leagues; at least 10 valid '
                                              'peers per statistic).'),
                                             ('Benchmark peer counts', 'How many players are compared?'),
                                             ('No candidates satisfy the approved criteria and evidence requirements. Edit the settings; '
                                              'filters are never automatically relaxed.',
                                              'No players meet all requirements with enough data. Try relaxing your filters; ScoutIQ never '
                                              'changes them automatically.'),
                                             ('Why this candidate ranked here', 'Why this player ranks here'),
                                             ("c.number_input(f'Weight {i+1}'", "c.number_input(f'Importance {i+1}'")],
 'src/scoutiq_criteria_ui.py': [('Age filter requires an accepted age or an estimated upper bound at or below the limit; unknown ages are '
                                 'excluded.',
                                 'Age limits exclude unknown ages and estimates that may exceed the limit.'),
                                ('No finite statistics are available in this position and season.',
                                 'No usable statistics for this position and season.'),
                                ('All weighted metrics must have valid evidence. Target-range utility is 100 inside the range and loses '
                                 'one point per percentile point outside it. Missing evidence is not scored as zero.',
                                 'Ranking requires every preferred statistic. Target ranges give full credit inside the range and reduce '
                                 'credit by one point per percentile point outside it. Missing data is not treated as zero.'),
                                ('Percentiles: same position and season, all five covered leagues, 900+ positional minutes; at least 10 '
                                 'finite peers per metric. Candidate age, league and minute filters do not change this benchmark. Midrank '
                                 'ties can change how many players qualify; missing values never qualify for a requirement.',
                                 'Compare with same-position players that season across all five leagues (900+ minutes; 10 valid peers per '
                                 'statistic). Your filters do not change that comparison group. Ties affect the number who qualify; '
                                 'missing values do not qualify.'),
                                ('Low-minute rates can be volatile. Percentiles are numeric ranks, not ability grades. Recruitment results '
                                 'may include profiles without an ML archetype.',
                                 'Stats from limited minutes can be misleading. Peer rankings are not ability ratings. Players without a '
                                 'playing-style assignment may appear.'),
                                ('No profiles meet these requirements. Try relaxing the percentile thresholds, choosing different metrics '
                                 'or reducing candidate restrictions.',
                                 'No players meet these requirements. Try a wider percentage range, different statistics or fewer '
                                 'restrictions.'),
                                ("st.expander('Benchmark details')", "st.expander('How players are compared')"),
                                ('Contributions add to the fit score before rounding. The score is relative to your selected criteria, not '
                                 'a probability, ability grade or similarity distance.',
                                 'The score adds each quality’s contribution. It reflects your requirements, not a player rating or '
                                 'probability of success.'),
                                ("horizontal=True,key='criteria_mode')",
                                 "horizontal=True,key='criteria_mode',format_func=lambda v: {'Statistical leaderboard':'Top "
                                 "performers','Custom recruitment criteria':'Must-have qualities','Weighted recruitment fit':'Must-haves & "
                                 "preferences'}[v])"),
                                ("horizontal=True,key='criteria_order')",
                                 "horizontal=True,key='criteria_order',format_func=lambda v: {'Mean directional percentile':'Overall match "
                                 "to requirements','Selected statistic':'One statistic'}[v])")],
 'src/scoutiq_history_ui.py': [('Coverage is limited to the five source competitions and recorded seasons. All recorded seasons are shown, '
                                'including seasons after the selected profile. Last observed role clubs are not a complete transfer '
                                'history.',
                                'Career history covers the five leagues in our data, including later seasons. Club records are not a '
                                'complete transfer history.'),
                               ('Each bar is a separate competition-season. Wide midfielder and Winger buckets are consolidated; '
                                'unclassified substitute minutes are retained. Match-recorded roles are not exact in-match positional '
                                'intervals.',
                                'Each bar represents a league season. Wide midfielders and wingers are grouped here; unknown substitute '
                                'minutes are included. Positions are recorded per appearance, not tracked throughout the match.'),
                               ('Each point is one exact competition-season-role profile. Percentiles use the same role and season across '
                                'all covered leagues, ≥900 minutes and ≥10 finite peers per metric. Changing the displayed minimum does '
                                'not change peers. Missing values and missing seasons are not filled with zero.',
                                'Each point represents a position and league season. Compare with same-position peers that season (900+ '
                                'minutes, at least 10 valid peers per statistic). Display filters do not change those peers. Missing '
                                'seasons and values stay blank.'),
                               ('Percentiles describe numeric standing, not talent. Lower values can be desirable for some metrics. '
                                'Competition, role, team context and sample size affect comparisons.',
                                'Peer rankings are not talent ratings. Lower can be better for some statistics. Consider league, role, '
                                'team and playing time.'),
                               ('Different competitions: changes are descriptive, not league-strength adjusted.',
                                'Different leagues: differences are not adjusted for league strength.'),
                               ('Archetypes are existing model assignments, not new predictions. No assignment is invented for '
                                'descriptive-only profiles. Labels are role-specific and not directly comparable across different '
                                'positions; independent scouting review may be pending.',
                                'Playing styles come from the existing model, not predictions. Some players have no assignment. Styles '
                                'differ by position and may need independent scouting review.')],
 'src/scoutiq_match_ui.py': [('Show match-level performance analysis', 'Show match history'),
                             ('Loading recorded appearances and checking position-minute totals…', 'Loading and checking match history…'),
                             ('Positive-minute appearances only, within the five covered leagues. No unused substitutes, cup or '
                              'international matches are inferred. The selected competition-season is the default; career scope may '
                              'include matches after the selected profile.',
                              'League appearances with playing time only. Cup and international matches are not covered. Career view may '
                              'include later seasons.'),
                             ('Match performance metrics (up to six)', 'Match statistics (up to six)'),
                             ('Per-90 metrics use actual played minutes. Match percentages require at least one attempt; rolling '
                              'percentages use summed attempts and the established 10/20-attempt minimum. Missing evidence is not zero.',
                              'Per-90 stats use minutes played. Match accuracy needs at least one attempt; recent-form accuracy uses '
                              'combined attempts (minimum 10 or 20, depending on the statistic). Missing data stays blank.'),
                             ('Show underlying event counts', 'Show action totals'),
                             ('Each point is a recorded appearance, not a scheduled team fixture. Short appearances can produce extreme '
                              'per-90 rates.',
                              'Each point is an appearance. Short cameos can produce extreme per-90 figures.'),
                             ('Partial recent sample: fewer qualifying appearances than the selected window. Full rolling values require a '
                              'complete window.',
                              'Fewer matches are available than requested. Full recent-form averages need the complete match window.'),
                             ('Recent sample has fewer than 90 minutes; interpret rates cautiously.',
                              'Less than 90 minutes played in these matches; treat the numbers cautiously.'),
                             ('The rolling window controls the calculation; chart range controls how many appearance endpoints are '
                              'displayed. Each point uses only qualifying appearances up to and including that match. Per-90 = 90 × '
                              'sum(events) / sum(minutes); percentages = 100 × sum(successes) / sum(attempts). Totals are window totals. '
                              'Career windows can span seasons and clubs; position filters can skip intervening appearances in other '
                              'roles.',
                              'Each point summarizes the chosen number of matches up to that appearance. Per-90 rates use combined '
                              'minutes; accuracy uses combined attempts. Totals cover those matches. Career views can span clubs and '
                              'seasons, and position filters can skip appearances in other positions.'),
                             ('Include partial warm-up windows', 'Include shorter match windows'),
                             ('Open circles indicate partial warm-up windows (fewer than the selected number of appearances). Hover to see '
                              'the actual sample size. Window totals from partial samples are not directly comparable with full-window '
                              'totals; rates may be less stable.',
                              'Open circles mean fewer matches were available. Hover to see how many. Compare totals only for equal-length '
                              'match windows; shorter samples can be less reliable.'),
                             ('Unweighted distribution of individual match values after the minimum-minute filter. IQR is the middle 50% '
                              'spread; sample SD measures variation in the same units. At least three finite appearances are required for '
                              'spread estimates. Lower variation is not automatically better; role, opponents, tactics and minutes affect '
                              'it. No universal consistency score is assigned.',
                              'Match-to-match variation after the minutes filter. The middle 50% range and standard deviation describe '
                              'spread (at least three valid matches). Less variation is not always better: role, opponents, tactics and '
                              'minutes matter.')],
 'src/scoutiq_pca_maps_ui.py': [('Zoom or pan to explore; use the camera icon for a local PNG. Points close in two dimensions are not '
                                 'necessarily close in the full similarity space. Clusters may overlap in this projection.',
                                 'Zoom or pan to explore, or save a chart image. Nearby players on this map may differ in other '
                                 'statistics; playing-style groups can overlap.'),
                                ('Shares count records, not unique players. The same player can appear in several seasons or competitions.',
                                 'Shares count player profiles. A player may appear in several seasons or leagues.'),
                                ('Empty selections show no profiles. An age filter excludes unknown ages and uncertain age ranges that '
                                 'extend past the limit.',
                                 'Choose filters to display players. Age limits exclude unknown ages and estimates that may exceed the '
                                 'limit.'),
                                ('Only complete-case ML profiles are eligible for this map.',
                                 'Only players with complete model statistics appear on this map.')],
 'src/scoutiq_visual_ui.py': [('Full descriptive scouting data is required.', 'Full player statistics are required.'),
                              ('No comparable points; try changing filters or metrics.',
                               'No comparable players; try different filters or statistics.'),
                              ('Totals favor more minutes. Direction is descriptive guidance, not a player-quality verdict. Missing '
                               'statistics and insufficient peers stay blank.',
                               'Totals favor more playing time. Higher values are not always better. Missing statistics and comparisons '
                               'stay blank.')],
 'src/scoutiq_advanced_comparison_ui.py': [('Same recorded position and season, peers with ≥900 positional minutes and ≥10 finite values '
                                            'per metric. Numeric percentile is not a quality score; league-specific ranks do not adjust '
                                            'for league strength.',
                                            'Compare with same-position players that season (900+ minutes; at least 10 valid peers per '
                                            'statistic). Rankings are not ability ratings or league-strength adjustments.'),
                                           ('Radar requires at least three finite shared metric axes across all selected profiles.',
                                            'A radar needs at least three comparable statistics for every selected player.'),
                                           ('Blank values are unavailable, not zero. The table retains metrics omitted from the shared '
                                            'charts.',
                                            'Blank means unavailable, not zero. The table includes statistics that cannot be charted for '
                                            'every player.'),
                                           ('Largest absolute gaps per comparison profile (up to three). These are descriptive '
                                            'differences, not causal findings or recommendations.',
                                            'Up to three biggest statistical differences for each player. They describe performance, not '
                                            'causes or recruitment recommendations.')],
 'src/scoutiq_team_profiles_ui.py': [('Results describe only included clean fixtures; not an official league table. Partial seasons and '
                                      'excluded matches may affect comparisons.',
                                      'Only matches in our dataset count. This is not an official league table; incomplete seasons can '
                                      'affect comparisons.'),
                                     ('Events are aggregated from all recorded player rows, including zero-minute event rows. Eleven '
                                      'identified starters and known starter status are required for each event side. This is a coverage '
                                      'screen, not proof that every event is present.',
                                      'Team totals include all recorded player actions. We require eleven identified starters and known '
                                      'starter status for each team; even then, some events may be missing.'),
                                     ('Peer pool: same competition, season and venue selection, at least five valid fixtures and 80% '
                                      'metric coverage per club; at least five qualifying clubs per metric. Each metric uses its own valid '
                                      'fixtures. Ratios are ratios of summed counts, not averages of match percentages.',
                                      'Compare clubs in the same league, season and venue (at least five valid matches, 80% data coverage '
                                      'and five clubs per statistic). Accuracy uses combined attempts, not average match percentages.'),
                                     ('Pass share is a share of recorded pass attempts, not ball possession. Long balls per 100 passes is '
                                      'a recorded event ratio, not a direct tactical label.',
                                      'Pass share is not possession. Long balls per 100 passes describes passing choices, not a tactical '
                                      'instruction.'),
                                     ('Numeric gaps are not automatically strengths or weaknesses. Both clubs use the same comparison '
                                      'scope; missing values remain blank.',
                                      'Differences are not automatically strengths or weaknesses. Both clubs use the same comparison '
                                      'group; missing values stay blank.'),
                                     ('Direct links below include verified ML-index profiles only; other squad members can be found in '
                                      'Player Explorer.',
                                      'Direct links cover players in the similarity model. Find other squad members under Find a player.')],
 'src/scoutiq_reports_ui.py': [('All positive-minute roles', 'All positions played'),
                               ('Include written statistical assessments', 'Include written scouting assessments'),
                               ('Includes both exact profiles, descriptive metrics and shared percentile axes. Local research only.',
                                'Includes both player profiles, performance statistics and comparable charts. Local research only.'),
                               ('Saved priorities, status and notes plus optional current exact-profile statistics. Local research only.',
                                'Includes saved priorities, status, notes and optional player statistics. Local research only.')],
 'src/scoutiq_written_reports_ui.py': [('Written statistical scouting assessment', 'Scouting assessment'),
                                       ('Supporting statistical evidence & interpretation rules', 'Supporting statistics & methodology'),
                                       ('Only metrics referenced by the stored interpretation are shown. Missing values are not zeros.',
                                        'These are the statistics used in the assessment. Missing values stay blank.')],
 'src/scoutiq_watchlists_ui.py': [('Local single-user workspace. Save exact competition, season, player and recorded position; notes and '
                                   'priorities persist in PostgreSQL. No ML eligibility requirement.',
                                   'Your local scouting workspace. Save players by league, season and position, along with your notes and '
                                   'priorities.'),
                                  ('Saved profile no longer exists in the current local artefacts. Its snapshot and notes are retained; '
                                   'profile navigation is unavailable.',
                                   'This saved player profile is unavailable in the current data. Your saved information and notes are '
                                   'retained.'),
                                  ('Compare shortlisted profiles', 'Compare shortlisted players'),
                                  ('Advanced comparison (up to five profiles)', 'Compare up to five players')],
 'src/scoutiq_shadow_squads_ui.py': [('Local planning workspace. Build alternative squads from exact recorded profiles; this is not a '
                                      'current registered roster or a transfer feasibility model.',
                                      'Build your squad plans using recorded player profiles. This is not a current registered squad or a '
                                      'check of transfer availability.'),
                                     ('Some saved historical profiles are unavailable. Their snapshots are retained; they do not count as '
                                      'available depth.',
                                      'Some saved players are unavailable in the current data. Their saved details remain, but they do not '
                                      'count towards squad depth.'),
                                     ('Role is preselected; apply your written requirements using the existing recruitment filters. Notes '
                                      'do not automatically become statistical filters.',
                                      'The position is already selected. Set your requirements in the recruitment search; notes do not '
                                      'automatically filter players.')]}
for _name, _pairs in MORE_COPY.items():
    COPY.setdefault(_name, []).extend(_pairs)


# Keep the detailed interpretation warnings available, but do not fill the
# recruitment form with routine defaults. Unresolved warnings stay prominent.
COPY['src/scoutiq_recruitment_assistant_ui.py'] += [
    ("if routine: st.caption(' '.join(routine))", "if routine:\n        with st.expander('Search assumptions & defaults'):\n            st.caption(' '.join(routine))"),
    ("a.selectbox(f'Metric {i+1}'", "a.selectbox(f'Statistic {i+1}'"),
    ("b.selectbox(f'Direction {i+1}'", "b.selectbox(f'Prefer {i+1}'"),
    ("st.number_input('Number of metrics'", "st.number_input('Number of statistics'"),
    ("'Recognized statistics: '", "'Suggested statistics: '"),
]


def plan(root):
    root=Path(root)
    result={}; notes=[]
    for name,pairs in COPY.items():
        if name in SIGNED: raise ValueError('Attempt to alter signed report input')
        path=root/name
        if not path.is_file(): raise FileNotFoundError(path)
        before=path.read_text(encoding='utf-8-sig'); after=edit_main(before) if name==MAIN else before
        count=0
        for old,new in pairs:
            if old in after:
                count+=after.count(old); after=after.replace(old,new)
        ast.parse(after,filename=name)
        if before!=after: result[name]=after
        notes.append((name,count))
    return result,notes


def install(root,dry_run=False):
    root=Path(root); result,notes=plan(root)
    for name,count in notes: print(f'{name}: {count} wording updates')
    print(f'{len(result)} existing files to update. New modules/tests were supplied in the ZIP.')
    if dry_run or not result: return result
    # Backup originals in the already-local data directory, never overwrite player data.
    backup=root/'data'/'ui_consolidation_backups'/('ui_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.zip')
    backup.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(backup,'w',ZIP_DEFLATED) as z:
        for name in result: z.write(root/name,name)
    for name,content in result.items():
        p=root/name; tmp=p.with_name(p.name+'.ui.tmp')
        tmp.write_text(content,encoding='utf-8'); tmp.replace(p)
    print(f'Installed. Original UI files backed up at {backup}')
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--dry-run',action='store_true'); args=ap.parse_args()
    install(ROOT,args.dry_run)
