"""Streamlit adapter; database and data signature checks are read-only."""
from pathlib import Path
import pandas as pd
import streamlit as st
from src.scoutiq_written_reports import (latest_catalogue, load_assessment, ReportUnavailable,
    SECTIONS, NOTICE, evidence_rows)
from src.scoutiq_nine_role_app_support import profile_key


def _source_stamp(root):
    from src.scoutiq_report_source_verification import signature_paths
    return tuple((str(p),p.stat().st_size,p.stat().st_mtime_ns) for p in signature_paths(root))

@st.cache_data(show_spinner='Verifying written-report source signature…')
def _signature_candidates(root,stamp):
    from src.scoutiq_report_source_verification import signature_candidates
    return signature_candidates(root)


def assessment_for_profile(root,row):
    from src.scoutiq_report_source_verification import verified_signature
    path=latest_catalogue(root)
    signature=verified_signature(path,_signature_candidates(str(root),_source_stamp(root)))
    return load_assessment(path,profile_key(row),row['minutes'],signature)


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
