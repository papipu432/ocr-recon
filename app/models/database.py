from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.sql import func
try:
    from sqlalchemy.dialects.postgresql import JSONB
    POSTGRES_AVAILABLE = True
except ImportError:
    JSONB = None
    POSTGRES_AVAILABLE = False
import enum

Base = declarative_base()


class SlipType(str, enum.Enum):
    PAYMENT = "payment"
    TRAVEL = "travel"
    OTHER = "other"


class ReconciliationStatus(str, enum.Enum):
    MATCHED = "matched"
    MISSING = "missing"
    MISMATCH = "mismatch"
    DUPLICATE = "duplicate"
    PENDING = "pending"


class ValidationStatus(str, enum.Enum):
    PENDING = "pending"
    VALIDATED = "validated"
    REJECTED = "rejected"


class Slip(Base):
    __tablename__ = "slips"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    slip_type = Column(SQLEnum(SlipType), default=SlipType.OTHER)
    
    # OCR Results
    ocr_text = Column(Text)
    confidence_score = Column(Float)
    
    # Extracted fields (structured data stored in JSONB for PostgreSQL or Text for SQLite)
    extracted_data = Column(JSONB if POSTGRES_AVAILABLE else Text)  # Full structured JSON from AI
    date = Column(DateTime)
    vendor_name = Column(String)
    amount = Column(Float)
    tax_amount = Column(Float)
    payment_method = Column(String)
    description = Column(Text)
    
    # AI Metadata
    ai_model_used = Column(String)  # e.g., "claude-3-opus", "qwen2-vl:7b"
    ai_validation_confidence = Column(Float)
    validation_notes = Column(Text)
    
    # Vector embedding for semantic search (pgvector)
    embedding = Column(Text)  # Store as text in SQLite, vector in PostgreSQL
    
    # Metadata
    md_file_path = Column(String)
    validation_status = Column(SQLEnum(ValidationStatus), default=ValidationStatus.PENDING)
    validated_by = Column(String, nullable=True)
    validated_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    reconciliation = relationship("Reconciliation", back_populates="slip", uselist=False)
    audit_logs = relationship("AuditLog", back_populates="slip")


class GLEntry(Base):
    __tablename__ = "gl_entries"

    id = Column(Integer, primary_key=True, index=True)
    entry_date = Column(DateTime)
    vendor_name = Column(String)
    amount = Column(Float)
    account_code = Column(String)
    description = Column(Text)
    reference_number = Column(String)
    
    # Structured data in JSONB
    raw_data = Column(JSONB if POSTGRES_AVAILABLE else Text)  # Full row data from CSV/Excel
    
    source_file = Column(String)  # Excel/CSV file name
    imported_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    reconciliation = relationship("Reconciliation", back_populates="gl_entry")


class Reconciliation(Base):
    __tablename__ = "reconciliations"

    id = Column(Integer, primary_key=True, index=True)
    slip_id = Column(Integer, ForeignKey("slips.id"), unique=True)
    gl_entry_id = Column(Integer, ForeignKey("gl_entries.id"), nullable=True)
    
    status = Column(SQLEnum(ReconciliationStatus), default=ReconciliationStatus.PENDING)
    match_score = Column(Float)
    amount_difference = Column(Float)
    date_difference = Column(Integer)  # days
    
    # AI Analysis
    ai_analysis = Column(JSONB if POSTGRES_AVAILABLE else Text)  # AI reasoning for match/mismatch
    discrepancy_reason = Column(Text)
    
    notes = Column(Text)
    
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    slip = relationship("Slip", back_populates="reconciliation")
    gl_entry = relationship("GLEntry", back_populates="reconciliation")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    slip_id = Column(Integer, ForeignKey("slips.id"))
    action = Column(String, nullable=False)
    details = Column(Text)
    user = Column(String)
    
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    slip = relationship("Slip", back_populates="audit_logs")


class TaxRecord(Base):
    __tablename__ = "tax_records"

    id = Column(Integer, primary_key=True, index=True)
    slip_id = Column(Integer, ForeignKey("slips.id"))
    
    # Tax types
    ppn_amount = Column(Float, default=0.0)
    pph_21_amount = Column(Float, default=0.0)
    pph_23_amount = Column(Float, default=0.0)
    
    taxable_base = Column(Float)
    tax_rate = Column(Float)
    
    # Export tracking
    exported_to_excel = Column(Boolean, default=False)
    exported_to_csv = Column(Boolean, default=False)
    spt_reference = Column(String, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now())
