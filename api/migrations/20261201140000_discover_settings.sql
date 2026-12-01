-- A profile's Discover choices, kept for the next run. No row means the defaults. Like the other profile tables there
-- is no foreign key, so AppDb.delete_profile removes a profile's row.
CREATE TABLE discover_settings (
    profile_id INTEGER PRIMARY KEY,
    song_count INTEGER NOT NULL CHECK (song_count BETWEEN 1 AND 50),
    exploration INTEGER NOT NULL CHECK (exploration BETWEEN 0 AND 100)
);
