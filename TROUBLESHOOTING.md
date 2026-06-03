# Troubleshooting Guide

## Common Issues

### OCR Failing on Documents

**Symptoms**: Low confidence scores, missing fields

**Solutions**:
1. Check image preprocessing
   ```python
   # Ensure OpenCV is working
   import cv2
   print(cv2.__version__)
   ```
2. Try different AI model
   - Switch from qwen2-vl to Claude for difficult documents
3. Improve scan quality
   - Minimum 300 DPI recommended
   - Ensure good lighting

### Database Connection Errors

**SQLite**:
```bash
# Check file permissions
ls -la slip_ocr.db
chmod 644 slip_ocr.db
```

**PostgreSQL**:
```bash
# Test connection
psql -h localhost -U user -d slip_ocr

# Check pgvector extension
psql -c "SELECT * FROM pg_extension WHERE extname='vector';"
```

### Ollama Not Responding

```bash
# Check Ollama status
ollama list

# Pull required models
ollama pull qwen2-vl:7b
ollama pull qwen2.5:7b

# Restart Ollama service
sudo systemctl restart ollama
```

### Progress Bar Stuck

**Cause**: Background task crashed

**Solution**:
1. Check logs:
   ```bash
   tail -f logs/app.log
   ```
2. Restart processing:
   ```bash
   curl -X POST http://localhost:8000/api/projects/1/process
   ```

### Reconciliation Showing All Mismatches

**Check**:
1. Date format consistency
2. Currency conversion
3. Vendor name variations

**Fix**:
```python
# Adjust matching tolerance
MATCH_TOLERANCE = 0.05  # 5%
DATE_WINDOW = 7  # days
```

### Export Files Empty

**Verify**:
1. Documents are validated
2. Reconciliation completed
3. Tax records exist

```sql
SELECT COUNT(*) FROM tax_records WHERE project_id = 1;
```

## Performance Issues

### Slow OCR Processing

**Optimizations**:
1. Use batch processing
2. Increase worker threads
3. Consider Claude API for speed

### Database Queries Slow

**Solutions**:
1. Add indexes:
   ```sql
   CREATE INDEX idx_slips_date ON slips(date);
   CREATE INDEX idx_gl_vendor ON gl_entries(vendor_name);
   ```
2. Use JSONB GIN indexes
3. Analyze query plans

## Getting Help

1. Check documentation in `/docs`
2. Review API logs
3. Search GitHub Issues
4. Contact support
