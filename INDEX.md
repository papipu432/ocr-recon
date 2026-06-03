# SlipOCR AI - Enterprise Documentation Suite

This directory contains the complete documentation for the SlipOCR AI system, including RAG integration, Multi-tenancy, and Advanced Features.

## 📚 Document Index

| Document | Description |
| :--- | :--- |
| **[README.md](./README.md)** | Project overview, quick start, and core value proposition. |
| **[ARCHITECTURE.md](./ARCHITECTURE.md)** | System design, RAG/ChromaDB integration, Dual-AI strategy, and Blockchain audit. |
| **[API_COOKBOOK.md](./API_COOKBOOK.md)** | cURL examples for all endpoints including multi-tenant headers. |
| **[DATA_DICTIONARY.md](./DATA_DICTIONARY.md)** | PostgreSQL schema, JSONB structures, and Vector Collection definitions. |
| **[DEVELOPER_GUIDE.md](./DEVELOPER_GUIDE.md)** | Setup, coding standards, and how to extend the Workflow Engine. |
| **[USER_GUIDE.md](./USER_GUIDE.md)** | End-user manual for uploading, validating, and reconciling. |
| **[HOWTO.md](./HOWTO.md)** | Specific tasks: "How to connect SAP", "How to fine-tune OCR". |
| **[OPERATIONS_RUNBOOK.md](./OPERATIONS_RUNBOOK.md)** | Monitoring, backup strategies for ChromaDB, and incident response. |
| **[SECURITY.md](./SECURITY.md)** | Multi-tenancy isolation, encryption, and blockchain integrity. |
| **[MIGRATION.md](./MIGRATION.md)** | Moving from SQLite to Postgres+pgvector+ChromaDB. |
| **[CHANGELOG.md](./CHANGELOG.md)** | Version history and feature releases. |
| **[TROUBLESHOOTING.md](./TROUBLESHOOTING.md)** | Common errors and solutions. |
| **[WIKI.md](./WIKI.md)** | The "LLM Wiki" concept, glossary, and best practices. |

---

## 🚀 Advanced Features Overview

### 1. RAG & LLM Wiki
- **Technology:** ChromaDB + SentenceTransformers.
- **Purpose:** Semantic search across all processed slips and retrieval of historical "lessons learned" to improve reconciliation accuracy.
- **Usage:** Automatically enabled. Queries are enriched with context from `llm_wiki` collection.

### 2. Multi-tenant Support
- **Isolation:** Data isolated by `organization_id`.
- **Auth:** API Key based authentication for B2B scenarios.

### 3. Workflow Engine
- **Configurable:** Define approval chains per project (e.g., `['uploader', 'manager', 'cfo']`).
- **State Machine:** Enforces strict transitions between Upload → OCR → Validation → Reconciliation → Final.

### 4. ERP Integration
- **Connectors:** Built-in parsers for SAP (IDOC/CSV), Oracle (FBDI), and generic CSV/Excel.
- **Mapping:** AI-assisted field mapping between GL exports and Slip JSON.

### 5. Mobile Readiness
- **API:** Endpoints optimized for mobile payload sizes.
- **Flow:** Capture → Compress → Upload → Track Progress.

### 6. Blockchain Audit
- **Mechanism:** SHA-256 Hash Chain linking every state change.
- **Verification:** `POST /audit/verify` endpoint to prove data integrity.

---

## 📖 Quick Navigation

- **Getting Started:** See [README.md](./README.md)
- **System Design:** See [ARCHITECTURE.md](./ARCHITECTURE.md)
- **API Reference:** See [API_COOKBOOK.md](./API_COOKBOOK.md)
- **Deployment:** See [OPERATIONS_RUNBOOK.md](./OPERATIONS_RUNBOOK.md)
