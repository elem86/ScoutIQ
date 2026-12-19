"""Offline compositional grammar. No data retrieval or model calls.

A coordinated phrase can share a measurement word (e.g. long ball and pass
accuracy). Expand only when every subject is a known compatible metric family.
Keep explicit event-volume, role, age and scope constraints untouched.
"""
import re
from src.scoutiq_recruitment_vocabulary import ACCURACY_FAMILIES

# Each subject maps to the canonical efficiency expression. Generic words
# like 'ball', 'defending' and 'shooting volume' are deliberately excluded.
FAMILIES = {
    **{noun: f'{noun} accuracy' for nouns in ACCURACY_FAMILIES.values() for noun in nouns},
    'dribble':'dribble success rate','dribbles':'dribble success rate','dribbling':'dribble success rate',
    'take on':'dribble success rate','take ons':'dribble success rate',
    'tackle':'tackle success rate','tackles':'tackle success rate','tackling':'tackle success rate',
    'headers':'aerial success','header':'aerial success','heading':'aerial success',
    'aerial duel':'aerial success','aerial duels':'aerial success','aerial':'aerial success',
}
# Canonical labels guaranteed by the registered vocabulary.
for noun in ACCURACY_FAMILIES['shot_on_target_pct_benchmark']:
    FAMILIES[noun]='shot accuracy'
ACCURACY_SUBJECTS={n for ns in ACCURACY_FAMILIES.values() for n in ns}
SUBJECT=r'(?<!\w)(?:'+ '|'.join(re.escape(n) for n in sorted(FAMILIES,key=lambda n:(-len(n),n)))+r')(?!\w)'
# Require at least two subjects. Permit comma-separated lists and Oxford comma.
JOIN=r'(?:\s*,\s*(?:and\s+)?|\s+and\s+)'
LIST=rf'{SUBJECT}(?:{JOIN}{SUBJECT}){{1,5}}'
SUFFIX=re.compile(rf'(?P<subjects>{LIST})\s+(?P<kind>accuracy|precision|completion\s+(?:rate|percentage)|success\s+(?:rate|percentage)|win\s+(?:rate|percentage)|efficiency)\b')
PREFIX=re.compile(rf'\b(?P<kind>accurate|precise|efficient)\s+(?P<subjects>{LIST})')
NEGATIVE=re.compile(r'\b(?:not|no|without|avoid|remove|drop|exclude|ignore|rather than|instead of)\s+(?:(?:high|low|good|strong|excellent|the)\s+)?$')

def expand_coordination(text):
    """Return normalized text and explanations for supported shared measurements.

    Do not guess the scope of negation, an explicit threshold, or a mixed
    measurement phrase. Unsupported cases are left for normal review warnings.
    """
    notes=[]
    def expand(m):
        nouns=[n.group() for n in re.finditer(SUBJECT,m['subjects'])]
        kind=m['kind']
        if len(nouns)<2: return m.group()
        if kind in ('accuracy','precision','accurate','precise') and not set(nouns)<=ACCURACY_SUBJECTS: return m.group()
        if kind.startswith('win') and any(n in ACCURACY_SUBJECTS for n in nouns): return m.group()
        before=text[max(0,m.start()-75):m.start()]
        after=text[m.end():m.end()+40]
        # Never eat the subject of a qualified event such as key passes,
        # progressive passes or completed crosses.
        if re.search(r'\b(?:progressive|key|completed|attempted|successful|failed|non penalty|final third|blocked)\s*$',before):
            return m.group()
        if m.re is PREFIX and re.match(r'\s*(?:completed|attempted|won|missed|successful|inside|into|on target)\b',after):
            return m.group()
        if re.match(r'\s*(?:per (?:90|ninety|match|game)|p90|in total|per season)\b',after):
            notes.append('Shared measurement with an explicit event unit needs manual review; no automatic expansion.')
            return m.group()
        if NEGATIVE.search(before):
            notes.append(f'Negated shared measurement “{m.group()}” needs manual review; no new metric added.')
            return ' '
        threshold=re.search(r'\b(?:top|bottom)\s*\d+\s*%\s*(?:in|for|of|at)?\s*$',before)
        if re.match(r'\s*(?:in\s+the\s+)?(?:top|bottom)\s*\d+\s*%',after):
            notes.append(f'Percentile scope after “{m.group()}” needs manual review; no automatic expansion.')
            return m.group()
        # A leading directional adjective applies to every coordinated subject.
        qualifier=re.search(r'\b(high|higher|low|lower|excellent|elite|exceptional|strong|good)\s*$',before)
        inherited=(threshold.group().strip()+' ') if threshold else ((qualifier[1]+' ') if qualifier else '')
        parts=[FAMILIES[n] for n in nouns]
        expanded=parts[0]+''.join(' and '+inherited+p for p in parts[1:])
        notes.append(f'“{m.group()}” interpreted as separate efficiency metrics for '+', '.join(nouns)+'.')
        return expanded
    # Work on current text for each pass so lookaround offsets are correct.
    text=SUFFIX.sub(expand,text)
    text=PREFIX.sub(expand,text)
    # Discipline uses a shared noun, not an efficiency suffix.
    def cards(m):
        before=text[max(0,m.start()-60):m.start()]
        if NEGATIVE.search(before) or re.search(r'\b(?:top|bottom)\s*\d+\s*%\s*(?:in|for|of)?\s*$',before):
            notes.append('Shared card requirement needs manual review; no automatic expansion.')
            return m.group()
        modifier=re.search(r'\b(high|low|few|fewer|more|least)\s*$',before)
        return m[1]+' cards and '+(modifier[1]+' ' if modifier else '')+m[2]+' cards'
    text=re.sub(r'\b(yellow|red)\s+and\s+(red|yellow) cards\b',cards,text)
    return text,notes


def default_direction(metric, negative_metrics):
    return 'lowest' if metric in negative_metrics else 'highest'


def concept_direction(metric, negative_metrics, *, lower=False, higher=False, adverse=False):
    """Translate quality of a named concept, NOT the numeric proxy direction."""
    base=default_direction(metric,negative_metrics)
    if (lower and not higher and not adverse) or (higher and not lower and adverse):
        return 'highest' if base=='lowest' else 'lowest'
    return base
