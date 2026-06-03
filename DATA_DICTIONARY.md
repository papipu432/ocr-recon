# Data Dictionary

## Overview
This document defines the database schema, JSONB structures, and Vector Collections used in SlipOCR AI. The system uses **PostgreSQL** with **pgvector** extension and **ChromaDB** for vector storage.

---

## 1. PostgreSQL Schema (Relational)

### `organizations`
Multi-tenant root entity.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `name` | VARCHAR(255) | Organization name |
| `api_key_hash` | VARCHAR(255) | Hashed API key for B2B access |
| `config` | JSONB | Global settings (tax rates, default workflow) |
| `created_at` | TIMESTAMP | Creation timestamp |

### `projects`
Logical grouping of documents.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `org_id` | UUID | FK to `organizations.id` |
| `name` | VARCHAR(255) | Project name |
| `description` | TEXT | Optional description |
| `workflow_config` | JSONB | Custom approval chain and thresholds |
| `status` | VARCHAR(50) | `active`, `archived`, `locked` |
| `created_at` | TIMESTAMP | Creation timestamp |

### `upload_folders`
Named destinations for uploads within a project.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `project_id` | UUID | FK to `projects.id` |
| `name` | VARCHAR(255) | User-defined folder name (e.g., "Q1_Invoices") |
| `path` | VARCHAR(500) | Physical storage path |
| `override_policy` | BOOLEAN | If true, new uploads replace old files |
| `created_at` | TIMESTAMP | Creation timestamp |

### `documents`
Core entity representing a single PDF/Image slip.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `upload_folder_id` | UUID | FK to `upload_folders.id` |
| `filename` | VARCHAR(255) | Original filename |
| `file_path` | VARCHAR(500) | Path to stored file |
| `file_hash` | VARCHAR(64) | SHA-256 hash for deduplication |
| `doc_type` | VARCHAR(50) | `payment_slip`, `travel_slip`, `other` |
| `status` | VARCHAR(50) | Workflow state (`uploaded`, `processing`, `validated`, etc.) |
| `extracted_data` | JSONB | **See Section 2** |
| `ocr_confidence` | FLOAT | 0.0 - 1.0 score from OCR engine |
| `ai_validation_score` | FLOAT | 0.0 - 1.0 score from validation LLM |
| `vector_id` | VARCHAR(100) | Reference to ChromaDB vector ID |
| `created_at` | TIMESTAMP | Upload timestamp |

### `gl_entries`
General Ledger data imported from ERP.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `project_id` | UUID | FK to `projects.id` |
| `source_file` | VARCHAR(255) | Original import filename |
| `entry_date` | DATE | GL Posting Date |
| `vendor_name` | VARCHAR(255) | Vendor from GL |
| `amount` | DECIMAL(15,2) | Transaction Amount |
| `currency` | VARCHAR(3) | Currency code |
| `account_code` | VARCHAR(50) | GL Account |
| `description` | TEXT | GL Line description |
| `reference` | VARCHAR(100) | External reference (Invoice #) |
| `matched_slip_id` | UUID | FK to `documents.id` (if matched) |
| `recon_status` | VARCHAR(50) | `unmatched`, `matched`, `mismatch`, `duplicate` |
| `raw_data` | JSONB | Original row data from import |

### `reconciliations`
Results of matching slips to GL.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `project_id` | UUID | FK |
| `slip_id` | UUID | FK to `documents.id` |
| `gl_entry_id` | UUID | FK to `gl_entries.id` (nullable if MISSING) |
| `status` | VARCHAR(50) | `MISSING`, `MISMATCH`, `DUPLICATE`, `MATCHED` |
| `confidence` | FLOAT | AI confidence in this match |
| `discrepancy_reason` | TEXT | AI-generated explanation |
| `created_at` | TIMESTAMP | Run timestamp |

### `audit_logs` (Blockchain Chain)
Immutable log of all state changes.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `entity_type` | VARCHAR(50) | e.g., `document`, `project` |
| `entity_id` | UUID | ID of the changed entity |
| `action` | VARCHAR(50) | `create`, `update`, `validate`, `delete` |
| `actor_id` | UUID | User or System ID |
| `previous_hash` | VARCHAR(64) | Hash of previous log entry (Chain Link) |
| `current_hash` | VARCHAR(64) | **SHA256(entity_data + previous_hash + timestamp)** |
| `data_snapshot` | JSONB | Snapshot of data at time of change |
| `timestamp` | TIMESTAMP | UTC timestamp |

### `tax_records`
Calculated tax obligations.
| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | UUID | Primary Key |
| `document_id` | UUID | FK to `documents.id` |
| `tax_type` | VARCHAR(20) | `PPN`, `PPh_21`, `PPh_23` |
| `tax_base` | DECIMAL(15,2) | Amount subject to tax |
| `tax_rate` | DECIMAL(5,2) | Applied rate (e.g., 11.00) |
| `tax_amount` | DECIMAL(15,2) | Calculated tax |
| `spt_code` | VARCHAR(50) | Indonesian e-Filing code |
| `created_at` | TIMESTAMP | Calculation timestamp |

---

## 2. JSONB Structures

### `documents.extracted_data`
Stores the OCR/LLM extraction result.
```json
{
  "date": "2023-10-15",
  "vendor_name": "PT Maju Jaya",
  "total_amount": 1500000,
  "currency": "IDR",
  "tax_amount": 165000,
  "description": "Office Supplies Purchase",
  "payment_method": "Transfer",
  "invoice_number": "INV-001-2023",
  "line_items": [
    { "desc": "Paper A4", "qty": 10, "price": 150000 }
  ],
  "handwriting_detected": true,
  "raw_text": "..." 
}
```

### `projects.workflow_config`
Defines the approval process.
```json
{
  "approval_chain": ["uploader", "manager", "finance"],
  "auto_approve_threshold": 0.95,
  "reconciliation_tolerance": 0.05,
  "required_fields": ["date", "amount", "vendor"],
  "erp_mapping": {
    "vendor_field": "SupplierName",
    "amount_field": "NetValue"
  }
}
```

### `organizations.config`
Global tenant settings.
```json
{
  "default_currency": "IDR",
  "tax_rates": {
    "PPN": 11,
    "PPh_23": 2
  },
  "ai_provider": "ollama", 
  "blockchain_enabled": true,
  "retention_days": 3650
}
```

---

## 3. ChromaDB Collections (Vector)

### Collection: `{org_id}_slips`
Stores embeddings of processed slips for semantic search and reconciliation.
- **Metadata:**
  - `document_id`: UUID
  - `vendor_name`: String
  - `amount`: Float
  - `date`: String (ISO)
  - `project_id`: UUID
- **Embedding Source:** Concatenation of `vendor_name` + `description` + `raw_text`.
- **Dimension:** 768 (SentenceTransformers `all-MiniLM-L6-v2`).

### Collection: `{org_id}_llm_wiki`
Knowledge base for RAG (Retrieval Augmented Generation).
- **Content:** Corrections made by humans, vendor-specific rules, reconciliation patterns.
- **Example Document:**
  - **Text:** "Vendor 'PT Telkom' often splits PPN into a separate line item labeled 'PPN 11%'."
  - **Metadata:** `vendor_pattern`: "PT Telkom", `rule_type`: "tax_splitting".
- **Usage:** Queried before OCR to prompt the LLM with specific vendor knowledge.

---

## 4. Indexing Strategy

### PostgreSQL
```sql
-- Multi-tenant isolation
CREATE INDEX idx_projects_org ON projects(org_id);
CREATE INDEX idx_documents_folder ON documents(upload_folder_id);

-- JSONB Querying
CREATE INDEX idx_docs_extracted_vendor ON documents USING GIN ((extracted_data->>'vendor_name'));
CREATE INDEX idx_docs_status ON documents(status);

-- Reconciliation Performance
CREATE INDEX idx_gl_entries_project ON gl_entries(project_id);
CREATE INDEX idx_gl_entries_amount_date ON gl_entries(amount, entry_date);

-- Blockchain Integrity
CREATE UNIQUE INDEX idx_audit_chain ON audit_logs(current_hash);
```

### ChromaDB
- **Index Type:** HNSW (default in Chroma).
- **Sharding:** One collection per Organization for strict isolation.

---

## 5. Migration Notes (SQLite → PostgreSQL)

When migrating from SQLite:
1. **JSON:** SQLite `JSON` maps to PostgreSQL `JSONB`.
2. **Vectors:** SQLite cannot store vectors; you must run the embedding generation script post-migration to populate ChromaDB.
3. **UUID:** Ensure all primary keys are cast to `UUID` type.
4. **Sequences:** Reset sequences for any integer IDs if not using UUIDs everywhere.

**SQL Script Snippet:**
```sql
ALTER TABLE documents ALTER COLUMN extracted_data TYPE JSONB USING extracted_data::jsonb;
ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS previous_hash VARCHAR(64);
```
