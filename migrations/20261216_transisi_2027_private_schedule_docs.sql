CREATE TABLE public.cikgulaju_transisi_schedule_docs (
 code text PRIMARY KEY CHECK (code IN ('2027-a-v1','2027-b-v1')),
 doc_b64 text NOT NULL CHECK (length(doc_b64) BETWEEN 1000 AND 100000)
);
ALTER TABLE public.cikgulaju_transisi_schedule_docs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.cikgulaju_transisi_schedule_docs FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON TABLE public.cikgulaju_transisi_schedule_docs TO service_role;
