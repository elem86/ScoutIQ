"""Lazy, read-only career history panel for the existing Player profile page."""
import pandas as pd
import plotly.express as px
import streamlit as st
from src.scoutiq_history import career_evidence, historical_metrics, compare_periods, multi_trend_figure, UNCLASSIFIED
from src.scoutiq_nine_role_app_support import profile_key, profile_label, league_label, season_label, SCOUTING_METRICS_BY_ROLE, sample_label
from src.scoutiq_nine_role_similarity import ROLE, RKEY
from src.scoutiq_criteria_search import METRICS
from src.scoutiq_criteria_ui import metric_name
from src.scoutiq_visual_ui import plot


def period_label(row):
    return f'{season_label(row.season_start)} · {league_label(row.comp)}'


def historical_profile_panel(row, raw, profiles, usage_loader, open_profile):
    key = profile_key(row)
    k = 'history_'+'_'.join(map(str,key))
    st.subheader('Career history & seasonal development')
    if not st.checkbox('Show career history and seasonal development', key=k+'_enabled'):
        st.caption('Explore recorded seasons, positions, archetypes and statistical changes for this player.')
        return
    if raw is None:
        st.info('Historical analysis requires the full recorded-position source.'); return
    try:
        timeline, usage, catalogue = career_evidence(profiles, usage_loader(), key[2])
    except (OSError, ValueError, ImportError, KeyError) as exc:
        st.warning(f'Career evidence unavailable: {exc}'); return
    if timeline.empty:
        st.info('No positive-minute recorded history available.'); return
    st.caption('Coverage is limited to the five source competitions and recorded seasons. All recorded seasons are shown, including seasons after the selected profile. Last observed role clubs are not a complete transfer history.')
    a,b,c,d=st.columns(4)
    a.metric('Recorded seasons', timeline.season.nunique())
    b.metric('Covered minutes', f'{timeline.minutes.sum():,.0f}')
    c.metric('Recorded roles', usage.loc[usage[ROLE].ne(UNCLASSIFIED),ROLE].nunique())
    d.metric('Unclassified minutes', f'{timeline.unclassified_minutes.sum():,.0f}')
    if timeline.catalogue_missing_roles.gt(0).any():
        st.warning('Some mapped usage buckets lack detailed catalogue rows. Their minutes remain included; detailed evidence is unavailable.')
    overview, trends, styles = st.tabs(['Career timeline & positions','Statistical evolution','Archetypes & historical profiles'])
    with overview:
        t=timeline.copy(); t['Season']=t.season_start.map(season_label); t['Competition']=t.comp.map(league_label)
        st.dataframe(t[['Season','Competition','age','last_role_clubs','minutes','mapped_minutes','unclassified_minutes','dominant_role']].rename(columns={'age':'Season-start age','last_role_clubs':'Last observed role clubs','minutes':'Total minutes','mapped_minutes':'Mapped minutes','unclassified_minutes':'Unclassified minutes','dominant_role':'Most recorded mapped minutes'}),hide_index=True,width='stretch')
        u=usage.copy(); u['Period']=u.apply(period_label,axis=1)
        scale=st.radio('Position usage scale',['Minutes','Share (%)'],horizontal=True,key=k+'_usage_scale')
        y='minutes' if scale=='Minutes' else 'share_pct'
        periods=t.apply(period_label,axis=1).tolist()
        fig=px.bar(u,x='Period',y=y,color=ROLE,category_orders={'Period':periods},labels={ROLE:'Recorded position','minutes':'Minutes','share_pct':'Share (%)'},template='plotly_dark',color_discrete_map={UNCLASSIFIED:'#818794'},hover_data={'minutes':':,.0f','share_pct':':.1f'})
        fig.update_layout(barmode='stack',height=430,legend=dict(orientation='h'),margin=dict(l=15,r=15,t=20,b=20))
        if y=='share_pct': fig.update_yaxes(range=[0,100])
        plot(fig,k+'_usage_chart')
        st.caption('Each bar is a separate competition-season. Wide midfielder and Winger buckets are consolidated; unclassified substitute minutes are retained. Match-recorded roles are not exact in-match positional intervals.')
    with trends:
        roles=sorted(catalogue[ROLE].unique())
        if not roles:
            st.info('No mapped role statistics are available.')
        else:
            a,b=st.columns(2)
            role=a.selectbox('Historical recorded position',roles,index=roles.index(key[3]) if key[3] in roles else 0,key=k+'_role')
            mins=b.selectbox('Minimum positional minutes',[1,180,450,900,1800],index=2,key=k+'_mins')
            options=[m for m,(cat,_) in METRICS.items() if cat!='goalkeeping' or role=='Goalkeeper']
            defaults=[m for m in SCOUTING_METRICS_BY_ROLE[role] if m in options][:3]
            if not defaults: defaults=options[:3]
            metrics=st.multiselect('Development metrics (up to six)',options,default=defaults,max_selections=6,format_func=metric_name,key=k+'_metrics_'+role)
            st.caption('Each point is one exact competition-season-role profile. Percentiles use the same role and season across all covered leagues, ≥900 minutes and ≥10 finite peers per metric. Changing the displayed minimum does not change peers. Missing values and missing seasons are not filled with zero.')
            if not metrics:
                st.info('Select at least one metric.')
            else:
                try:
                    h=historical_metrics(raw,key[2],role,metrics,min_minutes=mins)
                except (ValueError,KeyError) as exc:
                    st.warning(str(exc)); h=pd.DataFrame()
                if h.empty:
                    st.info('No historical profiles meet the selected minimum minutes.')
                else:
                    if h.minutes.lt(900).any(): st.caption('Some samples have fewer than 900 minutes; interpret changes cautiously.')
                    labels={m:metric_name(m) for m in metrics}
                    separate=st.checkbox('Separate raw metric scales',value=False,key=k+'_raw_separate_'+role) if len(metrics)>1 else False
                    st.markdown('**Raw statistical evolution**')
                    st.caption('All selected metrics are shown. Different units use separate panels; enable separate raw metric scales if one metric dominates the shared axis. Colors identify metrics; line styles identify competitions. Click a legend entry to toggle that metric.')
                    plot(multi_trend_figure(h,metrics,labels=labels,separate_scales=separate),k+'_raw_chart')
                    st.markdown('**Relative percentile evolution**')
                    st.caption('All selected metrics share the same 0–100 numeric percentile scale, with matching colors. Missing evidence remains a gap.')
                    plot(multi_trend_figure(h,metrics,percentile=True,labels=labels),k+'_pct_chart')
                    t=h.copy(); t['Season']=t.season_start.map(season_label); t['Competition']=t.comp.map(league_label)
                    cols=['Season','Competition','minutes','sample']; names={'minutes':'Minutes','sample':'Sample'}
                    for m in metrics:
                        cols.extend([m,'pct__'+m,'n__'+m]); names.update({m:metric_name(m),'pct__'+m:metric_name(m)+' percentile','n__'+m:metric_name(m)+' peers'})
                    st.dataframe(t[cols].rename(columns=names).round(3),hide_index=True,width='stretch')
                    st.caption('Percentiles describe numeric standing, not talent. Lower values can be desirable for some metrics. Competition, role, team context and sample size affect comparisons.')
                    st.markdown('**Compare two recorded seasons**')
                    if h.season_start.nunique()<2:
                        st.info('Two different recorded seasons are required.')
                    else:
                        records={profile_key(r):r for _,r in h.iterrows()}
                        def label(p):
                            r=records[p]; return f'{period_label(r)} · {r.minutes:,.0f} min'
                        earlier_options=[p for p,r in records.items() if r.season_start<h.season_start.max()]
                        a,b=st.columns(2)
                        earlier=a.selectbox('Earlier profile',earlier_options,format_func=label,key=k+'_earlier_'+role+'_'+str(mins))
                        later_options=[p for p,r in records.items() if r.season_start>records[earlier].season_start]
                        later=b.selectbox('Later profile',later_options,index=len(later_options)-1,format_func=label,key=k+'_later_'+role+'_'+str(mins)+'_'+str(earlier))
                        delta=compare_periods(h,earlier,later,metrics); delta['Metric']=delta.Metric.map(metric_name)
                        st.dataframe(delta.round(3),hide_index=True,width='stretch')
                        if earlier[0]!=later[0]: st.warning('Different competitions: changes are descriptive, not league-strength adjusted.')
                        st.caption('Signed changes are later minus earlier; percentage-point changes are not percentage growth. No prediction of future development is made.')
    with styles:
        p=catalogue.copy()
        if p.empty:
            st.info('No mapped historical profiles available.'); return
        p['Season']=p.season_start.map(season_label); p['Competition']=p.comp.map(league_label); p['Sample']=p.minutes.map(sample_label)
        cols={'Season':'Season','Competition':'Competition',ROLE:'Recorded role','profile_last_team':'Last observed role club','minutes':'Minutes','Sample':'Sample','archetype':'Archetype','ml_ready':'ML-ready','assignment_warning':'Assignment warning','role_shift_warning':'Role shift warning','archetype_review_required':'Review required'}
        st.dataframe(p.reindex(columns=list(cols)).rename(columns=cols),hide_index=True,width='stretch')
        st.caption('Archetypes are existing model assignments, not new predictions. No assignment is invented for descriptive-only profiles. Labels are role-specific and not directly comparable across different positions; independent scouting review may be pending.')
        labels={profile_key(r):profile_label(r) for _,r in p.iterrows()}
        target=st.selectbox('Open a historical player profile',list(labels),index=None,format_func=labels.__getitem__,key=k+'_open_select')
        if target is not None:
            st.button('Open historical profile',on_click=open_profile,args=(target,),key=k+'_open')
