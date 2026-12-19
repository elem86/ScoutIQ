"""Single-user SQLite workspace; no PostgreSQL or network at application runtime.
The legacy store queries use a small fixed set of SQL constructs. The adapter
keeps their parameter binding and dictionary/JSON return contract intact.
"""
from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"
TABLES = ('watchlists', 'entries', 'shadow_squads', 'search_templates')
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS watchlists (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
 created_at TEXT NOT NULL DEFAULT ({NOW}), updated_at TEXT NOT NULL DEFAULT ({NOW}));
CREATE UNIQUE INDEX IF NOT EXISTS watchlists_name_ci ON watchlists(lower(name));
CREATE TABLE IF NOT EXISTS entries (
 id INTEGER PRIMARY KEY AUTOINCREMENT, watchlist_id INTEGER NOT NULL REFERENCES watchlists(id) ON DELETE CASCADE,
 comp TEXT NOT NULL, season TEXT NOT NULL, player_id INTEGER NOT NULL CHECK(player_id>0), position TEXT NOT NULL,
 player_name TEXT NOT NULL, last_team TEXT NOT NULL, minutes INTEGER NOT NULL CHECK(minutes>0),
 priority TEXT NOT NULL DEFAULT 'Normal' CHECK(priority IN ('Low','Normal','High')),
 status TEXT NOT NULL DEFAULT 'Monitoring' CHECK(status IN ('Monitoring','Further scouting','Under review','Shortlisted','Rejected')),
 notes TEXT NOT NULL DEFAULT '' CHECK(length(notes)<=10000),
 created_at TEXT NOT NULL DEFAULT ({NOW}), updated_at TEXT NOT NULL DEFAULT ({NOW}),
 UNIQUE(watchlist_id,comp,season,player_id,position));
CREATE TABLE IF NOT EXISTS shadow_squads (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
 plan TEXT NOT NULL CHECK(json_valid(plan) AND json_type(plan)='object'), revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
 created_at TEXT NOT NULL DEFAULT ({NOW}), updated_at TEXT NOT NULL DEFAULT ({NOW}));
CREATE UNIQUE INDEX IF NOT EXISTS shadow_squads_name_ci ON shadow_squads(lower(name));
CREATE TABLE IF NOT EXISTS search_templates (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 100),
 settings TEXT NOT NULL CHECK(json_valid(settings) AND json_type(settings)='object'),
 created_at TEXT NOT NULL DEFAULT ({NOW}), updated_at TEXT NOT NULL DEFAULT ({NOW}));
CREATE UNIQUE INDEX IF NOT EXISTS search_templates_name_ci ON search_templates(lower(name));
CREATE TABLE IF NOT EXISTS workspace_meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);
INSERT OR IGNORE INTO workspace_meta VALUES('schema_version','1');
"""

class UniqueViolation(sqlite3.IntegrityError):
    sqlstate = '23505'


def workspace_path():
    override = os.environ.get('SCOUTIQ_WORKSPACE_DB')
    return Path(override).expanduser().resolve() if override else ROOT / 'data' / 'processed' / 'scoutiq_workspace.sqlite'


@contextmanager
def raw_workspace(path=None):
    if sqlite3.sqlite_version_info < (3, 35, 0):
        raise RuntimeError('ScoutIQ requires SQLite 3.35 or newer (use a recent Python).')
    path = Path(path) if path is not None else workspace_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA busy_timeout=10000')
        # Serialize first-use initialization, without taking a write lock on normal reads.
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='workspace_meta'").fetchone():
            version=conn.execute("SELECT v FROM workspace_meta WHERE k='schema_version'").fetchone()
            if version is None or version[0] != '1':
                raise RuntimeError('Unsupported ScoutIQ workspace schema version.')
        else:
            # If another process initializes concurrently, the idempotent DDL is safe.
            names={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            if names and names != set(TABLES)|{'workspace_meta'}:
                raise RuntimeError('Existing database is not a ScoutIQ workspace.')
            conn.executescript('BEGIN IMMEDIATE;\n'+SCHEMA+'\nCOMMIT;')
        if not set(TABLES).issubset({r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}):
            raise RuntimeError('ScoutIQ workspace is missing tables; restore a backup.')
        with conn:
            yield conn


def initialize_workspace():
    with raw_workspace():
        pass


def _translate(sql):
    # Internal, static store SQL only; user input is always a bound parameter.
    return sql.replace('scoutiq_recruitment.', '').replace('%s::jsonb','?').replace('%s','?').replace('now()',NOW)


def _decode(row):
    if row is None: return None
    result=dict(row)
    for field in ('plan','settings'):
        if field in result: result[field]=json.loads(result[field])
    return result


class WorkspaceCursor:
    def __init__(self, cursor): self._cursor=cursor
    def __enter__(self): return self
    def __exit__(self,*args): self._cursor.close()
    def execute(self, sql, params=()):
        try: self._cursor.execute(_translate(sql),params)
        except sqlite3.IntegrityError as exc:
            if getattr(exc,'sqlite_errorname','') in ('SQLITE_CONSTRAINT_UNIQUE','SQLITE_CONSTRAINT_PRIMARYKEY'):
                raise UniqueViolation('A record with this unique name or key already exists.') from exc
            raise
        return self
    def fetchone(self): return _decode(self._cursor.fetchone())
    def fetchall(self): return [_decode(row) for row in self._cursor.fetchall()]
    @property
    def rowcount(self): return self._cursor.rowcount


class WorkspaceConnection:
    def __init__(self,conn): self._conn=conn
    def cursor(self): return WorkspaceCursor(self._conn.cursor())


@contextmanager
def connect_workspace():
    with raw_workspace() as conn:
        yield WorkspaceConnection(conn)
