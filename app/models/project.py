"""
Project and Upload management models
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum, Boolean, Float, Text
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.core.database import Base


class ProjectStatus(str, enum.Enum):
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


class UploadStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_VALIDATION = "needs_validation"


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.DRAFT)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Statistics
    total_folders = Column(Integer, default=0)
    total_documents = Column(Integer, default=0)
    processed_documents = Column(Integer, default=0)
    validation_required_count = Column(Integer, default=0)
    
    # Relationships
    upload_folders = relationship("UploadFolder", back_populates="project", cascade="all, delete-orphan")
    gl_uploads = relationship("GLUpload", back_populates="project", cascade="all, delete-orphan")
    processing_logs = relationship("ProcessingLog", back_populates="project", cascade="all, delete-orphan")
    tax_reports = relationship("TaxReport", back_populates="project", cascade="all, delete-orphan")

    def get_progress_percentage(self):
        if self.total_documents == 0:
            return 0.0
        return (self.processed_documents / self.total_documents) * 100


class UploadFolder(Base):
    __tablename__ = "upload_folders"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    folder_name = Column(String(255), nullable=False)  # User-defined destination name
    original_path = Column(String(512), nullable=True)  # Original system path if available
    storage_path = Column(String(512), nullable=False)  # Actual storage path
    upload_timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(Enum(UploadStatus), default=UploadStatus.PENDING)
    document_count = Column(Integer, default=0)
    processed_count = Column(Integer, default=0)
    override_old = Column(Boolean, default=False)
    
    # Relationships
    project = relationship("Project", back_populates="upload_folders")
    documents = relationship("Document", back_populates="upload_folder", cascade="all, delete-orphan")
    upload_logs = relationship("UploadLog", back_populates="upload_folder", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    upload_folder_id = Column(Integer, ForeignKey("upload_folders.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    md_file_path = Column(String(512), nullable=True)
    file_type = Column(String(50), nullable=True)  # payment_slip, travel_slip, other
    file_size = Column(Integer, nullable=True)
    
    # Processing status
    processing_status = Column(Enum(ProcessingStatus), default=ProcessingStatus.PENDING)
    ocr_confidence = Column(Float, nullable=True)
    ai_validation_confidence = Column(Float, nullable=True)
    needs_human_validation = Column(Boolean, default=False)
    human_validated = Column(Boolean, default=False)
    validated_by = Column(String(255), nullable=True)
    validated_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    upload_folder = relationship("UploadFolder", back_populates="documents")
    validation_logs = relationship("ValidationLog", back_populates="document", cascade="all, delete-orphan")

    def get_slip(self):
        from app.models.database import Slip
        # This would need a proper relationship or query
        pass


class GLUpload(Base):
    __tablename__ = "gl_uploads"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    file_type = Column(String(50), nullable=True)  # csv, excel
    upload_timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(Enum(UploadStatus), default=UploadStatus.PENDING)
    entry_count = Column(Integer, default=0)
    ai_identified_count = Column(Integer, default=0)
    
    # Relationships
    project = relationship("Project", back_populates="gl_uploads")
    gl_logs = relationship("GLUploadLog", back_populates="gl_upload", cascade="all, delete-orphan")


class ProcessingLog(Base):
    __tablename__ = "processing_logs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    action = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    message = Column(Text, nullable=True)
    progress_percentage = Column(Float, default=0.0)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    project = relationship("Project", back_populates="processing_logs")


class UploadLog(Base):
    __tablename__ = "upload_logs"

    id = Column(Integer, primary_key=True, index=True)
    upload_folder_id = Column(Integer, ForeignKey("upload_folders.id"), nullable=False)
    action = Column(String(100), nullable=False)
    message = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    upload_folder = relationship("UploadFolder", back_populates="upload_logs")


class GLUploadLog(Base):
    __tablename__ = "gl_upload_logs"

    id = Column(Integer, primary_key=True, index=True)
    gl_upload_id = Column(Integer, ForeignKey("gl_uploads.id"), nullable=False)
    action = Column(String(100), nullable=False)
    message = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    gl_upload = relationship("GLUpload", back_populates="gl_logs")


class ValidationLog(Base):
    __tablename__ = "validation_logs"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    validator_id = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False)  # approved, rejected, edited
    previous_md_content = Column(Text, nullable=True)
    new_md_content = Column(Text, nullable=True)
    confidence_before = Column(Float, nullable=True)
    confidence_after = Column(Float, nullable=True)
    comments = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    document = relationship("Document", back_populates="validation_logs")


class TaxReport(Base):
    __tablename__ = "tax_reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    report_type = Column(String(50), nullable=False)  # ppn, pph21, pph23, spt
    file_path = Column(String(512), nullable=False)
    generated_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(50), default="generated")
    
    # Relationships
    project = relationship("Project", back_populates="tax_reports")
