# Security & Regulatory Compliance — NEXORA

| Field | Value |
| --- | --- |
| **Document Status** | Draft v1.0 — Task 001 Foundation |
| **Scope** | Application security, data privacy, AI safety, and Indian securities-law readiness |

---

## 1. Security Baseline & Requirements

### 1.1 Authentication & Session Management
- **Password Hashing:** Use **Argon2id** (`argon2-cffi`) with memory-hard defaults (never MD5, SHA-1, plain SHA-256, or unsalted hashes).
- **Access & Refresh Tokens:** Short-lived signed access tokens (e.g., 15–30 minutes) paired with revocable refresh tokens stored in `HttpOnly`, `Secure`, `SameSite=Lax/Strict` cookies (avoid storing long-lived tokens in `localStorage`).
- **Brute-Force Protection:** Rate limit login, registration, and password-reset endpoints; generic error messages on invalid credentials (no account enumeration).
- **Future Hardening:** Optional TOTP/MFA support before handling paid subscriptions or sensitive portfolio data.

### 1.2 Secrets & Environment Configuration
- All secrets (`JWT_SECRET_KEY`, `DATABASE_URL`, `LLM_API_KEY`, vendor keys) live strictly in environment variables or a secret manager (e.g., AWS Secrets Manager / GCP Secret Manager / Vault in production).
- `.env` is ignored via `.gitignore`; only `.env.example` with safe placeholders is committed.
- Separate credentials per environment (`development`, `staging`, `production`); rotate any secret immediately if exposed.
- Frontend (`NEXT_PUBLIC_*`) variables must **never** hold secrets or private API keys.

### 1.3 API Input Validation & Hardening
- Validate every request body, query parameter, and path parameter using strict **Pydantic** schemas (explicit types, lengths, enums, and value bounds).
- Reject unknown/extra fields where appropriate (`extra="forbid"` on auth and write payloads).
- Enforce maximum request body sizes and JSON depth/array limits.
- Configure strict CORS (`ALLOWED_ORIGINS` explicit allowlist; never `*` with credentials).
- Set standard HTTP security headers (`Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, restrictive `Content-Security-Policy`).

### 1.4 Rate Limiting
- Implement tiered rate limits (in Redis for multi-instance production):
  - Public read endpoints: moderate per-IP limit (e.g., 60/min baseline).
  - Auth endpoints (`/login`, `/register`, `/refresh`): strict limit (e.g., 10/min per IP/account).
  - AI Research endpoints: strict per-user quota and concurrency cap to protect against cost abuse and LLM DoS.

### 1.5 User-Level Data Isolation (Authorization)
- Every private endpoint must derive `current_user.id` strictly from the verified token/session—**never** trust a `user_id` supplied in request bodies or query strings.
- All queries on `watchlists`, `watchlist_items`, `investment_theses`, `thesis_reviews`, `portfolio_holdings`, and user-owned `research_reports` must filter by `user_id == current_user.id`.
- Automated integration tests must explicitly verify cross-user access returns `403` or `404` (IDOR prevention).

### 1.6 Database Security
- Use parameterized SQLAlchemy ORM queries exclusively; never concatenate untrusted input into raw SQL.
- Apply least-privilege DB roles: runtime app user cannot run `DROP`/`ALTER` DDL; migrations run with a separate elevated role during deployment.
- Keep PostgreSQL and Redis on private internal networks with TLS in production.
- Automated encrypted backups with periodic restore drills before commercial launch.

### 1.7 Safe Logging & Observability
- Use structured JSON logging with request/correlation IDs.
- **Never log:** passwords, password hashes, JWTs, API keys, cookies, Authorization headers, full emails/PII unnecessarily, or sensitive user notes/portfolio holdings.
- Redact secrets in exception tracebacks and error reporting tools.
- Return sanitized error responses to clients (no stack traces or SQL internals in production).

### 1.8 AI & Prompt-Injection Security
- Treat all retrieved filing text, news headlines, and user questions as **untrusted data**, not system instructions.
- Clearly delimit retrieved document context inside LLM prompts and disable arbitrary tool/code execution by the LLM.
- Enforce deterministic citation verification on outputs before display.
- Never transmit user passwords, auth tokens, or personal portfolio data to third-party LLM providers.

### 1.9 Privacy & Account Deletion
- Collect minimal personal data required for the service.
- Support user-initiated **account deletion** (removing/anonymizing PII and cascading deletion of watchlists, theses, reviews, and private holdings within a defined SLA).
- Support user data export (watchlists, theses, reviews) in a machine-readable format (JSON/CSV).
- Prepare a clear Privacy Policy, Terms of Service, and data-retention schedule aligned with India's **Digital Personal Data Protection Act, 2023 (DPDP Act)** prior to public launch.

---

## 2. Indian Securities-Law & Regulatory Compliance

> **Critical Notice:** A disclaimer alone **does not** provide regulatory exemption under Indian securities law.

Before offering regulated research reports, price targets, buy/sell/hold calls, or personalized investment advice in India, NEXORA **must undergo formal Indian securities-law review** with qualified counsel.

### Key Frameworks to Review
1. **SEBI (Research Analysts) Regulations, 2014 (RA Regulations):**
   - Covers entities issuing research reports, price targets, or non-personalized buy/sell/hold recommendations on securities.
   - Registered RAs face explicit obligations on AI transparency (disclosing the extent of AI tool usage), data security, conflict-of-interest disclosures, and **sole human/entity accountability**—an intermediary cannot deflect liability onto an AI model or vendor.
2. **SEBI (Investment Advisers) Regulations, 2013 (IA Regulations):**
   - Covers **personalized** advice tailored to an individual's financial situation, risk profile, or goals (including automated robo-advisory tools).
   - Requires formal registration, risk profiling, suitability assessment, and strict fiduciary compliance.
3. **SEBI Guidance on Responsible Use of AI/ML:**
   - Emphasizes model governance, audit trails, bias/drift monitoring, human oversight, and explainability for regulated intermediaries.

### NEXORA's Foundation-Stage Posture (Task 001 / MVP)
- **No personalized buy/sell recommendations** or risk-profiled portfolio advice.
- **No automated trading or brokerage execution.**
- Focus strictly on **factual financial data, deterministic ratios, transparent educational explanations, source-backed risk synthesis, and user-authored thesis tracking**.
- Maintain full audit trails (`research_reports`, `verification_summary`, `prompt_version`, `llm_model`, `data_lineage`) so the platform is structurally prepared if SEBI RA/IA registration is later pursued.

---

## 3. Pre-Launch Security & Compliance Checklist

- [ ] Argon2id hashing and secure HttpOnly cookie/token flow implemented and tested.
- [ ] All private routes verified with cross-user IDOR integration tests.
- [ ] Tiered rate limiting active on auth and AI endpoints.
- [ ] Secrets audit confirms zero hardcoded keys in repo or Git history.
- [ ] Dependency vulnerability scanning (Python `pip-audit`/OSV, Node `npm audit`) enabled in CI.
- [ ] Encrypted DB backups tested with successful restore verification.
- [ ] Legal review completed for: (a) trademark/brand name, (b) data vendor commercial redistribution licenses, (c) DPDP Act 2023 privacy notices, (d) SEBI RA/IA boundary review.
- [ ] Clear UI disclosures for data freshness, data lineage (`reported`/`calculated`/`estimated`/`ai_generated`), and AI limitations.
