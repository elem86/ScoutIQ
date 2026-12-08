# ScoutIQ offline natural-language recruitment assistant

## Installation

On `feature/natural-language-recruitment`, extract the ZIP into the project root, replacing the earlier assistant files. If the previous assistant package was installed, no installer is necessary. Otherwise run `python install_recruitment_assistant.py` (the installer is included and idempotent on the expected merged Shadow Squads app). Then:

```powershell
python -m unittest discover -s tests -p "test_scoutiq*.py" -v
python -m streamlit run streamlit_app_v4.py
```

Open Natural-language recruitment. There is no model selector or Ollama mode. The interpreter uses Python's standard library; it does not download a model, contact an API, access the network or start a process. Existing local data and application dependencies are still required; PostgreSQL is needed only for persistent watchlist/shadow-squad actions. This is an English domain-specific deterministic NLP interpreter, not an embedded or trained LLM.

## Vocabulary and semantics

The base role, metric, league and multi-metric phrase dictionary is augmented with generated success-rate phrase variations and conversational aliases (plus actual catalogue metric/competition display labels); supported features are restricted to the existing metric registry. All nine roles are represented. The interpreter proposes statistical proxies for ball-playing defenders, box-to-box midfielders, registas, target men, false nines, clinical finishing, creativity, and other common terms. These are not inferred tactical roles or scouting observations. Single-word spelling correction is restricted to unique close one-edit matches of long known aliases; the user is told about corrections. Compound and ambiguous phrases are limited; the entire request always needs review. “Young” proposes age at most 23; “wonderkid” at most 21; these are editable conventions. Under 23 means at most 22 at season start. New metrics default to a mandatory top/bottom 20% filter in the selected direction and also contribute to weighted ranking. Set Required % to 0 for a ranking-only preference. Explicit per-metric thresholds override the default; previous edited thresholds are preserved in follow-ups. Explicit adjacent top/bottom percentages are mandatory AND conditions for single metrics. Ambiguous thresholds on a group of proxies require manual editing. Missing, incompatible or unsupported metrics must be corrected before searching. Recognized unavailable competitions and seasons generate warnings; a best-effort coverage check displays meaningful residual words in a “Not fully interpreted” warning; it is not a proof of complete understanding. An empty competition selection means all covered competitions. No live age, current availability, salary, contracts, physical attributes, preferred foot, pressing, off-ball or mental characteristics are inferred. Minimum age, absolute-statistic thresholds, maximum minutes, OR logic and advanced tactical requirements are not supported. The interpreter does not create new statistics. One role and season per search; multi-role recruitment remains in the existing page.

## Follow-ups

First interpret and edit a valid search. Check Refine the last valid edited search, then enter a follow-up. Examples:

- Increase minimum minutes to 1800 and include the Bundesliga.
- Only Serie A.
- Remove key passes.
- Prioritise progressive passing.
- Top 10% key passes.
- Key passes weight 5.
- No age limit.
- All leagues.
- Switch to 2024/25.

Supported changes preserve unmentioned settings, including the separate career-exclusion checkbox. Unrecognized changes retain the previous plan and produce a warning. Earlier requests (up to ten) remain visible in the session; they are not persisted. A new search with refinement unchecked starts from defaults. Incompatible old settings may need manual editing after changing the role or season. Approve the complete plan again to calculate results. Ranking does not use the language interpreter, and editing invalidates previous rankings. The existing weighted engine, percentile thresholds, peer definitions, source data, report files, ML artifacts, SQL schema, individual and batch shortlist integrations and CSV export remain unchanged.

## Separate Ollama report workflow

Existing development-time report scripts, SQLite checkpoint, experimental AI drafts and v2.1 deterministic catalogue are not modified by this package. Ollama is optional for generating experimental report drafts only. Retain the separate resume signature fix if installed. No Ollama-refined report drafts are automatically approved or surfaced by this assistant. Do not commit or publish local player-level outputs or datasets; source rights remain unresolved.

## Acceptance

1. Stop Ollama entirely; disconnect internet if desired. Start Streamlit and interpret a request with a named role, explicit age, season, competition, minutes and metrics. No model download or inference service should be requested.
2. Try a young ball-playing defender, target man, or box-to-box midfielder. Check proxy choices and warnings, edit the weights, select a season and approve the search.
3. Try top 20% non-penalty xG, bottom 20% dispossessions, and an unsupported physical/contract request. Do not approve a plan that drops an essential requirement.
4. Refine minimum minutes, add a competition, change a threshold, remove a metric and clear the age restriction. Verify unmentioned settings stay unchanged. Uncheck refinement to start a fresh search.
5. Compare identical approved settings with manual weighted search; results and explanations should match. Edit a criterion and verify results disappear until reapproval.
6. Test profile navigation, watchlist, single/bulk shadow-squad additions, and private CSV export.

Tests cover the interpreter, plan validation, mocked engine forwarding, installer and no-network parsing; the real-engine synthetic parity test skips without the full repository. Browser, actual data and database acceptance remain local tasks.

## Language coverage update

Extract this update over the already installed offline assistant; no installer is needed. The exact query “Looking for a central defender with good interception and headers won rate.” proposes Centre-back, Interceptions / 90, and Aerial success percentage, with equal-weight highest-value preferences and a required top 20% on both metrics. The aerial-success statistic is based on recorded aerial duels won divided by attempted aerial duels (not a header-only statistic). Header win rate, headers won %, and percentage of headers won are equivalent proxies. Headers won alone maps to aerial duels won / 90 instead. Eight metric families generate combinations of event nouns, outcome words, and percentage/rate qualifiers. Singular interception is now an exact alias, not a spelling correction. Unsupported specialised metrics (e.g. header goals, save percentage) do not silently map to a broad parent metric. A residual-text warning surfaces some unmatched conditions alongside successful mappings. Absolute raw thresholds remain unsupported; a top 20% rank and a raw success rate of 70% are different concepts. Routine defaults are displayed as captions instead of separate warning boxes. Season remains an explicit user selection if not requested. No ranking, report catalogue, database, model, or Ollama batch changes. Run the same regression suite and test real queries in Streamlit.

## Default percentile requirement update

Fresh interpreted and manually added metrics default to 20%. The engine applies all positive requirements together (AND), so multiple strict metrics may yield few or no candidates. No automatic relaxation is performed. Increase Required % to 30 or 40 for broader coverage, or set it to 0 for ranking-only behavior. Explicit raw-statistic thresholds remain unsupported; the default 20% is not a conversion of a raw percentage. Reinterpret the query as a fresh search (refinement unchecked) to apply the new defaults to an existing session. No changes to the statistical engine or Ollama batch.

## Registry-wide vocabulary implementation

This package supersedes the previous language expansion and default percentile fix. Extract at the repository root; no installer is needed if the assistant is already installed. The actual interpreter now imports `src/scoutiq_recruitment_vocabulary.py`, which covers every one of the 67 current registered recruitment metrics. It includes curated singular/plural and conversational expressions, per-90 and total forms, generated G+A combinations and spoken success-rate constructions. The matcher indexes normalized phrases by starting token and resolves longer overlapping phrases first. Registry terms take precedence over identical legacy aliases, while explicitly defined role/archetype groups remain intact. No ML or statistical engine, signed source data, database, report catalogue or Ollama script is altered. The searchable terminology reference in the assistant is optional guidance, not a required input syntax.

Interpretation conventions:

- Goal contribution, goal involvement, G+A, G/A, and combined goals and assists default to goals plus assists per 90. Explicit season/total wording maps to the separate season-total statistic. “High goals and low assists” remains two separate preferences. “Goals or assists” is flagged as unsupported OR logic, not converted into a sum.
- “Dribbling rate” proposes dribble success percentage, with a note that it is ambiguous. Explicit dribbling rate per 90 maps to attempts per 90; successful dribbles per 90 maps to completed attempts per 90. Likewise, accuracy means a percentage, not the number of successful actions. “Accurate crosses” proposes cross accuracy.
- The same principle applies to aerial, pass, tackle, long-ball and through-ball families. Event volume is not efficiency. Goal contribution share, xG+xA, save percentage, goal conversion, xG per shot, per-match rates, pressing and other measures not registered are not silently substituted with a nearby metric. Unavailable catalogue metrics are flagged. Broader contextual phrases may still be proxies, not verified football ability.
- New requirements keep the default 20% mandatory percentile threshold and equal weight unless modified by the request. Explicit thresholds and prior edited values are preserved. Approval is still required before ranking; absolute raw-value thresholds remain unsupported.
- A deterministic parser is not a general-purpose LLM; unfamiliar phrases, tactical nuances, negation or complicated conditions may need manual review. Unsupported-fragment detection is best-effort, not proof of completeness. The parser remains entirely offline and does not import or call Ollama.

Regression audit: independent snapshot of all 67 registry keys and natural-language examples; real registry comparison when the full repository is installed; all curated surface forms; all generated registry phrases through the actual phrase matcher; complete compound requests across the nine roles; totals vs rates; unsupported expressions; follow-ups; and disabled-network test. The prior assistant and installer tests remain. Actual local Streamlit rendering and full-dataset search parity remain acceptance tasks. No local data, player outputs or credentials are included in this patch.

## Contextual tactical role inference and accuracy language

The offline interpreter now recognizes a generic position noun followed by a bounded football-specific tactical description. For example, `Midfielder who sits deep and have accurate long balls.` suggests **Defensive midfielder** and **Long-ball accuracy (%)** (highest, weight 1, required top 20%). No other hard filters are invented. The role is a proposal, not evidence that the player occupies a particular tactical zone. The season is still selected by the scout.

Midfield descriptions distinguish holding, two-way and advanced roles; other contextual rules cover central defenders, wide defensive roles, central forwards and wide attackers. Generic nouns alone remain ambiguous. A literal role attached to the same described player takes precedence; unrelated conflicting role mentions or conflicting contextual suggestions require manual selection. Negated contextual predicates are not positive role evidence. Predicates such as playing behind the striker do not cause the referenced striker to be selected as the candidate role. Tactical descriptions cannot establish actual off-ball positioning from the available event data.

Accuracy expressions are composed across pass, cross, long-ball, through-ball and shot families (adjective before the event, noun plus copula/adjective, and verb/adverb forms). Accurate long balls map to the success ratio, not completed-long-ball volume. Explicit volume terms remain distinct. Shot accuracy is the registered shots-on-target proportion, not conversion. Unsupported terms and remaining unmatched fragments are still flagged. The searchable glossary includes role examples. The language engine is still deterministic, with bounded contextual patterns, not a general-purpose model.

Install by overwriting the files in this patch after the full vocabulary update. No installer, Ollama, new dependencies, database writes, or source/model changes. Tests: `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. In the isolated patch environment, 100 tests ran, 99 passed and one full-repository integration test skipped. The existing 87-test suite is preserved, plus 13 contextual test methods with multiple sentence variants. Verify against the local Streamlit catalogue; no player data included in this patch.

## Semantic audit: coordinated measurements and directional polarity

This cumulative patch supersedes all previous assistant updates. Extract the archive at the repository root, overwriting the included files. If the assistant was already installed, do not run the installer again. If not, the included installer uses the existing guarded navigation hooks.

The interpreter distinguishes the quality of a multi-statistic concept from the numerical direction of its constituent metrics. High ball retention or security favors higher pass accuracy and fewer dispossessions and miscontrols. Low ball losses favors fewer dispossessions and miscontrols. A direct request for high dispossessions still means highest numeric dispossessions; a conflict between that and high retention is flagged, and the explicit numeric direction is retained. All new individual metrics still default to the best 20% in the selected direction. A raw top/bottom threshold remains explicit; a threshold for an abstract proxy bundle remains ambiguous and requires manual review. Changing a metric in the editor defaults its direction independently rather than inheriting the previous metric's direction.

Coordinated expressions such as “long ball and passing accuracy” and “passing, crossing and long ball accuracy” now apply the shared measurement to every recognized subject. This is bounded to registered compatible measurement families, and preserves explicit volume phrases such as progressive passes and crossing accuracy. Shared explicit preceding top/bottom percentiles are distributed to all coordinated subjects. Negated shared measurements are flagged and do not create new positive filters. Ambiguous mixed units remain subject to manual review. Common shared card nouns are supported. The assistant continues to flag unsupported raw thresholds, OR conditions and unavailable attributes.

“Good midfielder who sits in front of the defence with high long ball and passing accuracy and also high ball retention” produces a suggested Defensive midfielder role and four criteria: high long-ball accuracy, high pass accuracy, low dispossessions, low miscontrols (20% each). Recorded role alone does not establish defensive quality; explicit “can defend”, “good defensively”, or “defensive contribution” adds three event proxies: tackles won, interceptions, ball recoveries. They are not proof of off-ball positioning or defending quality, and seven mandatory percentile requirements can be very restrictive. Edit them or make selected metrics ranking-only if required. The search engine does not relax them automatically.

Audit: 67 metrics × six numeric/quality modifier cases; all 53 defined proxy phrases × four modifier cases; compound efficiency language, adverse concepts, explicit-vs-proxy conflicts, role negation, independent explicit volume, follow-up preservation, mocked engine handoff, manual editor defaults, and disabled-network execution. Earlier vocabulary, contextual role, installation and validation tests are included. Isolated test run: 114 tests, 113 passed, one full-checkout integration test skipped. Actual Streamlit rendering, database/watchlist integration, and ranking against local data must be verified in the user's environment. This audit improves supported grammar but does not establish unrestricted English understanding or guarantee all scouting queries are interpreted correctly. No data, statistical engine, report generation, database, or Ollama changes.

## Broad football attributes (concept family expansion)

This cumulative package supersedes the semantic audit patch. It adds `src/scoutiq_recruitment_concepts.py`, a curated family-based mapping for broader attributes, including defensive/defending skills, abilities, qualities and capabilities, ball security, creativity, finishing, passing, dribbling, aerial play, tackling, crossing, long passing, discipline, first touch and attacking output. Specific registered metric phrases retain their original mappings. Subject contractions such as “I'm” are normalized without interpreting them as positions. The searchable terminology reference also lists concept bundles and their recommended numeric directions.

The exact request “I'm looking for a midfielder that plays in front of the defence, with high defensive skills and good long ball and passing accuracy” suggests Defensive midfielder, tackles won per 90, interceptions per 90, ball recoveries per 90, long-ball accuracy and pass accuracy. All five are highest numeric percentile, weight 1, required top 20% by default. Season remains an explicit selection. Broad defending is an event-based proxy, not a direct measure of defensive skill or tactical positioning. High ball retention remains distinct and uses pass accuracy, fewer dispossessions and fewer miscontrols. Qualifiers such as low/poor/weak on recognized concepts invert the quality direction; direct numeric metric requests are still literal. Specific unsupported concepts, e.g. defensive awareness or retention under pressure, must not silently become broader event metrics. Generic “good skills” still requires clarification. All mandatory criteria are ANDed and can be edited or changed to ranking-only. No automatic relaxation.

Install by overwriting the included files at the repository root; no installer needed if the assistant is already installed. Run the full regression suite and re-interpret the original request. 126 tests ran in the isolated environment, 125 passed, one full-repository integration test skipped. Earlier registry, concept polarity and coordinated-language tests are preserved. New tests cover full phrases, independent expected directions, unsupported qualifiers, negation, follow-ups and mocked search handoff. Actual Streamlit and local data integration remain outstanding. No changes to Ollama, statistical data, existing engine or databases.

### Season selector and everyday defensive terminology correction

The glossary previously reused the season-label dictionary's variable name for a proxy description, causing a string `.get()` exception during the season selectbox render. The two variables are now distinct. The page regression test executes the real page and editor with a Streamlit widget double (including all selectbox formatting callbacks), with empty/matching/nonmatching glossary filters, an explicit selected season, and manual setup. This is not a real Streamlit browser test.

Bare defence/defense/defending and ball-playing skill/ability/quality expressions now map to the existing defensive and distribution proxy families. Defensive-line references in contextual role phrases are excluded from this mapping; unsupported specific attributes such as defensive awareness remain flagged. `Central defender with good defense and ball playing skills` yields Centre-back, tackles won, interceptions, ball recoveries, pass accuracy and progressive passes, all highest/top 20% by default. Confirm the selected season and review the proxy interpretation before searching. No signed data, report checkpoints or ranking formulas are changed. Extract the cumulative ZIP over the installed assistant, restart Streamlit, and run the full local regression suite.
