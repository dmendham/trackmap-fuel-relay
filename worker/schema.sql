CREATE TABLE IF NOT EXISTS usage (
  month TEXT NOT NULL, kind TEXT NOT NULL,
  country TEXT NOT NULL, region TEXT NOT NULL, city TEXT NOT NULL,
  n INTEGER NOT NULL,
  PRIMARY KEY (month, kind, country, region, city)
);
