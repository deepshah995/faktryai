# REST API Reference

The Faktry AI Food Manufacturing Operations Swarm exposes REST APIs versioned under `/api`.

Interactive Swagger UI documentation is available at `http://localhost:8000/docs`.

---

## Authentication

### `POST /api/auth/login`
Authenticates a user and issues a Bearer JWT.
```json
{
  "email": "manager@apexmfg.com",
  "password": "OperationsPass123!"
}
```

### `GET /api/auth/me`
Returns the currently authenticated user and organization.

---

## Operational Records

### `GET /api/records`
Lists operational records for the tenant.
- Query params: `record_type`, `customer`, `search`, `limit`, `offset`.

### `POST /api/records/preview-csv`
Uploads a CSV file (multipart/form-data) and returns inferred column mappings, sample records, and row-level validation errors before committing.

### `POST /api/records/commit-batch`
Commits a batch of validated operational records.

### `POST /api/records/seed-demo`
Populates realistic food manufacturing operational records for Harvest Hearth Foods (ingredient POs, receiving dock scale slips, supplier/customer invoices, production runs, oven/mixer line schedules, and supplier NCR claims).

---

## Exceptions

### `GET /api/exceptions`
Lists detected operational discrepancies with filters for `status`, `severity`, and `exception_type`.

### `POST /api/exceptions/detect`
Executes the deterministic cross-record reconciliation engine and flags discrepancies.

### `GET /api/exceptions/stats`
Returns summary metrics (counts by severity, status, total at-risk dollar discrepancy).

---

## Investigations & Approvals

### `POST /api/investigations/trigger`
Triggers a stateful Google Antigravity SDK swarm investigation for a given `exception_id`.

### `GET /api/investigations/{id}`
Retrieves complete investigation details with side-by-side records, root cause findings, and grounded evidence items.

### `POST /api/approvals/{id}/review`
Processes a human manager's review decision (`approved`, `rejected`, `revision_requested`) with optional reviewer notes.
```json
{
  "decision": "approved",
  "reviewer_comment": "Approved credit memo issuance. Discrepancy confirmed by receiving dock scale slip."
}
```

---

## Swarm Agents, Workflows & Connectors

### `GET /api/agents` · `POST /api/agents/{agent_id}/run` · `POST /api/agents/{agent_id}/chat`
Lists, executes, and chats with the 5 specialized food production swarm agents (`bom_guard` / **RecipeGuard**, `cost_sentry` / **CostSentry**, `line_pulse` / **LinePulse**, `quality_shield` / **SafeBatch**, `plant_beacon` / **PlantBeacon**).

### `GET /api/workflows` · `POST /api/workflows/{id}/run`
Manages and executes visual Drag & Drop Swarm DAG pipelines via the Google Antigravity SDK runner.

### `GET /api/connectors` · `POST /api/connectors/{id}/sync`
Manages read-only and export connectors for Google Sheets, Google Docs, Food ERP/SQL (Fishbowl, NetSuite, QuickBooks, PostgreSQL), and Slack alerts.

### `GET /api/previews/{slug}` · `POST /api/previews/generate`
Serves and creates read-only Food Manufacturing Ops Audit Previews for prospect bakeries and food producers.

---

## Audit & Analytics

### `GET /api/analytics/summary`
Returns high-level KPI dashboard metrics (captured savings, at-risk variance, hours saved MTD, and reconciliation health).

### `GET /api/audit`
Returns chronological audit events for the tenant.
