# How-To Guides

## How to Add a New Project

1. Dashboard → Create Project
2. Enter name and description
3. Save and note project ID

## How to Upload Multiple Folders

1. Go to Upload Management
2. Select project
3. Create folder "January" → Upload files
4. Create folder "February" → Upload files
5. Each folder tracked separately

## How to Override Old Uploads

1. In upload form, check "Override old uploads"
2. Files with same names replaced
3. Old files archived (if configured)

## How to Validate Documents in Bulk

1. Go to Validation page
2. Filter by confidence < 0.8
3. Review each document
4. Use keyboard shortcuts:
   - `A` = Approve
   - `R` = Reject
   - `E` = Edit MD

## How to Import GL from SAP

1. Export GL to Excel from SAP
2. Ensure columns: Date, Vendor, Amount, Account
3. Upload via GL Upload page
4. Map columns if needed

## How to Fix Mismatched Reconciliation

1. View discrepancy details
2. Check AI analysis reason
3. Options:
   - Manual match (select correct GL entry)
   - Mark as missing
   - Add note and skip

## How to Generate SPT Report

1. Complete reconciliation
2. Go to Tax Reports
3. Select "SPT Format"
4. Choose period (monthly/annual)
5. Download CSV for e-Filing

## How to Search Documents

```sql
-- By vendor
SELECT * FROM slips 
WHERE extracted_data->>'vendor' ILIKE '%PT Maju%';

-- By amount range
SELECT * FROM slips 
WHERE (extracted_data->>'amount')::float BETWEEN 1000000 AND 5000000;

-- By date
SELECT * FROM slips 
WHERE date BETWEEN '2024-01-01' AND '2024-01-31';
```

## How to Backup Data

```bash
# SQLite backup
cp slip_ocr.db slip_ocr_backup_$(date +%Y%m%d).db

# PostgreSQL backup
pg_dump slip_ocr > backup_$(date +%Y%m%d).sql

# Backup files
tar -czf uploads_backup.tar.gz data/projects/
```

## How to Restore from Backup

```bash
# Stop application
# Restore database
psql slip_ocr < backup_20240115.sql

# Restore files
tar -xzf uploads_backup.tar.gz -C /data/

# Start application
```
