"""Local SQLite watchlists (legacy PostgreSQL connector for migration). No writes to the analytical schema or artifacts."""
from pathlib import Path
import operator
import os
from src.scoutiq_workspace import connect_workspace, initialize_workspace

PRIORITIES = ('Low', 'Normal', 'High')
STATUSES = ('Monitoring', 'Further scouting', 'Under review', 'Shortlisted', 'Rejected')
ROLES = ('Goalkeeper', 'Centre-back', 'Full-back', 'Wide defensive role',
         'Defensive midfielder', 'Central midfielder', 'Attacking midfielder', 'Winger', 'Striker')
SCHEMA_FILE = Path(__file__).resolve().parents[1] / 'sql' / '02_create_watchlists.sql'


def positive_int(value):
    if isinstance(value, bool):
        raise ValueError('Expected a positive integer')
    try:
        n = operator.index(value)
    except TypeError as exc:
        raise ValueError('Expected a positive integer') from exc
    if n <= 0:
        raise ValueError('Expected a positive integer')
    return int(n)


def nonblank(value, field, limit=100):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit or '\x00' in value:
        raise ValueError(f'{field} must be nonblank and at most {limit} characters')
    return value.strip()


def validate_key(key):
    if isinstance(key, str) or len(key) != 4:
        raise ValueError('Expected competition, season, player ID and recorded position')
    comp, season, pid, role = key
    role = nonblank(role, 'Position')
    if role not in ROLES:
        raise ValueError('Position must be one of the nine recorded scouting roles')
    return (nonblank(comp, 'Competition'), nonblank(season, 'Season'), positive_int(pid), role)


def entry_key(entry):
    return validate_key((entry['comp'], entry['season'], entry['player_id'], entry['position']))


def compare_pair(a, b):
    a, b = validate_key(a), validate_key(b)
    if a == b or a[3] != b[3]:
        raise ValueError('Choose two distinct profiles in the same recorded position')
    return a, b


def find_profile(profiles, key):
    comp, season, pid, role = key
    matches = profiles.loc[profiles.comp.astype(str).eq(comp) & profiles.season.astype(str).eq(season)
                           & profiles.player_id.eq(pid) & profiles.position_group_observed.eq(role)]
    if len(matches) > 1:
        raise ValueError('Duplicate scouting profile key')
    return None if matches.empty else matches.iloc[0]


def connect_postgres():
    # Lazy import: the existing read-only app remains usable without the driver.
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(host=os.getenv('PGHOST', 'localhost'),
                           port=os.getenv('PGPORT', '5432'),
                           dbname=os.getenv('PGDATABASE', 'scoutiq'),
                           user=os.getenv('PGUSER', 'postgres'),
                           connect_timeout=5, row_factory=dict_row)


class WatchlistStore:
    """One short transaction per operation; default storage is SQLite."""
    def __init__(self, connect=connect_workspace):
        self.connect = connect

    def _run(self, sql, params=(), fetch=None):
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                if fetch == 'all':
                    return cur.fetchall()
                if fetch == 'one':
                    return cur.fetchone()
                return cur.rowcount

    def initialize(self):
        if self.connect is connect_workspace:
            return initialize_workspace()
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SCHEMA_FILE.read_text(encoding='utf-8'))

    def lists(self):
        return self._run('''SELECT w.id,w.name,w.created_at,w.updated_at,count(e.id) AS entry_count
            FROM scoutiq_recruitment.watchlists w LEFT JOIN scoutiq_recruitment.entries e ON e.watchlist_id=w.id
            GROUP BY w.id ORDER BY lower(w.name),w.id''', fetch='all')

    def create(self, name):
        return self._run('''INSERT INTO scoutiq_recruitment.watchlists(name) VALUES (%s)
            RETURNING id,name''', (nonblank(name, 'Watchlist name'),), 'one')

    def rename(self, list_id, name):
        return self._run('''UPDATE scoutiq_recruitment.watchlists SET name=%s,updated_at=now()
            WHERE id=%s RETURNING id,name''', (nonblank(name, 'Watchlist name'), positive_int(list_id)), 'one')

    def delete(self, list_id):
        return self._run('DELETE FROM scoutiq_recruitment.watchlists WHERE id=%s', (positive_int(list_id),))

    def entries(self, list_id):
        return self._run('''SELECT * FROM scoutiq_recruitment.entries WHERE watchlist_id=%s
            ORDER BY CASE priority WHEN 'High' THEN 0 WHEN 'Normal' THEN 1 ELSE 2 END, created_at DESC,id DESC''',
            (positive_int(list_id),), 'all')

    def add(self, list_id, key, player_name, last_team, minutes):
        # No overwrite: re-saving a profile must preserve the scout's existing notes.
        comp, season, pid, role = validate_key(key)
        return self._run('''INSERT INTO scoutiq_recruitment.entries
            (watchlist_id,comp,season,player_id,position,player_name,last_team,minutes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (watchlist_id,comp,season,player_id,position) DO NOTHING RETURNING id''',
            (positive_int(list_id),comp,season,pid,role,nonblank(player_name,'Player',300),
             nonblank(last_team,'Club',300),positive_int(minutes)), 'one')

    def update(self, list_id, entry_id, priority, status, notes):
        if priority not in PRIORITIES or status not in STATUSES:
            raise ValueError('Invalid priority or evaluation status')
        if not isinstance(notes,str) or len(notes)>10000 or '\x00' in notes:
            raise ValueError('Notes must be text of at most 10,000 characters')
        return self._run('''UPDATE scoutiq_recruitment.entries SET priority=%s,status=%s,notes=%s,updated_at=now()
            WHERE watchlist_id=%s AND id=%s''', (priority,status,notes,positive_int(list_id),positive_int(entry_id)))

    def remove(self, list_id, entry_id):
        return self._run('DELETE FROM scoutiq_recruitment.entries WHERE watchlist_id=%s AND id=%s',
                         (positive_int(list_id),positive_int(entry_id)))

# scoutiq-standalone-sqlite-v1
