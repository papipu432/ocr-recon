from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional

from app.core.database import get_db
from app.models import Reconciliation, ReconciliationStatus, Slip, GLEntry
from app.services.reconciliation import run_reconciliation

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])


@router.post("/run")
async def run_reconciliation_endpoint(
    slip_ids: Optional[List[int]] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Run reconciliation for all or specified slips"""
    try:
        stats = await run_reconciliation(db, slip_ids)
        return {
            "status": "success",
            "statistics": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/summary")
async def get_reconciliation_summary(
    db: AsyncSession = Depends(get_db)
):
    """Get summary of reconciliation status"""
    query = select(
        Reconciliation.status,
        func.count(Reconciliation.id)
    ).group_by(Reconciliation.status)
    
    from sqlalchemy.sql import func
    query = select(
        Reconciliation.status,
        func.count(Reconciliation.id).label('count')
    ).group_by(Reconciliation.status)
    
    result = await db.execute(query)
    rows = result.all()
    
    summary = {
        "total": sum(r.count for r in rows),
        "by_status": {
            str(r.status): r.count for r in rows
        }
    }
    
    return summary


@router.get("/")
async def list_reconciliations(
    status: Optional[ReconciliationStatus] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """List reconciliations with optional status filter"""
    query = select(Reconciliation).offset(skip).limit(limit)
    
    if status:
        query = query.where(Reconciliation.status == status)
    
    query = query.order_by(Reconciliation.created_at.desc())
    
    result = await db.execute(query)
    reconciliations = list(result.scalars().all())
    
    return {
        "total": len(reconciliations),
        "reconciliations": [
            {
                "id": r.id,
                "slip_id": r.slip_id,
                "gl_entry_id": r.gl_entry_id,
                "status": r.status.value,
                "match_score": r.match_score,
                "amount_difference": r.amount_difference,
                "date_difference": r.date_difference,
                "notes": r.notes,
                "created_at": r.created_at.isoformat()
            }
            for r in reconciliations
        ]
    }


@router.get("/{rec_id}")
async def get_reconciliation_detail(
    rec_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get detailed reconciliation information"""
    query = (
        select(Reconciliation)
        .options(
            joinedload(Reconciliation.slip),
            joinedload(Reconciliation.gl_entry)
        )
        .where(Reconciliation.id == rec_id)
    )
    
    from sqlalchemy.orm import joinedload
    query = (
        select(Reconciliation)
        .options(
            joinedload(Reconciliation.slip),
            joinedload(Reconciliation.gl_entry)
        )
        .where(Reconciliation.id == rec_id)
    )
    
    result = await db.execute(query)
    rec = result.scalar_one_or_none()
    
    if not rec:
        raise HTTPException(status_code=404, detail="Reconciliation not found")
    
    return {
        "id": rec.id,
        "status": rec.status.value,
        "match_score": rec.match_score,
        "amount_difference": rec.amount_difference,
        "date_difference": rec.date_difference,
        "notes": rec.notes,
        "slip": {
            "id": rec.slip.id,
            "filename": rec.slip.filename,
            "vendor_name": rec.slip.vendor_name,
            "amount": rec.slip.amount,
            "date": rec.slip.date.isoformat() if rec.slip.date else None
        } if rec.slip else None,
        "gl_entry": {
            "id": rec.gl_entry.id,
            "vendor_name": rec.gl_entry.vendor_name,
            "amount": rec.gl_entry.amount,
            "entry_date": rec.gl_entry.entry_date.isoformat() if rec.gl_entry.entry_date else None,
            "account_code": rec.gl_entry.account_code
        } if rec.gl_entry else None
    }


@router.get("/missing")
async def get_missing_slips(
    db: AsyncSession = Depends(get_db)
):
    """Get all slips without matching GL entries"""
    query = (
        select(Slip, Reconciliation)
        .join(Reconciliation)
        .where(Reconciliation.status == ReconciliationStatus.MISSING)
    )
    
    result = await db.execute(query)
    rows = result.all()
    
    return {
        "count": len(rows),
        "missing_slips": [
            {
                "slip_id": s.id,
                "filename": s.filename,
                "vendor_name": s.vendor_name,
                "amount": s.amount,
                "date": s.date.isoformat() if s.date else None,
                "reconciliation_notes": r.notes
            }
            for s, r in rows
        ]
    }


@router.get("/mismatch")
async def get_mismatched_records(
    db: AsyncSession = Depends(get_db)
):
    """Get all mismatched reconciliations"""
    query = (
        select(Slip, Reconciliation, GLEntry)
        .join(Reconciliation)
        .join(GLEntry, isouter=True)
        .where(Reconciliation.status == ReconciliationStatus.MISMATCH)
    )
    
    result = await db.execute(query)
    rows = result.all()
    
    return {
        "count": len(rows),
        "mismatches": [
            {
                "slip_id": s.id,
                "slip_amount": s.amount,
                "slip_vendor": s.vendor_name,
                "gl_amount": g.amount if g else None,
                "gl_vendor": g.vendor_name if g else None,
                "difference": r.amount_difference,
                "notes": r.notes
            }
            for s, r, g in rows
        ]
    }
