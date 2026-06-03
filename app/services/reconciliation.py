from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload

from app.models import Slip, GLEntry, Reconciliation, ReconciliationStatus
from app.core.config import settings
from app.services.ollama_service import ollama_service


def fuzzy_match_vendor(name1: str, name2: str) -> float:
    """
    Simple fuzzy matching for vendor names
    Returns similarity score 0.0 to 1.0
    """
    if not name1 or not name2:
        return 0.0
    
    n1 = name1.lower().strip()
    n2 = name2.lower().strip()
    
    # Exact match
    if n1 == n2:
        return 1.0
    
    # One contains the other
    if n1 in n2 or n2 in n1:
        return 0.9
    
    # Levenshtein distance based similarity
    def levenshtein(s1, s2):
        if len(s1) < len(s2):
            return levenshtein(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    distance = levenshtein(n1, n2)
    max_len = max(len(n1), len(n2))
    return 1.0 - (distance / max_len) if max_len > 0 else 0.0


async def find_gl_candidates(db: AsyncSession, slip: Slip) -> List[GLEntry]:
    """
    Find potential GL entries that might match this slip
    Uses amount +/- tolerance and date window
    """
    if not slip.amount:
        return []
    
    min_date = slip.date - timedelta(days=settings.DATE_TOLERANCE_DAYS)
    max_date = slip.date + timedelta(days=settings.DATE_TOLERANCE_DAYS)
    min_amount = slip.amount - settings.AMOUNT_TOLERANCE
    max_amount = slip.amount + settings.AMOUNT_TOLERANCE
    
    query = select(GLEntry).where(
        and_(
            GLEntry.entry_date >= min_date,
            GLEntry.entry_date <= max_date,
            GLEntry.amount >= min_amount,
            GLEntry.amount <= max_amount
        )
    )
    
    result = await db.execute(query)
    return list(result.scalars().all())


async def reconcile_slip_with_ai(slip: Slip, gl_candidates: List[GLEntry], db: AsyncSession) -> Reconciliation:
    """
    Use Ollama (qwen2.5) to analyze reconciliation between slip and GL entries.
    Falls back to rule-based matching if AI is disabled or fails.
    """
    
    # Prepare candidate data for AI
    candidate_data = []
    for gl in gl_candidates:
        candidate_data.append({
            "id": str(gl.id),
            "entry_date": gl.entry_date.isoformat() if gl.entry_date else None,
            "vendor_name": gl.vendor_name,
            "amount": float(gl.amount) if gl.amount else 0.0,
            "description": gl.description,
            "reference": gl.reference
        })
    
    slip_data = {
        "id": str(slip.id),
        "date": slip.date.isoformat() if slip.date else None,
        "vendor_name": slip.vendor_name,
        "amount": float(slip.amount) if slip.amount else 0.0,
        "tax_amount": float(slip.tax_amount) if slip.tax_amount else 0.0,
        "description": slip.description
    }
    
    ai_result = None
    
    # Try AI reconciliation if enabled
    if settings.USE_OLLAMA and candidate_data:
        try:
            ai_result = await ollama_service.analyze_reconciliation(slip_data, candidate_data)
        except Exception as e:
            # Log error but fall back to rule-based
            pass
    
    # Determine status
    if ai_result:
        status_map = {
            "MATCH": ReconciliationStatus.MATCHED,
            "MISMATCH": ReconciliationStatus.MISMATCH,
            "MISSING": ReconciliationStatus.MISSING,
            "DUPLICATE": ReconciliationStatus.DUPLICATE
        }
        status = status_map.get(ai_result.get("status", "MISSING"), ReconciliationStatus.MISSING)
        confidence = ai_result.get("confidence_score", 0.5)
        notes = ai_result.get("discrepancy_reason", "")
        matched_gl_id = ai_result.get("matched_gl_id")
    else:
        # Rule-based fallback
        status, matched_gl, confidence, notes = await reconcile_slip_rule_based(slip, gl_candidates, db)
        matched_gl_id = str(matched_gl.id) if matched_gl else None
    
    # Create reconciliation record
    reconciliation = Reconciliation(
        slip_id=slip.id,
        gl_entry_id=int(matched_gl_id) if matched_gl_id and matched_gl_id.isdigit() else None,
        status=status,
        confidence_score=confidence,
        notes=notes,
        ai_analysis=ai_result if ai_result else None
    )
    
    return reconciliation


async def reconcile_slip_rule_based(slip: Slip, gl_candidates: List[GLEntry], db: AsyncSession):
    """
    Traditional rule-based reconciliation (fallback method)
    Returns: (status, matched_gl, confidence, notes)
    """
    if not gl_candidates:
        return (ReconciliationStatus.MISSING, None, 1.0, "No GL entry found within date/amount tolerance")
    
    best_match = None
    best_score = 0.0
    
    for gl in gl_candidates:
        score = 0.0
        
        # Amount match (exact is best)
        if gl.amount and slip.amount:
            amount_diff = abs(float(gl.amount) - float(slip.amount))
            if amount_diff < 0.01:
                score += 0.5
            elif amount_diff < settings.AMOUNT_TOLERANCE:
                score += 0.3
        
        # Date match (closer is better)
        if gl.entry_date and slip.date:
            days_diff = abs((gl.entry_date - slip.date).days)
            if days_diff == 0:
                score += 0.3
            elif days_diff <= 1:
                score += 0.2
            elif days_diff <= settings.DATE_TOLERANCE_DAYS:
                score += 0.1
        
        # Vendor fuzzy match
        if gl.vendor_name and slip.vendor_name:
            vendor_score = fuzzy_match_vendor(gl.vendor_name, slip.vendor_name)
            score += vendor_score * 0.2
        
        if score > best_score:
            best_score = score
            best_match = gl
    
    if best_score >= settings.VENDOR_MATCH_THRESHOLD:
        return (ReconciliationStatus.MATCHED, best_match, best_score, f"Auto-matched with GL entry {best_match.id}")
    elif best_score > 0.3:
        return (ReconciliationStatus.MISMATCH, best_match, best_score, f"Possible match with GL entry {best_match.id}, but confidence low")
    else:
        return (ReconciliationStatus.MISSING, None, 1.0, "No confident match found")


async def find_matching_gl_entries(
    db: AsyncSession,
    slip: Slip,
    date_tolerance: int = None,
    amount_tolerance: float = None
) -> List[GLEntry]:
    """
    Find potential GL entries that match a slip
    """
    if date_tolerance is None:
        date_tolerance = settings.DATE_TOLERANCE_DAYS
    if amount_tolerance is None:
        amount_tolerance = settings.AMOUNT_TOLERANCE
    
    if not slip.date or slip.amount is None:
        return []
    
    # Date range
    min_date = slip.date - timedelta(days=date_tolerance)
    max_date = slip.date + timedelta(days=date_tolerance)
    
    # Amount range
    min_amount = slip.amount - amount_tolerance
    max_amount = slip.amount + amount_tolerance
    
    query = select(GLEntry).where(
        and_(
            GLEntry.entry_date >= min_date,
            GLEntry.entry_date <= max_date,
            GLEntry.amount >= min_amount,
            GLEntry.amount <= max_amount
        )
    )
    
    result = await db.execute(query)
    return list(result.scalars().all())


async def reconcile_slip(db: AsyncSession, slip: Slip) -> Reconciliation:
    """
    Reconcile a single slip against GL entries
    Uses AI (qwen2.5) if enabled, otherwise falls back to rule-based matching
    """
    # Check if already reconciled
    existing = await db.execute(
        select(Reconciliation).where(Reconciliation.slip_id == slip.id)
    )
    existing_rec = existing.scalar_one_or_none()
    
    if existing_rec:
        return existing_rec
    
    # Find matching GL entries
    gl_candidates = await find_gl_candidates(db, slip)
    
    # Use AI-enhanced reconciliation
    reconciliation = await reconcile_slip_with_ai(slip, gl_candidates, db)
    
    db.add(reconciliation)
    return reconciliation


async def run_reconciliation(db: AsyncSession, slip_ids: Optional[List[int]] = None) -> dict:
    """
    Run reconciliation for all or specified slips
    
    Returns summary statistics
    """
    # Get slips to reconcile
    if slip_ids:
        query = select(Slip).where(Slip.id.in_(slip_ids))
    else:
        query = select(Slip)
    
    result = await db.execute(query)
    slips = list(result.scalars().all())
    
    stats = {
        "total": len(slips),
        "matched": 0,
        "missing": 0,
        "mismatch": 0,
        "duplicate": 0,
        "pending": 0
    }
    
    for slip in slips:
        rec = await reconcile_slip(db, slip)
        
        if rec.status == ReconciliationStatus.MATCHED:
            stats["matched"] += 1
        elif rec.status == ReconciliationStatus.MISSING:
            stats["missing"] += 1
        elif rec.status == ReconciliationStatus.MISMATCH:
            stats["mismatch"] += 1
        elif rec.status == ReconciliationStatus.DUPLICATE:
            stats["duplicate"] += 1
        else:
            stats["pending"] += 1
    
    await db.commit()
    
    return stats
