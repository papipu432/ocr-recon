# Ollama Integration Guide - Local AI for Slip OCR

## Overview

This application supports **dual AI backends**:
1. **Claude API** (Frontier model) - Best accuracy, requires internet & API key
2. **Ollama** (Local models) - Free, private, offline-capable

For production with sensitive financial data, **Ollama is recommended** for privacy and cost savings.

## Why Ollama?

### Advantages
- ✅ **Free** - No per-document costs
- ✅ **Private** - All processing stays on your machine
- ✅ **Offline** - No internet required after model download
- ✅ **Unlimited** - Process thousands of documents without usage limits
- ✅ **Customizable** - Fine-tune models for your specific slip formats

### Trade-offs
- ⚠️ **Hardware** - Requires GPU (recommended) or powerful CPU
- ⚠️ **Accuracy** - Slightly lower on very difficult handwriting (~90% vs ~95%)
- ⚠️ **Speed** - Slower than API calls (depends on hardware)

## Recommended Models

### For Vision Extraction (Slip → JSON)
```bash
ollama pull qwen2-vl:7b
```
- **Qwen2-VL** (7B parameters) - Excellent for document understanding
- Handles both printed and handwritten text
- Supports multilingual (Indonesian, English, Chinese)
- Alternative: `llama3.2-vision` (11B) if you have more VRAM

### For Logic & Reconciliation
```bash
ollama pull qwen2.5:7b
```
- **Qwen2.5** (7B parameters) - Strong reasoning capabilities
- Perfect for matching slips to GL entries
- Explains discrepancies clearly
- Alternative: `mistral-nemo` or `phi3` for faster inference

## Installation

### Step 1: Install Ollama

**Linux:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

**macOS:**
```bash
brew install ollama
```

**Windows:**
Download from https://ollama.ai/download

### Step 2: Pull Models

```bash
# Start Ollama server (usually auto-starts)
ollama serve

# In another terminal, pull models
ollama pull qwen2-vl:7b    # ~4GB download
ollama pull qwen2.5:7b     # ~4GB download
```

### Step 3: Configure Application

Edit `.env`:
```bash
USE_OLLAMA=true
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_VISION_MODEL=qwen2-vl:7b
OLLAMA_LOGIC_MODEL=qwen2.5:7b
```

### Step 4: Test Connection

```bash
# Test vision model
curl http://localhost:11434/api/generate -d '{
  "model": "qwen2-vl",
  "prompt": "Hello",
  "stream": false
}'

# Should return JSON response
```

## How It Works

### Stage 1: Vision Extraction (qwen2-vl)

When a PDF is uploaded:
1. Convert PDF page → PNG image
2. Preprocess (deskew, denoise)
3. Send to qwen2-vl with structured prompt
4. Extract JSON: `{date, vendor_name, total_amount, tax_amount, ...}`

**Example Prompt:**
```
You are an expert accounting AI specialized in Indonesian tax documents.
Analyze this image of a payment/travel slip (may contain handwriting).

Extract the following fields strictly:
- date (YYYY-MM-DD)
- vendor_name (string)
- total_amount (float, remove currency symbols)
- currency (string, e.g., IDR, USD)
- tax_amount (float, if visible, else null)
- description (brief summary of items)
- slip_type (classify as: 'payment', 'travel', 'invoice', 'receipt', 'other')
- confidence_score (0.0 to 1.0 based on image clarity)

Rules:
1. Output ONLY valid JSON. No markdown, no conversational text.
2. If a field is unreadable, set it to null.
3. For amounts, assume IDR if no currency specified but context is Indonesian.
```

### Stage 2: Cataloging (Markdown + Database)

The extracted JSON is:
1. Saved to PostgreSQL/SQLite database
2. Converted to Markdown for human review
3. Stored with confidence score for validation queue

### Stage 3: Reconciliation (qwen2.5)

When reconciling slips with GL data:
1. Find candidate GL entries (amount ± tolerance, date window)
2. Send slip data + candidates to qwen2.5
3. AI analyzes and returns: `{status, matched_gl_id, discrepancy_reason, confidence}`

**Example Prompt:**
```
You are a senior auditor AI. Reconcile this slip against GL entries.

SLIP DATA: {json}
CANDIDATE GL ENTRIES: [list of json]

TASK:
1. Determine if MATCH, MISMATCH, MISSING, or DUPLICATE
2. If MATCH: identify specific GL entry ID
3. If MISMATCH: explain discrepancy
4. Provide confidence score (0-1)

Output STRICTLY as JSON:
{
    "status": "MATCH" | "MISMATCH" | "MISSING" | "DUPLICATE",
    "matched_gl_id": "id_string" or null,
    "discrepancy_reason": "string",
    "confidence_score": 0.0-1.0,
    "suggested_action": "AUTO_APPROVE" | "MANUAL_REVIEW"
}
```

## Performance Tuning

### Hardware Requirements

| Model | Min RAM | Recommended VRAM | Inference Speed |
|-------|---------|------------------|-----------------|
| qwen2-vl:7b | 8GB | 6GB GPU | ~2 sec/image |
| qwen2.5:7b | 8GB | 6GB GPU | ~1 sec/query |

### Optimization Tips

1. **Use GPU acceleration:**
   ```bash
   # Ollama auto-detects NVIDIA/AMD GPUs
   # Ensure CUDA drivers are installed
   ```

2. **Adjust context length:**
   ```bash
   # Create custom Modelfile
   echo "FROM qwen2-vl:7b" > Modelfile
   echo "PARAMETER num_ctx 4096" >> Modelfile
   ollama create qwen2-vl-custom -f Modelfile
   ```

3. **Batch processing:**
   - Process multiple pages in parallel
   - Use background tasks in FastAPI

4. **Model quantization:**
   ```bash
   # Use smaller quantized models if VRAM limited
   ollama pull qwen2-vl:7b-q4_K_M  # 4-bit quantized
   ```

## Troubleshooting

### Issue: "Connection refused"
```bash
# Check if Ollama is running
ps aux | grep ollama

# Restart service
sudo systemctl restart ollama
# or
ollama serve
```

### Issue: "Model not found"
```bash
# Verify model is downloaded
ollama list

# Re-pull if needed
ollama pull qwen2-vl:7b
```

### Issue: Slow inference
```bash
# Check GPU utilization
nvidia-smi

# If using CPU only, expect slower speeds
# Consider smaller models:
ollama pull qwen2-vl:3b
```

### Issue: Poor extraction accuracy
1. Improve image preprocessing (deskew, denoise)
2. Increase image DPI (300 → 600)
3. Try alternative model: `llama3.2-vision`
4. Fine-tune prompt for your specific slip format

## Comparison: Claude vs Ollama

| Feature | Claude API | Ollama (qwen2-vl) |
|---------|-----------|-------------------|
| Handwriting Accuracy | ~95% | ~90% |
| Printed Text Accuracy | ~99% | ~97% |
| Cost per Document | $0.01-0.05 | $0.00 |
| Latency | 2-5 sec | 1-3 sec (GPU) |
| Privacy | Cloud-based | Local |
| Rate Limits | Yes | None |
| Customization | Limited | Full control |
| Offline Support | No | Yes |

## When to Use Which

**Use Claude API when:**
- Maximum accuracy is critical
- Processing low volumes (<100 docs/month)
- No local GPU available
- Need quick setup

**Use Ollama when:**
- Processing high volumes (>1000 docs/month)
- Data privacy is required
- Have local GPU hardware
- Want to avoid recurring costs
- Need offline capability

## Advanced: Fine-Tuning for Your Slips

If you have consistent slip formats, fine-tune for better accuracy:

1. **Collect training data** (50-100 example slips with labeled fields)
2. **Create dataset** in JSONL format
3. **Fine-tune using LoRA:**
   ```bash
   # Using Unsloth or Axolotl
   python train.py --model qwen2-vl --data slips.jsonl
   ```
4. **Deploy custom model:**
   ```bash
   ollama create my-slip-model -f Modelfile
   ```

## Monitoring & Logging

All AI interactions are logged in the `audit_log` table:
- Which backend was used (Claude/Ollama)
- Confidence scores
- Processing time
- Any errors

View logs via API:
```bash
GET /api/projects/{id}/audit-logs
```

## Next Steps

1. Start with Ollama for development/testing
2. Evaluate accuracy on your specific slip types
3. If needed, switch to Claude for production
4. Or fine-tune Ollama models for your use case
5. Monitor costs vs accuracy trade-offs

---

**Need Help?**
- Ollama Docs: https://ollama.ai/docs
- Qwen2-VL Paper: https://arxiv.org/abs/2409.12191
- Community Discord: https://discord.gg/ollama
