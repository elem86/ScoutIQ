"""ScoutIQ: consolidate previously collected local enrichment evidence and load/verify PostgreSQL.

Run from the project root. No network requests; no writes unless --stage load.
Requires pandas and psycopg. Earlier enrichment notebooks supply the input CSVs.
"""
import argparse
import json
import os
from pathlib import Path
from getpass import getpass
from io import StringIO

import pandas as pd

ROOT = Path(__file__).resolve().parent
AS_OF = pd.Timestamp("2026-12-04")  # pinned to the existing enrichment snapshot

def consolidate(base, v2, wy, wd, target, remaining):
    base = base.copy()
    for f in (base,v2,wy,wd,target,remaining):
        assert f.player_id.is_unique
    ids = set(base.player_id)
    assert set(v2.player_id) == ids
    accepted = v2[v2.status.isin(['accepted_referenced','accepted_unreferenced'])].copy()
    for f in (wy,wd,target):
        assert f.decision.eq('proposed_recovery').all()
    groups = [accepted,wy,wd,target,remaining]
    assert set.union(*(set(f.player_id) for f in groups)) == ids
    assert sum(len(f) for f in groups) == len(ids)
    assert set(base.loc[base.date_of_birth.isna(),'player_id']) == set(target.player_id)|set(remaining.player_id)
    assert len(base) == 9517
    base['date_of_birth'] = pd.to_datetime(base.date_of_birth,errors='raise')
    base = base.set_index('player_id')
    for col in ('birth_source','birth_source_url','birth_source_id','birth_match_method','birth_evidence_json'):
        base[col] = pd.Series(index=base.index,dtype='object')
    for f, source, status, date_col, id_col in [
        (accepted,'wikidata',None,'date_of_birth','resolved_qid'),
        (wy,'wyscout','provisional_wyscout','proposed_birth_date','wyId'),
        (wd,'wikidata','provisional_wikidata','proposed_birth_date','resolved_qid'),
        (target,'wikidata','provisional_targeted','proposed_birth_date','resolved_qid')
    ]:
        assert f[id_col].notna().all() and f[id_col].is_unique
        for row in f.to_dict('records'):
            pid = row['player_id']
            dob = pd.Timestamp(row[date_col])
            assert pd.notna(dob) and dob <= AS_OF
            assert base.at[pid,'birth_year_lower'] <= dob.year <= base.at[pid,'birth_year_upper']
            expected = row['status'] if status is None else status
            if status != 'provisional_targeted':
                assert base.at[pid,'date_of_birth'] == dob
                assert base.at[pid,'birth_date_status'] == expected
            else:
                assert pd.isna(base.at[pid,'date_of_birth'])
                assert base.at[pid,'birth_date_status'] == 'unresolved'
                base.at[pid,'date_of_birth'] = dob
                base.at[pid,'birth_date_status'] = expected
            sid = str(int(row[id_col])) if source=='wyscout' else str(row[id_col])
            base.at[pid,'birth_source'] = source
            base.at[pid,'birth_source_id'] = sid
            url = row.get('source_url')
            assert isinstance(url,str) and url.startswith('https://')
            base.at[pid,'birth_source_url'] = url
            method = row.get('match_method') or row.get('recovery_method')
            if not isinstance(method,str) or not method.strip():
                method = 'provider_bridge_validated' if status is None else 'historical_club_identity'
            base.at[pid,'birth_match_method'] = method
            # CSV metadata only; no raw response or credentials are stored.
            payload = {k:v for k,v in row.items() if pd.notna(v)}
            base.at[pid,'birth_evidence_json'] = json.dumps(payload,ensure_ascii=False,default=str,allow_nan=False)
    base = base.reset_index()
    known = base.date_of_birth.notna()
    assert base.loc[known,['birth_source','birth_source_id']].duplicated().sum()==0
    assert set(base.loc[~known,'player_id']) == set(remaining.player_id)
    assert base.loc[known,'birth_evidence_json'].notna().all()
    base['birth_date_status'] = base.birth_date_status.astype(str)
    # Do not overwrite trusted career identity: birth-source ID is separate.
    base['accepted_birth_date'] = base.date_of_birth.where(base.birth_date_status.str.startswith('accepted_'))
    base['candidate_birth_date'] = base.date_of_birth
    assert base.accepted_birth_date.notna().sum() == len(accepted)
    assert base.candidate_birth_date.notna().sum() == len(ids)-len(remaining)
    assert base.career_status.isin(['unknown','active','retired','deceased']).all()
    ended = base.career_status.isin(['retired','deceased'])
    assert base.loc[ended,'status_source_url'].notna().all()
    assert base.loc[base.career_status.eq('deceased'),'death_date'].notna().all()
    base['recruitment_excluded'] = ended
    return base

def prepare_frame(result):
    columns = [
        'player_id','accepted_birth_date','candidate_birth_date','birth_date_status',
        'birth_source','birth_source_url','birth_source_id','birth_match_method','birth_evidence_json',
        'trusted_qid','career_status','status_confidence','status_reason','status_source_url',
        'status_reference_urls','status_claim_ids','status_retrieved_at','retirement_date','death_date',
        'status_as_of','last_observed_match','last_observed_season','last_observed_team_id',
        'activity_band','observed_2425','observed_2526','recruitment_excluded'
    ]
    frame = result[columns].copy()
    date_columns = ['accepted_birth_date','candidate_birth_date','retirement_date','death_date','status_as_of','last_observed_match']
    for c in date_columns:
        frame[c] = pd.to_datetime(frame[c],errors='raise').dt.date
    assert frame.player_id.is_unique
    assert frame.status_as_of.notna().all()
    assert frame.last_observed_match.notna().all()
    assert frame.last_observed_match.le(frame.status_as_of).all()
    assert frame.loc[frame.death_date.notna(),'death_date'].ge(frame.loc[frame.death_date.notna(),'last_observed_match']).all()
    assert frame.loc[frame.death_date.notna(),'death_date'].le(frame.loc[frame.death_date.notna(),'status_as_of']).all()
    assert frame.loc[frame.recruitment_excluded,'status_confidence'].eq('source_backed').all()

    return frame

def build_enrichment(out):
    base = pd.read_csv(out/'player_career_status_audit.csv',dtype={'last_observed_season':str})
    v2 = pd.read_csv(out/'birth_date_candidates_v2.csv')
    wy = pd.read_csv(out/'wyscout_recovery_proposals_expanded.csv')
    wd = pd.read_csv(out/'wikidata_identity_search_proposals.csv')
    target = pd.read_csv(out/'targeted_birth_recovery_proposals.csv')
    remaining = pd.read_csv(out/'birth_date_review_queue_v6_provisional.csv')
    result = consolidate(base,v2,wy,wd,target,remaining)

    return result, prepare_frame(result)

DDL = '''
CREATE TABLE IF NOT EXISTS scoutiq.player_identity_enrichment (
 player_id integer PRIMARY KEY REFERENCES scoutiq.players(player_id),
 accepted_birth_date date, candidate_birth_date date,
 birth_date_status text NOT NULL CHECK (birth_date_status IN
 ('accepted_referenced','accepted_unreferenced','provisional_wyscout','provisional_wikidata','provisional_targeted','unresolved')),
 birth_source text, birth_source_url text, birth_source_id text, birth_match_method text,
 birth_evidence_json jsonb,
 trusted_qid text, career_status text NOT NULL CHECK (career_status IN ('active','retired','deceased','unknown')),
 status_confidence text, status_reason text, status_source_url text,
 status_reference_urls text, status_claim_ids text, status_retrieved_at text,
 retirement_date date, death_date date, status_as_of date NOT NULL,
 last_observed_match date NOT NULL, last_observed_season text NOT NULL,
 last_observed_team_id integer REFERENCES scoutiq.teams(team_id),
 activity_band text, observed_2425 boolean NOT NULL, observed_2526 boolean NOT NULL,
 recruitment_excluded boolean NOT NULL,
 CHECK ((birth_date_status = 'unresolved') = (candidate_birth_date IS NULL)),
 CHECK ((birth_date_status IN ('accepted_referenced','accepted_unreferenced')) = (accepted_birth_date IS NOT NULL)),
 CHECK (accepted_birth_date IS NULL OR accepted_birth_date = candidate_birth_date),
 CHECK (candidate_birth_date IS NULL OR (birth_source IS NOT NULL AND birth_source_url IS NOT NULL AND birth_evidence_json IS NOT NULL)),
 CHECK (recruitment_excluded = (career_status IN ('retired','deceased'))),
 CHECK (NOT recruitment_excluded OR status_source_url IS NOT NULL),
 CHECK (career_status <> 'deceased' OR death_date IS NOT NULL),
 CHECK (last_observed_match <= status_as_of)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_enrichment_source_identity
 ON scoutiq.player_identity_enrichment(birth_source,birth_source_id)
 WHERE birth_source_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_enrichment_recent
 ON scoutiq.player_identity_enrichment(observed_2526,recruitment_excluded);
CREATE OR REPLACE VIEW scoutiq.player_season_age AS
WITH s AS (
 SELECT p.comp,p.season,p.player_id,
        make_date(2000 + substring(p.season,1,2)::integer,7,1) AS age_reference_date
 FROM scoutiq.player_season_profiles p
)
SELECT s.*, e.birth_date_status, e.career_status, e.recruitment_excluded,
 extract(year FROM age(s.age_reference_date,e.accepted_birth_date))::integer AS age_accepted,
 extract(year FROM age(s.age_reference_date,e.candidate_birth_date))::integer AS age_candidate,
 extract(year FROM s.age_reference_date)::integer - p.birth_year_upper - 1 AS age_estimated_lower,
 extract(year FROM s.age_reference_date)::integer - p.birth_year_lower AS age_estimated_upper
FROM s JOIN scoutiq.players p USING(player_id)
JOIN scoutiq.player_identity_enrichment e USING(player_id);
'''

CORE = {'competitions':5,'teams':168,'players':9517,'matches':21528,
        'player_match_stats':628578,'player_season_profiles':32560}
def core_check(cur, result, frame):
    from psycopg import sql
    for table,n in CORE.items():
        cur.execute(sql.SQL('SELECT count(*) FROM scoutiq.{}').format(sql.Identifier(table)))
        assert cur.fetchone()[0] == n, f'Unexpected core count: {table}'
    cur.execute('SELECT player_id,player,birth_year_lower,birth_year_upper FROM scoutiq.players')
    db = pd.DataFrame(cur.fetchall(),columns=['player_id','player','birth_year_lower','birth_year_upper']).set_index('player_id').sort_index()
    loc = result[['player_id','player','birth_year_lower','birth_year_upper']].set_index('player_id').sort_index()
    pd.testing.assert_frame_equal(db,loc,check_dtype=False)
    cur.execute('''SELECT p.player_id,count(*) FILTER (WHERE p.eligible_for_positional_analysis)
                   FROM scoutiq.player_season_profiles p GROUP BY p.player_id''')
    db_profiles = dict(cur.fetchall())
    assert db_profiles == dict(zip(result.player_id,result.eligible_profiles))
    cur.execute('''SELECT DISTINCT ON (s.player_id) s.player_id,m.date,s.team_id
                   FROM scoutiq.player_match_stats s JOIN scoutiq.matches m USING(match_id)
                   ORDER BY s.player_id,m.date DESC,s.match_id DESC''')
    db_last = {pid:(d,tid) for pid,d,tid in cur.fetchall()}
    assert db_last == {int(r.player_id):(r.last_observed_match,int(r.last_observed_team_id)) for r in frame.itertuples(index=False)}
    print('Core table counts, identities, eligible profiles and last observed appearances reconcile.')


def verify_enrichment(cur, frame):
    cur.execute('SELECT player_id,accepted_birth_date,candidate_birth_date,birth_date_status,career_status,recruitment_excluded FROM scoutiq.player_identity_enrichment')
    cols = ['player_id','accepted_birth_date','candidate_birth_date','birth_date_status','career_status','recruitment_excluded']
    actual = pd.DataFrame(cur.fetchall(),columns=cols).set_index('player_id').sort_index()
    expected = frame[cols].set_index('player_id').sort_index()
    for c in ('accepted_birth_date','candidate_birth_date'):
        actual[c] = pd.to_datetime(actual[c])
        expected[c] = pd.to_datetime(expected[c])
    pd.testing.assert_frame_equal(actual,expected,check_dtype=False)
    cur.execute('SELECT count(*) FROM scoutiq.player_season_age')
    assert cur.fetchone()[0] == CORE['player_season_profiles']
    cur.execute('SELECT count(*) FROM scoutiq.player_season_age WHERE age_candidate IS NOT NULL AND age_candidate < 0')
    assert cur.fetchone()[0] == 0
    cur.execute('SELECT birth_date_status,count(*) FROM scoutiq.player_identity_enrichment GROUP BY 1 ORDER BY 1')
    print(pd.DataFrame(cur.fetchall(),columns=['birth_date_status','players']).to_string(index=False))
    print('Enrichment records and historical age view reconcile.')


def age_report(cur):
    """Compare historical U23 classification under three explicitly different age policies."""
    cur.execute("""
        WITH ages AS (
            SELECT a.*, p.eligible_for_positional_analysis
            FROM scoutiq.player_season_age a
            JOIN scoutiq.player_season_profiles p USING (comp, season, player_id)
            WHERE p.eligible_for_positional_analysis
        ), policies AS (
            SELECT 'estimated_only' AS policy, age_estimated_lower AS lo,
                   age_estimated_upper AS hi FROM ages
            UNION ALL
            SELECT 'accepted_else_estimated', COALESCE(age_accepted, age_estimated_lower),
                   COALESCE(age_accepted, age_estimated_upper) FROM ages
            UNION ALL
            SELECT 'candidate_else_estimated', COALESCE(age_candidate, age_estimated_lower),
                   COALESCE(age_candidate, age_estimated_upper) FROM ages
        )
        SELECT policy, COUNT(*) AS profiles,
               COUNT(*) FILTER (WHERE hi < 23) AS u23,
               COUNT(*) FILTER (WHERE lo < 23 AND hi >= 23) AS uncertain,
               COUNT(*) FILTER (WHERE lo >= 23) AS age_23_plus,
               COUNT(*) FILTER (WHERE lo IS NULL OR hi IS NULL) AS unknown
        FROM policies GROUP BY policy ORDER BY policy
    """)
    report = pd.DataFrame(cur.fetchall(), columns=[
        "age_policy", "profiles", "u23", "uncertain", "age_23_plus", "unknown"])
    assert len(report) == 3
    assert report.profiles.eq(20022).all()
    assert report[["u23","uncertain","age_23_plus","unknown"]].sum(axis=1).eq(report.profiles).all()
    print("\nHistorical U23 analysis (age on July 1 of season start; eligible profiles):")
    print(report.to_string(index=False))
    print("Candidate policy is exploratory only; it includes provisional dates.")
    print("No historical profiles are excluded on the basis of present-day career status.")
    return report

def load_enrichment(conn, result, frame):
    from psycopg import sql
    with conn.transaction():
        with conn.cursor() as cur:
            core_check(cur, result, frame)
            cur.execute(DDL)
            cur.execute("LOCK TABLE scoutiq.player_identity_enrichment IN SHARE ROW EXCLUSIVE MODE")
            cur.execute("SELECT count(*) FROM scoutiq.player_identity_enrichment")
            if cur.fetchone()[0]:
                raise RuntimeError("Enrichment table already populated. No records overwritten.")
            buf = StringIO()
            for c in frame.select_dtypes(include=["object","string"]).columns:
                assert not frame[c].eq(r"\N").fillna(False).any()
            frame.to_csv(buf, index=False, header=False, na_rep=r"\N", lineterminator="\n")
            stmt = sql.SQL("COPY scoutiq.player_identity_enrichment ({}) FROM STDIN WITH (FORMAT CSV, NULL {})").format(
                sql.SQL(", ").join(map(sql.Identifier, frame.columns)), sql.Literal(r"\N"))
            with cur.copy(stmt) as copy:
                copy.write(buf.getvalue())
            verify_enrichment(cur, frame)
            core_check(cur, result, frame)
    print("Enrichment transaction committed.")

def verify(conn, result, frame):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            core_check(cur, result, frame)
            cur.execute("SELECT to_regclass('scoutiq.player_identity_enrichment')")
            if cur.fetchone()[0] is None:
                raise RuntimeError("Enrichment table not found. Use --stage load only on an intended target.")
            verify_enrichment(cur, frame)
            return age_report(cur)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["verify","load"], default="verify")
    parser.add_argument("--dbname", required=True, help="Explicit target database")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--user", default="postgres")
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "processed" / "player_enrichment")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Do not run with Python -O: assertions must remain enabled.")
    result, frame = build_enrichment(args.input_dir)
    print("Validated local enrichment rows:", len(frame))
    print(frame.birth_date_status.value_counts().to_string())
    print(f"Database target: {args.user}@{args.host}:{args.port}/{args.dbname}; stage={args.stage}")
    import psycopg
    password = os.environ.get("PGPASSWORD") or getpass("PostgreSQL password: ")
    params = dict(host=args.host, port=args.port, dbname=args.dbname,
                  user=args.user, password=password, connect_timeout=10)
    if args.stage == "load":
        with psycopg.connect(**params) as conn:
            load_enrichment(conn, result, frame)
    # Separate connection for post-commit verification (also used for verify-only).
    with psycopg.connect(**params) as conn:
        verify(conn, result, frame)
    print("Enrichment stage completed successfully.")

if __name__ == "__main__":
    main()
