-- Set once the user acknowledges that fetching audio from YouTube may violate YouTube's terms. App-wide, so it is the
-- single row with id 1; no row means not yet acknowledged.
CREATE TABLE youtube_notice (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    accepted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
