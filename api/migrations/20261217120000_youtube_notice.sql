-- Settings shared by every profile, kept as the single row with id 1. No row means the YouTube content notice has not been acknowledged.
CREATE TABLE app_notices (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    youtube_notice_acknowledged_at TEXT NOT NULL
);
