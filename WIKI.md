# LLM Wiki & Knowledge Base

## Overview

The **LLM Wiki** is a Retrieval-Augmented Generation (RAG) knowledge base that stores historical corrections, vendor-specific rules, and reconciliation patterns. It enables the AI to "learn" from human interventions and improve over time.

## Concept (Karpathy-style)

Inspired by [Andrej Karpathy's LLM Wiki concept](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f), this system treats all human corrections and domain knowledge as retrievable context for future LLM queries.

### How It Works

```
Human Correction → Embedding → ChromaDB Storage
                      ↓
Future Similar Slip → Query ChromaDB → Inject Context into Prompt → Better Extraction
```

## Knowledge Types

### 1. Vendor-Specific Rules
Stored patterns about how specific vendors format their slips.

**Example Entry:**
```json
{
  "text": "Vendor 'PT Telkom Indonesia' always lists PPN (11%) as a separate line item below the subtotal. The date format is DD-MM-YYYY.",
  "metadata": {
    "vendor_pattern": "PT Telkom",
    "rule_type": "formatting",
    "confidence": 0.98,
    "source": "human_correction",
    "created_by": "user_123"
  }
}
```

### 2. Handwriting Interpretation
Common handwriting quirks discovered during validation.

**Example Entry:**
```json
{
  "text": "In travel slips from 'Hotel Mulia', the handwritten room number often looks like '80S' but is actually '805'.",
  "metadata": {
    "vendor_pattern": "Hotel Mulia",
    "rule_type": "handwriting",
    "field": "room_number"
  }
}
```

### 3. Reconciliation Patterns
Rules for matching slips to GL entries.

**Example Entry:**
```json
{
  "text": "GL entries from SAP for vendor 'PT Astra' often have a 1-day lag between slip date and posting date. Amount may include a small bank fee difference (<0.5%).",
  "metadata": {
    "vendor_pattern": "PT Astra",
    "rule_type": "reconciliation",
    "tolerance": 0.005,
    "date_offset": 1
  }
}
```

### 4. Tax Classification Rules
Guidance on tax type determination.

**Example Entry:**
```json
{
  "text": "Payments to individual consultants for design services should be classified as PPh 21 (withholding tax on services by individuals), not PPh 23.",
  "metadata": {
    "rule_type": "tax_classification",
    "tax_type": "PPh_21",
    "condition": "recipient_type=individual AND service_type=consulting"
  }
}
```

## ChromaDB Schema

### Collection: `{org_id}_llm_wiki`

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | String | Unique document ID |
| `embedding` | Vector[768] | SentenceTransformers embedding |
| `document` | String | The rule/correction text |
| `metadata.vendor_pattern` | String | Vendor name or regex pattern |
| `metadata.rule_type` | String | `formatting`, `handwriting`, `reconciliation`, `tax` |
| `metadata.confidence` | Float | How reliable this rule is |
| `metadata.source` | String | `human_correction`, `ai_discovered`, `manual_entry` |
| `metadata.created_at` | Timestamp | When the rule was added |

## Usage in Processing Pipeline

### Step 1: Pre-OCR Context Retrieval

Before sending an image to the OCR/LLM:

```python
# Extract preliminary vendor name from filename or previous slips
vendor_hint = extract_vendor_hint(filename)

# Query wiki for relevant context
context = chroma_collection.query(
    query_text=vendor_hint,
    n_results=3,
    filter={"vendor_pattern": vendor_hint}
)

# Inject into prompt
prompt = f"""
Context from knowledge base:
{context['documents']}

Now analyze this slip image...
"""
```

### Step 2: Post-Correction Learning

When a human corrects a field:

```python
if human_correction_detected:
    # Create new wiki entry
    wiki_entry = {
        "text": f"Slip from {vendor} had incorrect {field}. Correct value is {corrected_value}.",
        "metadata": {
            "vendor_pattern": vendor,
            "rule_type": "correction",
            "field": field,
            "source": "human_correction"
        }
    }
    
    # Embed and store
    embedding = embedding_model.encode(wiki_entry["text"])
    chroma_collection.add(
        embeddings=[embedding],
        documents=[wiki_entry["text"]],
        metadatas=[wiki_entry["metadata"]]
    )
```

## Best Practices

### 1. Confidence Thresholding
Only add wiki entries if:
- Human correction confidence > 0.95
- Pattern observed in 3+ separate documents
- AI disagreement score > 0.3 (indicates learning opportunity)

### 2. Expiration & Decay
Old rules may become obsolete. Implement decay:
```python
# Reduce confidence over time
if days_since_creation > 365:
    confidence *= 0.9
```

### 3. Conflict Resolution
If multiple rules conflict:
- Prefer higher confidence
- Prefer more recent
- Prefer human-sourced over AI-discovered

### 4. Privacy Filtering
Never store:
- Full account numbers
- Personal ID numbers (NIK, NPWP full)
- Bank account details

Store only patterns: `"Bank account ends in 1234"`

## Query Examples

### Find All Rules for a Vendor
```python
results = chroma_collection.query(
    query_text="PT Telkom invoice formatting",
    filter={"vendor_pattern": "PT Telkom"},
    n_results=10
)
```

### Find Reconciliation Rules
```python
results = chroma_collection.query(
    query_text="GL matching date tolerance",
    filter={"rule_type": "reconciliation"},
    n_results=5
)
```

### Semantic Search
```python
# Find rules about "handwriting issues with amounts"
results = chroma_collection.query(
    query_text="handwritten numbers difficult to read",
    n_results=3
)
```

## Integration with Ollama

When using local Ollama models (qwen2-vl):

```python
# Retrieve context
wiki_context = get_wiki_context(vendor_name)

# Build enhanced prompt
system_prompt = f"""You are an expert accounting assistant. 
Relevant knowledge from past corrections:
{wiki_context}

Extract fields from this slip. Pay special attention to known issues."""

# Send to Ollama
response = ollama.chat(
    model='qwen2-vl:7b',
    messages=[{'role': 'system', 'content': system_prompt}],
    images=[image_base64]
)
```

## Metrics to Track

| Metric | Target | Description |
| :--- | :--- | :--- |
| Wiki Hit Rate | > 60% | % of slips where wiki context was retrieved |
| Correction Reduction | -20%/month | Decrease in human corrections over time |
| Rule Confidence Avg | > 0.85 | Average confidence of active rules |
| Stale Rules | < 10% | Rules not used in 90+ days |

## Manual Curation Interface

Admins can manage the wiki via API:

```bash
# Add manual rule
curl -X POST /api/v1/wiki/entries \
  -H "X-API-Key: $KEY" \
  -d '{"text": "...", "metadata": {...}}'

# Delete outdated rule
curl -X DELETE /api/v1/wiki/entries/{id} \
  -H "X-API-Key: $KEY"

# Export all rules
curl -X GET /api/v1/wiki/export \
  -H "X-API-Key: $KEY" \
  --output wiki_backup.json
```

## Future Enhancements

1. **Automatic Rule Discovery**: Clustering algorithms to find patterns without human input
2. **Cross-Organization Learning**: Anonymized rule sharing between tenants (opt-in)
3. **Rule Explanation**: LLM-generated explanations for why a rule exists
4. **Version Control**: Git-like versioning for wiki entries with rollback capability
