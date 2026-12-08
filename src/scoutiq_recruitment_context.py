"""Contextual tactical-role suggestions; no inference of unmeasured attributes.

The rules match a role noun plus a bounded tactical predicate. The returned
spans refer to the original normalized request so unrelated text is not hidden.
"""
import re

# The predicates are intentionally football-specific, not single words such as
# 'deep', 'wide', 'high' or 'forward'. A bare midfielder is ambiguous.
MID = r'\b(?:midfielders?|midfield players?|mids?)\b'
DEF = r'\b(?:defenders?|defensive players?)\b'
WIDE = r'\b(?:wide players?|wide defenders?)\b'
FWD = r'\b(?:forwards?|attackers?|attacking players?)\b'
RULES = (
 ('Defensive midfielder', MID, (
     r'(?:sits?|sitting|stays?|staying|holds?|holding|plays?|playing|operates?|operating|drops?|dropping|positions? (?:himself|herself|themselves))\s+(?:(?:a little|slightly|very|quite|really|much|relatively|normally|usually|further|farther|deeper)\s+)*deep(?:er)?(?:\s+(?:in midfield|in the midfield|in possession))?',
     r'(?:sits?|stays?|plays?|operates?|holds? (?:his|her|their) position)\s+(?:(?:just|directly|right)\s+)?in front of (?:the |his |her |their )?(?:back (?:four|three|line|4|3)|defen[cs]e|defenders|centre backs|center backs|central defenders)',
     r'(?:screens?|screening|shields?|shielding|protects?|protecting)\s+(?:the |his |her |their )?(?:back (?:line|four|three|4|3)|defen[cs]e|centre backs|center backs|central defenders)',
     r'(?:anchors?|anchoring)\s+(?:the )?midfield',
     r'(?:stays?|sits?|operates?|plays?)\s+at the base of (?:the )?midfield',
     r'(?:plays?|playing|operates?|operating|sits?|sitting)\s+in (?:a |the )?deep(?:er)? (?:role|position|area|areas)',
     r'(?:drops?|dropping|sits?|sitting)\s+between (?:the |his |her |their )?(?:centre backs|center backs|central defenders)',
     r'(?:stays?|sits?|plays?)\s+behind (?:the |his |her |their )?(?:other midfielders|central midfielders)',
 )),
 ('Central midfielder', MID, (
     r'(?:gets?|getting|runs?|running|moves?|moving|goes?|going)\s+up and down (?:the )?(?:pitch|field)',
     r'(?:covers?|covering|runs?|running|moves?|moving)\s+(?:from )?(?:both boxes|one box to the other|box to box)',
     r'(?:links?|linking|connects?|connecting)\s+(?:the )?defen[cs]e (?:and|to|with) (?:the )?attack',
 )),
 ('Attacking midfielder', MID, (
     r'(?:plays?|playing|operates?|operating|sits?|sitting|finds? space)\s+(?:(?:in (?:the )?spaces?|in the pockets?)\s+)?between (?:the |opposition )?lines',
     r'(?:plays?|playing|operates?|operating|sits?|sitting)\s+(?:(?:just|directly|right)\s+)?behind (?:the |a |his |her |their )?(?:striker|centre forward|center forward|number nine|number 9|front two)',
     r'(?:plays?|playing|operates?|operating)\s+in (?:the )?number (?:ten|10) (?:space|role|position)',
 )),
 ('Centre-back', DEF, (
     r'(?:plays?|playing|operates?|operating|sits?|sitting)\s+(?:in the (?:middle|centre|center) of (?:the )?(?:back (?:line|four|three)|defen[cs]e)|centrally in (?:the )?(?:back (?:line|four|three)|defen[cs]e))',
 )),
 ('Full-back', WIDE, (
     r'(?:plays?|playing|operates?|operating)\s+(?:as part of|in) (?:a |the )?back (?:four|4)',
 )),
 ('Wide defensive role', WIDE, (
     r'(?:plays?|playing|operates?|operating)\s+(?:as part of|in) (?:a |the )?back (?:five|5)',
 )),
 ('Striker', FWD, (
     r'(?:plays?|playing|operates?|operating)\s+(?:through the middle|centrally up front|as (?:the |a )?lone striker)',
     r'(?:leads?|leading)\s+(?:the )?(?:attacking |front )?line',
 )),
 ('Winger', FWD, (
     r'(?:plays?|playing|operates?|operating|stays?|staying)\s+(?:out wide|on (?:the )?(?:left|right) wing|wide in attack)',
 )),
)
DIRECT = (
 ('Defensive midfielder', r'\b(?:deep lying|deep seated|deep sitting|deep playing|deep positioned|deep lying central) (?:midfielders?|midfield players?|playmakers?)\b'),
 ('Defensive midfielder', r'\b(?:midfield anchors?|midfield screen|holding six|holding number (?:six|6))\b'),
 ('Central midfielder', r'\b(?:two way|all action) midfielders?\b'),
 ('Attacking midfielder', r'\b(?:advanced midfielders?|midfield number (?:ten|10))\b'),
)
ROLE_EXAMPLES = (
 ('Defensive midfielder', 'Midfielder who sits deep; midfielder who screens the back four; deep-lying playmaker; midfielder who plays in front of the defence'),
 ('Central midfielder', 'Midfielder who gets up and down the pitch; midfielder who links defence and attack; two-way midfielder'),
 ('Attacking midfielder', 'Midfielder who plays between the lines; midfielder who operates behind the striker; advanced midfielder'),
 ('Centre-back', 'Defender who plays in the middle of the back line'),
 ('Full-back', 'Wide player who plays as part of a back four'),
 ('Wide defensive role', 'Wide player who operates in a back five'),
 ('Striker', 'Forward who leads the line; attacker who plays through the middle'),
 ('Winger', 'Forward who stays out wide; attacker who plays on the left wing'),
)

def _negated(q,start):
    # Within the current clause only. Negated descriptions are not evidence.
    before=re.split(r'[,;.!?]|\b(?:but|and|or)\b',q[max(0,start-55):start])[-1]
    return bool(re.search(r"\b(?:not|never|without|avoid|doesn't|does not|don't|do not|shouldn't|should not|rather than|instead of)\b",before))

def contextual_roles(q):
    """Return (role, evidence spans) proposals; no automatic statistical filters."""
    out=[]
    for role,pattern in DIRECT:
        for m in re.finditer(pattern,q):
            if not _negated(q,m.start()): out.append((role,((m.start(),m.end(),m.group(),role),)))
    for role,noun,patterns in RULES:
        for n in re.finditer(noun,q):
            # Avoid cross-clause matches (e.g. midfielder and a striker who sits deep).
            tail=q[n.end():n.end()+95]
            for pattern in patterns:
                for m in re.finditer(pattern,tail):
                    gap=tail[:m.start()]
                    if not re.fullmatch(r"\s*(?:(?:who|that|which|he|she|they|can|will|would|should|normally|usually|often|typically|generally|always|tends? to|likes? to|prefers? to|is|are|primarily|mainly|mostly|consistently|naturally)\s+)*",gap): continue
                    a=n.end()+m.start(); b=n.end()+m.end()
                    if _negated(q,a) or _negated(q,n.start()): continue
                    spans=((n.start(),n.end(),n.group(),role),(n.end(),b,q[n.end():b],role))
                    out.append((role,spans))
                    # If a second immediately connected tactical predicate is
                    # explicit, capture it too; conflicting roles require review.
                    suffix=q[b:b+100]
                    connector=re.match(r'\s+(?:and|or|but)\s+(?:(?:he|she|they|usually|sometimes|often|also|can|should|will)\s+)*',suffix)
                    if connector:
                        start=b+connector.end()
                        for other,other_noun,other_patterns in RULES:
                            if not re.fullmatch(other_noun,n.group()): continue
                            for pat in other_patterns:
                                second=re.match(pat,q[start:])
                                if second and not _negated(q,start):
                                    end=start+second.end()
                                    out.append((other,((n.start(),n.end(),n.group(),other),(start,end,second.group(),other))))
    return list(dict.fromkeys(out))
