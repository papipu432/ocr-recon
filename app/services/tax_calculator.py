from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import pandas as pd

from app.models import Slip, Reconciliation, ReconciliationStatus, TaxRecord
from app.core.config import settings


def calculate_ppn(amount: float) -> float:
    """Calculate PPN (Value Added Tax) at 11%"""
    return amount * settings.PPN_RATE


def calculate_pph_21(annual_income: float) -> float:
    """
    Calculate PPh 21 (Income Tax) based on Indonesian tax brackets
    """
    brackets = settings.PPH_21_BRACKETS
    sorted_brackets = sorted(brackets.items(), reverse=True)
    
    tax = 0.0
    remaining_income = annual_income
    
    for threshold, rate in sorted_brackets:
        if remaining_income > threshold:
            taxable_in_bracket = remaining_income - threshold
            tax += taxable_in_bracket * rate
            remaining_income = threshold
    
    return tax


def calculate_pph_23(amount: float, is_gross: bool = True) -> float:
    """
    Calculate PPh 23 (Withholding Tax on Services/Royalties) at 2%
    """
    if is_gross:
        return amount * settings.PPH_23_RATE
    else:
        # If amount is net, gross it up
        gross_amount = amount / (1 - settings.PPH_23_RATE)
        return gross_amount * settings.PPH_23_RATE


def determine_tax_type(slip_type: str, description: str = None) -> str:
    """
    Determine which tax type applies based on slip type and description
    """
    description = (description or "").lower()
    
    # PPh 21 indicators (salary/employment related)
    pph_21_keywords = ['gaji', 'salary', 'honorarium', 'consultant fee', 'professional fee']
    if any(keyword in description for keyword in pph_21_keywords):
        return 'pph_21'
    
    # PPh 23 indicators (services/royalties)
    pph_23_keywords = ['service', 'jasa', 'royalty', 'sewa', 'rent', 'commission']
    if any(keyword in description for keyword in pph_23_keywords):
        return 'pph_23'
    
    # Default to PPN for general transactions
    return 'ppn'


async def create_tax_record(db: AsyncSession, slip: Slip) -> TaxRecord:
    """
    Create tax record for a reconciled slip
    """
    # Check if tax record already exists
    existing = await db.execute(
        select(TaxRecord).where(TaxRecord.slip_id == slip.id)
    )
    existing_record = existing.scalar_one_or_none()
    
    if existing_record:
        return existing_record
    
    # Determine tax type
    tax_type = determine_tax_type(slip.slip_type.value, slip.description)
    
    # Calculate tax amounts
    amount = slip.amount or 0.0
    ppn_amount = 0.0
    pph_21_amount = 0.0
    pph_23_amount = 0.0
    taxable_base = amount
    tax_rate = 0.0
    
    if tax_type == 'ppn':
        ppn_amount = calculate_ppn(amount)
        tax_rate = settings.PPN_RATE
    elif tax_type == 'pph_21':
        # Assume monthly, calculate annual estimate
        pph_21_amount = calculate_pph_21(amount * 12) / 12
        tax_rate = 0.05  # Base rate
    elif tax_type == 'pph_23':
        pph_23_amount = calculate_pph_23(amount)
        tax_rate = settings.PPH_23_RATE
    
    tax_record = TaxRecord(
        slip_id=slip.id,
        ppn_amount=ppn_amount,
        pph_21_amount=pph_21_amount,
        pph_23_amount=pph_23_amount,
        taxable_base=taxable_base,
        tax_rate=tax_rate
    )
    
    db.add(tax_record)
    await db.flush()
    
    return tax_record


async def process_tax_for_reconciled_slips(db: AsyncSession) -> int:
    """
    Process tax calculations for all matched slips
    Returns count of processed records
    """
    # Get all matched reconciliations without tax records
    query = (
        select(Slip)
        .join(Reconciliation)
        .where(Reconciliation.status == ReconciliationStatus.MATCHED)
        .outerjoin(TaxRecord)
        .where(TaxRecord.id.is_(None))
    )
    
    result = await db.execute(query)
    slips = list(result.scalars().all())
    
    count = 0
    for slip in slips:
        await create_tax_record(db, slip)
        count += 1
    
    await db.commit()
    
    return count


async def export_tax_report(
    db: AsyncSession,
    start_date: datetime = None,
    end_date: datetime = None,
    format: str = 'excel'
) -> bytes:
    """
    Export tax report to Excel or CSV
    """
    query = (
        select(TaxRecord, Slip)
        .join(Slip)
        .join(Reconciliation)
        .where(Reconciliation.status == ReconciliationStatus.MATCHED)
    )
    
    if start_date:
        query = query.where(Slip.date >= start_date)
    if end_date:
        query = query.where(Slip.date <= end_date)
    
    result = await db.execute(query)
    rows = result.all()
    
    # Prepare data
    data = []
    for tax_record, slip in rows:
        data.append({
            'Slip ID': slip.id,
            'Date': slip.date.strftime('%Y-%m-%d') if slip.date else '',
            'Vendor': slip.vendor_name,
            'Amount': slip.amount,
            'Tax Type': determine_tax_type(slip.slip_type.value, slip.description),
            'PPN': tax_record.ppn_amount,
            'PPh 21': tax_record.pph_21_amount,
            'PPh 23': tax_record.pph_23_amount,
            'Total Tax': tax_record.ppn_amount + tax_record.pph_21_amount + tax_record.pph_23_amount,
            'Taxable Base': tax_record.taxable_base
        })
    
    df = pd.DataFrame(data)
    
    # Export
    if format == 'excel':
        output = pd.ExcelWriter('output.xlsx', engine='openpyxl')
        df.to_excel(output, index=False, sheet_name='Tax Report')
        # Get bytes
        import io
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Tax Report')
        return buffer.getvalue()
    else:
        return df.to_csv(index=False).encode('utf-8')


async def generate_spt_data(db: AsyncSession, period: str) -> dict:
    """
    Generate SPT-compatible data for e-Filing
    period format: YYYYMM
    """
    year = int(period[:4])
    month = int(period[4:])
    
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1)
    else:
        end_date = datetime(year, month + 1, 1)
    
    # Get tax records for period
    query = (
        select(TaxRecord, Slip)
        .join(Slip)
        .where(Slip.date >= start_date)
        .where(Slip.date < end_date)
    )
    
    result = await db.execute(query)
    rows = result.all()
    
    # Aggregate by tax type
    total_ppn = sum(r[0].ppn_amount for r in rows)
    total_pph_21 = sum(r[0].pph_21_amount for r in rows)
    total_pph_23 = sum(r[0].pph_23_amount for r in rows)
    
    spt_data = {
        'period': period,
        'total_transactions': len(rows),
        'ppn': {
            'amount': total_ppn,
            'rate': settings.PPN_RATE
        },
        'pph_21': {
            'amount': total_pph_21
        },
        'pph_23': {
            'amount': total_pph_23,
            'rate': settings.PPH_23_RATE
        },
        'grand_total_tax': total_ppn + total_pph_21 + total_pph_23
    }
    
    return spt_data
