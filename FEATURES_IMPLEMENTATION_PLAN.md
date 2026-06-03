# Advanced Features Implementation Plan

## 1. Self-Healing Data Pipeline (Active Learning)
**Goal**: System learns from human corrections to improve OCR/Prompt accuracy over time.

### Implementation Details:
- **Correction Logging**: Every time a user edits an extracted field in the UI, log:
  - `original_ai_value`
  - `human_corrected_value`
  - `document_image_hash`
  - `prompt_version`
- **Feedback Dataset**: Store these pairs in a `training_feedback` table.
- **Prompt Evolution**: 
  - Weekly job analyzes frequent corrections.
  - Automatically appends "Few-Shot" examples to the system prompt: 
    *"Note: For 'Hotel Nikko', users often correct 'Nikko' to 'Hotel Nikko Jakarta'. Remember this pattern."*
- **Fine-Tuning Trigger**: When 50+ corrections for a specific vendor/format are collected, flag for LoRA fine-tuning of the local Qwen model.

### Code Structure:
```python
# app/services/active_learning.py
class ActiveLearningEngine:
    def log_correction(self, doc_id, field, ai_val, human_val):
        # Save to DB
        pass
    
    def generate_few_shot_examples(self, vendor_name):
        # Retrieve top 3 corrections for this vendor
        # Format into prompt string
        pass
```

## 2. Graph-Based Fraud Detection (Neo4j)
**Goal**: Detect complex fraud rings, split invoices, and shell vendors.

### Implementation Details:
- **Graph Schema**:
  - Nodes: `Vendor`, `Employee`, `BankAccount`, `TaxID`, `IPAddress`
  - Relationships: `(:Employee)-[:SUBMITTED]->(:Slip)`, `(:Slip)-[:PAID_TO]->(:BankAccount)`
- **Detection Queries (Cypher)**:
  - **Round Tripping**: Find cycles where money returns to the same entity.
  - **Split Invoices**: Find multiple slips from same vendor, same day, sum > approval limit.
  - **Shared Identities**: Multiple vendors sharing the same bank account or tax ID.
- **Integration**: 
  - Use `neo4j` Python driver.
  - Run graph analysis after every batch import.
  - Flag suspicious clusters in the Dashboard.

### Code Structure:
```python
# app/services/graph_fraud.py
class FraudGraphEngine:
    def detect_split_invoices(self, employee_id, limit_amount):
        query = """
        MATCH (e:Employee {id: $eid})-[:SUBMITTED]->(s:Slip)
        WHERE s.amount < $limit
        WITH e, count(s) as cnt, sum(s.amount) as total
        WHERE total > $limit AND cnt > 1
        RETURN s, total
        """
        return self.session.run(query, eid=employee_id, limit=limit_amount)
```

## 3. Voice-First Financial Analyst (RAG + TTS)
**Goal**: Allow auditors to ask questions via voice: "Show me all unapproved travel slips over 5 million IDR."

### Implementation Details:
- **Stack**: 
  - **STT**: Whisper (local via Ollama or API) for Speech-to-Text.
  - **NLU**: LLM (Qwen2.5) to convert natural language to SQL/Cypher.
  - **TTS**: Piper or Edge-TTS for Text-to-Speech response.
- **Workflow**:
  1. User uploads voice note or speaks into UI.
  2. Whisper transcribes to text.
  3. LLM converts text to parameterized SQL query (Read-Only).
  4. Execute query, format results.
  5. LLM summarizes results naturally.
  6. TTS reads summary back to user.
- **Security**: Strict read-only DB role for voice queries. No DELETE/UPDATE allowed.

### Code Structure:
```python
# app/services/voice_analyst.py
class VoiceAnalyst:
    def process_voice_query(self, audio_file):
        text = self.whisper.transcribe(audio_file)
        sql = self.llm.generate_sql(text, schema_context)
        if not self.is_safe_query(sql): raise SecurityError
        results = db.execute(sql)
        summary = self.llm.summarize(results)
        audio_response = self.tts.speak(summary)
        return audio_response
```

## 4. Real-Time "Shadow Ledger" Streaming
**Goal**: Dashboard updates instantly without refreshing.

### Implementation Details:
- **Tech**: Redis Pub/Sub + FastAPI WebSockets.
- **Flow**:
  1. Document Processor finishes OCR -> Publishes `doc_processed` event to Redis.
  2. Reconciliation Engine finishes match -> Publishes `recon_update` event.
  3. Frontend subscribes to WebSocket `ws://.../ws/dashboard`.
  4. Server pushes JSON updates to connected clients immediately.
- **Benefit**: Users see progress bars move and stats update in real-time.

### Code Structure:
```python
# app/main.py
@app.websocket("/ws/dashboard")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle commands
    except:
        manager.disconnect(websocket)

# app/services/stream_publisher.py
redis_client.publish("dashboard_updates", json.dumps({"type": "new_slip", "data": ...}))
```

## 5. Privacy-Preserving Synthetic Data Generator
**Goal**: Create realistic fake slips for testing/training without exposing real financial data.

### Implementation Details:
- **Method**: 
  - Use `Faker` library for text (Vendor names, addresses).
  - Use `Stable Diffusion` or `GANs` (via Ollama/Local) to generate realistic slip backgrounds.
  - Overlay generated text on images using OpenCV.
- **Statistical Fidelity**: Ensure distribution of amounts, dates, and tax rates matches real data (e.g., Benford's Law compliance).
- **Usage**: Share these datasets with external AI trainers or use for stress-testing the reconciliation engine.

### Code Structure:
```python
# app/services/synthetic_data.py
class SyntheticSlipGenerator:
    def generate_batch(self, count, locale='id_ID'):
        fake = Faker(locale)
        for _ in range(count):
            amount = fake.random_number(digits=6)
            vendor = fake.company()
            image = self.render_slip_template(vendor, amount)
            yield image
```

## 6. Automated "Tax Defense" Dossier Generation
**Goal**: One-click generation of audit-ready PDF reports.

### Implementation Details:
- **Library**: `ReportLab` or `WeasyPrint` (HTML->PDF).
- **Content Per Slip**:
  - Original Slip Image (thumbnail + full page link).
  - Extracted MD Data (formatted table).
  - GL Entry Match (Screenshot/Row).
  - Approval Chain Log (Who approved, when, IP).
  - Blockchain Hash Verification (Proof of immutability).
- **Aggregation**: Group by Tax Type (PPN, PPh 23) or Month.
- **Output**: Single PDF with bookmarks and digital signature.

### Code Structure:
```python
# app/services/report_generator.py
class TaxDossierGenerator:
    def generate_audit_pdf(self, project_id):
        doc = SimpleDocTemplate("audit_dossier.pdf")
        story = []
        slips = db.get_slips(project_id)
        for slip in slips:
            story.append(self.create_slip_section(slip))
        doc.build(story)
```

## 7. Multilingual Core Enhancements
**Goal**: Seamless handling of global slips.

### Implementation Details:
- **OCR Engine**: Integrate `PaddleOCR` with `lang` parameter auto-detection.
- **Translation**: 
  - Detect language of extracted text.
  - If not ID/EN, call local NLLB model to translate "Description" and "Vendor" for the GL matcher.
  - Store both `original_text` and `translated_text` in JSONB.
- **Currency**: 
  - Regex detect symbols (¥, €, £, ₩).
  - Fetch real-time exchange rates (via API or cached daily).
  - Store `amount_local`, `currency_code`, `amount_idr_equivalent`.
- **Date Parsing**: Use `dateparser` library which supports 30+ locales automatically.

### Code Structure:
```python
# app/services/multilingual_ocr.py
class MultiLangProcessor:
    def extract_and_translate(self, image):
        # PaddleOCR auto-detects lang
        result = paddle_ocr.ocr(image) 
        text = result.text
        
        # Translate if needed
        if detect_lang(text) not in ['id', 'en']:
            translation = nllb_model.translate(text, tgt_lang="ind")
        else:
            translation = text
            
        # Parse Amount/Currency
        amount, currency = parse_currency(text)
        
        return {
            "original": text,
            "translated": translation,
            "amount_local": amount,
            "currency": currency,
            "amount_idr": convert_to_idr(amount, currency)
        }
```

## Next Steps
1. Update `requirements.txt` with new dependencies (`neo4j`, `redis`, `paddleocr`, `dateparser`, `reportlab`).
2. Add `docker-compose` services for Redis and Neo4j.
3. Implement the Python service classes outlined above.
4. Update Database Models to support graph nodes, translation fields, and streaming logs.
5. Build Frontend components for Voice Input and Real-time Dashboard.

Shall I proceed with generating the specific code files for these updates?
