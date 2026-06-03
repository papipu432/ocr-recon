"""
Main FastAPI Application for Slip OCR System
"""
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os

from app.core.database import engine, Base, get_db
from app.models.database import Slip, GLEntry, Reconciliation, TaxRecord, AuditLog
from app.models.project import Project, UploadFolder, Document, ProcessingStatus, GLUpload, ProcessingLog, UploadLog, ValidationLog, TaxReport

# Import routers
from app.routers.slips import router as slips_router
from app.routers.reconciliation import router as reconciliation_router
from app.routers.tax import router as tax_router
from app.routers.projects import router as projects_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create database tables
    Base.metadata.create_all(bind=engine)
    
    # Create necessary directories
    os.makedirs("uploads/projects", exist_ok=True)
    os.makedirs("storage/md_files", exist_ok=True)
    os.makedirs("reports", exist_ok=True)
    
    yield
    
    # Shutdown (if needed)
    pass


app = FastAPI(
    title="Slip OCR System",
    description="OCR processing for payment slips, travel slips with AI validation and tax calculation",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Templates
templates = Jinja2Templates(directory="app/templates")

# Include API routers
app.include_router(slips_router, prefix="/api")
app.include_router(reconciliation_router, prefix="/api")
app.include_router(tax_router, prefix="/api")
app.include_router(projects_router, prefix="/api")


# Web UI Routes
@app.get("/")
async def dashboard(request: Request):
    """Main dashboard"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/projects/create")
async def create_project_page(request: Request):
    """Create project page"""
    return templates.TemplateResponse("create_project.html", {"request": request})


@app.get("/projects/upload")
async def upload_management_page(request: Request):
    """Upload management page"""
    return templates.TemplateResponse("upload_management.html", {"request": request})


@app.get("/projects/process")
async def process_documents_page(request: Request):
    """Process documents page"""
    return templates.TemplateResponse("process_documents.html", {"request": request})


@app.get("/validation")
async def validation_queue_page(request: Request):
    """Validation queue page with side-by-side viewer"""
    return templates.TemplateResponse("validation.html", {"request": request})


@app.get("/reconciliation")
async def reconciliation_page(request: Request):
    """Reconciliation page"""
    return templates.TemplateResponse("reconciliation.html", {"request": request})


@app.get("/tax-reports")
async def tax_reports_page(request: Request):
    """Tax reports page"""
    return templates.TemplateResponse("tax_reports.html", {"request": request})


@app.get("/projects/{project_id}")
async def project_detail_page(request: Request, project_id: int):
    """Project detail page"""
    return templates.TemplateResponse("project_detail.html", {"request": request, "project_id": project_id})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
