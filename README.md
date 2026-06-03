# SlipOCR AI - Intelligent Document Processing for Tax Compliance

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-blue.svg)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-blue.svg)](https://www.docker.com/)

**SlipOCR AI** is an enterprise-grade intelligent document processing system designed for Indonesian tax compliance. It uses AI (Claude API or local Ollama models) to OCR payment slips, travel slips, and receipts, reconciles them with GL data, and generates tax reports (PPN, PPh 21, PPh 23).

## 🚀 Quick Start

### Option 1: Docker (Recommended)

```bash
# Run the interactive setup wizard
python setup_wizard.py

# Or manually:
cp .env.example .env
# Edit .env with your settings
docker compose up -d
```

The setup wizard will:
- ✅ Configure database credentials
- ✅ Generate secure passwords
- ✅ Set up AI provider keys (Claude/Ollama)
- ✅ Create admin user
- ✅ Initialize Docker containers
- ✅ Pull required AI models

### Option 2: Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Setup environment
cp .env.example .env
# Edit .env

# Run migrations
python -m app.core.database

# Start server
uvicorn app.main:app --reload
```

Access the application at http://localhost:8000

## 📋 Features

### Core Capabilities
- **Multi-Project Management**: Organize documents by project with timestamped folders
- **Smart Upload**: Multiple folder uploads with override options and progress tracking
- **Dual AI Backend**: 
  - Claude API for maximum accuracy
  - Local Ollama (qwen2-vl, qwen2.5) for privacy/cost efficiency
- **Advanced OCR**: Handwriting recognition with preprocessing (deskew, denoise)
- **Confidence Scoring**: Human-in-the-loop validation queue
- **Duplicate Detection**: Multi-layer deduplication (hash, perceptual, semantic)
- **Fraud Detection**: ML-powered anomaly detection (Isolation Forest, Benford's Law)
- **GL Reconciliation**: Fuzzy matching on amount + date + vendor
- **Indonesian Tax Engine**: PPN (11%), PPh 21, PPh 23 (2%) calculations
- **Audit Trail**: Blockchain-style immutable hash chains

### Technology Stack
- **Backend**: FastAPI, SQLAlchemy (async), Pydantic
- **Database**: PostgreSQL 16 + pgvector, SQLite (dev)
- **Vector Store**: ChromaDB for RAG/semantic search
- **AI/ML**: 
  - Vision: qwen2-vl (Ollama), Claude-3 (API)
  - Logic: qwen2.5 (Ollama), Claude-3 (API)
  - ML: scikit-learn (anomaly detection)
- **Image Processing**: OpenCV, Pillow
- **Frontend**: Jinja2 templates, HTMX, TailwindCSS
- **Deployment**: Docker, Docker Compose

## 📖 Documentation

| Document | Description |
|----------|-------------|
| [README.md](README.md) | Project overview and quick start |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System design, data flow, component diagrams |
| [USER_GUIDE.md](USER_GUIDE.md) | End-user instructions with screenshots |
| [API_COOKBOOK.md](API_COOKBOOK.md) | REST API examples with curl commands |
| [DATA_DICTIONARY.md](DATA_DICTIONARY.md) | Database schema reference |
| [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) | Development setup and contribution guide |
| [HOWTO.md](HOWTO.md) | Task-specific guides |
| [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) | Production operations procedures |
| [SECURITY.md](SECURITY.md) | Security policies and compliance |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Common issues and solutions |
| [MIGRATION.md](MIGRATION.md) | Database migration guides |
| [CHANGELOG.md](CHANGELOG.md) | Version history |
| [WIKI.md](WIKI.md) | Glossary, best practices, FAQ |
| [INDEX.md](INDEX.md) | Documentation index |
| [OLLAMA_GUIDE.md](OLLAMA_GUIDE.md) | Local AI model setup guide |
| [ADVANCED_FEATURES.md](ADVANCED_FEATURES.md) | Advanced feature documentation |

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Upload    │────▶│   Preprocess │────▶│    OCR/AI   │
│   Manager   │     │  (OpenCV)    │     │ (Claude/    │
└─────────────┘     └──────────────┘     │  Ollama)    │
                                          └──────┬──────┘
                                                 ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│Tax Reports  │◀────│ Reconciliation│◀────│  Validation │
│(PPN/PPh)    │     │  (Fuzzy Match)│     │  (Human-in- │
└─────────────┘     └──────────────┘     │   the-Loop) │
                                          └──────┬──────┘
                                                 ▼
                                          ┌─────────────┐
                                          │  PostgreSQL │
                                          │  + pgvector │
                                          │  ChromaDB   │
                                          └─────────────┘
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://...` |
| `SECRET_KEY` | Application secret key | (auto-generated) |
| `ANTHROPIC_API_KEY` | Claude API key | (optional) |
| `OLLAMA_BASE_URL` | Ollama API endpoint | `http://localhost:11434` |
| `CHROMA_HOST` | ChromaDB host | `http://localhost:8000` |
| `ADMIN_EMAIL` | Admin user email | `admin@local.dev` |
| `ADMIN_PASSWORD` | Admin password | (auto-generated) |

### AI Model Configuration

The system supports dual AI backends:

**Claude API (High Accuracy)**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

**Ollama (Local/Private)**
```bash
ollama pull qwen2-vl:7b
ollama pull qwen2.5:7b
```

Switch between backends in the UI or via API parameters.

## 📊 Workflow

1. **Create Project**: Organize work by project with timestamps
2. **Upload Documents**: Drag-and-drop PDFs/images into named folders
3. **Process with AI**: OCR extraction with confidence scoring
4. **Validate**: Review low-confidence extractions in side-by-side viewer
5. **Import GL**: Upload Excel/CSV from ERP systems
6. **Reconcile**: Auto-match slips to GL entries with fuzzy logic
7. **Generate Reports**: Export tax reports (Excel, CSV, SPT format)

## 🔒 Security

- Password hashing with bcrypt
- JWT token authentication
- Role-based access control (RBAC)
- Encrypted database connections
- Audit logging with hash chains
- File permission hardening (600 for .env)

See [SECURITY.md](SECURITY.md) for details.

## 🧪 Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=app --cov-report=html

# Integration tests
pytest tests/integration
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

See [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md) for detailed guidelines.

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Anthropic for Claude API
- Ollama team for local LLM runtime
- Qwen team for qwen2-vl and qwen2.5 models
- FastAPI community
- PostgreSQL pgvector extension

## 📞 Support

- Documentation: See all .md files in this repository
- Issues: GitHub Issues
- Email: support@slipocr.ai (example)

---

**Built with ❤️ for Indonesian tax compliance**
