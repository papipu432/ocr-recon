# Operations Runbook

## Daily Operations

### Morning Checks

```bash
# 1. Check system health
curl http://localhost:8000/health

# 2. Check database connectivity
psql slip_ocr -c "SELECT COUNT(*) FROM projects;"

# 3. Check pending validations
psql slip_ocr -c "SELECT COUNT(*) FROM documents WHERE needs_human_validation=true;"

# 4. Check disk space
df -h /data

# 5. Review overnight processing logs
tail -n 100 /var/log/slip-ocr/app.log | grep -i error
```

### Processing Queue Management

```bash
# Check stuck jobs
psql slip_ocr -c "SELECT * FROM processing_logs WHERE completed_at IS NULL AND started_at < NOW() - INTERVAL '1 hour';"

# Restart failed processing
curl -X POST http://localhost:8000/api/projects/{id}/process
```

## Weekly Operations

### Monday: Review Reconciliation

1. Generate weekly reconciliation report
2. Review all mismatches > 5%
3. Escalate unresolved discrepancies

### Wednesday: Validation Backlog

1. Check validation queue size
2. Allocate resources if backlog > 100 documents
3. Review average validation time

### Friday: Backup Verification

```bash
# Verify backups exist
ls -lh /backups/slip-ocr-week-*.sql

# Test restore (monthly)
pg_restore --list /backups/latest.sql
```

## Monthly Operations

### Month-End Close

1. **Week Before**:
   - Notify users of upcoming close
   - Clear validation backlog
   
2. **Day 1**:
   - Generate tax reports for all completed projects
   - Export SPT data
   - Archive processed projects

3. **Day 2-3**:
   - Reconcile any remaining items
   - Generate management reports

### Performance Review

```sql
-- Processing volume
SELECT DATE_TRUNC('week', created_at) as week, COUNT(*) 
FROM slips 
GROUP BY 1 
ORDER BY 1 DESC 
LIMIT 8;

-- Average processing time
SELECT AVG(EXTRACT(EPOCH FROM (updated_at - created_at))) as avg_seconds
FROM documents
WHERE processing_status = 'completed';

-- Validation rate
SELECT 
  COUNT(*) FILTER (WHERE human_validated = true) * 100.0 / COUNT(*) as validation_rate
FROM documents;
```

## Quarterly Operations

### System Updates

1. Review changelog for updates
2. Test in staging environment
3. Schedule maintenance window
4. Apply updates
5. Verify functionality

### Capacity Planning

1. Review storage growth
2. Project next quarter needs
3. Plan infrastructure upgrades

## Incident Response

### OCR Service Down

**Symptoms**: Processing stuck, errors in logs

**Actions**:
1. Check Claude API status: https://status.anthropic.com
2. If Claude down, switch to Ollama:
   ```bash
   # Update .env
   AI_BACKEND=ollama
   
   # Restart service
   systemctl restart slip-ocr
   ```
3. Notify users of slower processing

### Database Issues

**Symptoms**: Slow queries, connection errors

**Actions**:
1. Check connections:
   ```sql
   SELECT count(*) FROM pg_stat_activity;
   ```
2. Kill long-running queries:
   ```sql
   SELECT pg_terminate_backend(pid) 
   FROM pg_stat_activity 
   WHERE state = 'active' AND query_start < NOW() - INTERVAL '30 minutes';
   ```
3. Restart database if needed

### Disk Space Critical

**Actions**:
1. Identify large files:
   ```bash
   du -sh /data/* | sort -hr | head -20
   ```
2. Clean old logs:
   ```bash
   find /var/log/slip-ocr -name "*.log" -mtime +30 -delete
   ```
3. Archive old projects:
   ```bash
   tar -czf archive_2023.tar.gz /data/projects/2023-*
   rm -rf /data/projects/2023-*
   ```

## Monitoring Alerts

| Alert | Threshold | Action |
|-------|-----------|--------|
| CPU Usage | > 80% | Scale up or optimize |
| Memory | > 90% | Check for leaks |
| Disk Space | > 85% | Clean archives |
| Queue Size | > 500 | Add workers |
| Error Rate | > 5% | Investigate logs |
| Response Time | > 5s | Check database |

## Contact List

| Role | Name | Contact |
|------|------|---------|
| On-call Engineer | TBD | oncall@example.com |
| Database Admin | TBD | dba@example.com |
| Security Team | TBD | security@example.com |
| Management | TBD | management@example.com |

## Runbook Testing

Test this runbook quarterly:
1. Simulate OCR failure
2. Practice database recovery
3. Verify backup restoration
4. Update contact information
