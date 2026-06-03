# Architecture Design

## System Overview

SlipOCR AI is an enterprise-grade document processing system designed for high-volume OCR, intelligent reconciliation, and tax compliance. It leverages a **Dual-AI Strategy** (Cloud + Local), **RAG** for context awareness, and **Blockchain** for immutable auditing.

## High-Level Architecture Diagram

```mermaid
graph TD
    Client[Web/Mobile Client] --> LB[Load Balancer]
    LB --> API[FastAPI Gateway]
    
    subgraph "Core Services"
        API --> Auth[Auth & Multi-tenancy]
        API --> Workflow[Workflow Engine]
        API --> Recon[Reconciliation Engine]
        API --> Tax[Tax Calculator]
    end
    
    subgraph "AI Layer (Dual Backend)"
        Router{AI Router}
        Router -->|High Confidence/Complex| Claude[Claude API]
        Router -->|Privacy/Batch/Cost| Ollama[Ollama (qwen2-vl/qwen2.5)]
        Router -->|RAG Context| Chroma[ChromaDB]
    end
    
    subgraph "Data Layer"
        DB[(PostgreSQL + pgvector)]
        FS[File Storage (S3/Local)]
        Chain[Blockchain Audit Log]
    end
    
    API --> Router
    Workflow --> DB
    Recon --> DB
    Router --> DB
    FS -.->|Images/PDFs| API
    Chain -.->|Hash Links| DB
```

## 1. Multi-Tenant Architecture

### Isolation Strategy
- **Database Level:** Every table includes `organization_id`. Row-Level Security (RLS) policies in PostgreSQL enforce isolation.
- **Storage Level:** File paths are prefixed: `/data/{org_id}/{project_id}/...`.
- **Vector Level:** ChromaDB collections are namespaced: `{org_id}_slips`, `{org_id}_wiki`.

### Data Model
```python
class Organization(Base):
    id = Column(UUID, primary_key=True)
    name = Column(String)
    api_key_hash = Column(String)
    config = Column(JSONB) # Custom workflows, tax settings

class Project(Base):
    id = Column(UUID, primary_key=True)
    org_id = Column(UUID, ForeignKey('organizations.id'))
    workflow_config = Column(JSONB) # e.g., {"steps": ["ocr", "validate", "recon"]}
```

## 2. RAG & LLM Wiki Implementation

### Why RAG?
Standard OCR/LLM extraction lacks context. RAG allows the system to:
1. **Learn from Corrections:** When a human corrects a field, that correction is embedded and stored. Future similar slips retrieve this "lesson".
2. **Vendor Context:** Retrieve historical data about specific vendors (e.g., "Vendor X often omits tax in subtotal").
3. **Reconciliation Hints:** Store patterns of common GL mismatches.

### ChromaDB Integration
- **Collections:**
  - `slips_embeddings`: Vector representations of extracted slip text/metadata.
  - `llm_wiki`: Curated knowledge base of rules, vendor quirks, and correction history.
  
- **Flow:**
  1. **Ingest:** On successful validation, slip text + metadata → Embedding Model → ChromaDB.
  2. **Query:** Before OCR/Extraction, query ChromaDB with "vendor name" or "slip type" to get relevant context.
  3. **Prompt Enrichment:** Inject retrieved context into the LLM prompt: *"Note: Historical data shows Vendor X usually formats dates as DD-MM-YYYY."*

## 3. Dual-AI Strategy

| Feature | Claude API (Frontier) | Ollama (Local qwen2-vl/2.5) |
| :--- | :--- | :--- |
| **Use Case** | Complex handwriting, ambiguous layouts, final validation | High-volume batch, PII-sensitive docs, cost-saving |
| **Model** | Claude 3.5 Sonnet | qwen2-vl-7b (Vision), qwen2.5-7b (Logic) |
| **Latency** | Higher (Network) | Lower (Local GPU) |
| **Cost** | Token-based | Free (Hardware cost) |
| **Routing** | Default for < 50 docs/day or low confidence | Default for bulk imports |

### AI Router Logic
```python
async def route_ai_request(task_type, confidence_threshold=None):
    if task_type == "reconciliation_logic":
        return ollama_client # qwen2.5 excels at logic
    
    if config.FORCE_LOCAL_AI:
        return ollama_client
        
    if confidence_threshold and last_confidence < confidence_threshold:
        return claude_client # Escalate to stronger model
    
    return ollama_client # Default to local for cost
```

## 4. Workflow Engine

A state-machine based engine allowing configurable approval chains.

### States
`UPLOADED` → `PROCESSING` → `OCR_COMPLETE` → `VALIDATION_PENDING` → `VALIDATED` → `RECONCILING` → `RECONCILED` → `TAX_READY` → `ARCHIVED`

### Configurable Chains
Defined in `Project.workflow_config`:
```json
{
  "approval_chain": ["uploader", "finance_manager"],
  "auto_approve_threshold": 0.95,
  "reconciliation_tolerance": 0.05
}
```

## 5. Blockchain Audit Trail

### Implementation
- **Mechanism:** SHA-256 Hash Chain stored in PostgreSQL.
- **Structure:** Each record change creates an `AuditLog` entry containing:
  - `previous_hash`: Hash of the previous log entry.
  - `current_hash`: SHA256(`record_data` + `previous_hash` + `timestamp`).
  - `actor`: User/System ID.
  
### Verification
```bash
curl -X POST /api/v1/audit/verify -d {"slip_id": "uuid"}
# Returns: { "valid": true, "chain_integrity": "intact" }
```
This ensures no historical data has been tampered with, crucial for tax audits.

## 6. ERP Integration Architecture

### Connectors
- **SAP:** Parses IDOC texts or CSV exports (FBL3N, FB03).
- **Oracle:** Handles FBDI templates.
- **Generic:** Smart column mapping using AI.

### Reconciliation Flow
1. **Ingest GL:** Upload Excel/CSV → Normalize to `GLEntry` schema.
2. **Vector Search:** For each Slip, search GL entries using Amount + Date + Vendor Embedding.
3. **LLM Analysis:** Pass top 5 candidates to qwen2.5 to determine match/non-match with reasoning.
4. **Flagging:** Auto-flag MISSING, MISMATCH, DUPLICATE.

## 7. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.10+, FastAPI, Uvicorn |
| **Database** | PostgreSQL 16+ (with pgvector extension) |
| **Vector DB** | ChromaDB (Persistent mode) |
| **AI (Local)** | Ollama (qwen2-vl, qwen2.5), SentenceTransformers |
| **AI (Cloud)** | Anthropic Claude API |
| **OCR Pre-proc** | OpenCV, Pillow |
| **Task Queue** | Celery + Redis (for background OCR/Recon) |
| **Frontend** | HTML/Tailwind/JS (Server-side rendered for speed) |
| **Storage** | Local FS or S3-compatible |

## 8. Security Architecture

- **Encryption:** TLS 1.3 in transit, AES-256 at rest.
- **Secrets:** Managed via environment variables or Vault.
- **PII Handling:** Optional redaction layer before sending to Cloud AI.
- **Network:** VPC peering for DB, private endpoints for Ollama.

## 9. Scalability Considerations

- **Horizontal Scaling:** Stateless API servers behind LB.
- **Database:** Read replicas for reporting, connection pooling (PgBouncer).
- **Vector DB:** ChromaDB clustering (or migration to Milvus/Qdrant for massive scale).
- **Queue:** Celery workers auto-scaling based on queue depth.
