CREATE TABLE IF NOT EXISTS usage (
  month TEXT NOT NULL, kind TEXT NOT NULL,
  country TEXT NOT NULL, region TEXT NOT NULL, city TEXT NOT NULL,
  n INTEGER NOT NULL,
  PRIMARY KEY (month, kind, country, region, city)
);

-- Tide lookups per phone per day (device = a one-way hash of a random id the app makes).
CREATE TABLE IF NOT EXISTS tide_use (
  day TEXT NOT NULL, device TEXT NOT NULL,
  n INTEGER NOT NULL, credits INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, device)
);
