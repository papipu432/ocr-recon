# API Cookbook

Quick-start cURL examples for all major operations in SlipOCR AI. Includes multi-tenant headers and advanced RAG features.

**Base URL:** `http://localhost:8000/api/v1`  
**Auth Header:** `X-API-Key: your_org_api_key` (Required for multi-tenant isolation)

---

## 1. Authentication & Multi-Tenancy

All requests require the `X-API-Key` header to identify the organization.

```bash
export API_KEY="your_secret_api_key"
export BASE_URL="http://localhost:8000/api/v1"
```

---

## 2. Project Management

### Create a Project
Creates a new project with custom workflow config.
```bash
curl -X POST "$BASE_URL/projects" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "name": "Q4_2023_Audit",
    "description": "End of year tax reconciliation",
    "workflow_config": {
      "approval_chain": ["uploader", "manager"],
      "auto_approve_threshold": 0.90
    }
  }'
```

### List Projects
```bash
curl -X GET "$BASE_URL/projects" \
  -H "X-API-Key: $API_KEY"
```

### Get Project Details
```bash
curl -X GET "$BASE_URL/projects/{project_id}" \
  -H "X-API-Key: $API_KEY"
```

---

## 3. Upload Management

### Create Named Upload Folder
Creates a destination folder within a project.
```bash
curl -X POST "$BASE_URL/projects/{project_id}/folders" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "name": "Travel_Slips_Nov",
    "override_policy": false
  }'
```

### Upload Documents (Multipart)
Uploads PDFs/Images to a specific folder.
```bash
curl -X POST "$BASE_URL/folders/{folder_id}/upload" \
  -H "X-API-Key: $API_KEY" \
  -F "files=@/path/to/slip1.pdf" \
  -F "files=@/path/to/slip2.jpg" \
  -F "override": "false"
```

### List Uploaded Documents
```bash
curl -X GET "$BASE_URL/projects/{project_id}/documents?status=uploaded" \
  -H "X-API-Key: $API_KEY"
```

---

## 4. Document Processing (OCR & AI)

### Trigger Processing
Starts OCR and extraction for all unprocessed docs in a project.
```bash
curl -X POST "$BASE_URL/projects/{project_id}/process" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "ai_backend": "ollama", 
    "model": "qwen2-vl:7b",
    "use_rag_context": true
  }'
```
*Options:* `ai_backend`: `ollama` or `claude`. `use_rag_context`: enables LLM Wiki lookup.

### Check Processing Progress
```bash
curl -X GET "$BASE_URL/projects/{project_id}/progress" \
  -H "X-API-Key: $API_KEY"
```
*Response:* `{ "total": 100, "processed": 45, "failed": 2, "current_file": "slip_46.pdf" }`

### Get Document Details (with Extracted JSON)
```bash
curl -X GET "$BASE_URL/documents/{document_id}" \
  -H "X-API-Key: $API_KEY"
```

---

## 5. Validation & Human-in-the-Loop

### List Documents Needing Validation
Filters by low confidence scores.
```bash
curl -X GET "$BASE_URL/documents?validation_required=true&min_confidence=0.8" \
  -H "X-API-Key: $API_KEY"
```

### Approve/Correct Document
Submit corrected Markdown/JSON and approve.
```bash
curl -X POST "$BASE_URL/documents/{document_id}/validate" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "approved": true,
    "corrected_data": {
      "vendor_name": "PT Corrected Name",
      "total_amount": 150000
    },
    "comment": "Fixed vendor name typo"
  }'
```

### Reject Document
```bash
curl -X POST "$BASE_URL/documents/{document_id}/validate" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "approved": false,
    "comment": "Illegible handwriting, need original"
  }'
```

---

## 6. Reconciliation (GL Matching)

### Upload GL Data (Excel/CSV)
```bash
curl -X POST "$BASE_URL/projects/{project_id}/gl/upload" \
  -H "X-API-Key: $API_KEY" \
  -F "file=@/path/to/gl_export.xlsx" \
  -F "source_type": "sap" 
```
*Options:* `source_type`: `sap`, `oracle`, `generic`.

### Run Reconciliation Engine
Matches slips to GL entries using AI + Vector search.
```bash
curl -X POST "$BASE_URL/projects/{project_id}/reconcile" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "tolerance": 0.05,
    "date_window_days": 5,
    "use_ai_analysis": true
  }'
```

### Get Reconciliation Report
```bash
curl -X GET "$BASE_URL/projects/{project_id}/reconciliation/report" \
  -H "X-API-Key: $API_KEY"
```
*Response:* Summary of MATCHED, MISSING, MISMATCH, DUPLICATE counts.

### Get Specific Discrepancies
```bash
curl -X GET "$BASE_URL/projects/{project_id}/reconciliation?status=MISMATCH" \
  -H "X-API-Key: $API_KEY"
```

---

## 7. Tax Calculation & Reporting

### Calculate Taxes
Runs tax engine on validated, reconciled docs.
```bash
curl -X POST "$BASE_URL/projects/{project_id}/tax/calculate" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "tax_types": ["PPN", "PPh_23"],
    "jurisdiction": "ID"
  }'
```

### Export Tax Report (Excel)
```bash
curl -X GET "$BASE_URL/projects/{project_id}/tax/export?format=xlsx" \
  -H "X-API-Key: $API_KEY" \
  --output tax_report.xlsx
```

### Export SPT Compatible Format
```bash
curl -X GET "$BASE_URL/projects/{project_id}/tax/export?format=spt_csv" \
  -H "X-API-Key: $API_KEY" \
  --output spt_upload.csv
```

---

## 8. RAG & LLM Wiki (Advanced)

### Add Entry to LLM Wiki
Manually teach the system a rule.
```bash
curl -X POST "$BASE_URL/wiki/entries" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "text": "Vendor PT X always rounds tax down to nearest 1000 IDR",
    "metadata": {
      "vendor_pattern": "PT X",
      "rule_type": "rounding"
    }
  }'
```

### Query Wiki (Semantic Search)
Test what context the AI will see.
```bash
curl -X POST "$BASE_URL/wiki/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "query": "How does PT X handle tax?",
    "top_k": 3
  }'
```

---

## 9. Audit & Blockchain

### Verify Document Integrity
Checks the blockchain hash chain for tampering.
```bash
curl -X POST "$BASE_URL/audit/verify" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "document_id": "{uuid}"
  }'
```
*Response:* `{ "valid": true, "chain_integrity": "intact", "hash": "..." }`

### Get Audit Trail
```bash
curl -X GET "$BASE_URL/documents/{document_id}/audit-log" \
  -H "X-API-Key: $API_KEY"
```

---

## 10. Mobile & ERP Integration

### Mobile Upload (Compressed)
Optimized for mobile networks.
```bash
curl -X POST "$BASE_URL/mobile/upload" \
  -H "X-API-Key: $API_KEY" \
  -F "image=@photo.jpg" \
  -F "project_id={uuid}" \
  -F "gps_lat=-6.2088" \
  -F "gps_lon=106.8456"
```

### SAP IDOC Parsing
Directly paste SAP IDOC text for parsing.
```bash
curl -X POST "$BASE_URL/integrations/sap/parse" \
  -H "Content-Type: text/plain" \
  -H "X-API-Key: $API_KEY" \
  --data-binary @idoc_file.txt
```
