-- Prototipo independiente. No sustituye la base SQLite del servicio actual.
CREATE TABLE IF NOT EXISTS experiment_events (
  seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id TEXT NOT NULL UNIQUE CHECK (length(event_id) BETWEEN 1 AND 200),
  experiment_id TEXT NOT NULL CHECK (length(experiment_id) BETWEEN 1 AND 200),
  event_type TEXT NOT NULL CHECK (event_type IN ('proposal','execution','evidence','verification','knowledge')),
  actor TEXT NOT NULL CHECK (length(actor) > 0),
  payload JSONB NOT NULL,
  fingerprint TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS experiment_events_experiment ON experiment_events(experiment_id, seq);
CREATE OR REPLACE FUNCTION reject_event_mutation() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'experiment_events is append-only'; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS protect_event_history ON experiment_events;
CREATE TRIGGER protect_event_history BEFORE UPDATE OR DELETE ON experiment_events
FOR EACH ROW EXECUTE FUNCTION reject_event_mutation();
