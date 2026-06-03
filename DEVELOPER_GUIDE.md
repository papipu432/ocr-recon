# Developer Guide

## Development Setup

### Prerequisites

```bash
# Python 3.11+
python --version

# PostgreSQL (optional for dev, can use SQLite)
postgres --version

# Ollama (optional for local AI)
ollama --version
```

### Installation

```bash
# Clone and setup
git clone <repo-url>
cd slip-ocr-system
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy environment
cp .env.example .env

# Edit .env with your settings
nano .env
```

### Database Setup

```bash
# SQLite (default for dev)
# No setup needed, creates automatically

# PostgreSQL
createdb slip_ocr
psql slip_ocr -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Run migrations
alembic upgrade head
```

### Running Locally

```bash
# Development server with auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# With debug logging
LOG_LEVEL=debug uvicorn app.main:app --reload
```

### Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_projects.py

# With coverage
pytest --cov=app --cov-report=html
```

## Code Structure

### Models

```python
# app/models/project.py
class Project(Base):
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.DRAFT)
    # ... see DATA_DICTIONARY.md for full schema
```

### Services

```python
# app/services/project_service.py
async def create_project(db: AsyncSession, project: ProjectCreate) -> Project:
    # Business logic here
    pass

async def process_documents(project_id: int, ai_backend: str) -> dict:
    # Orchestrates OCR pipeline
    pass
```

### Routers

```python
# app/routers/projects.py
@router.post("/")
async def create_project(project: ProjectCreate, db: AsyncSession = Depends(get_db)):
    return await project_service.create_project(db, project)
```

## Adding New Features

### 1. Create Model

```python
# app/models/new_feature.py
class NewFeature(Base):
    __tablename__ = "new_features"
    id = Column(Integer, primary_key=True)
    # ... fields
```

### 2. Create Schema

```python
# app/schemas/new_feature.py
class NewFeatureBase(BaseModel):
    name: str
    
class NewFeatureCreate(NewFeatureBase):
    pass
```

### 3. Create Service

```python
# app/services/new_feature_service.py
async def get_new_feature(db: AsyncSession, id: int) -> NewFeature:
    result = await db.execute(select(NewFeature).where(NewFeature.id == id))
    return result.scalar_one_or_none()
```

### 4. Create Router

```python
# app/routers/new_feature.py
@router.get("/{id}")
async def read_new_feature(id: int, db: AsyncSession = Depends(get_db)):
    return await new_feature_service.get_new_feature(db, id)
```

### 5. Register Router

```python
# app/main.py
from app.routers import new_feature
app.include_router(new_feature.router, prefix="/api/new-feature", tags=["New Feature"])
```

## AI Integration

### Adding New Model

```python
# app/services/ollama_ocr.py
async def extract_with_new_model(image_base64: str, model: str = "new-model:7b"):
    prompt = """Your structured prompt here"""
    response = await ollama_client.generate(model=model, prompt=prompt, images=[image_base64])
    return json.loads(response)
```

## Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Add new column"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Debugging

```python
# Enable debug logging
import logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
logger.debug(f"Processing document {doc_id}")
```
