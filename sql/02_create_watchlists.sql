-- Local ScoutIQ recruitment workspace. Does not modify scoutiq analytical tables.
CREATE SCHEMA IF NOT EXISTS scoutiq_recruitment;
CREATE TABLE IF NOT EXISTS scoutiq_recruitment.watchlists (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS watchlists_name_ci
    ON scoutiq_recruitment.watchlists (lower(name));
CREATE TABLE IF NOT EXISTS scoutiq_recruitment.entries (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    watchlist_id bigint NOT NULL REFERENCES scoutiq_recruitment.watchlists(id) ON DELETE CASCADE,
    comp text NOT NULL,
    season text NOT NULL,
    player_id bigint NOT NULL CHECK (player_id > 0),
    position text NOT NULL,
    player_name text NOT NULL,
    last_team text NOT NULL,
    minutes integer NOT NULL CHECK (minutes > 0),
    priority text NOT NULL DEFAULT 'Normal' CHECK (priority IN ('Low','Normal','High')),
    status text NOT NULL DEFAULT 'Monitoring' CHECK (status IN ('Monitoring','Further scouting','Under review','Shortlisted','Rejected')),
    notes text NOT NULL DEFAULT '' CHECK (length(notes) <= 10000),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(watchlist_id, comp, season, player_id, position)
);
