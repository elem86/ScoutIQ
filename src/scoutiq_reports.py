"""Read-only PDF rendering for ScoutIQ's already calculated scouting results.
No ML fitting, database writes, network, or invented qualitative assessments.
"""
from datetime import date
from io import BytesIO
import math
import os
from pathlib import Path
import re
from collections import Counter
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, LongTable, KeepTogether, PageBreak)
from reportlab.graphics.shapes import Drawing, Polygon, Line, String, Circle

from src.scoutiq_nine_role_app_support import (profile_key, league_label, season_label,
    age_label, sample_label, comparison_names)

INK = colors.HexColor('#173331')
TEAL = colors.HexColor('#087E70')
AMBER = colors.HexColor('#BA650E')
MUTED = colors.HexColor('#526566')
LIGHT = colors.HexColor('#EAF4F1')
GRID = colors.HexColor('#CFDDDB')
NOTICE = 'Historical data: OpenPlay (Noah Bair), CC BY 4.0 as declared upstream. Statistical decision support, not a video-based assessment.'
BENCHMARK = ('Descriptive percentiles use the same recorded position and each player’s own season, '
             'all five covered competitions, and peers with at least 900 positional minutes. '
             'At least 10 finite peer values per metric; missing values are not zeros. '
             'Percentiles are numeric ranks, not ability ratings; higher is not always better.')
ROLE_NOTICE = ('Statistics are attributed to one recorded role per match appearance; '
               'in-match position changes cannot be resolved. Unclassified substitute minutes are not assigned to a role.')


def _fonts():
    # Use installed fonts only. No font files are included in the package.
    import reportlab
    base = Path(reportlab.__file__).parent / 'fonts'
    win = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    candidates = [(win/'arial.ttf', win/'arialbd.ttf'),
        (Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
         Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')),
        (base/'Vera.ttf',base/'VeraBd.ttf')]
    if 'ScoutIQBody' not in pdfmetrics.getRegisteredFontNames():
        for normal,bold in candidates:
            if normal.is_file() and bold.is_file():
                pdfmetrics.registerFont(TTFont('ScoutIQBody', str(normal)))
                pdfmetrics.registerFont(TTFont('ScoutIQBold', str(bold)))
                break
    if 'ScoutIQBody' in pdfmetrics.getRegisteredFontNames():
        return 'ScoutIQBody','ScoutIQBold'
    return 'Helvetica','Helvetica-Bold'


def text(value):
    if value is None or str(value) in ('nan','NaN','<NA>','NaT'):
        return '—'
    # Remove controls not meaningful in a PDF and escape ReportLab markup.
    return ''.join(c for c in str(value) if ord(c)>=32 or c in '\n\t')


def number(value, digits=2):
    try: n=float(value)
    except (TypeError,ValueError): return '—'
    return f'{n:,.{digits}f}' if math.isfinite(n) else '—'


def report_filename(title):
    safe = re.sub(r'[^A-Za-z0-9_-]+','_',str(title)).strip('_')[:95]
    return f'ScoutIQ_{safe or "report"}.pdf'


def _styles():
    normal,bold=_fonts()
    def style(name, **kw):
        args=dict(fontName=normal,fontSize=9,leading=13,textColor=INK,spaceAfter=5,splitLongWords=True)
        args.update(kw)
        return ParagraphStyle(name,**args)
    return {'title':style('title',fontName=bold,fontSize=24,leading=29,spaceAfter=8),
        'h':style('h',fontName=bold,fontSize=13,leading=17,spaceBefore=12,spaceAfter=6,keepWithNext=True),
        'body':style('body'),'small':style('small',fontSize=8,leading=11,textColor=MUTED),
        'cell':style('cell',fontSize=8,leading=11,spaceAfter=0),
        'th':style('th',fontName=bold,fontSize=8,leading=11,textColor=colors.white,spaceAfter=0),
        'kpi':style('kpi',fontName=bold,fontSize=17,leading=21,alignment=TA_CENTER,spaceAfter=0),
        'klabel':style('klabel',fontSize=8,leading=11,alignment=TA_CENTER,textColor=MUTED,spaceAfter=0)}


def _p(value, style):
    return Paragraph(escape(text(value)).replace('\n','<br/>'),style)


def _table(headers, rows, widths, s):
    cells=[[_p(x,s['th']) for x in headers]]
    cells.extend([[_p(x,s['cell']) for x in r] for r in rows])
    t=LongTable(cells,colWidths=widths,repeatRows=1,hAlign='LEFT',splitByRow=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),TEAL),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('LINEBELOW',(0,0),(-1,0),0.5,TEAL),
        ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),
        ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6)]))
    return t


def _build(title, kind, story):
    buf=BytesIO(); normal,bold=_fonts()
    doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=38,leftMargin=38,topMargin=65,bottomMargin=48,
        title=title,author='ScoutIQ',subject=kind)
    def page(c,d):
        w,h=A4
        c.saveState(); c.setFillColor(INK); c.rect(0,h-47,w,47,fill=1,stroke=0)
        c.setFillColor(colors.white); c.setFont(bold,17); c.drawString(38,h-30,'ScoutIQ')
        c.setFont(normal,8); c.drawRightString(w-38,h-28,kind.upper())
        c.setStrokeColor(GRID); c.line(38,36,w-38,36)
        c.setFont(normal,7); c.setFillColor(MUTED); c.drawString(38,23,'DATA: OPENPLAY (NOAH BAIR)  |  CC BY 4.0')
        c.drawRightString(w-38,23,f'{date.today().isoformat()}  •  {d.page}')
        c.restoreState()
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return buf.getvalue()


def _heading(story, value, s): story.append(_p(value,s['h']))


def _identity(row):
    comp, season, pid, role=profile_key(row)
    return f'{text(row.get("player"))} | {role} | {season_label(int(row["season_start"]))} | {league_label(comp)} | ID {pid}'


def _meta(row):
    return (f'Last observed club: {text(row.get("profile_last_team"))}  |  '
            f'Season-start age: {age_label(row)}  |  '
            f'{number(row.get("minutes"),0)} minutes  |  {sample_label(row["minutes"])} sample')


def _profile_meta(story,row,ml_ready,s):
    story.append(_p(_identity(row),s['body']))
    story.append(_p(_meta(row),s['body']))
    if ml_ready:
        story.append(_p('Historical cluster: '+text(row.get('archetype'))+' | Assignment warning: '+text(row.get('assignment_warning'))+' | Role shift warning: '+text(row.get('role_shift_warning')),s['small']))
    else:
        story.append(_p('Descriptive profile only; no validated similarity ranking or archetype assignment.',s['small']))
    if float(row['minutes'])<900:
        story.append(_p('Limited playing time: interpret rates and percentiles cautiously.',s['small']))


def _total_values(totals):
    g,a=totals.get('goals'),totals.get('assists')
    def finite(x):
        try:return math.isfinite(float(x))
        except (TypeError,ValueError):return False
    ga=float(g)+float(a) if finite(g) and finite(a) else None
    return [number(g,0),number(a,0),number(ga,0),number(totals.get('xg')),number(totals.get('xa'))]


def _kpis(totals,s):
    t=Table([[_p(x,s['klabel']) for x in ['Goals','Assists','G+A','xG','xA']],
             [_p(x,s['kpi']) for x in _total_values(totals)]],colWidths=[103]*5,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),LIGHT),('TOPPADDING',(0,0),(-1,0),8),
        ('BOTTOMPADDING',(0,1),(-1,1),9),('LINEAFTER',(0,0),(-2,-1),0.5,colors.white)]))
    return t


RADAR_COLORS = (TEAL, AMBER, colors.HexColor('#365FA6'),
                colors.HexColor('#8D428D'), colors.HexColor('#B33F45'))
MAX_RADAR_PROFILES = len(RADAR_COLORS)


def _shared_tables(tables):
    """Keep the first table's order; require a finite rank on every profile."""
    columns = ['Feature ID', 'Feature', 'Percentile']
    if not tables or any(t.empty for t in tables): return []
    indexed = [t[columns].set_index('Feature ID') for t in tables]
    if any(not t.index.is_unique for t in indexed):
        raise ValueError('Duplicate radar feature ID')
    first = indexed[0]
    aligned = [t.reindex(first.index) for t in indexed]
    def valid(x):
        return number(x) != '—' and 0 <= float(x) <= 100
    shared = [k for k in first.index if all(valid(t.at[k, 'Percentile']) for t in aligned)]
    result = []
    for t in aligned:
        part = t.loc[shared].copy()
        part['Feature'] = first.loc[shared, 'Feature']
        result.append(part.reset_index())
    return result


def _radar(tables,names):
    """Named axes and aligned percentiles for one to five exact profiles."""
    if len(tables)!=len(names) or not 1<=len(tables)<=MAX_RADAR_PROFILES:
        raise ValueError('Radar requires one to five named profiles')
    tables=_shared_tables(tables)
    if not tables or len(tables[0])<3: return None,[]
    ids=list(tables[0]['Feature ID']); n=len(ids)
    normal,bold=_fonts()
    legends=[simpleSplit(text(name),bold,9,220) or ['—'] for name in names]
    legend_heights=[max(len(lines) for lines in legends[i:i+2])*12+8 for i in range(0,len(legends),2)]
    legend_h=sum(legend_heights)+24
    d=Drawing(515,legend_h+282); cx,cy,r=257.5,legend_h+141,94
    def xy(i,scale):
        ang=2*math.pi*i/n
        return cx+r*scale*math.sin(ang),cy+r*scale*math.cos(ang)
    for level in (.25,.5,.75,1):
        d.add(Polygon([v for i in range(n) for v in xy(i,level)],fillColor=None,strokeColor=GRID,strokeWidth=.7))
    for i,label in enumerate(tables[0]['Feature']):
        x,y=xy(i,1); d.add(Line(cx,cy,x,y,strokeColor=GRID,strokeWidth=.6))
        x,y=xy(i,1.20)
        direction=math.sin(2*math.pi*i/n)
        anchor='middle' if abs(direction)<.15 else ('start' if direction>0 else 'end')
        maxwidth=140 if anchor=='middle' else min(140, 509-x if anchor=='start' else x-6)
        lines=simpleSplit(text(label),bold,8.5,maxwidth)
        for j,line in enumerate(lines):
            size=min(8.5,8.5*maxwidth/max(1,pdfmetrics.stringWidth(line,bold,8.5)))
            d.add(String(x,y+(len(lines)-1)*5-j*10-3,line,fontName=bold,fontSize=size,fillColor=INK,textAnchor=anchor))
    for t,color in zip(tables,RADAR_COLORS):
        pts=[xy(i,float(v)/100) for i,v in enumerate(t.Percentile)]
        d.add(Polygon([v for p in pts for v in p],fillColor=None,strokeColor=color,strokeWidth=1.8))
        for x,y in pts:d.add(Circle(x,y,2,fillColor=color,strokeColor=None))
    y=legend_h-2
    for i in range(0,len(names),2):
        for j,lines in enumerate(legends[i:i+2]):
            x=12+257*j; color=RADAR_COLORS[i+j]
            d.add(Line(x,y,x+20,y,strokeColor=color,strokeWidth=2.3))
            for k,line in enumerate(lines):
                size=min(9,9*220/max(1,pdfmetrics.stringWidth(line,bold,9)))
                d.add(String(x+26,y-3-k*12,line,fontName=bold,fontSize=size,fillColor=INK))
        y-=legend_heights[i//2]
    d.add(String(12,10,'Percentile scale: 0–100  |  Rings: 25, 50, 75, 100  |  Higher is not always better.',fontName=normal,fontSize=8,fillColor=MUTED))
    return d,ids


def _metric_rows(tables, ids):
    labels={k:i+1 for i,k in enumerate(ids)}
    maps=[{r['Feature ID']:r for r in t.to_dict('records')} for t in tables]
    keys=list(dict.fromkeys(k for m in maps for k in m))
    for k in keys:
        ref=next(m[k] for m in maps if k in m)
        values=[]
        for m in maps:
            r=m.get(k,{})
            values.extend([number(r.get('Source feature value'),3),number(r.get('Percentile'),1),number(r.get('Benchmark n'),0)])
        yield [str(labels.get(k,'—')),ref['Feature'],*values,ref.get('Interpretation','—')]


def _notes(story, notes, s):
    _heading(story,'Scout observations',s)
    story.append(_p(notes.strip() if notes and notes.strip() else 'No scout observations supplied.',s['body']))


def _end(story,s):
    _heading(story,'Method and limitations',s)
    for msg in (BENCHMARK,ROLE_NOTICE,'Archetypes describe historical clusters, not tactical instructions or player quality. Similarity distances are statistical proximity, not recruitment suitability. Independent football scouting validation remains deferred.',NOTICE):
        story.append(_p(msg,s['small']))


def _written_assessment_story(story,row,assessment,s,heading='Written statistical scouting assessment'):
    if assessment is not None:
        from src.scoutiq_written_reports import SECTIONS, NOTICE as WRITTEN_NOTICE, verify_identity, evidence_rows
        verify_identity(assessment,profile_key(row),row['minutes'])
        _heading(story,heading,s)
        story.append(_p(WRITTEN_NOTICE,s['small']))
        for section,label in SECTIONS:
            _heading(story,label,s);story.append(_p(assessment.draft[section],s['body']))
        if assessment.evidence:
            _heading(story,'Supporting evidence for the written assessment',s)
            story.append(_table(['Metric','Value','Percentile','Peer n','Attempts','Success n'],
                ([r['Metric'],number(r['Value'],3),number(r['Raw percentile'],1),number(r['Peer n'],0),number(r['Attempts'],0),number(r['Successes'],0)] for r in evidence_rows(assessment)),[195,75,63,55,60,67],s))


def _player_story(row, totals, metrics, usage, *, ml_ready, recommendations=None, recommendation_note='', notes='', assessment=None, include_method=True, include_notes=True, written_unavailable=False):
    s=_styles(); name=text(row.get('player')); story=[_p('Player scouting report',s['small']),_p(name,s['title'])]
    _profile_meta(story,row,ml_ready,s); story.append(Spacer(1,5)); story.append(_kpis(totals,s))
    _written_assessment_story(story,row,assessment,s)
    if written_unavailable and assessment is None:
        story.append(_p('Written assessment unavailable for this exact position; descriptive statistics remain available.',s['small']))
    _heading(story,'Recorded-position performance',s)
    if metrics.empty: story.append(_p('Exact scouting statistics are unavailable.',s['body']))
    else:
        chart,ids=_radar([metrics],[name])
        if chart: story.append(chart)
        else: story.append(_p('Fewer than three available percentiles; no radar drawn.',s['small']))
        story.append(_table(['Statistic','Value','Percentile','Peer n','Interpretation'],(r[1:] for r in _metric_rows([metrics],ids)),[195,70,66,50,134],s))
    if usage is not None and not usage.empty:
        _heading(story,'Season position breakdown',s)
        story.append(_table(['Recorded position','Minutes','Share (%)'],([r['Position'],number(r['Minutes'],0),number(r['Share (%)'],1)] for r in usage.to_dict('records')),[295,110,110],s))
    if recommendation_note:
        _heading(story,'Similar players',s); story.append(_p(recommendation_note,s['small']))
        if recommendations is not None and not recommendations.empty:
            rows=[]
            for r in recommendations.to_dict('records'):
                rows.append([number(r['rank'],0),text(r.get('player')),text(r.get('profile_last_team')),league_label(r['comp']),season_label(int(r['season_start'])),number(r['minutes'],0),number(r['distance'],3)])
            story.append(_table(['Rank','Player','Last club','League','Season','Min','RMS'],rows,[34,118,111,81,61,55,55],s))
    if include_notes: _notes(story,notes,s)
    if include_method: _end(story,s)
    return story


def player_report(row, totals, metrics, usage, **kwargs):
    return _build('ScoutIQ - '+text(row.get('player')), 'Player report', _player_story(row,totals,metrics,usage,**kwargs))


def season_player_report(reference, plan, details, *, min_minutes=1, usage_available=True, notes=''):
    """One player's competition-season dossier; all role sections use exact keys."""
    from src.scoutiq_season_reports import THRESHOLDS
    if min_minutes not in THRESHOLDS:
        raise ValueError('Unsupported position minutes threshold')
    prefix=profile_key(reference)[:3]
    expected={p['key'] for p in plan if p['status']=='Included'}
    if len(expected)!=sum(p['status']=='Included' for p in plan) or expected!=set(details):
        raise ValueError('Season export details do not match included positions')
    for p in plan:
        key=p['key']
        if key is not None and (key[:3]!=prefix or key[3]!=p['role']):
            raise ValueError('Season export contains a different profile identity')
        if p['status']=='Included':
            d=details[key]
            if profile_key(d['row'])!=key or not math.isclose(float(d['row']['minutes']),p['minutes'],rel_tol=0,abs_tol=1e-6) or p['minutes']<min_minutes:
                raise ValueError('Season export role identity or minutes mismatch')
    s=_styles(); name=text(reference.get('player'))
    story=[_p('Full-season player scouting report',s['small']),_p(name,s['title']),
        _p(f'{season_label(int(reference["season_start"]))} | {league_label(prefix[0])} | ID {prefix[2]}',s['body']),
        _p(f'{len(expected)} detailed recorded-position assessments. Minimum positional minutes: {min_minutes}. Each role has its own benchmark and statistics; no cross-position radar or combined ability score.',s['body'])]
    _heading(story,'Season position breakdown',s)
    if plan:
        total=sum(p['minutes'] for p in plan)
        rows=[[p['role'],number(p['minutes'],0),number(100*p['minutes']/total,1) if usage_available and total else '—',p['status']] for p in plan]
        story.append(_table(['Recorded position','Minutes','Share (%)','Export status'],rows,[190,65,70,190],s))
    else: story.append(_p('No available recorded positions.',s['body']))
    if not usage_available:
        story.append(_p('Season usage source unavailable; only mapped source roles are listed. Season shares and unclassified minutes cannot be verified.',s['small']))
    story.append(_p(ROLE_NOTICE,s['small']))
    for p in plan:
        if p['status']!='Included': continue
        d=details[p['key']]; story.append(PageBreak())
        _heading(story,p['role']+' — positional assessment',s)
        story.extend(_player_story(d['row'],d['totals'],d['metrics'],None,ml_ready=d['ready'],
            recommendations=d.get('recommendations'),recommendation_note=d.get('recommendation_note',''),
            assessment=d.get('assessment'),written_unavailable=d.get('written_unavailable',False),include_method=False,include_notes=False))
    _notes(story,notes,s); _end(story,s)
    return _build('ScoutIQ - '+name+' - season dossier','Player report',story)


def comparison_observations(metrics_a, metrics_b, names, *, minimum_gap=15, max_findings=3):
    """Descriptive differences, aligned by metric ID; never an ability ranking."""
    if metrics_a.empty or metrics_b.empty:
        return []
    maps = [{r['Feature ID']: r for r in frame.to_dict('records')} for frame in (metrics_a, metrics_b)]
    findings = []
    for metric, a in maps[0].items():
        b = maps[1].get(metric)
        if b is None:
            continue
        try:
            va, vb = (float(r['Source feature value']) for r in (a,b))
            pa, pb = (float(r['Percentile']) for r in (a,b))
            na, nb = (float(r['Benchmark n']) for r in (a,b))
        except (KeyError, TypeError, ValueError):
            continue
        if not all(math.isfinite(v) for v in (va,vb,pa,pb,na,nb)) or not (0 <= pa <= 100 and 0 <= pb <= 100 and min(na,nb)>=10):
            continue
        gap=abs(pa-pb)
        if gap < minimum_gap:
            continue
        # Do not imply that a larger raw percentile is intrinsically favorable.
        label=text(a['Feature'])
        sentence=(f"{label}: {names[0]} records {number(va,3)} (percentile {number(pa,1)}); "
                  f"{names[1]} records {number(vb,3)} (percentile {number(pb,1)}). "
                  f"The relative ranks differ by {number(gap,1)} percentile points.")
        findings.append((gap, str(metric), sentence))
    return [line for _,_,line in sorted(findings,key=lambda item:(-item[0],item[1]))[:max_findings]]


def _comparison_story(a,b,totals_a,totals_b,metrics_a,metrics_b,*,ready_a,ready_b,distance=None,notes='',include_method=True,include_written=False,assessment_a=None,assessment_b=None):
    if profile_key(a)==profile_key(b) or profile_key(a)[3]!=profile_key(b)[3]:
        raise ValueError('Compare two distinct profiles in the same recorded position')
    s=_styles(); names=comparison_names(a,b)
    story=[_p('Player comparison report',s['small']),_p('Recorded-role comparison',s['title'])]
    for name,row,ready in zip(names,(a,b),(ready_a,ready_b)):
        _heading(story,name,s); _profile_meta(story,row,ready,s)
    _heading(story,'Attacking output (selected role only)',s)
    story.append(_table(['Profile','Goals','Assists','G+A','xG','xA'],[[names[0],*_total_values(totals_a)],[names[1],*_total_values(totals_b)]],[215,60,60,60,60,60],s))
    _heading(story,'Scouting comparison',s)
    chart,ids=_radar([metrics_a,metrics_b],names)
    if chart: story.append(chart)
    else: story.append(_p('Fewer than three shared percentiles; no radar drawn.',s['small']))
    rows=list(_metric_rows([metrics_a,metrics_b],ids))
    if rows:
        # Name groups span each player's three numeric columns, repeated on later pages.
        headers=[['Statistic',names[0],'','',names[1],'','','Interpretation'],
                 ['','Value','Pct','n','Value','Pct','n','']]
        cells=[[_p(x,s['th']) for x in line] for line in headers]+[[_p(x,s['cell']) for x in line] for line in (r[1:] for r in rows)]
        table=LongTable(cells,colWidths=[147,50,43,35,50,43,35,112],repeatRows=2,hAlign='LEFT',splitByRow=1)
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,1),TEAL),('ROWBACKGROUNDS',(0,2),(-1,-1),[colors.white,LIGHT]),('VALIGN',(0,0),(-1,-1),'TOP'),('SPAN',(1,0),(3,0)),('SPAN',(4,0),(6,0)),('SPAN',(0,0),(0,1)),('SPAN',(7,0),(7,1)),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
        story.append(table)
    else: story.append(_p('Exact scouting statistics are unavailable.',s['body']))
    if ready_a and ready_b and distance is not None:
        story.append(_p('Validated same-role RMS distance: '+number(distance,4)+'. Smaller is closer; not a quality score.',s['body']))
    else: story.append(_p('ML comparison distance unavailable for this pair.',s['small']))
    if include_written:
        _heading(story,'Written comparative statistical assessment',s)
        story.append(_p('Largest shared percentile gaps of at least 15 points (up to three). These describe differences in recorded statistics, not relative ability or recruitment suitability. Each profile is ranked against its own season; changes in rank are not proof of development or decline.',s['small']))
        if min(float(a['minutes']),float(b['minutes'])) < 900:
            story.append(_p('At least one profile has fewer than 900 positional minutes; comparisons are preliminary.',s['small']))
        observations=comparison_observations(metrics_a,metrics_b,names)
        for observation in observations:
            story.append(_p(observation,s['body']))
        if not observations:
            story.append(_p('No shared valid percentile difference reached the selected threshold. This does not establish identical playing styles.',s['body']))
        for name,row,assessment in zip(names,(a,b),(assessment_a,assessment_b)):
            if assessment is None:
                _heading(story,'Written statistical scouting assessment — '+name,s)
                story.append(_p('Stored assessment unavailable for this exact profile; no substitute report used.',s['body']))
            else:
                _written_assessment_story(story,row,assessment,s,heading='Written statistical scouting assessment — '+name)
    _notes(story,notes,s)
    if include_method: _end(story,s)
    return story


def comparison_report(a,b,totals_a,totals_b,metrics_a,metrics_b,**kwargs):
    names=comparison_names(a,b)
    return _build('ScoutIQ - '+names[0]+' vs '+names[1],'Comparison report',_comparison_story(a,b,totals_a,totals_b,metrics_a,metrics_b,**kwargs))


def _group_names(group):
    rows=[d['row'] for d in group]
    names=[text(row.get('player')) for row in rows]
    counts=Counter(names); ids=Counter(profile_key(r)[2] for r in rows)
    for i,r in enumerate(rows):
        if counts[names[i]]>1 or ids[profile_key(r)[2]]>1:
            names[i]=f'{names[i]} · {season_label(int(r["season_start"]))} · {league_label(r["comp"])}'
    counts=Counter(names)
    return [f'{name} · ID {profile_key(r)[2]}' if counts[name]>1 else name for name,r in zip(names,rows)]


def _group_comparison_story(group, *, distance_loader=None):
    """One radar per comparison group; complete values stay in individual reports."""
    if not 2<=len(group)<=MAX_RADAR_PROFILES: raise ValueError('Group size must be 2–5')
    keys=[profile_key(d['row']) for d in group]
    if len(set(keys))!=len(keys) or len({k[3] for k in keys})!=1:
        raise ValueError('Compare distinct profiles in the same recorded position')
    s=_styles(); names=_group_names(group); tables=[d['metrics'] for d in group]
    story=[]
    _heading(story,keys[0][3]+' — group comparison',s)
    story.append(_p('Percentiles use each profile’s own season. Only shared finite percentile axes appear on the radar. Playing-time samples and raw values are provided below and in the individual reports.',s['small']))
    summary=[]
    for i,(name,d) in enumerate(zip(names,group)):
        row=d['row']; distance=None
        if i and distance_loader and group[0]['ready'] and d['ready']:
            distance=distance_loader(group[0]['row'],row)
        summary.append([name,season_label(int(row['season_start'])),number(row['minutes'],0),sample_label(row['minutes']),*_total_values(d['totals']),number(distance,3)])
    story.append(_table(['Player','Season','Min','Sample','G','A','G+A','xG','xA','RMS*'],summary,[124,47,38,70,28,28,35,39,39,67],s))
    story.append(_p('* RMS distance to '+names[0]+' when both profiles are ML-ready; smaller is closer statistically, not better. A dash means unavailable or reference.',s['small']))
    if any(float(d['row']['minutes'])<900 for d in group):
        story.append(_p('At least one profile has fewer than 900 positional minutes; interpret comparisons cautiously.',s['small']))
    chart,ids=_radar(tables,names)
    if chart: story.append(chart)
    else: story.append(_p('Fewer than three shared percentiles; no group radar drawn.',s['body']))
    # One readable table of all group statistics, even axes omitted from the radar.
    maps=[{r['Feature ID']:r for r in t.to_dict('records')} for t in tables]
    keys_all=list(dict.fromkeys(k for m in maps for k in m))
    if keys_all:
        table_story=[]
        _heading(table_story,'Group statistical comparison',s)
        table_story.append(_p('Each cell: raw value / percentile, followed by valid benchmark peer count (n). A dash is missing, not zero.',s['small']))
        rows=[]
        for k in keys_all:
            ref=next(m[k] for m in maps if k in m)
            cells=[]
            for m in maps:
                r=m.get(k,{})
                cells.append(f"{number(r.get('Source feature value'),3)} / {number(r.get('Percentile'),1)}\nn={number(r.get('Benchmark n'),0)}")
            rows.append([ref['Feature'],*cells])
        table_story.append(_table(['Statistic',*names],rows,[145]+[370/len(names)]*len(names),s))
        story.append(KeepTogether(table_story))
    return story


def shortlist_report(name,entries,*,details=None,compare=False,distance_loader=None):
    s=_styles(); entries=list(entries)
    story=[_p('Recruitment shortlist report',s['small']),_p(name,s['title']),
           _p(f'{len(entries):,} saved profiles. Club and minutes are snapshots from the time of saving; priorities, statuses and notes reflect the current saved entries.',s['body'])]
    saved_notes=[]
    if not entries: story.append(_p('No saved profiles in this watchlist.',s['body']))
    else:
        rows=[]
        for e in entries:
            rows.append([e['player_name'],e['position'],season_label(2000+int(e['season'][:2])),league_label(e['comp']),e['last_team'],number(e['minutes'],0),e['priority'],e['status']])
        story.append(_table(['Player','Position','Season','League','Club','Min','Priority','Status'],rows,[91,80,52,65,75,40,52,60],s))
        _heading(saved_notes,'Saved scouting observations',s)
        for i,e in enumerate(entries,1):
            _heading(saved_notes,f"{i}. {e['player_name']} — {e['position']}",s)
            saved_notes.append(_p(f"{league_label(e['comp'])} | {season_label(2000+int(e['season'][:2]))} | ID {e['player_id']} | {e['priority']} | {e['status']}",s['small']))
            saved_notes.append(_p(e.get('notes') or 'No saved scouting notes.',s['body']))
    if details is None: story.extend(saved_notes)
    _heading(story,'Scope',s)
    story.append(_p('Saved recruitment entries are not a fresh player ranking. Separate positions and seasons remain distinct. Detailed sections use current exact-profile statistics, not the saved snapshots.',s['small']))
    if details is not None:
        from src.scoutiq_watchlists import entry_key
        groups={}; individual=[]
        for e in entries:
            key=entry_key(e); detail=details.get(key)
            individual.append(PageBreak())
            if detail is None:
                _heading(individual,e['player_name']+' — '+e['position'],s)
                individual.append(_p('Exact saved profile is unavailable; no substitute statistics used.',s['body']))
                continue
            row=detail['row']
            if profile_key(row)!=key: raise ValueError('Shortlist detail does not match the saved profile')
            groups.setdefault(key[3],[]).append(detail)
            if detail.get('written_unavailable'):
                individual.append(_p('Written assessment unavailable for this exact profile; descriptive statistics remain available.',s['small']))
            individual.extend(_player_story(row,detail['totals'],detail['metrics'],detail.get('usage'),ml_ready=detail['ready'],assessment=detail.get('assessment'),recommendations=detail.get('recommendations'),recommendation_note=detail.get('recommendation_note',''),notes=e.get('notes',''),include_method=False))
        story.extend(individual)
        if compare and entries:
            story.append(PageBreak());_heading(story,'Same-position shortlist comparisons',s)
            story.append(_p('Profiles are grouped by recorded position. Up to five profiles share one radar; larger groups are split into labeled batches in saved order. Cross-position comparisons are excluded.',s['body']))
            if not any(len(group)>1 for group in groups.values()):
                story.append(_p('No two available saved profiles share a recorded position.',s['body']))
            first_group=True
            for role,group in groups.items():
                if len(group)<2: continue
                # Balance chunks to avoid an orphan single profile (e.g. 6 -> 3+3).
                batches=math.ceil(len(group)/MAX_RADAR_PROFILES)
                base,extra=divmod(len(group),batches); offset=0
                for i in range(batches):
                    count=base+(i<extra); batch=group[offset:offset+count]; offset+=count
                    if not first_group: story.append(PageBreak())
                    first_group=False
                    if batches>1: _heading(story,f'{role} — batch {i+1} of {batches}',s)
                    story.extend(_group_comparison_story(batch,distance_loader=distance_loader))
        story.extend(saved_notes)
        _end(story,s)
    else:
        story.append(_p(NOTICE,s['small']))
    return _build('ScoutIQ - '+str(name),'Shortlist report',story)
