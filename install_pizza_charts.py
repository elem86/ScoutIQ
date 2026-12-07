"""Guarded, idempotent UI integration for ScoutIQ v4. Run from project root."""
from pathlib import Path
import ast
import shutil
import tempfile


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Expected exactly one source anchor: '+repr(old[:140]))
    return text.replace(old,new,1)


def patch_app(s):
    marker='from src.scoutiq_pizza_ui import chart_style, render_pizzas'
    if marker in s:
        if all(x in s for x in ("key='profile_scouting_chart'", "key='profile_model_chart'", "key='pair_scouting_chart'", "key='pair_model_chart'", 'def radar_and_bars(')):
            return s
        raise ValueError('Partial pizza app integration')
    s=replace(s, 'def radar(tables, names, *, key=None):\n    fig = radar_figure(tables, names)', """def radar(tables, names, *, key=None, style=None):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    if key is None:
        raise ValueError('A stable chart key is required')
    if style is None:
        style = chart_style(key)
    if style == 'Pizza':
        render_pizzas(tables, names, key=key)
        return
    fig = radar_figure(tables, names)""")
    s=replace(s, 'def percentile_caption(row, n):', """def radar_and_bars(tables, names, *, key):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    style = chart_style(key)
    if style == 'Pizza':
        render_pizzas(tables, names, key=key)
        with st.expander('Percentile bar chart'):
            percentile_bars(tables, names)
    else:
        left, right = st.columns(2)
        with left: radar(tables, names, key=key, style='Radar')
        with right: percentile_bars(tables, names)


def percentile_caption(row, n):""")
    for old,new in [
      ("            a, b = st.columns([1,1])\n            with a: radar([plot_scouting],[str(q.player)])\n            with b: percentile_bars([plot_scouting],[str(q.player)])", "            radar_and_bars([plot_scouting],[str(q.player)], key='profile_scouting_chart')"),
      ("            a,b = st.columns([1,1])\n            with a: radar([table],[str(q.player)])\n            with b: percentile_bars([table],[str(q.player)])", "            radar_and_bars([table],[str(q.player)], key='profile_model_chart')"),
      ("            l,r=st.columns(2)\n            with l: radar([t1.loc[shared].reset_index(),t2.loc[shared].reset_index()],names)\n            with r: percentile_bars([t1.loc[shared].reset_index(),t2.loc[shared].reset_index()],names)", "            radar_and_bars([t1.loc[shared].reset_index(),t2.loc[shared].reset_index()],names, key='pair_scouting_chart')"),
      ("            l,r=st.columns(2)\n            with l: radar([t1,t2],names)\n            with r: percentile_bars([t1,t2],names)", "            radar_and_bars([t1,t2],names, key='pair_model_chart')"),
    ]: s=replace(s,old,new)
    return s


def patch_group(s):
    marker='from src.scoutiq_pizza_ui import chart_style, render_pizzas'
    if marker in s:
        if "render_pizzas(shared,names,key='group_radar')" in s: return s
        raise ValueError('Partial advanced comparison pizza integration')
    s=replace(s,"        st.subheader('Shared percentile radar')\n        fig = group_radar(shared,names)\n        st.plotly_chart(fig,width='stretch',key='group_radar')",'''        st.subheader('Shared percentile charts')
        from src.scoutiq_pizza_ui import chart_style, render_pizzas
        if chart_style('group_radar') == 'Pizza':
            render_pizzas(shared,names,key='group_radar')
        else:
            fig = group_radar(shared,names)
            st.plotly_chart(fig,width='stretch',key='group_radar')''')
    return s


def patch_team(s):
    marker='from src.scoutiq_pizza_ui import chart_style, render_pizzas'
    if marker in s:
        if "key='team_compare_pizza'" in s and "key='team_radar'" in s: return s
        raise ValueError('Partial team pizza integration')
    s=replace(s,'def _radar(tables,names,ids):','''def _radar(tables,names,ids,*,key='team_radar'):
    from src.scoutiq_pizza_ui import chart_style, render_pizzas
    if chart_style(key) == 'Pizza':
        pizza_tables = [t.rename(columns={'Metric ID':'Feature ID','Metric':'Feature'}).set_index('Feature ID').reindex(ids).reset_index() for t in tables]
        render_pizzas(pizza_tables,names,key=key)
        return''')
    s=replace(s,"plot(fig,'team_radar')",'plot(fig,key)')
    s=replace(s,"'Radar statistics'","'Chart statistics'")
    # Comparison already has a percentile bar chart; add an optional radial
    # chart section with its own stable key, preserving existing bars/table.
    s=replace(s,"            selected_metrics=[METRICS[m][0] for m in ids2]",'''            _radar([t,t2],[names[team],names[other]],ids2,key='team_compare_pizza')
            selected_metrics=[METRICS[m][0] for m in ids2]''')
    return s


def patch_extended(s):
    # This page already offers Radar/Pizza. Reuse the new renderer for a common
    # visual scale, readable labels, hover and PNG behavior.
    marker='from src.scoutiq_pizza_ui import render_pizzas'
    if marker in s:
        if "render_pizzas([t],[f'{row.player} · {role} · {season}']" in s: return s
        raise ValueError('Partial extended-profile pizza integration')
    old="""        fig=radar_figure([t],[str(row.player)]) if style=='Radar' else pizza_figure(t)
        fig.update_layout(title=f'{row.player} · {role} · {season}',title_font_size=14)
        plot(fig,f'extended_plot_{k}')"""
    new="""        if style=='Pizza':
            from src.scoutiq_pizza_ui import render_pizzas
            render_pizzas([t],[f'{row.player} · {role} · {season}'],key=f'extended_plot_{k}',columns=1)
        else:
            fig=radar_figure([t],[str(row.player)])
            fig.update_layout(title=f'{row.player} · {role} · {season}',title_font_size=14)
            plot(fig,f'extended_plot_{k}')"""
    return replace(s,old,new)


TARGETS={'streamlit_app_v4.py':patch_app,'src/scoutiq_advanced_comparison_ui.py':patch_group,
         'src/scoutiq_team_profiles_ui.py':patch_team,'src/scoutiq_visual_ui.py':patch_extended}


def main(root=None):
    root=Path(root or Path(__file__).resolve().parent)
    prepared={}
    # Validate all anchors and parse every file before changing any source.
    for rel,func in TARGETS.items():
        path=root/rel; raw=path.read_bytes(); old=raw.decode('utf-8').replace('\r\n','\n')
        new=func(old); ast.parse(new,filename=rel)
        if new!=old:
            prepared[path]=new.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode('utf-8')
    if not prepared:
        print('Pizza charts already integrated.'); return
    backup=Path(tempfile.mkdtemp(prefix='scoutiq_pizza_backup_'))
    for path in prepared:
        dest=backup/path.relative_to(root); dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,dest)
    for path,data in prepared.items():
        path.write_bytes(data)
    print('Pizza charts installed. Original source backups:',backup)

if __name__=='__main__': main()
