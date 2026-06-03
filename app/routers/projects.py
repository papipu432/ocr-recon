"""
API routes for Project and Upload management
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
import os

from app.core.database import get_db
from app.models.project import ProjectStatus, ProcessingStatus
from app.schemas.project import (
    ProjectCreate, ProjectResponse, ProjectUpdate, ProjectDashboardItem,
    UploadFolderResponse, UploadFolderWithProgress, DocumentResponse, 
    DocumentValidationRequest, DocumentWithContent, GLUploadResponse,
    ProcessingProgress, DashboardSummary, UploadProgress
)
from app.services.project_service import (
    ProjectService, UploadFolderService, DocumentService, GLUploadService
)
from app.services.document_processor import DocumentProcessor

router = APIRouter(prefix="/projects", tags=["projects"])


# Project Management
@router.post("", response_model=ProjectResponse)
def create_project(project_data: ProjectCreate, db: Session = Depends(get_db)):
    """Create a new project"""
    return ProjectService.create_project(db, project_data)


@router.get("", response_model=List[ProjectResponse])
def list_projects(db: Session = Depends(get_db)):
    """List all projects"""
    return ProjectService.get_all_projects(db)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: int, db: Session = Depends(get_db)):
    """Get a specific project"""
    project = ProjectService.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(project_id: int, project_data: ProjectUpdate, db: Session = Depends(get_db)):
    """Update a project"""
    project = ProjectService.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_data = project_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    
    from datetime import datetime
    project.updated_at = datetime.utcnow()
    
    from app.core.database import SessionLocal
    db.commit()
    db.refresh(project)
    return project


@router.get("/dashboard/summary", response_model=DashboardSummary)
def get_dashboard_summary(db: Session = Depends(get_db)):
    """Get dashboard summary statistics"""
    return ProjectService.get_dashboard_summary(db)


@router.get("/dashboard/needing-action/{action_type}")
def get_projects_needing_action(action_type: str, db: Session = Depends(get_db)):
    """Get projects that need specific action (upload, processing, validation, gl_upload, reconciliation, report)"""
    projects = ProjectService.get_projects_needing_action(db, action_type)
    return [
        {
            "id": p.id,
            "name": p.name,
            "status": p.status.value,
            "total_folders": p.total_folders,
            "total_documents": p.total_documents,
            "processed_documents": p.processed_documents,
            "progress_percentage": p.get_progress_percentage(),
            "created_at": p.created_at
        }
        for p in projects
    ]


# Upload Folder Management
@router.post("/{project_id}/folders", response_model=UploadFolderResponse)
def create_upload_folder(
    project_id: int,
    folder_name: str = Form(...),
    override_old: bool = Form(False),
    db: Session = Depends(get_db)
):
    """Create a new upload folder for a project"""
    project = ProjectService.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    folder, storage_path = UploadFolderService.create_upload_folder(
        db, project_id, folder_name, override_old
    )
    
    # Update project status
    ProjectService.update_project_status(db, project_id, ProjectStatus.UPLOADING)
    
    return folder


@router.post("/{project_id}/folders/{folder_id}/upload")
async def upload_files_to_folder(
    project_id: int,
    folder_id: int,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db)
):
    """Upload multiple files to an upload folder"""
    folder = db.query(lambda: None).filter(lambda x: x.id == folder_id).first()
    from app.models.project import UploadFolder
    folder = db.query(UploadFolder).filter(UploadFolder.id == folder_id).first()
    
    if not folder or folder.project_id != project_id:
        raise HTTPException(status_code=404, detail="Upload folder not found")
    
    uploaded_docs = []
    for file in files:
        doc = UploadFolderService.save_uploaded_file(db, folder_id, file.file, file.filename)
        uploaded_docs.append(doc)
    
    # Mark upload as completed
    UploadFolderService.complete_upload(db, folder_id)
    
    # Update project stats
    ProjectService.update_project_stats(db, project_id)
    
    # Update project status to UPLOADED if ready for processing
    ProjectService.update_project_status(db, project_id, ProjectStatus.UPLOADED)
    
    return {
        "message": f"Uploaded {len(uploaded_docs)} files",
        "documents": [
            {
                "id": doc.id,
                "filename": doc.filename,
                "original_filename": doc.original_filename
            }
            for doc in uploaded_docs
        ]
    }


@router.get("/{project_id}/folders/{folder_id}/progress", response_model=UploadProgress)
def get_upload_progress(project_id: int, folder_id: int, db: Session = Depends(get_db)):
    """Get upload progress for a folder"""
    progress = UploadFolderService.get_upload_progress(db, folder_id)
    if not progress:
        raise HTTPException(status_code=404, detail="Upload folder not found")
    return progress


# Document Management
@router.get("/{project_id}/documents/validation")
def get_documents_for_validation(project_id: int, db: Session = Depends(get_db)):
    """Get documents that need human validation for a project"""
    docs = DocumentService.get_documents_for_validation(db, project_id)
    return [
        {
            "id": doc.id,
            "filename": doc.filename,
            "original_filename": doc.original_filename,
            "ocr_confidence": doc.ocr_confidence,
            "ai_validation_confidence": doc.ai_validation_confidence,
            "needs_human_validation": doc.needs_human_validation,
            "created_at": doc.created_at
        }
        for doc in docs
    ]


@router.get("/documents/{document_id}/view", response_model=DocumentWithContent)
def get_document_for_viewing(document_id: int, db: Session = Depends(get_db)):
    """Get document with PDF and MD content for side-by-side viewing"""
    result = DocumentService.get_document_with_content(db, document_id)
    if not result:
        raise HTTPException(status_code=404, detail="Document not found")
    
    doc = result["document"]
    return {
        "id": doc.id,
        "upload_folder_id": doc.upload_folder_id,
        "filename": doc.filename,
        "original_filename": doc.original_filename,
        "file_path": doc.file_path,
        "md_file_path": doc.md_file_path,
        "file_type": doc.file_type,
        "file_size": doc.file_size,
        "processing_status": doc.processing_status,
        "ocr_confidence": doc.ocr_confidence,
        "ai_validation_confidence": doc.ai_validation_confidence,
        "needs_human_validation": doc.needs_human_validation,
        "human_validated": doc.human_validated,
        "validated_by": doc.validated_by,
        "validated_at": doc.validated_at,
        "created_at": doc.created_at,
        "md_content": result["md_content"],
        "pdf_base64": result["pdf_base64"]
    }


@router.post("/documents/{document_id}/validate")
def validate_document(
    document_id: int,
    validation_data: DocumentValidationRequest,
    validator_id: str = "user",  # In real app, get from auth
    db: Session = Depends(get_db)
):
    """Validate a document with edited MD content"""
    doc = DocumentService.validate_document(
        db, document_id, validation_data.md_content,
        validation_data.approved, validator_id, validation_data.comments
    )
    
    # Update project stats
    from app.models.project import UploadFolder
    upload_folder = db.query(UploadFolder).filter(UploadFolder.id == doc.upload_folder_id).first()
    if upload_folder:
        ProjectService.update_project_stats(db, upload_folder.project_id)
    
    return {"message": "Document validated successfully", "document_id": doc.id}


# Processing Management
@router.post("/{project_id}/process")
async def start_processing(
    project_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Start OCR processing for all documents in a project"""
    project = ProjectService.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Update status to PROCESSING
    ProjectService.update_project_status(db, project_id, ProjectStatus.PROCESSING)
    
    # Start background processing
    background_tasks.add_task(process_project_documents, project_id, db)
    
    return {"message": "Processing started", "project_id": project_id}


@router.get("/{project_id}/processing/progress", response_model=ProcessingProgress)
def get_processing_progress(project_id: int, db: Session = Depends(get_db)):
    """Get processing progress for a project"""
    progress = DocumentService.get_processing_progress(db, project_id)
    
    # Get current action from processing logs
    from app.models.project import ProcessingLog
    latest_log = db.query(ProcessingLog).filter(
        ProcessingLog.project_id == project_id
    ).order_by(ProcessingLog.started_at.desc()).first()
    
    if latest_log:
        progress["current_action"] = latest_log.action
        progress["current_file"] = latest_log.message
    
    return progress


def process_project_documents(project_id: int, db: Session):
    """Background task to process all documents in a project"""
    from app.models.project import UploadFolder, Document, ProcessingLog
    
    # Get all documents for this project
    folders = db.query(UploadFolder).filter(UploadFolder.project_id == project_id).all()
    all_docs = []
    for folder in folders:
        docs = db.query(Document).filter(Document.upload_folder_id == folder.id).all()
        all_docs.extend(docs)
    
    total_docs = len(all_docs)
    
    # Create processing log
    log = ProcessingLog(
        project_id=project_id,
        action="ocr_processing",
        status="started",
        message=f"Starting OCR processing for {total_docs} documents"
    )
    db.add(log)
    db.commit()
    
    processor = DocumentProcessor()
    
    for idx, doc in enumerate(all_docs):
        try:
            # Update document status
            doc.processing_status = ProcessingStatus.IN_PROGRESS
            db.commit()
            
            # Process document
            result = processor.process_pdf(doc.file_path)
            
            # Update document with results
            doc.file_type = result.get("slip_type")
            doc.ocr_confidence = result.get("confidence", 0.0)
            doc.md_file_path = result.get("md_path")
            
            # Check if needs human validation
            if doc.ocr_confidence < 0.85:  # Threshold
                doc.needs_human_validation = True
                doc.processing_status = ProcessingStatus.NEEDS_VALIDATION
            else:
                doc.processing_status = ProcessingStatus.COMPLETED
            
            # Update progress log
            progress = ((idx + 1) / total_docs) * 100
            log.progress_percentage = progress
            log.message = f"Processed: {doc.filename}"
            db.commit()
            
        except Exception as e:
            doc.processing_status = ProcessingStatus.FAILED
            log.status = "error"
            log.message = f"Error processing {doc.filename}: {str(e)}"
            db.commit()
    
    # Complete processing
    log.status = "completed"
    log.completed_at = __import__('datetime').datetime.utcnow()
    db.commit()
    
    # Update project stats and status
    ProjectService.update_project_stats(db, project_id)
    
    # Check if any documents need validation
    validation_count = db.query(Document).join(UploadFolder).filter(
        UploadFolder.project_id == project_id,
        Document.needs_human_validation == True,
        Document.human_validated == False
    ).count()
    
    if validation_count > 0:
        ProjectService.update_project_status(db, project_id, ProjectStatus.VALIDATION_REQUIRED)
    else:
        ProjectService.update_project_status(db, project_id, ProjectStatus.PROCESSED)


# GL Upload Management
@router.post("/{project_id}/gl-upload")
async def upload_gl_file(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload GL data file for a project"""
    project = ProjectService.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    gl_upload = GLUploadService.save_gl_file(db, project_id, file.file, file.filename)
    
    # Update project status
    ProjectService.update_project_status(db, project_id, ProjectStatus.GL_UPLOADED)
    
    return {
        "message": "GL file uploaded successfully",
        "gl_upload": {
            "id": gl_upload.id,
            "filename": gl_upload.filename,
            "file_type": gl_upload.file_type,
            "upload_timestamp": gl_upload.upload_timestamp
        }
    }


@router.get("/{project_id}/gl-uploads", response_model=List[GLUploadResponse])
def list_gl_uploads(project_id: int, db: Session = Depends(get_db)):
    """List all GL uploads for a project"""
    from app.models.project import GLUpload
    uploads = db.query(GLUpload).filter(GLUpload.project_id == project_id).all()
    return uploads
