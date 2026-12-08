# Security & Tenant Isolation Architecture

## 1. Multi-Tenant Data Isolation

- **Mandatory Tenant Scoping**: Every database entity (`operational_records`, `exceptions`, `investigations`, `evidence_items`, `approvals`, `audit_events`, `source_documents`, `app_connectors`, `swarm_workflows`, `swarm_runs`) contains a non-nullable foreign key to `organizations.id`.
- **Query-Level Enforcement**: Every database query, repository lookup, and `OperationsDataTools` agent tool explicitly filters by `organization_id` bound server-side. Cross-tenant record references are rejected with HTTP 404.
- **Automated Verification**: The test suite includes [`test_tenant_isolation.py`](../backend/tests/test_tenant_isolation.py) and [`test_workflows_and_connectors.py`](../backend/tests/test_workflows_and_connectors.py) confirming that authenticated sessions cannot inspect or alter records, connectors, or workflows belonging to other tenants.

---

## 2. Authentication & Authorization (RBAC)

- **Password Storage**: Passwords hashed with PBKDF2-HMAC-SHA256 (100,000 iterations) using per-user cryptographic salts. Constant-time verification (`hmac.compare_digest`) prevents timing attacks.
- **JWT Session Tokens**: Signed with `HS256`, explicitly rejecting `none` algorithm. Validated with explicit expiration (`exp`) and tenant identity (`org_id`).
- **Role-Based Access Control**:
  - `admin`: Tenant configuration, user management, tolerance settings.
  - `operations_manager`: Exception triage, running swarm workflows, approving financial adjustments and supplier NCRs.
  - `reviewer`: Reviewing exception evidence, SFCR/HACCP packets, and leaving audit comments.

---

## 3. Storage & Path Traversal Protections (CWE-22)

- User-provided filenames are sanitized via `os.path.basename` and stripped of traversal characters (`../`, `..\`).
- Storage paths are resolved to canonical realpaths and verified against base storage boundaries using trailing-separator prefix verification (`base_prefix = real_base + os.sep`).
- Uploads are validated against magic byte headers:
  - PDF: `%PDF-`
  - CSV: Text validation rejecting embedded binary null bytes.
- Size limit strictly capped at 10 MB per document.

---

## 4. App Connector SSRF & Credential Protection

- **Strict URL Allowlisting**: Google Sheets and Google Docs connectors accept only `https://docs.google.com/spreadsheets/d/...` and `https://docs.google.com/document/d/...` URLs.
- **Webhook Egress Filtering**: Slack and webhook endpoints require `https://` and block `localhost`, `127.0.0.1`, `::1`, `metadata.google.internal`, private, loopback, link-local, reserved, and multicast IP ranges.
- **Masked Secrets**: Connector credential tokens are never logged or returned raw (`secret_preview` masks values to `••••XXXX`).

---

## 5. Grounding, SFCR/HACCP Audit Trail & Fail-Closed Policies

- **Fail-Closed Google Antigravity Policies**: SDK agents execute with `policy.deny_all()` plus an explicit tool allowlist (`policy.allow(...)`) and disabled filesystem/shell builtins.
- **No Autonomous Financial/Schedule Writes**: Swarm agents cannot post ERP payments, transmit vendor credit memos/NCRs, or alter production line schedules autonomously. Adjustments (`>=$500` or flagged disputes) stage in `awaiting_approval` for human manager sign-off.
- **Strict Evidence Requirement & CFIA SFCR / HACCP Traceability**: Every evidence item linked to an investigation resolves to an actual `operational_records` or `source_documents` row, backed by immutable `audit_events` linking POs, receiving slips, lot records, and invoices.
- **Deterministic Math**: Financial variance, recipe yield deltas, and percentage discrepancies are calculated in deterministic Python, never estimated by LLM token generation.

---

## 6. HTTP Security Headers

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: SAMEORIGIN`
- `Content-Security-Policy: frame-ancestors 'self';`
- CORS allowlist restricted to authorized origins.
