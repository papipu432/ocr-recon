"""
Services for Project and Upload management
"""
import os
import shutil
from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from app.models.project import (
    Project, ProjectStatus, UploadFolder, UploadStatus, Document, 
    ProcessingStatus, GLUpload, ProcessingLog, UploadLog, ValidationLog, TaxReport
)
from app.schemas.project import ProjectCreate, UploadFolderCreate


class ProjectService:
    @staticmethod
    def create_project(db: Session, project_data: ProjectCreate) -> Project:
        """Create a new project with timestamp"""
        db_project = Project(
            name=project_data.name,
            description=project_data.description,
            status=ProjectStatus.DRAFT
        )
        db.add(db_project)
        db.commit()
        db.refresh(db_project)
        return db_project

    @staticmethod
    def get_project(db: Session, project_id: int) -> Optional[Project]:
        return db.query(Project).filter(Project.id == project_id).first()

    @staticmethod
    def get_all_projects(db: Session) -> List[Project]:
        return db.query(Project).order_by(Project.created_at.desc()).all()

    @staticmethod
    def update_project_status(db: Session, project_id: int, status: ProjectStatus) -> Optional[Project]:
        project = db.query(Project).filter(Project.id == project_id).first()
        if project:
            project.status = status
            project.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(project)
        return project

    @staticmethod
    def update_project_stats(db: Session, project_id: int) -> Optional[Project]:
        """Update project statistics based on folders and documents"""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return None
        
        # Count folders
        total_folders = db.query(func.count(UploadFolder.id)).filter(
            UploadFolder.project_id == project_id
        ).scalar() or 0
        
        # Count documents
        total_docs = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id
        ).scalar() or 0
        
        # Count processed documents
        processed_docs = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.processing_status.in_([ProcessingStatus.COMPLETED, ProcessingStatus.NEEDS_VALIDATION])
        ).scalar() or 0
        
        # Count validation required
        validation_required = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.needs_human_validation == True,
            Document.human_validated == False
        ).scalar() or 0
        
        project.total_folders = total_folders
        project.total_documents = total_docs
        project.processed_documents = processed_docs
        project.validation_required_count = validation_required
        project.updated_at = datetime.utcnow()
        
        db.commit()
        db.refresh(project)
        return project

    @staticmethod
    def get_dashboard_summary(db: Session) -> dict:
        """Get dashboard summary statistics"""
        total_projects = db.query(func.count(Project.id)).scalar() or 0
        
        # Count by status
        status_counts = db.query(Project.status, func.count(Project.id)).group_by(Project.status).all()
        status_dict = {status.value: count for status, count in status_counts}
        
        # Total folders and documents
        total_folders = db.query(func.count(UploadFolder.id)).scalar() or 0
        total_docs = db.query(func.count(Document.id)).scalar() or 0
        processed_docs = db.query(func.count(Document.id)).filter(
            Document.processing_status.in_([ProcessingStatus.COMPLETED, ProcessingStatus.NEEDS_VALIDATION])
        ).scalar() or 0
        
        # Pending validation
        pending_validation = db.query(func.count(Document.id)).filter(
            Document.needs_human_validation == True,
            Document.human_validated == False
        ).scalar() or 0
        
        overall_percentage = (processed_docs / total_docs * 100) if total_docs > 0 else 0.0
        
        return {
            "total_projects": total_projects,
            "projects_draft": status_dict.get("draft", 0),
            "projects_uploading": status_dict.get("uploading", 0),
            "projects_processing": status_dict.get("processing", 0),
            "projects_validation_required": status_dict.get("validation_required", 0),
            "projects_gl_upload_required": status_dict.get("gl_upload_required", 0),
            "projects_reconciling": status_dict.get("reconciling", 0),
            "projects_report_ready": status_dict.get("report_ready", 0),
            "projects_completed": status_dict.get("completed", 0),
            "total_folders": total_folders,
            "total_documents": total_docs,
            "total_processed_documents": processed_docs,
            "overall_processing_percentage": round(overall_percentage, 2),
            "documents_pending_validation": pending_validation
        }

    @staticmethod
    def get_projects_needing_action(db: Session, action_type: str) -> List[Project]:
        """Get projects that need specific action"""
        status_map = {
            "upload": [ProjectStatus.DRAFT, ProjectStatus.UPLOADED],
            "processing": [ProjectStatus.UPLOADED],
            "validation": [ProjectStatus.PROCESSED, ProjectStatus.VALIDATION_REQUIRED],
            "gl_upload": [ProjectStatus.PROCESSED, ProjectStatus.VALIDATION_REQUIRED],
            "reconciliation": [ProjectStatus.GL_UPLOADED],
            "report": [ProjectStatus.RECONCILED]
        }
        
        statuses = status_map.get(action_type, [])
        return db.query(Project).filter(Project.status.in_(statuses)).all()


class UploadFolderService:
    @staticmethod
    def create_upload_folder(db: Session, project_id: int, folder_name: str, 
                            override_old: bool = False) -> Tuple[UploadFolder, str]:
        """Create upload folder with timestamp"""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project {project_id} not found")
        
        # Generate storage path with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        storage_path = f"uploads/projects/{project_id}/{timestamp}_{folder_name}"
        
        # Create directory
        os.makedirs(storage_path, exist_ok=True)
        
        # Handle override if requested
        if override_old:
            # Delete old folders for this project
            old_folders = db.query(UploadFolder).filter(
                UploadFolder.project_id == project_id
            ).all()
            for old_folder in old_folders:
                # Mark documents for deletion
                for doc in old_folder.documents:
                    doc.processing_status = ProcessingStatus.PENDING
                old_folder.status = UploadStatus.FAILED
        
        db_folder = UploadFolder(
            project_id=project_id,
            folder_name=folder_name,
            storage_path=storage_path,
            override_old=override_old,
            status=UploadStatus.PENDING
        )
        db.add(db_folder)
        
        # Log the action
        log = UploadLog(
            upload_folder_id=db_folder.id,
            action="folder_created",
            message=f"Created upload folder: {folder_name}"
        )
        db.add(log)
        
        db.commit()
        db.refresh(db_folder)
        
        return db_folder, storage_path

    @staticmethod
    def save_uploaded_file(db: Session, upload_folder_id: int, file, original_filename: str) -> Document:
        """Save uploaded file to folder"""
        upload_folder = db.query(UploadFolder).filter(UploadFolder.id == upload_folder_id).first()
        if not upload_folder:
            raise ValueError(f"Upload folder {upload_folder_id} not found")
        
        # Generate unique filename
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        safe_filename = f"{timestamp}_{original_filename}"
        file_path = os.path.join(upload_folder.storage_path, safe_filename)
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file, buffer)
        
        # Get file size
        file_size = os.path.getsize(file_path)
        
        # Create document record
        db_doc = Document(
            upload_folder_id=upload_folder_id,
            filename=safe_filename,
            original_filename=original_filename,
            file_path=file_path,
            file_size=file_size,
            processing_status=ProcessingStatus.PENDING
        )
        db.add(db_doc)
        
        # Update folder stats
        upload_folder.document_count += 1
        upload_folder.status = UploadStatus.IN_PROGRESS
        
        # Log the action
        log = UploadLog(
            upload_folder_id=upload_folder_id,
            action="file_uploaded",
            message=f"Uploaded file: {original_filename}"
        )
        db.add(log)
        
        db.commit()
        db.refresh(db_doc)
        
        return db_doc

    @staticmethod
    def complete_upload(db: Session, upload_folder_id: int) -> UploadFolder:
        """Mark upload folder as completed"""
        folder = db.query(UploadFolder).filter(UploadFolder.id == upload_folder_id).first()
        if folder:
            folder.status = UploadStatus.COMPLETED
            folder.upload_timestamp = datetime.utcnow()
            
            log = UploadLog(
                upload_folder_id=upload_folder_id,
                action="upload_completed",
                message=f"Upload completed with {folder.document_count} documents"
            )
            db.add(log)
            
            db.commit()
            db.refresh(folder)
        return folder

    @staticmethod
    def get_upload_progress(db: Session, upload_folder_id: int) -> dict:
        """Get upload progress for a folder"""
        folder = db.query(UploadFolder).filter(UploadFolder.id == upload_folder_id).first()
        if not folder:
            return None
        
        pending = db.query(func.count(Document.id)).filter(
            Document.upload_folder_id == upload_folder_id,
            Document.processing_status == ProcessingStatus.PENDING
        ).scalar() or 0
        
        processing = db.query(func.count(Document.id)).filter(
            Document.upload_folder_id == upload_folder_id,
            Document.processing_status == ProcessingStatus.IN_PROGRESS
        ).scalar() or 0
        
        completed = db.query(func.count(Document.id)).filter(
            Document.upload_folder_id == upload_folder_id,
            Document.processing_status == ProcessingStatus.COMPLETED
        ).scalar() or 0
        
        total = folder.document_count
        progress = (completed / total * 100) if total > 0 else 0.0
        
        return {
            "upload_folder_id": folder.id,
            "folder_name": folder.folder_name,
            "total_documents": total,
            "processed_documents": completed,
            "progress_percentage": round(progress, 2),
            "status": folder.status,
            "documents_pending": pending,
            "documents_processing": processing,
            "documents_completed": completed
        }


class DocumentService:
    @staticmethod
    def get_documents_for_validation(db: Session, project_id: Optional[int] = None) -> List[Document]:
        """Get documents that need human validation"""
        query = db.query(Document).join(UploadFolder).filter(
            Document.needs_human_validation == True,
            Document.human_validated == False
        )
        
        if project_id:
            query = query.filter(UploadFolder.project_id == project_id)
        
        return query.order_by(Document.created_at.asc()).all()

    @staticmethod
    def get_document_with_content(db: Session, document_id: int) -> Optional[dict]:
        """Get document with MD content and PDF base64"""
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return None
        
        md_content = None
        if doc.md_file_path and os.path.exists(doc.md_file_path):
            with open(doc.md_file_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
        
        pdf_base64 = None
        if os.path.exists(doc.file_path):
            import base64
            with open(doc.file_path, 'rb') as f:
                pdf_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        return {
            "document": doc,
            "md_content": md_content,
            "pdf_base64": pdf_base64
        }

    @staticmethod
    def validate_document(db: Session, document_id: int, md_content: str, 
                         approved: bool, validator_id: str, comments: Optional[str] = None) -> Document:
        """Validate a document with edited MD content"""
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            raise ValueError(f"Document {document_id} not found")
        
        # Get previous content for logging
        previous_md = None
        if doc.md_file_path and os.path.exists(doc.md_file_path):
            with open(doc.md_file_path, 'r', encoding='utf-8') as f:
                previous_md = f.read()
        
        # Save new MD content
        if not doc.md_file_path:
            doc.md_file_path = doc.file_path.replace('.pdf', '.md').replace('.PDF', '.md')
        
        with open(doc.md_file_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        # Update document status
        doc.human_validated = True
        doc.validated_by = validator_id
        doc.validated_at = datetime.utcnow()
        
        if approved:
            doc.processing_status = ProcessingStatus.COMPLETED
        else:
            doc.processing_status = ProcessingStatus.FAILED
        
        # Log validation
        validation_log = ValidationLog(
            document_id=document_id,
            validator_id=validator_id,
            action="approved" if approved else "rejected",
            previous_md_content=previous_md,
            new_md_content=md_content,
            confidence_before=doc.ai_validation_confidence,
            confidence_after=doc.ai_validation_confidence,  # Could be updated after validation
            comments=comments
        )
        db.add(validation_log)
        
        db.commit()
        db.refresh(doc)
        
        return doc

    @staticmethod
    def get_processing_progress(db: Session, project_id: int) -> dict:
        """Get processing progress for a project"""
        total = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id
        ).scalar() or 0
        
        processed = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.processing_status == ProcessingStatus.COMPLETED
        ).scalar() or 0
        
        pending = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.processing_status == ProcessingStatus.PENDING
        ).scalar() or 0
        
        needs_validation = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.needs_human_validation == True,
            Document.human_validated == False
        ).scalar() or 0
        
        failed = db.query(func.count(Document.id)).join(UploadFolder).filter(
            UploadFolder.project_id == project_id,
            Document.processing_status == ProcessingStatus.FAILED
        ).scalar() or 0
        
        overall_progress = (processed / total * 100) if total > 0 else 0.0
        
        return {
            "project_id": project_id,
            "total_documents": total,
            "processed_documents": processed,
            "pending_documents": pending,
            "needs_validation": needs_validation,
            "failed_documents": failed,
            "overall_progress": round(overall_progress, 2)
        }


class GLUploadService:
    @staticmethod
    def save_gl_file(db: Session, project_id: int, file, filename: str) -> GLUpload:
        """Save GL upload file"""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project {project_id} not found")
        
        # Determine file type
        file_type = "excel" if filename.endswith(('.xlsx', '.xls')) else "csv"
        
        # Create storage path
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        storage_dir = f"uploads/projects/{project_id}/gl"
        os.makedirs(storage_dir, exist_ok=True)
        
        file_path = os.path.join(storage_dir, f"{timestamp}_{filename}")
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file, buffer)
        
        # Create GL upload record
        gl_upload = GLUpload(
            project_id=project_id,
            filename=filename,
            file_path=file_path,
            file_type=file_type,
            status=UploadStatus.COMPLETED
        )
        db.add(gl_upload)
        
        # Log the action
        log = GLUploadLog(
            gl_upload_id=gl_upload.id,
            action="gl_uploaded",
            message=f"GL file uploaded: {filename}"
        )
        db.add(log)
        
        db.commit()
        db.refresh(gl_upload)
        
        return gl_upload
