# Advanced Features: Deduplication, Fraud Detection & RAG

This document details the advanced ML-powered features for handling duplicates, detecting fraud, and implementing Retrieval-Augmented Generation (RAG).

## 1. Multi-Layer Deduplication Engine

The system uses a 4-layer approach to detect duplicates across all projects:

### Layer 1: Exact Binary Duplicates (SHA-256)
- **What**: Detects identical file bytes
- **When**: During upload, before OCR
- **Scope**: Global (all projects)
- **Action**: Block upload immediately

### Layer 2: Visual Near-Duplicates (Perceptual Hash)
- **What**: Detects resized, compressed, or slightly cropped versions
- **Algorithm**: pHash (Perceptual Hash) with Hamming distance
- **Threshold**: ≤5 bits difference = similar
- **Scope**: Project-level (configurable to global)
- **Action**: Flag for review

### Layer 3: Semantic Duplicates (Vector Similarity)
- **What**: Detects same transaction content from different images
- **Technology**: pgvector with cosine similarity
- **Threshold**: >0.85 similarity = duplicate
- **Data**: Uses extracted text embeddings
- **Action**: Flag for review

### Layer 4: Business Rule Duplicates
- **What**: Same Vendor + Amount + Date across projects
- **Logic**: Fuzzy match on key fields
- **Scope**: Global cross-project
- **Action**: Alert for potential double-billing

### Usage Example:
```python
from app.services.deduplication import analyze_for_duplicates

report = analyze_for_duplicates(
    db=db,
    file_bytes=image_data,
    data=extracted_json,
    project_id=123
)

if report["risk_level"] == "CRITICAL":
    # Reject upload
elif report["visual_duplicates"]:
    # Show user similar slips for confirmation
```

## 2. Fraud Detection & Anomaly Analysis

Uses scikit-learn to detect suspicious patterns:

### A. Outlier Detection (Isolation Forest)
- **Purpose**: Find unusual amounts or descriptions
- **Features**: Amount, description length, time of day
- **Output**: List of anomalous slips with severity scores

### B. Split Invoice Detection (DBSCAN Clustering)
- **Purpose**: Catch invoices split to bypass approval limits
- **Method**: Cluster by amount, check if sum ≈ round number (1000, 5000, etc.)
- **Example**: 5 invoices of $980 each = likely split $4,900 invoice

### C. Benford's Law Violation
- **Purpose**: Detect manual manipulation of numbers
- **Method**: Chi-square test on first-digit distribution
- **Threshold**: p-value < 0.05 = suspicious
- **Sample Size**: Requires ≥30 slips for statistical validity

### D. Risk Scoring
Each project gets a 0-100 risk score:
- HIGH flag: +20 points
- MEDIUM flag: +10 points
- LOW flag: +5 points

### Usage Example:
```python
from app.services.fraud_detector import analyze_project_slips

results = analyze_project_slips(all_slips_in_project)

print(f"Risk Score: {results['project_risk_score']}/100")
for flag in results['flags']:
    print(f"{flag['type']}: {flag['reason']}")
```

## 3. RAG & LLM Wiki Integration

### ChromaDB Setup
```python
import chromadb
from chromadb.config import Settings

client = chromadb.Client(Settings(
    persist_directory="./chroma_db",
    anonymized_telemetry=False
))

collection = client.get_or_create_collection(name="slip_knowledge")
```

### Embedding Generation
```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')
embedding = model.encode("Invoice from PT ABC for Rp 1,000,000 dated 2024-01-15")
```

### Knowledge Categories (Karpathy-style LLM Wiki):
1. **Vendor Profiles**: Historical data per vendor
2. **Transaction Patterns**: Typical amounts, frequencies
3. **Policy Rules**: Company spending limits, approval chains
4. **Tax Codes**: PPN, PPh 21, PPh 23 rules
5. **Exception Cases**: Previously flagged/resolved issues

### Query Example:
```python
results = collection.query(
    query_embeddings=[new_slip_embedding],
    n_results=5,
    where={"project_id": "123"}
)
```

## 4. Ollama Local AI Integration

### Vision Extraction (qwen2-vl)
```python
import ollama

response = ollama.chat(model='qwen2-vl:7b', messages=[{
    'role': 'user',
    'content': 'Extract: Date, Vendor, Amount, Currency from this slip. Output JSON only.',
    'images': [base64_image]
}])

data = json.loads(response['message']['content'])
```

### Reconciliation Logic (qwen2.5)
```python
response = ollama.chat(model='qwen2.5:7b', messages=[{
    'role': 'user',
    'content': f'''
    Compare extracted slip data with GL entry.
    Slip: {slip_json}
    GL: {gl_entry_json}
    
    Identify discrepancies and suggest resolution.
    Output JSON: {{"match": bool, "discrepancies": [], "confidence": float}}
    '''
}])
```

## 5. PostgreSQL + pgvector Schema

### Required Extensions:
```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### Table Modifications:
```sql
ALTER TABLE slips ADD COLUMN embedding vector(384);
ALTER TABLE slips ADD COLUMN file_sha256 VARCHAR(64);
ALTER TABLE slips ADD COLUMN perceptual_hash VARCHAR(32);
ALTER TABLE slips ADD COLUMN extracted_json JSONB;

-- Index for fast similarity search
CREATE INDEX ON slips USING ivfflat (embedding vector_cosine_ops);
```

### Similarity Query:
```sql
SELECT id, vendor_name, amount, 
       1 - (embedding <=> '[0.123,...]'::vector) as similarity
FROM slips
WHERE project_id = 123
ORDER BY embedding <=> '[0.123,...]'::vector
LIMIT 5;
```

## 6. Performance Considerations

### Optimization Strategies:
1. **Pre-filtering**: Use SHA-256 before expensive pHash/vector ops
2. **Batch Processing**: Generate embeddings in batches of 32
3. **Indexing**: IVFFlat index for vector search (probe=10)
4. **Caching**: Cache pHash results for re-uploads
5. **Async Processing**: Run deduplication in background tasks

### Scalability:
- **SQLite**: Up to 10,000 slips (with basic hashing)
- **PostgreSQL + pgvector**: 1M+ slips (with proper indexing)
- **ChromaDB**: 100K+ vectors per collection

## 7. API Endpoints

### Check Duplicates:
```bash
POST /api/v1/slips/check-duplicate
Content-Type: multipart/form-data

file: (binary)
project_id: 123
```

Response:
```json
{
  "risk_level": "HIGH",
  "visual_duplicates": [
    {"slip_id": 456, "similarity_score": 0.92}
  ],
  "business_duplicates": []
}
```

### Run Fraud Analysis:
```bash
POST /api/v1/projects/123/fraud-analysis
```

Response:
```json
{
  "project_risk_score": 45,
  "flags": [
    {
      "type": "BENFORD_LAW_VIOLATION",
      "severity": "HIGH",
      "reason": "Chi2: 18.45, p<0.05"
    }
  ]
}
```

### Query RAG Knowledge:
```bash
POST /api/v1/knowledge/query
{
  "query": "Show me all travel slips from PT Garuda exceeding 5M IDR",
  "project_id": 123
}
```

## 8. Configuration

### Environment Variables:
```bash
# Deduplication thresholds
DEDUP_PHASH_THRESHOLD=5
DEDUP_VECTOR_THRESHOLD=0.85
DEDUP_DATE_TOLERANCE_DAYS=3

# Fraud detection
FRAUD_CONTAMINATION=0.05
FRAUD_MIN_SAMPLE_SIZE=30

# RAG settings
CHROMA_PERSIST_DIR=./chroma_db
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Ollama models
OLLAMA_VISION_MODEL=qwen2-vl:7b
OLLAMA_LOGIC_MODEL=qwen2.5:7b
OLLAMA_BASE_URL=http://localhost:11434
```

## 9. Monitoring & Alerts

### Metrics to Track:
- Duplicate rejection rate
- Fraud flag frequency by type
- Average risk score per project
- Vector search latency (p95 < 100ms)
- Ollama inference time

### Alert Thresholds:
- Risk score > 70: Immediate review required
- Benford violation: Audit team notification
- >10 visual duplicates/day: Investigate upload process

## 10. Best Practices

1. **Run L1/L2 checks BEFORE OCR** to save costs
2. **Use async tasks** for L3/L4 checks to avoid blocking uploads
3. **Retrain embeddings** monthly as new data arrives
4. **Tune thresholds** based on false positive rates
5. **Log all decisions** for audit trail
6. **Human-in-the-loop** for MEDIUM/HIGH flags
7. **Regular model updates** for Ollama (quarterly)
