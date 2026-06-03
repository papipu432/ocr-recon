"""
Pydantic schemas for Project and Upload management
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class ProjectStatusEnum(str, Enum):
    DRAFT = "draft"
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    VALIDATION_REQUIRED = "validation_required"
    GL_UPLOAD_REQUIRED = "gl_upload_required"
    GL_UPLOADED = "gl_uploaded"
    RECONCILING = "reconciling"
    RECONCILED = "reconciled"
    REPORT_READY = "report_ready"
    COMPLETED = "completed"


class UploadStatusEnum(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingStatusEnum(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_VALIDATION = "needs_validation"


# Project Schemas
class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ProjectStatusEnum] = None


class ProjectResponse(ProjectBase):
    id: int
    status: ProjectStatusEnum
    created_at: datetime
    updated_at: datetime
    total_folders: int = 0
    total_documents: int = 0
    processed_documents: int = 0
    validation_required_count: int = 0
    progress_percentage: float = 0.0

    class Config:
        from_attributes = True


class ProjectDashboardItem(BaseModel):
    id: int
    name: str
    status: ProjectStatusEnum
    total_folders: int
    total_documents: int
    processed_documents: int
    progress_percentage: float
    created_at: datetime
    needs_action: bool  # True if needs upload, processing, GL upload, or report generation


# Upload Folder Schemas
class UploadFolderBase(BaseModel):
    folder_name: str = Field(..., min_length=1, max_length=255)
    override_old: bool = False


class UploadFolderCreate(UploadFolderBase):
    project_id: int


class UploadFolderResponse(UploadFolderBase):
    id: int
    project_id: int
    storage_path: str
    upload_timestamp: datetime
    status: UploadStatusEnum
    document_count: int
    processed_count: int

    class Config:
        from_attributes = True


class UploadFolderWithProgress(UploadFolderResponse):
    progress_percentage: float
    documents_pending: int
    documents_processing: int
    documents_completed: int


# Document Schemas
class DocumentBase(BaseModel):
    filename: str
    original_filename: str


class DocumentResponse(DocumentBase):
    id: int
    upload_folder_id: int
    file_path: str
    md_file_path: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    processing_status: ProcessingStatusEnum
    ocr_confidence: Optional[float] = None
    ai_validation_confidence: Optional[float] = None
    needs_human_validation: bool
    human_validated: bool
    validated_by: Optional[str] = None
    validated_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentValidationRequest(BaseModel):
    md_content: str
    approved: bool
    comments: Optional[str] = None


class DocumentWithContent(DocumentResponse):
    md_content: Optional[str] = None
    pdf_base64: Optional[str] = None


# GL Upload Schemas
class GLUploadBase(BaseModel):
    filename: str


class GLUploadCreate(GLUploadBase):
    project_id: int


class GLUploadResponse(GLUploadBase):
    id: int
    project_id: int
    file_path: str
    file_type: Optional[str] = None
    upload_timestamp: datetime
    status: UploadStatusEnum
    entry_count: int
    ai_identified_count: int

    class Config:
        from_attributes = True


# Processing Log Schemas
class ProcessingLogResponse(BaseModel):
    id: int
    project_id: int
    action: str
    status: str
    message: Optional[str] = None
    progress_percentage: float
    started_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Upload Progress Schema
class UploadProgress(BaseModel):
    upload_folder_id: int
    folder_name: str
    total_documents: int
    processed_documents: int
    progress_percentage: float
    status: UploadStatusEnum
    current_file: Optional[str] = None
    error_message: Optional[str] = None


class ProcessingProgress(BaseModel):
    project_id: int
    total_documents: int
    processed_documents: int
    pending_documents: int
    needs_validation: int
    failed_documents: int
    overall_progress: float
    current_action: Optional[str] = None
    current_file: Optional[str] = None


# Dashboard Summary Schema
class DashboardSummary(BaseModel):
    total_projects: int
    projects_draft: int
    projects_uploading: int
    projects_processing: int
    projects_validation_required: int
    projects_gl_upload_required: int
    projects_reconciling: int
    projects_report_ready: int
    projects_completed: int
    total_folders: int
    total_documents: int
    total_processed_documents: int
    overall_processing_percentage: float
    documents_pending_validation: int


# Validation Log Schema
class ValidationLogResponse(BaseModel):
    id: int
    document_id: int
    validator_id: Optional[str] = None
    action: str
    previous_md_content: Optional[str] = None
    new_md_content: Optional[str] = None
    confidence_before: Optional[float] = None
    confidence_after: Optional[float] = None
    comments: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True


# Tax Report Schema
class TaxReportResponse(BaseModel):
    id: int
    project_id: int
    report_type: str
    file_path: str
    generated_at: datetime
    status: str

    class Config:
        from_attributes = True
