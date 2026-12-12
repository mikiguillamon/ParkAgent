PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS snapshots(
  version TEXT PRIMARY KEY, observed TEXT NOT NULL, retrieved TEXT NOT NULL,
  recorded TEXT NOT NULL, sources TEXT NOT NULL, digest TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS segments(
  segment TEXT PRIMARY KEY, address TEXT, area TEXT, geometry TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cases(
  id TEXT PRIMARY KEY, segment TEXT NOT NULL, address TEXT, area TEXT, category TEXT NOT NULL,
  label TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('open','checking','field','archived')),
  present INTEGER NOT NULL, fingerprint TEXT NOT NULL, question TEXT,
  generation INTEGER NOT NULL DEFAULT 1, revision INTEGER NOT NULL DEFAULT 1,
  created TEXT NOT NULL, updated TEXT NOT NULL, due TEXT,
  UNIQUE(segment,category)
);
CREATE TABLE IF NOT EXISTS evidence(
  id TEXT REFERENCES cases(id), version TEXT REFERENCES snapshots(version),
  generation INTEGER NOT NULL, issue TEXT NOT NULL, location TEXT NOT NULL,
  PRIMARY KEY(id,version)
);
CREATE TABLE IF NOT EXISTS events(
  seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES cases(id), generation INTEGER NOT NULL,
  at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL,
  version TEXT REFERENCES snapshots(version)
);
CREATE INDEX IF NOT EXISTS events_case ON events(id);
CREATE INDEX IF NOT EXISTS cases_due ON cases(due);

CREATE TABLE IF NOT EXISTS observations(
  token TEXT PRIMARY KEY, id TEXT NOT NULL REFERENCES cases(id), generation INTEGER NOT NULL,
  participant TEXT NOT NULL, side TEXT NOT NULL, answer TEXT NOT NULL, hours TEXT NOT NULL,
  observed TEXT NOT NULL, expires TEXT NOT NULL, version TEXT REFERENCES snapshots(version),
  UNIQUE(id,generation,participant)
);
CREATE INDEX IF NOT EXISTS observations_owner ON observations(participant);
CREATE TABLE IF NOT EXISTS attempts(participant TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS recent_attempts ON attempts(participant,at);


CREATE TABLE IF NOT EXISTS area_events(
  seq INTEGER PRIMARY KEY, area TEXT NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
  at TEXT NOT NULL, reason TEXT NOT NULL, version TEXT REFERENCES snapshots(version)
);
CREATE INDEX IF NOT EXISTS events_area ON area_events(area,seq);


-- More than one independent field visit can refer to the same municipal snapshot.
CREATE TABLE IF NOT EXISTS field_evidence(
  id TEXT NOT NULL REFERENCES cases(id), version TEXT NOT NULL REFERENCES snapshots(version),
  generation INTEGER NOT NULL, issue TEXT NOT NULL, location TEXT NOT NULL,
  recorded TEXT NOT NULL, day TEXT NOT NULL, hold INTEGER NOT NULL CHECK(hold IN (0,1))
);
CREATE INDEX IF NOT EXISTS field_case ON field_evidence(id);

-- Complete documentary editions are independent of street and parking imports.
CREATE TABLE IF NOT EXISTS policy_editions(
  edition TEXT NOT NULL, digest TEXT NOT NULL, content TEXT NOT NULL
);
