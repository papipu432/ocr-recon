from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from typing import Optional

from app.core.database import get_db
from app.services.tax_calculator import (
    process_tax_for_reconciled_slips,
    export_tax_report,
    generate_spt_data
)

router = APIRouter(prefix="/tax", tags=["tax"])


@router.post("/process")
async def process_taxes(
    db: AsyncSession = Depends(get_db)
):
    """Process tax calculations for all reconciled slips"""
    try:
        count = await process_tax_for_reconciled_slips(db)
        return {
            "status": "success",
            "processed_count": count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export")
async def export_tax_data(
    format: str = Query("csv", regex="^(excel|csv)$"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Export tax report to Excel or CSV"""
    try:
        start_dt = datetime.fromisoformat(start_date) if start_date else None
        end_dt = datetime.fromisoformat(end_date) if end_date else None
        
        file_bytes = await export_tax_report(db, start_dt, end_dt, format)
        
        media_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if format == "excel" else "text/csv"
        )
        filename = f"tax_report.{format}"
        
        from fastapi.responses import Response
        return Response(
            content=file_bytes,
            media_type=media_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/spt/{period}")
async def get_spt_data(
    period: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get SPT-compatible data for e-Filing
    period format: YYYYMM
    """
    try:
        # Validate period format
        if len(period) != 6 or not period.isdigit():
            raise ValueError("Period must be in YYYYMM format")
        
        spt_data = await generate_spt_data(db, period)
        return spt_data
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
