"""Streamlit adapter; database and data signature checks are read-only."""
from pathlib import Path
import pandas as pd
import streamlit as st
from src.scoutiq_written_reports import (latest_catalogue, load_assessment, ReportUnavailable,
    SECTIONS, NOTICE, evidence_rows)
from src.scoutiq_nine_role_app_support import profile_key


def _source_stamp(root):
    from src.scoutiq_report_batch import RELEASE_SUBDIR
    root=Path(root); data=root/'data/processed'; src=Path(__file__).parent
    paths=[data/RELEASE_SUBDIR/'nine_role_release_index.parquet',data/RELEASE_SUBDIR/'nine_role_release_feature_registry.csv',
           data/'scoutiq_ml/multi_position_features/observed_position_features.parquet',
           data/'scoutiq_ml/wide_position_consolidation_experiment/wing_experiment_merged_features.parquet']
    paths += [src/p for p in ('scoutiq_report_batch.py','scoutiq_criteria_search.py','scoutiq_nine_role_app_support.py','scoutiq_app_support.py')]
    return tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in paths)

@st.cache_data(show_spinner='Verifying written-report source signature…')
def _signature(root,stamp):
    from src.scoutiq_report_batch import source_signature
    return source_signature(root)


def assessment_for_profile(root,row):
    path=latest_catalogue(root)
    return load_assessment(path,profile_key(row),row['minutes'],_signature(str(root),_source_stamp(root)))


def written_report_panel(root,row):
    st.subheader('Written statistical scouting assessment')
    try:
        assessment=assessment_for_profile(root,row)
    except (ReportUnavailable,OSError,ImportError,ValueError) as exc:
        st.info(str(exc) if isinstance(exc,ReportUnavailable) else 'Written report unavailable. Check the local catalogue and source files; other scouting features remain available.')
        return None
    st.caption(NOTICE)
    st.caption(f'{assessment.sample} playing-time sample · {assessment.minutes:,.0f} recorded positional minutes')
    for name,label in SECTIONS:
        st.markdown('**'+label+'**')
        st.write(assessment.draft[name])
    with st.expander('Supporting statistical evidence & interpretation rules'):
        st.caption('Only metrics referenced by the stored interpretation are shown. Missing values are not zeros.')
        if assessment.evidence:
            frame=pd.DataFrame(evidence_rows(assessment)).drop(columns=['Metric ID']).rename(columns={'Raw percentile':'Percentile (0–100)'})
            for col in ('Value','Percentile (0–100)','Peer n','Attempts','Successes'):
                frame[col]=pd.to_numeric(frame[col],errors='coerce')
            styled=frame.style.format({'Value':'{:.3f}','Percentile (0–100)':'{:.1f}','Peer n':'{:.0f}','Attempts':'{:.0f}','Successes':'{:.0f}'},na_rep='—')
            st.dataframe(styled,hide_index=True,use_container_width=True,column_config={'Metric':st.column_config.TextColumn(width='large')})
        else: st.info('No linked numerical evidence available.')
        if assessment.claims:
            st.dataframe(pd.DataFrame([{'Section':x['section'],'Rule':x['rule'],'Metrics':', '.join(x['metrics']),'Observation':x['text']} for x in assessment.claims]),hide_index=True,use_container_width=True)
    return assessment
