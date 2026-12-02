-- A profile's settings, kept for the next launch. Each column is NULL until saved, which means the default (the OS
-- theme, the frontend's Discover defaults). Like the other profile tables there is no foreign key, so
-- AppDb.delete_profile removes a profile's row.
CREATE TABLE profile_settings (
    profile_id INTEGER PRIMARY KEY,
    song_count INTEGER CHECK (song_count BETWEEN 1 AND 50),
    exploration INTEGER CHECK (exploration BETWEEN 0 AND 100),
    theme TEXT CHECK (theme IN ('light', 'dark'))
);

-- The app-wide theme becomes every existing profile's theme.
INSERT INTO profile_settings (profile_id, song_count, exploration, theme)
SELECT profiles.id, discover_settings.song_count, discover_settings.exploration,
       (SELECT theme FROM app_settings WHERE id = 1)
FROM profiles
LEFT JOIN discover_settings ON discover_settings.profile_id = profiles.id
WHERE discover_settings.profile_id IS NOT NULL OR (SELECT theme FROM app_settings WHERE id = 1) IS NOT NULL;

DROP TABLE discover_settings;
DROP TABLE app_settings;
