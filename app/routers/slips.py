from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
import os

from app.core.database import get_db
from app.models import Slip, ValidationStatus, SlipType
from app.services.document_processor import process_pdf_file
from app.core.config import settings

router = APIRouter(prefix="/slips", tags=["slips"])


@router.post("/upload")
async def upload_slip(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """Upload and process a PDF slip"""
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    
    # Save file temporarily
    file_path = os.path.join(settings.INPUT_FOLDER, file.filename)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)
    
    try:
        # Process the PDF
        slip = await process_pdf_file(file_path, db)
        
        return {
            "id": slip.id,
            "filename": slip.filename,
            "slip_type": slip.slip_type.value,
            "confidence_score": slip.confidence_score,
            "validation_status": slip.validation_status.value,
            "requires_review": slip.validation_status == ValidationStatus.PENDING
        }
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def list_slips(
    skip: int = 0,
    limit: int = 100,
    slip_type: Optional[SlipType] = None,
    validation_status: Optional[ValidationStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    """List all slips with optional filters"""
    query = select(Slip).offset(skip).limit(limit)
    
    if slip_type:
        query = query.where(Slip.slip_type == slip_type)
    if validation_status:
        query = query.where(Slip.validation_status == validation_status)
    
    query = query.order_by(Slip.created_at.desc())
    
    result = await db.execute(query)
    slips = list(result.scalars().all())
    
    return {
        "total": len(slips),
        "slips": [
            {
                "id": s.id,
                "filename": s.filename,
                "slip_type": s.slip_type.value,
                "amount": s.amount,
                "vendor_name": s.vendor_name,
                "date": s.date.isoformat() if s.date else None,
                "confidence_score": s.confidence_score,
                "validation_status": s.validation_status.value,
                "created_at": s.created_at.isoformat()
            }
            for s in slips
        ]
    }


@router.get("/{slip_id}")
async def get_slip(
    slip_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get detailed information about a specific slip"""
    result = await db.execute(select(Slip).where(Slip.id == slip_id))
    slip = result.scalar_one_or_none()
    
    if not slip:
        raise HTTPException(status_code=404, detail="Slip not found")
    
    return {
        "id": slip.id,
        "filename": slip.filename,
        "file_path": slip.file_path,
        "slip_type": slip.slip_type.value,
        "ocr_text": slip.ocr_text,
        "confidence_score": slip.confidence_score,
        "low_confidence_sections": [],  # Could be stored separately
        "extracted_data": {
            "date": slip.date.isoformat() if slip.date else None,
            "vendor_name": slip.vendor_name,
            "amount": slip.amount,
            "tax_amount": slip.tax_amount,
            "payment_method": slip.payment_method,
            "description": slip.description
        },
        "md_file_path": slip.md_file_path,
        "validation_status": slip.validation_status.value,
        "validated_by": slip.validated_by,
        "validated_at": slip.validated_at.isoformat() if slip.validated_at else None,
        "created_at": slip.created_at.isoformat(),
        "updated_at": slip.updated_at.isoformat()
    }


@router.get("/{slip_id}/view")
async def view_slip_documents(slip_id: int):
    """Get URLs for viewing PDF and MD files side-by-side"""
    # This would return URLs or base64 encoded content for the viewer
    # For now, return file paths (in production, use proper file serving)
    result = await get_slip(slip_id)
    
    return {
        "slip_id": slip_id,
        "pdf_url": f"/static/input/{result['filename']}",
        "md_url": f"/static/md_archive/{os.path.basename(result['md_file_path'])}",
        "summary": result['extracted_data']
    }


@router.put("/{slip_id}/validate")
async def validate_slip(
    slip_id: int,
    validated: bool,
    corrections: Optional[dict] = None,
    user: str = "admin",
    db: AsyncSession = Depends(get_db)
):
    """Human-in-the-loop validation endpoint"""
    result = await db.execute(select(Slip).where(Slip.id == slip_id))
    slip = result.scalar_one_or_none()
    
    if not slip:
        raise HTTPException(status_code=404, detail="Slip not found")
    
    from datetime import datetime
    from app.models import AuditLog
    
    if validated:
        slip.validation_status = ValidationStatus.VALIDATED
        
        # Apply corrections if provided
        if corrections:
            if 'date' in corrections and corrections['date']:
                slip.date = datetime.fromisoformat(corrections['date'])
            if 'vendor_name' in corrections:
                slip.vendor_name = corrections['vendor_name']
            if 'amount' in corrections:
                slip.amount = float(corrections['amount'])
            if 'tax_amount' in corrections:
                slip.tax_amount = float(corrections['tax_amount'])
        
        slip.validated_by = user
        slip.validated_at = datetime.now()
        
        action = "VALIDATE"
        details = f"Validated by {user}" + (f" with corrections" if corrections else "")
    else:
        slip.validation_status = ValidationStatus.REJECTED
        slip.validated_by = user
        slip.validated_at = datetime.now()
        
        action = "REJECT"
        details = f"Rejected by {user}"
    
    # Log the action
    audit_log = AuditLog(
        slip_id=slip.id,
        action=action,
        details=details,
        user=user
    )
    db.add(audit_log)
    
    await db.commit()
    await db.refresh(slip)
    
    return {
        "id": slip.id,
        "validation_status": slip.validation_status.value,
        "validated_by": slip.validated_by,
        "validated_at": slip.validated_at.isoformat()
    }


@router.get("/validation-queue")
async def get_validation_queue(
    db: AsyncSession = Depends(get_db)
):
    """Get slips pending human validation"""
    result = await db.execute(
        select(Slip)
        .where(Slip.validation_status == ValidationStatus.PENDING)
        .order_by(Slip.created_at)
    )
    slips = list(result.scalars().all())
    
    return {
        "count": len(slips),
        "slips": [
            {
                "id": s.id,
                "filename": s.filename,
                "slip_type": s.slip_type.value,
                "confidence_score": s.confidence_score,
                "amount": s.amount,
                "vendor_name": s.vendor_name,
                "needs_attention": s.confidence_score < settings.OCR_CONFIDENCE_THRESHOLD
            }
            for s in slips
        ]
    }
