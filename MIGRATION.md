# Migration Guide

## SQLite to PostgreSQL

### Prerequisites

```bash
pip install psycopg2-binary asyncpg
createdb slip_ocr
```

### Step 1: Export SQLite Data

```python
import sqlite3
import json

sqlite_conn = sqlite3.connect('slip_ocr.db')
cursor = sqlite_conn.cursor()

# Export each table
for table in ['projects', 'documents', 'slips', 'gl_entries']:
    cursor.execute(f"SELECT * FROM {table}")
    rows = cursor.fetchall()
    
    with open(f'{table}.json', 'w') as f:
        json.dump(rows, f)
```

### Step 2: Create PostgreSQL Schema

```bash
alembic upgrade head
psql slip_ocr -c "CREATE EXTENSION vector;"
```

### Step 3: Convert JSONB Columns

```sql
-- Slip extracted_data
ALTER TABLE slips ALTER COLUMN extracted_data TYPE jsonb 
USING extracted_data::jsonb;

-- GL raw_data
ALTER TABLE gl_entries ALTER COLUMN raw_data TYPE jsonb 
USING raw_data::jsonb;

-- Reconciliation ai_analysis
ALTER TABLE reconciliations ALTER COLUMN ai_analysis TYPE jsonb 
USING ai_analysis::jsonb;
```

### Step 4: Enable Vector Support

```sql
ALTER TABLE slips ALTER COLUMN embedding TYPE vector(768);
CREATE INDEX ON slips USING ivfflat (embedding vector_cosine_ops);
```

### Step 5: Create Indexes

```sql
CREATE INDEX idx_slips_extracted_data ON slips USING GIN (extracted_data);
CREATE INDEX idx_gl_raw_data ON gl_entries USING GIN (raw_data);
```

### Step 6: Update Configuration

```bash
# .env
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/slip_ocr
USE_PGVECTOR=true
```

### Step 7: Verify Migration

```bash
# Run tests
pytest

# Check counts match
psql slip_ocr -c "SELECT COUNT(*) FROM slips;"
```

## Version Upgrades

### 0.1.x to 0.2.x

```bash
# Backup first
alembic revision --autogenerate -m "Upgrade to 0.2"
alembic upgrade head
```

## Rollback Procedure

```bash
# Stop application
# Restore database backup
# Restore file backup
# Downgrade migrations
alembic downgrade -1
```
