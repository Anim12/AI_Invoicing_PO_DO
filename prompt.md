# AI Invoicing, PO, and DO Application Prompt

Build a production-oriented web application for automatically creating purchase orders (PO), delivery orders (DO), and invoices/bills from inventory items added to a shopping cart.

## Technology stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy 2, Alembic
- Database: PostgreSQL
- Cache/task queue: Redis and Celery or ARQ
- Authentication: JWT or OIDC, with organization-based tenant isolation
- Frontend: React or Next.js with TypeScript
- AI: Hugging Face Transformers or a local open-source model runtime such as vLLM or Ollama
- PDF: Jinja2 with WeasyPrint or ReportLab
- File storage: local storage for development and an S3-compatible store for production
- Deployment: Docker Compose locally and container-ready configuration for production
- MCP: Official Python MCP SDK/FastMCP over stdio and optional Streamable HTTP

### MCP repository layout

```text
app/
  mcp/
    server.py
    tools.py
    resources.py
    prompts.py
```

## Python module separation

Keep external connections and business rules in dedicated modules:

### Database connection module

- Create a separate Python module at `app/core/database.py` or `app/infrastructure/database.py`.
- Keep the PostgreSQL connection string in environment configuration or secrets; never hard-code credentials.
- Provide database engine creation, SQLAlchemy session factory, base model, and FastAPI session dependency in this module.
- Support normal PostgreSQL URLs and async PostgreSQL URLs when using async SQLAlchemy.
- Keep migrations in `alembic/` and connect Alembic to the same database URL configuration.
- Never place database URL construction or session management directly inside API routes.

Example responsibilities:

```python
# app/core/database.py
DATABASE_URL = settings.database_url
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(...)

# FastAPI dependency
def get_db():
    ...
```

### LLM connection module

- Create a separate Python module at `app/core/llm_connection.py` or `app/infrastructure/llm_connection.py`.
- Keep model provider, model name, endpoint, API token, timeout, temperature, and generation settings in environment configuration.
- Provide one centralized function or client factory for Hugging Face, Inference Provider, Ollama, vLLM, or deterministic fallback connections.
- API routes must not directly construct clients or call provider SDKs.
- Put provider-specific logic behind an interface such as `LLMClient`, exposing a simple `generate()` or `chat()` method.
- Make all AI calls optional and feature-flagged.
- Never read or write credentials directly from business services.

Example responsibilities:

```python
# app/core/llm_connection.py
class LLMClient:
    async def generate(self, prompt: str, response_schema: type) -> dict:
        ...

llm_client = create_llm_client(settings)
```

### Business logic separation

- Keep all domain and workflow logic in `app/services/` modules, not in API route functions or database models.
- API routes should only validate input, obtain dependencies, call a service, and return a response.
- Database repositories may persist records but must not contain pricing rules or workflow decisions.
- Implement separate services for inventory, cart, reservations, pricing, tax, documents, PDF generation, notifications, and AI assistance.
- Route handlers must not calculate money, issue document numbers, reserve stock, or change document states themselves.
- Unit-test services independently from FastAPI and keep financial calculations pure wherever possible.
- Use dependency injection for database sessions, LLM clients, repositories, PDF generators, and notification adapters.

## Core workflow

1. An authenticated user views inventory and adds items to a cart.
2. The system validates stock, pricing, tax, currency, and organization settings.
3. The user reserves inventory for the cart.
4. The system generates draft PO, DO, and/or invoice documents from immutable cart and item snapshots.
5. Draft values are calculated by deterministic application code.
6. Optional Hugging Face AI assistance rewrites or completes non-financial document text.
7. An authorized reviewer reviews and approves the draft.
8. The system issues the document with an immutable snapshot and an atomic, tenant-specific document number.
9. A PDF is generated asynchronously and optionally sent by email.

## Conversation and document-generation experience

The application must provide a persistent conversational interface for generating and editing invoices, purchase orders, and delivery orders.

### Conversation page

- Provide a dedicated chat/conversation page for invoice, PO, and DO generation.
- Let the user select a document type and optional existing cart or draft document before chatting.
- Send natural-language requests such as changing notes, requesting a delivery order, summarizing a draft, or adding a document-specific instruction.
- Use the selected cart, organization configuration, customer/supplier details, and document snapshot as structured context.
- Distinguish between AI suggestions and authoritative business values in the UI.
- Require the user to review and confirm proposed document changes before applying them.
- Show clear loading, retry, provider failure, and fallback-template states.
- Support streaming responses when supported by the selected LLM provider.

### Conversation history

- Persist each conversation, message, role, timestamp, model metadata, prompt version, and associated document/cart identifiers.
- Support listing, reopening, searching, and archiving conversations.
- Associate important generated or edited document versions with the conversation that produced them.
- Never use conversation text alone to change prices, taxes, quantities, stock, document numbers, or issue/approval state.
- Preserve conversation history as an immutable audit trail according to the organization's retention policy.
- Tenant-isolate every conversation and prevent cross-organization access.

### Configurable document templates

- Provide a configuration file or database-backed configuration service for organization-level document settings.
- Include configuration for invoice, PO, and DO title, prefix, logo, company details, footer, notes, colors, fonts, page size, and visible fields.
- Support uploading and selecting a company logo, with type, size, dimensions, and storage validation.
- Allow administrators to configure default notes and additional custom notes for a specific draft or issued document.
- Keep notes as user-editable text and preserve them in the document snapshot.
- Use a separate JSON/YAML/Python configuration module such as `app/config/document_config.py` or `config/document_templates.yaml` for defaults, and allow organization overrides from PostgreSQL.
- Render PDF documents from versioned Jinja2 templates and configuration values.
- Generate previews whenever document configuration, logo, notes, or line items change.

Example configuration fields:

```yaml
document:
  invoice:
    title: "Tax Invoice"
    prefix: "INV"
    default_note: "Thank you for your business."
  purchase_order:
    title: "Purchase Order"
    prefix: "PO"
    default_note: "Please confirm receipt of this order."
  delivery_order:
    title: "Delivery Order"
    prefix: "DO"
    default_note: "Please verify goods at the time of delivery."
  logo:
    storage_key: null
  currency: "INR"
  timezone: "Asia/Kolkata"
```

### User interface

Build a responsive web UI covering the complete application workflow:

- Authentication, organization selection, profile, and role-based navigation
- Dashboard with document status, stock alerts, pending approvals, and recent conversations
- Inventory and cart pages with search, CRUD, quantities, stock checks, and reservations
- Conversation page with chat, linked cart/draft context, AI suggestions, and document preview
- Conversation-history page with search, reopening, filtering, and archiving
- Invoice/PO/DO list and document editor with party, line, tax, logo, header, footer, and note controls
- Review and approval screens that separate AI text suggestions from authoritative calculations
- PDF download, email, cancellation, payment, and credit-document actions
- Organization settings for prefixes, logo, company details, colors, fonts, notes, numbering, currency, and timezone
- User/role administration, responsive layouts, and accessible controls

The UI must use versioned FastAPI endpoints and must not calculate financial values locally. Display totals and issued values only from the API.

## Required capabilities

### Inventory

- Create, update, search, and deactivate inventory items.
- Store SKU, name, description, stock quantity, unit price, tax code, category, supplier, and warehouse location.
- Prevent overselling and support multiple stock locations.
- Record stock movements and reservations.

### Cart

- Support one active cart per customer or purchasing session.
- Add, update, and remove cart items.
- Snapshot item details and prices when items are added.
- Validate available inventory before reservation.
- Prevent duplicate or concurrent stock reservations.

### Documents

- Create purchase orders for suppliers.
- Create delivery orders for goods movement.
- Create customer or supplier invoices/bills.
- Support draft, reviewed, approved, issued, sent, cancelled, paid, and credit states.
- Generate document numbers atomically only when a document is issued.
- Use the format `<document-type-code>-<DDMMYYYY>-<running-number>`, for example `PO-18112026-0001`, `DO-18112026-0001`, or `INV-18112026-0001`.
- The `<document-type-code>` is a configurable organization-specific prefix or digit code. If prefixes are not configured, use the default codes `PO`, `DO`, and `INV`.
- Use `DDMMYYYY` as the issue date in the organization's configured time zone.
- The `<running-number>` must be at least four digits and left-padded with zeros.
- Atomically generate the running number per organization, document type, and issue date, starting at `0001` each day.
- Store the issued timestamp, issue date, document number, and sequence/running number separately in the database.
- Use a PostgreSQL transaction and row/advisory locking so concurrent issuance cannot produce duplicate numbers.
- Draft documents must not consume a sequence number. Cancellation must not reuse or renumber an existing sequence.
- Support document versions and an audit trail.
- Generate repeatable, professionally formatted PDFs.
- Preserve all issued document values as immutable snapshots.

## Calculations and data integrity

- Use `Decimal` or integer minor units for money; never use binary floating-point arithmetic for financial calculations.
- Calculate subtotal, discounts, tax, shipping, and grand total on the server.
- Never allow the AI model to calculate or modify prices, taxes, totals, quantities, or stock.
- Validate cart prices against effective pricing unless an authorized override exists.
- Use PostgreSQL transactions, locking, and constraints for reservations and document issuance.
- Use idempotency keys for issuance and payment operations.
- Never delete issued documents; use cancellation or credit documents instead.

## Hugging Face AI integration

Create an abstraction for the AI service so the implementation can use either:

- A local open-source Hugging Face model
- A Hugging Face-hosted Inference Provider
- Ollama or vLLM
- A deterministic fallback when AI is unavailable

AI may assist with:

- Rewriting item descriptions
- Improving PO, DO, or invoice wording
- Drafting delivery instructions
- Suggesting non-financial terms and payment wording
- Extracting document fields from uploaded documents for human review

AI must not:

- Change quantities or prices
- Calculate taxes or totals
- Reserve or release inventory
- Issue or approve documents
- Invent customer, supplier, bank, tax, or shipping details

Use a strict Pydantic response schema. Reject or ignore invalid AI output and compare every returned field with source data. Store model name, prompt version, input/output digest, status, and latency for auditability.

## Security

- Apply organization/tenant ID to every database query and write operation.
- Authenticate users using JWT or OIDC.
- Implement role-based authorization for inventory, sales, reviewers, accountants, and administrators.
- Protect every endpoint against unauthorized access and tenant cross-over.
- Validate uploaded files and enforce size limits.
- Keep secrets outside source control.
- Add rate limiting and structured audit logs.
- Use secure password or identity-provider practices.

## Database

Include SQLAlchemy/Alembic support for entities such as:

- Organizations and users
- Customers and suppliers
- Inventory items and stock locations
- Carts and cart items
- Reservations and stock movements
- Tax rates and effective pricing
- Documents and document lines
- Document sequences and versions
- Document PDF files
- AI runs and prompt versions
- Conversation threads and conversation messages
- Document configuration and logo settings
- Document template versions and custom notes

Document and line records must retain all values needed to reproduce an issued document. Issued document records must include `issued_at` timestamp, `issue_date` in the organization timezone, `document_number`, document type code, and `running_number`.

## REST API

Implement clear, versioned endpoints similar to:

- `GET /api/v1/inventory-items`
- `POST /api/v1/inventory-items`
- `POST /api/v1/carts/{cart_id}/items`
- `PATCH /api/v1/cart-items/{cart_item_id}`
- `DELETE /api/v1/cart-items/{cart_item_id}`
- `POST /api/v1/carts/{cart_id}/reserve`
- `POST /api/v1/carts/{cart_id}/draft/po`
- `POST /api/v1/carts/{cart_id}/draft/do`
- `POST /api/v1/carts/{cart_id}/draft/invoice`
- `POST /api/v1/documents/{document_id}/review-draft`
- `POST /api/v1/documents/{document_id}/approve`
- `POST /api/v1/documents/{document_id}/issue`
- `POST /api/v1/documents/{document_id}/pdf`
- `POST /api/v1/ai/document-draft`
- `POST /api/v1/ai/extract-document`
- `POST /api/v1/conversations`
- `GET /api/v1/conversations`
- `GET /api/v1/conversations/{conversation_id}`
- `POST /api/v1/conversations/{conversation_id}/messages`
- `PATCH /api/v1/conversations/{conversation_id}/archive`
- `GET /api/v1/document-config`
- `PUT /api/v1/document-config/{document_type}`
- `POST /api/v1/document-config/logo`
- `POST /api/v1/documents/{document_id}/preview`

## Repository structure

Create a maintainable structure similar to:

```text
app/
  api/routes/
  core/
    database.py
    llm_connection.py
    settings.py
  config/
    document_config.py
  infrastructure/repositories/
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
    server.py
    tools.py
    resources.py
    prompts.py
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
compose.yml
pyproject.toml
README.md
PLAN.md
prompt.md
```

## Implementation sequence

1. Initialize FastAPI, SQLAlchemy, Alembic, PostgreSQL, Docker, authentication, and CI.
2. Implement database and LLM connection modules, configuration defaults, and organization settings.
3. Implement organizations, users, inventory, carts, and reservations.
4. Implement server-side money calculations and tax rules.
5. Implement PO, DO, and invoice draft workflows, numbering, review, and immutable issuance.
6. Implement configurable templates, logos, notes, PDF previews, and PDF/email delivery.
7. Implement conversation threads, persisted messages, history, and document associations.
8. Build the complete React/Next.js UI for inventory, carts, documents, conversations, settings, and approvals.
9. Add the Hugging Face AI adapter behind a feature flag.
10. Add OCR/document extraction only after core documents are stable.
11. Add unit, integration, UI, concurrency, security, and end-to-end tests.
12. Complete production hardening, observability, backups, and deployment.
13. Add the MCP SDK dependency and MCP server entry point.
14. Implement read-only tools for inventory, carts, totals, documents, configuration, and conversations.
15. Register MCP resources and prompts that expose only tenant-scoped, structured data.
16. Add authenticated MCP sessions, organization context, role checks, audit logging, and read-only transport tests.
17. Add confirmed write tools for cart changes and reservations.
18. Add draft, review, approval, issuance, PDF, and conversation write tools with idempotency.
19. Add Streamable HTTP transport, Docker configuration, tool allowlisting, and remote authentication.

The result should be secure, tenant-isolated, testable, and maintainable. It should use AI to assist document language but never as the authority for financial or inventory decisions.

## MCP server integration

Build a separate MCP server interface for agents and MCP-compatible clients. MCP must use the project's existing domain services and must never implement independent financial, inventory, numbering, approval, or document workflow logic.

### MCP setup

- Add the official Python MCP SDK dependency, for example `mcp[cli]` or the project-compatible FastMCP package.
- Create `app/mcp/server.py`, `app/mcp/tools.py`, `app/mcp/resources.py`, and `app/mcp/prompts.py`.
- Support stdio as the local/desktop MCP transport.
- Optionally support Streamable HTTP for remote/container deployments.
- Add a Python entry point or module command for starting the MCP server.
- Keep the MCP server and FastAPI application in the same Python package so both can reuse settings, database sessions, repositories, Pydantic schemas, and services.

### MCP tool rules

Implement tools by delegating to existing application services:

- Inventory search and item retrieval.
- Cart retrieval and server-side cart totals.
- Document and document-line retrieval.
- Document configuration retrieval.
- Conversation and conversation-history retrieval.
- Later, cart mutations and inventory reservation.
- Later, PO/DO/invoice draft creation, review, approval, issuance, PDF generation, and document messaging.

MCP tools must:

- Accept structured Pydantic/JSON Schema arguments.
- Derive organization and principal identity from verified MCP session/auth context, not from untrusted tool arguments.
- Apply the same organization and role authorization as REST handlers.
- Recalculate and validate all money through pricing/tax/document services.
- Use service and repository code for database changes.
- Use idempotency keys for reserve, approve, issue, and PDF operations.
- Return structured errors without stack traces or secret values.
- Record write operations in the audit log.

The server must not expose a raw database-query or arbitrary SQL tool.

### MCP security

- Tenant isolation is mandatory for every MCP resource and tool.
- MCP write operations require authentication and role authorization.
- Keep write tools disabled or read-only until confirmation, audit, and idempotency requirements are complete.
- Require explicit human confirmation for financial actions and any tool that changes inventory or document state.
- Never accept user-supplied prices, totals, taxes, quantities, document numbers, or organization IDs as authoritative.
- Redact credentials, PII, and document content from logs unless explicitly required for a tenant audit policy.
- Support bearer authentication or authenticated sessions for Streamable HTTP and reject unauthenticated HTTP tool calls.
- Keep stdio restricted to trusted local processes and do not expose it publicly.

### MCP resources and prompts

- Provide tenant-scoped resources for organizations, document configuration, inventory, carts, documents, conversations, and issued snapshots.
- Provide prompts for document drafting, document review, cart summary, document configuration help, and extraction review.
- Prompts must describe AI as a text assistant only.
- Every AI-generated suggestion must use a strict Pydantic response schema and require human confirmation before mutation.

### MCP testing and deployment

- Unit-test every tool's Pydantic input/output contract and service delegation.
- Integration-test stdio and Streamable HTTP transports.
- Security-test tenant isolation, roles, confirmation, idempotency, and unauthenticated access.
- Test that MCP cannot issue documents or reserve inventory outside the service transaction and state machine.
- Add a tool allowlist/denylist and MCP environment settings for production deployments.
- Update Docker Compose only after MCP authentication and HTTP transport are configured.
