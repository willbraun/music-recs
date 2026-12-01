-- Settings shared by every profile, kept as the single row with id 1. No row, or a NULL theme, means follow the OS.
CREATE TABLE app_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    theme TEXT CHECK (theme IN ('light', 'dark'))
);
