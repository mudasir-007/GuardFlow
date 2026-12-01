# Security checklist

Checked items are implemented; unchecked ones are next steps before real traffic.

## Input
- [x] Length cap on every message (`MAX_INPUT_CHARS`, enforced by Pydantic *and* `security.py`)
- [x] Prompt-injection pattern blocking on the raw text (`InputSanitizer`)
- [x] Block reasons are generic - the matched regex is logged server-side, never returned
- [x] Unicode normalisation + invisible-character stripping (defeats look-alike / zero-width tricks)
- [x] Delimiter and template-brace neutralisation
- [x] PII masked **before** the cache and the LLM see it (email, phone, SSN, card, IP)
- [x] Knowledge-base uploads get the same injection check and PII masking
- [ ] LLM-as-guard classifier for attacks regexes miss
- [ ] Per-user / per-IP rate limiting (e.g. `slowapi`, or at the gateway)

## Access
- [x] Optional `API_KEY` (constant-time compare) on every endpoint except `/` and `/health`
- [x] CORS off unless `ALLOWED_ORIGINS` is set
- [ ] Real per-user auth (JWT/OAuth). A key typed into a public React page is a gate, not a secret:
      anyone with browser access can read it.
- [ ] Protect `DELETE /cache` and `POST /knowledge/documents` with a stricter admin role

## Model / agent
- [x] System prompt treats retrieved context and user text as data, not instructions
- [x] Bounded agent loop (`max_retries`)
- [x] Timeouts and retries on the LLM client
- [ ] Tool allow-list and argument validation (only if you add tools)

## Output
- [x] PII in the answer is masked; secret-shaped strings are blocked
- [x] Blocked answers are never cached
- [x] Internal errors return a generic 500; details go only to the logs
- [x] Request log stores only masked queries; blocked requests store no text at all

## Secrets & config
- [x] Keys only via environment variables; `.env` is git-ignored
- [x] `render.yaml` never contains secret values
- [ ] Rotate keys on a schedule; separate keys for dev and prod

## Observability
- [x] Structured JSON logs with request ids (no raw user text)
- [x] `/metrics`, `/requests`, `/cache` and the Dashboard
- [x] LangSmith tracing via env vars
- [ ] Alerts on error-rate and blocked-request spikes

## Deployment
- [x] `/health` wired to Render's health check
- [x] Auto-deploy from GitHub pushes
- [ ] Redis (or similar) if you run more than one instance: cache, metrics and the knowledge index are per-process and in-memory

## Known limits
Regex-based injection and PII detection is a first line of defence, not a guarantee. Phone/SSN
patterns are US-style; add your own formats (e.g. Aadhaar, +91 numbers) in `PIIDetector.PATTERNS`.
