"""Small optional export panels. Existing analytical pages work without ReportLab."""
import streamlit as st

from src.scoutiq_nine_role_app_support import (
    profile_key, position_attacking_totals, position_usage_table, compare_profiles,
)
from src.scoutiq_profile_recommendations import profile_recommendations


def _download(prefix, build, filename, signature):
    # Build only on explicit request. Store bytes for the current exact panel,
    # not on disk; invalidate when any relevant input changes.
    import hashlib
    fingerprint=hashlib.sha256(repr(signature).encode('utf-8')).hexdigest()
    state_key = '_scoutiq_report_' + prefix
    if st.button('Prepare PDF', key=prefix+'_prepare'):
        try:
            from src.scoutiq_reports import report_filename
            data=build()
        except ImportError:
            st.error('PDF export requires ReportLab. Run: python -m pip install reportlab')
            st.session_state.pop(state_key,None)
        except Exception as exc:
            st.error(f'Unable to prepare PDF ({type(exc).__name__}). Check the local report inputs.')
            st.session_state.pop(state_key,None)
        else:
            # One prepared report per panel type, preventing unbounded memory use.
            st.session_state[state_key]=(fingerprint,data,report_filename(filename))
    result=st.session_state.get(state_key)
    if result is not None and result[0]==fingerprint:
        st.download_button('Download PDF',data=result[1],file_name=result[2],mime='application/pdf',key=prefix+'_download')
        st.caption('Prepared snapshot. Prepare again after changing notes, options or saved entries.')


def profile_report_panel(engine,row,raw,metrics,ml_ready,usage_loader,assessment=None):
    with st.expander('Export player scouting report (PDF)'):
        st.caption('Exports the exact selected recorded position and season. Local research only; do not distribute.')
        scope='report_profile_'+repr(profile_key(row))
        notes=st.text_area('Scout observations for this report',key=scope+'_notes',max_chars=10000)
        count=st.selectbox('Include similar players (same season, 900+ candidate minutes)',[0,5,10],index=1 if ml_ready else 0,disabled=not ml_ready,key=scope+'_similar')
        include_written=st.checkbox('Include written statistical assessment',value=assessment is not None,disabled=assessment is None,key=scope+'_written')
        selected_assessment=assessment if include_written else None
        def build():
            from src.scoutiq_reports import player_report
            usage=None
            try: usage=position_usage_table(usage_loader(),row)
            except (OSError,ValueError,ImportError): pass
            recs=None; message=''
            if count and ml_ready:
                result=profile_recommendations(engine,row,ml_ready=True,min_minutes=900,top_k=int(count))
                recs=result.recommendations
                message=f'{result.returned_count} recommendations from {result.eligible_count} eligible unique players; same role and season, all covered competitions, 900+ minutes, known ended careers excluded. Smaller RMS means closer statistical style.'
            return player_report(row,position_attacking_totals(raw,row),metrics,usage,ml_ready=ml_ready,recommendations=recs,recommendation_note=message,notes=notes,assessment=selected_assessment)
        _download('profile_pdf',build,'Player_'+str(row.player)+'_'+str(row.player_id)+'_'+str(row.comp)+'_'+str(row.season)+'_'+str(row.primary_position), (profile_key(row),notes,count,metrics.to_json(),position_attacking_totals(raw,row),selected_assessment.fingerprint if selected_assessment else None))


def comparison_report_panel(engine,a,b,raw,metrics_a,metrics_b,ready_a,ready_b,root=None):
    with st.expander('Export player comparison (PDF)'):
        st.caption('Includes both exact profiles, descriptive metrics and shared percentile axes. Local research only.')
        scope='report_comparison_'+repr((profile_key(a),profile_key(b)))
        notes=st.text_area('Scout observations for comparison',key=scope+'_notes',max_chars=10000)
        include_written=st.checkbox('Include written scouting assessments and comparison summary',value=True,key=scope+'_written')
        assessments=[None,None]
        if include_written and root is not None:
            from src.scoutiq_written_reports_ui import assessment_for_profile
            from src.scoutiq_written_reports import ReportUnavailable
            for i,row in enumerate((a,b)):
                try: assessments[i]=assessment_for_profile(root,row)
                except (ReportUnavailable,OSError,ImportError,ValueError):
                    st.caption(f'Written assessment unavailable for {row.player} ({row.season}); statistical comparison remains available.')
        def build():
            from src.scoutiq_reports import comparison_report
            distance=compare_profiles(engine,profile_key(a),profile_key(b))[1] if ready_a and ready_b else None
            return comparison_report(a,b,position_attacking_totals(raw,a),position_attacking_totals(raw,b),metrics_a,metrics_b,ready_a=ready_a,ready_b=ready_b,distance=distance,notes=notes,include_written=include_written,assessment_a=assessments[0],assessment_b=assessments[1])
        _download('comparison_pdf',build,'Comparison_'+str(a.player)+'_'+str(a.player_id)+'_'+str(a.comp)+'_'+str(a.season)+'_vs_'+str(b.player)+'_'+str(b.player_id)+'_'+str(b.comp)+'_'+str(b.season)+'_'+str(a.primary_position),(profile_key(a),profile_key(b),notes,metrics_a.to_json(),metrics_b.to_json(),position_attacking_totals(raw,a),position_attacking_totals(raw,b),include_written,tuple(x.fingerprint if x else None for x in assessments)))


def shortlist_report_panel(active,entries,engine,raw_loader,usage_loader,root):
    with st.expander('Export active watchlist (PDF)'):
        st.caption('Saved priorities, status and notes plus optional current exact-profile statistics. Local research only.')
        detailed=st.checkbox('Include individual scouting statistics and radars',value=True,key='shortlist_detail')
        written=st.checkbox('Include written assessments',value=True,disabled=not detailed,key='shortlist_written')
        compare=st.checkbox('Include same-position group comparisons (up to five per radar)',value=True,disabled=not detailed,key='shortlist_compare')
        count=st.selectbox('Similar players per profile',[0,5,10],disabled=not detailed,key='shortlist_similar')
        def build():
            from src.scoutiq_reports import shortlist_report
            from src.scoutiq_watchlists import entry_key
            from src.scoutiq_nine_role_app_support import resolve_display_profile, descriptive_percentiles
            from src.scoutiq_written_reports_ui import assessment_for_profile
            from src.scoutiq_written_reports import ReportUnavailable
            if not detailed: return shortlist_report(active['name'],entries)
            raw=raw_loader(); ml=engine.profiles(); details={}
            try: usage_source=usage_loader()
            except (OSError,ValueError,ImportError): usage_source=None
            for e in entries:
                key=entry_key(e)
                try: row,ready=resolve_display_profile(engine,ml,raw,key)
                except (KeyError,ValueError): continue
                metrics,_=descriptive_percentiles(row,raw)
                usage=position_usage_table(usage_source,row) if usage_source is not None else None
                assessment=None
                if written:
                    try: assessment=assessment_for_profile(root,row)
                    except (ReportUnavailable,OSError,ImportError,ValueError): pass
                recs=None; message=''
                if count and ready:
                    result=profile_recommendations(engine,row,ml_ready=True,min_minutes=900,top_k=int(count))
                    recs=result.recommendations
                    message=f'{result.returned_count} recommendations from {result.eligible_count} eligible unique players; same role and season, all covered competitions, 900+ minutes, known ended careers excluded. Smaller RMS means closer statistical style.'
                details[key]=dict(row=row,ready=ready,totals=position_attacking_totals(raw,row),metrics=metrics,usage=usage,assessment=assessment,written_unavailable=bool(written and assessment is None),recommendations=recs,recommendation_note=message)
            return shortlist_report(active['name'],entries,details=details,compare=compare,distance_loader=lambda a,b:compare_profiles(engine,profile_key(a),profile_key(b))[1])
        _download('shortlist_pdf',build,'Watchlist_'+str(active['id'])+'_'+active['name'],(active['id'],active['name'],entries,detailed,written,compare,count))
