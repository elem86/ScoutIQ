"""Local in-memory PDF with exact identities, selected data, and descriptive gaps."""
from io import BytesIO
from xml.sax.saxutils import escape
import math
import pandas as pd
from src.scoutiq_advanced_comparison import shared_tables, COLORS


def group_pdf(rows,names,tables,reference,benchmark,gaps,distances,*,notes='',written=None):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.graphics.shapes import Drawing, Polygon, Line, String
    out=BytesIO(); doc=SimpleDocTemplate(out,pagesize=landscape(A4),leftMargin=32,rightMargin=32,topMargin=32,bottomMargin=32)
    styles=getSampleStyleSheet(); small=ParagraphStyle('Cell',parent=styles['BodyText'],fontSize=8,leading=10); normal=styles['BodyText']; story=[]
    def p(s,style=normal): return Paragraph(escape(str(s)).replace('\n','<br/>'),style)
    def h(s): story.append(p(s,styles['Heading2']))
    def grid(data,widths):
        t=Table([[p(x,small) for x in row] for row in data],colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#D8E9E9')),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F5F6')]),('LINEBELOW',(0,0),(-1,0),0.5,colors.HexColor('#447879'))]))
        story.append(t); story.append(Spacer(1,10))
    def fmt(v,n=1): return '—' if pd.isna(v) else f'{float(v):,.{n}f}'
    story.append(p('ScoutIQ | Advanced player comparison',styles['Title']))
    story.append(p(f'Recorded position: {rows[0]["primary_position"]} | Reference: {names[reference]} | Benchmark: {benchmark}'))
    story.append(p('Local research only. Do not distribute player-level outputs. Percentiles are numeric ranks in each profile’s own season, not ability scores. Peers: at least 900 recorded role minutes and 10 finite values per metric. No adjustment for league strength.'))
    h('Selected exact profiles')
    grid([['Profile','Competition','Season','Player ID','Recorded club','Minutes']]+[[name,r['comp'],r['season'],r['player_id'],r['profile_last_team'],fmt(r['minutes'],0)] for name,r in zip(names,rows)],[200,85,85,70,200,90])
    if any(float(r['minutes'])<900 for r in rows): story.append(p('Caution: one or more profiles have fewer than 900 recorded positional minutes.'))
    shared=shared_tables(tables)
    if shared and 3<=len(shared[0])<=16:
        h('Shared percentile radar')
        n=len(shared[0]); d=Drawing(730,320); cx,cy,rad=365,158,106
        def xy(i,val): return (cx+rad*val/100*math.sin(i*2*math.pi/n),cy+rad*val/100*math.cos(i*2*math.pi/n))
        for v in (25,50,75,100): d.add(Polygon([z for i in range(n) for z in xy(i,v)],fillColor=None,strokeColor=colors.lightgrey,strokeWidth=.5))
        for i,label in enumerate(shared[0].Feature):
            x,y=xy(i,100); d.add(Line(cx,cy,x,y,strokeColor=colors.lightgrey)); x,y=xy(i,118)
            d.add(String(x,y,str(label)[:34],fontSize=7,textAnchor='middle'))
        for t,name,color in zip(shared,names,COLORS):
            d.add(Polygon([z for i,v in enumerate(t.Percentile) for z in xy(i,v)],fillColor=None,strokeColor=colors.HexColor(color),strokeWidth=1.6))
        for i,(name,color) in enumerate(zip(names,COLORS)):
            d.add(String(5,305-13*i,name[:60],fontSize=8,fillColor=colors.HexColor(color)))
        story.append(d)
    elif shared and len(shared[0])>16: story.append(p('Radar omitted in PDF for readability (more than 16 shared metrics); select fewer metrics for a printable chart. All selected metrics remain in the table.'))
    else: story.append(p('Fewer than three shared percentile axes: radar unavailable.'))
    if tables and len(tables[0]):
        h('Selected metrics — raw value | percentile | peer count')
        data=[['Metric','Interpretation']+names]
        for j,metric in enumerate(tables[0].Feature):
            data.append([metric,tables[0].iloc[j]['Interpretation']]+[f"{fmt(t.iloc[j]['Source feature value'],3)} | {fmt(t.iloc[j]['Percentile'])} | {fmt(t.iloc[j]['Benchmark n'],0)}" for t in tables])
        grid(data,[145,125]+[(730-270)/len(names)]*len(names))
    h('Largest descriptive gaps from reference')
    if gaps.empty: story.append(p('No selected gaps of at least 15 percentile points with sufficient evidence.'))
    else: grid([list(gaps.columns)]+[[fmt(v) if isinstance(v,(float,int)) else v for v in row] for row in gaps.itertuples(index=False,name=None)],[155,155,155,85,85,95])
    h('Similarity to reference')
    grid([['Profile','RMS distance']]+[[r['Profile'],fmt(r['RMS distance'],4)] for _,r in distances.iterrows()],[350,150])
    story.append(p('Lower RMS indicates closer standardized statistical style, not better performance. Missing distance indicates unavailable ML comparison.'))
    if notes: h('Scout observations'); story.append(p(notes))
    if written is not None:
        story.append(PageBreak()); h('Stored written assessments'); story.append(p('These assessments use their original validated benchmark, independent of the interactive benchmark selection.'))
        for name,sections in zip(names,written):
            h(name)
            if sections is None: story.append(p('Stored assessment unavailable.'))
            else:
                for label,content in sections: story.append(p(label,styles['Heading3'])); story.append(p(content))
    doc.build(story); return out.getvalue()
