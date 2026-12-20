CREATE TABLE pilot_attempt (
 limiter TEXT NOT NULL,
 window INTEGER NOT NULL,
 total INTEGER NOT NULL DEFAULT 1,
 PRIMARY KEY (limiter, window)
);
CREATE INDEX pilot_attempt_window ON pilot_attempt(window);
