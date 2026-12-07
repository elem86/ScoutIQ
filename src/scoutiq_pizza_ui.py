"""Shared opt-in Pizza view for existing ScoutIQ percentile radars."""
from src.scoutiq_pizza_charts import align_pizza_tables, pizza_figure


def chart_style(key):
    import streamlit as st
    return st.radio('Chart style', ['Radar', 'Pizza'], horizontal=True, key=key+'_style')


def render_pizzas(tables, names, *, key, columns=2):
    import streamlit as st
    if len(tables) != len(names) or not tables:
        raise ValueError('Expected one name for each percentile table')
    aligned = align_pizza_tables(tables)
    if not aligned or len(aligned[0]) < 3:
        st.info('Pizza charts require at least three finite shared percentile metrics. The statistics table remains available.')
        return
    if len(tables) > 1:
        st.caption('One pizza per profile, using identical metrics, metric order and 0–100 scale. Only shared finite percentiles are plotted.')
    elif len(tables[0]) != len(aligned[0]):
        st.caption('Unavailable percentiles are omitted, not replaced with zero.')
    st.caption('Slice length is a numeric percentile, not an ability rating. Colors: 0–<25 amber, 25–<50 slate, 50–<75 blue, 75–100 teal. Higher is not always better.')
    # Put one chart on each row in existing narrow columns; full-width views
    # can use two charts per row. Keep each independently exportable as PNG.
    columns = max(1, min(int(columns), len(aligned), 2))
    for start in range(0,len(aligned),columns):
        batch = st.columns(min(columns,len(aligned)-start))
        for i, panel in enumerate(batch, start):
            with panel:
                fig = pizza_figure(aligned[i], names[i])
                st.plotly_chart(fig, width='stretch', key=f'{key}_pizza_{i}',
                    config={'displaylogo':False,'toImageButtonOptions':{
                        'format':'png','filename':f'scoutiq_pizza_{i+1}','scale':2}})
    st.caption('Use the camera icon to download an individual chart as PNG.')
