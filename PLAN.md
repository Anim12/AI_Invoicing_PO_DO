# AI Auto-Invoicing PO/DO Plan

## 1. Goal

Build a web application that lets authenticated users add inventory items to a cart, then generates:

- **PO — Purchase Order:** a request to a supplier
- **DO — Delivery Order:** instructions for delivering purchased goods
- **Invoice/Bill:** the final customer-facing or supplier-facing billing document

The LLM assists with structured document drafting and language polishing only. All totals, taxes, discounts, inventory reservations, and document numbers are calculated deterministically by application code.

## 2. Product assumptions

- One cart belongs to one customer or purchase session.
- Inventory items have stock, unit price, tax class, and optional supplier information.
- Currency and tax rules are configured per organization.
- PO, DO, and invoice are separate but linked records.
- The system supports review and approval before issuing a document.
- PDF generation, email delivery, and accounting-system integration are later stages.

## 3. Suggested architecture

```mermaid
flowchart LR
    UI[React Web UI] --> API[FastAPI REST API]
    API --> AUTH[JWT/OIDC Auth]
    API --> CART[Cart Service]
    API --> DOC[Document Service]
    API --> INV[Inventory Service]
    API --> CONV[Conversation Service]
    API --> CONF[Document Config Service]
    API --> TASKS[Celery Worker]
    CART --> PG[(PostgreSQL)]
    INV --> PG
    DOC --> PG
    CONV --> PG
    CONF --> PG
    CONV --> HF[Hugging Face Model Runtime]
    CONF --> PDF[PDF Generation]
    TASKS --> PDF[PDF Generation]
    TASKS --> MAIL[Email Delivery]
```

### Technology choices

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy/Alembic
- **Database:** PostgreSQL
- **Cache/task queue:** Redis with Celery or ARQ
- **Frontend:** React or Next.js with TypeScript
- **Authentication:** OpenID Connect provider or JWT with role-based access
- **AI:** Hugging Face Transformers/vLLM or Ollama for a local open-source model
- **Documents:** Jinja2 templates, WeasyPrint or ReportLab
- **Object storage:** S3-compatible storage for generated PDFs
- **Observability:** OpenTelemetry, Prometheus, Grafana, and structured logs
- **Deployment:** Docker Compose locally; Kubernetes or managed containers in production

### Python module boundaries

- Put PostgreSQL engine, SQLAlchemy session creation, base models, and the FastAPI database dependency in `app/core/database.py` or `app/infrastructure/database.py`.
- Read the PostgreSQL connection string from environment variables or secrets; do not hard-code credentials.
- Put Hugging Face provider, Ollama, vLLM, and deterministic fallback client creation in `app/core/llm_connection.py` or `app/infrastructure/llm_connection.py`.
- API routes must only validate input, resolve dependencies, invoke services, and serialize responses.
- Place inventory, cart, reservation, pricing, tax, document, PDF, notification, and AI orchestration rules in `app/services/`.
- Repositories may access PostgreSQL, but must not own financial or document workflow decisions.
- Inject database sessions, LLM clients, repositories, PDF generators, and notification adapters into services.
- Place document configuration defaults in `app/config/document_config.py` or `config/document_templates.yaml`.
- Keep conversation persistence and message-history logic in `app/services/conversation_service.py` and conversation repositories.
- Build all user-facing workflows in the React/Next.js frontend and keep financial calculations server-side.

## 4. Hugging Face model strategy

Keep AI optional and isolate it behind an adapter interface.

Recommended deployment modes:

1. **Local/self-hosted:** e.g. Qwen2.5/3 Instruct, Phi-4 Mini Instruct, or another small instruct model approved by the organization.
2. **Hugging Face Inference Providers:** for hosted access during prototyping.
3. **Fallback:** deterministic templates when AI is unavailable or confidence is low.

Example model tasks:

- Convert a structured draft into a clear PO/DO/invoice description.
- Suggest missing shipping or payment wording from organization templates.
- Extract supplier/customer fields from an uploaded document.
- Answer natural-language questions about a cart or document.

Do not allow the model to:

- Change item quantities or prices.
- Calculate taxes or totals.
- Reserve inventory.
- Issue or approve a document.
- Invent supplier, customer, tax, or bank details.

### AI service contract

```python
class DocumentAssistant:
    async def draft(self, payload: DocumentDraftInput) -> DocumentDraftOutput:
        ...

    async def extract(self, payload: ExtractionInput) -> ExtractionOutput:
        ...
```

The AI output must validate against a strict Pydantic schema and be checked against source values. Store model name, prompt version, input/output digest, and latency for auditability.

## 5. Core database entities

- `organizations` — tenant/company settings
- `users` — identity, organization, and role
- `customers` — billing and shipping information
- `suppliers` — PO vendor information
- `inventory_items` — SKU, name, stock, price, and tax code
- `stock_locations` — warehouse or store location
- `carts` — active shopping cart
- `cart_items` — SKU, quantity, selected price snapshot
- `reservations` — temporary inventory holds
- `document_sequences` — atomic per-type document numbering
- `documents` — PO, DO, or invoice header and state
- `document_lines` — immutable item snapshots and line calculations
- `document_versions` — approval and audit history
- `document_files` — PDF, storage key, checksum, and metadata
- `tax_rates` — effective-dated tax definitions
- `ai_runs` — model, prompt version, validation result, and audit data
- `conversations` — persistent document-generation chat threads
- `conversation_messages` — role, content, timestamps, model/prompt metadata, and context references
- `document_configurations` — tenant-level invoice/PO/DO template settings
- `document_template_versions` — versioned logo, layout, notes, colors, fonts, and visible fields

Use PostgreSQL transactions, row locking, and `SELECT ... FOR UPDATE` or advisory locks for document numbering and stock updates.

### Document numbering

- Allocate a number only during the `issue` operation, never for draft documents.
- Format: `<document-type-code>-<DDMMYYYY>-<running-number>`.
- Examples: `PO-18112026-0001`, `DO-18112026-0001`, `INV-18112026-0001`.
- Organization-specific prefixes are configurable; default codes are `PO`, `DO`, and `INV`.
- Use the organization's configured time zone for `DDMMYYYY`.
- Use a minimum four-digit, zero-padded running number per organization, document type, and issue date.
- Reset the running number to `0001` daily and use PostgreSQL locking or sequences within the issue transaction to prevent duplicates.
- Store `issued_at`, `issue_date`, `document_number`, document type code, and `running_number` separately.
- Draft cancellation or deletion must not consume or reuse a sequence number.

## 6. Suggested API endpoints

### Inventory and cart

- `GET /api/v1/inventory-items`
- `POST /api/v1/inventory-items`
- `PATCH /api/v1/inventory-items/{item_id}`
- `POST /api/v1/carts/{cart_id}/items`
- `PATCH /api/v1/cart-items/{cart_item_id}`
- `DELETE /api/v1/cart-items/{cart_item_id}`
- `POST /api/v1/carts/{cart_id}/reserve`

### Document creation

- `POST /api/v1/carts/{cart_id}/draft/po`
- `POST /api/v1/carts/{cart_id}/draft/do`
- `POST /api/v1/carts/{cart_id}/draft/invoice`
- `POST /api/v1/documents/{document_id}/review-draft`
- `POST /api/v1/documents/{document_id}/approve`
- `POST /api/v1/documents/{document_id}/issue`
- `POST /api/v1/documents/{document_id}/pdf`
- `GET /api/v1/documents/{document_id}`
- `GET /api/v1/documents/{document_id}/versions`

### AI

- `POST /api/v1/ai/document-draft`
- `POST /api/v1/ai/extract-document` — upload optional; return a structured, reviewable draft
- `POST /api/v1/conversations`
- `GET /api/v1/conversations`
- `GET /api/v1/conversations/{conversation_id}`
- `POST /api/v1/conversations/{conversation_id}/messages`
- `PATCH /api/v1/conversations/{conversation_id}/archive`
- `GET /api/v1/document-config`
- `PUT /api/v1/document-config/{document_type}`
- `POST /api/v1/document-config/logo`
- `POST /api/v1/documents/{document_id}/preview`
- `GET /ai/models`

Every write endpoint must be tenant-scoped and validate cart/document ownership.

### Conversation and document-generation experience

- Provide a persistent conversation page for invoice, PO, and DO generation.
- Link each conversation to an organization, optional cart, document draft, and generated document versions.
- Persist messages, roles, timestamps, model metadata, prompt versions, and associated context.
- Provide conversation-history search, reopen, archive, and audit capabilities.
- Show AI suggestions separately from server-calculated financial values; require human confirmation before applying edits.
- Never allow conversation text to directly calculate totals, reserve stock, issue documents, or change document numbers.

### Configurable document templates

- Store default invoice, PO, and DO settings in a JSON/YAML/Python configuration module.
- Permit organization overrides in PostgreSQL for prefixes, titles, logos, company details, footer, notes, colors, fonts, page size, and visible fields.
- Support validated logo uploads and immutable logo/document snapshots.
- Allow default and document-specific notes to be edited in the UI and preserved in issued documents.
- Render versioned Jinja2 templates with the effective configuration and generate live PDF previews.

### User interface

Build a responsive React/Next.js UI containing:

- Authentication and organization/role navigation
- Dashboard, inventory, cart, and stock management
- Conversation and conversation-history pages
- Invoice/PO/DO lists and editors
- Document preview, review, approval, PDF, email, and cancellation actions
- Organization document settings and logo/notes configuration
- User and role administration
- Accessible desktop/mobile layouts

The UI must obtain all totals and document values from FastAPI; it must not perform financial calculations.

## 3A. MCP server integration

Expose selected application capabilities to MCP-compatible desktop and agent clients through a dedicated MCP server. The MCP server is an additional interface; it must not become a second source of business rules or bypass FastAPI authorization and service workflows.

### Recommended architecture

```mermaid
flowchart LR
    MCP[MCP Host / Agent] -->|stdio or Streamable HTTP| SERVER[MCP Server]
    SERVER --> SERVICES[Application Services]
    SERVICES --> REPOS[Repositories]
    REPOS --> PG[(PostgreSQL)]
    SERVICES --> PDF[PDF / Storage]
    SERVICES --> AI[Optional AI Adapter]
    SERVER --> AUTH[Token / Tenant Context]
```

- Implement `app/mcp/` for MCP registration and server startup.
- Place MCP resource/tool adapters in `app/mcp/tools.py`, `app/mcp/resources.py`, and `app/mcp/server.py`.
- Use the official Python MCP SDK (`FastMCP`) for stdio and optional Streamable HTTP transport.
- MCP tools must call existing `app/services/` methods and reuse Pydantic schemas, database sessions, repositories, and authorization dependencies.
- Do not execute raw SQL or directly mutate SQLAlchemy models from MCP handlers.
- Keep the FastAPI REST API as the primary web interface and HTTP API for browser clients.
- Define MCP as read-only and non-destructive until authentication, tenant isolation, audit logging, confirmation, and idempotency are implemented.

### MCP tools

Initial read-only tools:

- `list_inventory_items` — tenant-scoped inventory search.
- `get_inventory_item` — retrieve one inventory item and availability.
- `list_carts` / `get_cart` — retrieve tenant carts and authoritative item snapshots.
- `calculate_cart_totals` — call the pricing/tax services; never calculate totals in MCP code.
- `list_documents` / `get_document` — retrieve draft or issued document summaries and immutable snapshots.
- `get_document_preview` — return approved preview data or a generated preview artifact reference.
- `list_conversations` / `get_conversation` — retrieve tenant-isolated chat history.
- `get_document_config` — return effective organization-specific PO/DO/invoice configuration.

Initial write tools, enabled only after authorization and confirmation policy are complete:

- `create_cart_item`, `update_cart_item`, and `remove_cart_item`
- `reserve_cart_inventory`
- `create_document_draft` for PO, DO, or invoice
- `update_document_notes`
- `review_document_draft`
- `approve_document` — require a role and explicit approval confirmation
- `issue_document` — require an idempotency key and authorized role
- `generate_document_pdf`
- `send_document_message` — add a user or assistant message to a conversation

Destructive or financially significant tools must require human confirmation at the MCP host or application layer. MCP clients must not be trusted to supply organization IDs, approval identities, prices, totals, or stock quantities.

### MCP resources and prompts

- Resources: effective document configuration, organization, inventory, carts, document snapshots, and conversation history.
- Prompts: `draft_document`, `review_document`, `summarize_cart`, `extract_document_request`, and `document_ai_help`.
- AI prompts may create suggestions only. MCP handlers must use strict Pydantic result schemas and must not apply AI output directly to financial fields.

### Authentication and tenant isolation

- Accept an authenticated organization and principal identity from a bearer token or server-issued MCP session; support the existing `X-Organization-ID` only in development/test mode.
- Apply organization scope and role checks inside the MCP tool dispatch and again in the domain service/repository layer.
- Expose no cross-organization resources or tools.
- Use role checks for inventory, sales, approver, accountant, and administrator operations.
- Add audit records for every MCP write tool call, including principal, organization, tool name, arguments with secrets redacted, idempotency key, result, and timestamp.
- Reject anonymous write operations and rate-limit Streamable HTTP.
- Do not log cart contents, document snapshots, API tokens, or PII unnecessarily.

### Deployment

- Provide a stdio entry point for local MCP clients, for example `python -m app.mcp.server`.
- Provide an optional Streamable HTTP endpoint for containerized or remote MCP clients behind the FastAPI reverse proxy or an MCP-specific endpoint.
- Add an `mcp` service to Docker Compose only after transport configuration and authentication are finalized.
- Use environment variables for MCP transport, bind address, allowed origins, authentication issuer/audience, and enabled tools.
- Use a tool allowlist/denylist so production deployments expose a minimal capability set.

### Testing

- Unit-test MCP argument schemas and service delegation.
- Integration-test stdio and Streamable HTTP transports.
- Security-test tenant isolation, role authorization, unauthenticated access, and cross-tool authorization bypasses.
- Test confirmation and idempotency for reserve, approve, issue, and PDF operations.
- Verify MCP output does not expose secrets or calculate values outside the domain services.
- Add MCP end-to-end tests for inventory search, cart totals, draft review, approval, issuance, PDF generation, and conversation history.
```

## 7. State and business workflow

```mermaid
stateDiagram-v2
    [*] --> Cart
    Cart --> Reserved: Reserve stock
    Reserved --> Draft: Generate document
    Draft --> Reviewed: Human review
    Reviewed --> Approved: Authorized approval
    Approved --> Issued: Allocate number and snapshot
    Issued --> Sent: Deliver PDF/email
    Issued --> Cancelled: Cancel if not paid/fulfilled
    Sent --> Paid: Record payment
```

### Generation sequence

1. Validate the organization, customer/supplier, cart, and available stock.
2. Open a PostgreSQL transaction.
3. Snapshot item name, SKU, unit price, tax code, and quantity.
4. Calculate subtotal, discounts, taxes, and grand total in the pricing/tax services.
5. Persist PO/DO/invoice in `draft` state without consuming a sequence number.
6. Optionally call the Hugging Face AI adapter for non-financial wording.
7. Return structured JSON plus a document preview.
8. Require review and authorized approval before issuing.
9. In the issue transaction, allocate the tenant-, type-, and date-specific running number and store the issued timestamp and immutable snapshot.
10. Generate a PDF asynchronously, store it immutably, and optionally email it.

## 8. Security and compliance

- Tenant isolation on every table and query.
- OAuth/OIDC or JWT authentication and role-based authorization.
- Roles: inventory manager, sales buyer, approver, accountant, administrator.
- Immutable document snapshots after issuing.
- Redis rate limiting and request-size limits.
- Secret management outside source control.
- Virus scanning for uploaded documents.
- Audit log for cart changes, approvals, issuances, and AI runs.
- Configurable retention policy and tenant data export/delete workflows.
- Dependency scanning and regular model/prompt reviews.

## 9. MVP feature set

### Phase 1 — Core cart and inventory

- Inventory CRUD and search
- Cart CRUD
- Inventory availability checks
- Basic authentication and organization setup
- Reservation and stock movement

### Phase 2 — Generated documents

- Draft invoice, PO, and DO
- Document preview
- Sequential document numbers
- PDF generation
- Approval workflow
- Basic email delivery

### Phase 3 — Conversation, configuration, and AI assistance

- Conversation page and persistent message history
- Cart/draft/document context for the LLM
- Hugging Face adapter and deterministic fallback
- Structured document draft refinement
- Configurable invoice/PO/DO templates, logos, and notes
- PDF previews and live document editor
- Optional document/OCR extraction
- Prompt/model versioning
- Human review for every AI-assisted field

### Phase 4 — Production hardening

- Audit reports and exports
- Cancellation and credit invoices
- Partial deliveries and payments
- Webhooks/accounting integration
- Performance, load, and disaster recovery testing

## 10. Data integrity rules

- Never trust a cart price at generation time; compare it with effective pricing or require an authorized price override.
- Preserve a complete document snapshot after issuing.
- Use integer minor units or a decimal library for money; never use binary floating point.
- Recalculate all money server-side.
- Prevent overselling with reservations and database constraints.
- Use idempotency keys for issue/payment operations.
- Keep cancellation separate from deletion.
- Ensure a document can only move to valid states in a state machine.

## 11. Testing strategy

- Unit tests: pricing, tax, discounts, state transitions, AI schema validation
- Integration tests: PostgreSQL transactions and stock reservations
- API tests: FastAPI TestClient or httpx
- AI tests: deterministic fixture model outputs and hallucination checks
- Document tests: expected text, layout, checksum, and PDF rendering
- Concurrency tests: duplicate cart operations and document numbering
- Security tests: tenant isolation and role authorization
- End-to-end tests: cart → reserve → draft → review → issue → PDF
- Conversation tests: persistence, tenant isolation, context linking, archiving, and audit history
- Document configuration tests: prefixes, logo validation, notes, template versions, and previews
- UI tests: inventory/cart, chat generation, document editor, approval, settings, and responsive workflows

## 12. Implementation milestones

| Week | Deliverable |
|---|---|
| 1 | Workspace, Docker Compose, database schema, authentication, CI |
| 2 | Inventory, cart, reservations, document configuration, and stock APIs |
| 3 | Calculations, PO/DO/invoice drafts, state workflow, and numbering |
| 4 | PDF templates, logos, notes, previews, approval, and issuance |
| 5 | Conversation API/history and Hugging Face AI adapter |
| 6 | Complete React/Next.js UI for all major workflows |
| 7 | End-to-end tests, security review, observability, and deployment |
| 8 | MCP read-only tools/resources, authenticated stdio transport, and tenant-security tests |
| 9 | Confirmed MCP write tools, idempotency/audit coverage, HTTP transport, and Docker deployment |

## 13. Recommended initial repository layout

```text
app/
  api/routes/
  core/
    database.py          # PostgreSQL engine, sessions, and FastAPI dependency
    llm_connection.py    # Hugging Face/provider/Ollama/vLLM client factory
    settings.py
  config/
    document_config.py
  infrastructure/
    repositories/
  models/
  schemas/
  services/
    cart_service.py
    inventory_service.py
    reservation_service.py
    pricing_service.py
    tax_service.py
    document_service.py
    document_config_service.py
    conversation_service.py
    pdf_service.py
    notification_service.py
    ai_service.py
  mcp/
    server.py              # FastMCP or MCP SDK server entry point
    tools.py               # MCP adapters for application services
    resources.py           # Tenant-scoped MCP resources
    prompts.py             # Document assistance prompts
  templates/
  workers/
frontend/
  src/
    components/
    pages/
      Dashboard.tsx
      Inventory.tsx
      Cart.tsx
      Conversation.tsx
      ConversationHistory.tsx
      Documents.tsx
      DocumentEditor.tsx
      DocumentSettings.tsx
    services/
    types/
tests/
  unit/
  integration/
  api/
  documents/
alembic/
docker/
frontend/
compose.yml
pyproject.toml
README.md
PLAN.md
prompt.md
```

## 14. First implementation decision

Start with FastAPI, PostgreSQL, Docker Compose, Pydantic, SQLAlchemy, Alembic, JWT/OIDC, and React/Next.js. Implement cart → reserve inventory → invoice draft first. Build separate `database.py` and `llm_connection.py` modules, keep domain workflow decisions in `app/services/`, and add the conversation, document configuration, logo, notes, and responsive UI modules. Build the Hugging Face adapter behind an interface, but keep it disabled until deterministic calculations and approval workflows are stable.
