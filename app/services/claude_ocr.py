import anthropic
from typing import Optional
from app.core.config import settings

client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


OCR_PROMPT = """You are an expert OCR assistant. Analyze this slip/payment document image carefully.

Extract ALL text from the image, including:
- Printed text
- Handwritten text (do your best to interpret handwriting)
- Numbers, dates, amounts
- Vendor/company names
- Any stamps or seals

Return the extracted text in a clean, organized format. Also provide:
1. A confidence score (0.0 to 1.0) for the overall OCR quality
2. List any sections that were difficult to read or had low confidence

Format your response as JSON:
{
    "extracted_text": "full text content here",
    "confidence_score": 0.95,
    "low_confidence_sections": ["section1", "section2"],
    "document_type_guess": "payment_slip|travel_slip|receipt|invoice|other"
}"""

FIELD_EXTRACTION_PROMPT = """You are an expert data extraction assistant for Indonesian tax documents.

Extract the following fields from the document text and return as JSON:

Required fields:
- date: Transaction date (format: YYYY-MM-DD)
- vendor_name: Company or person name
- amount: Total amount (numeric, without currency symbol)
- tax_amount: Tax amount if shown (numeric)
- slip_type: "payment" | "travel" | "other"
- payment_method: "cash" | "transfer" | "credit_card" | "other"
- description: Brief description of the transaction
- currency: "IDR" | "USD" | "other"

Additional fields if available:
- invoice_number
- receipt_number
- npwp (tax ID)
- address

Return ONLY valid JSON with this structure:
{
    "date": "YYYY-MM-DD",
    "vendor_name": "...",
    "amount": 0.00,
    "tax_amount": 0.00,
    "slip_type": "...",
    "payment_method": "...",
    "description": "...",
    "currency": "...",
    "invoice_number": "...",
    "npwp": "..."
}

If a field cannot be determined, use null for that field."""


async def perform_ocr(base64_image: str) -> dict:
    """
    Perform OCR using Claude API
    Returns extracted text with confidence score
    """
    message = await client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": base64_image
                        }
                    },
                    {
                        "type": "text",
                        "text": OCR_PROMPT
                    }
                ]
            }
        ]
    )
    
    # Parse response
    response_text = message.content[0].text
    
    # Extract JSON from response
    import json
    import re
    
    # Find JSON in response
    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
    if json_match:
        result = json.loads(json_match.group())
    else:
        result = {
            "extracted_text": response_text,
            "confidence_score": 0.5,
            "low_confidence_sections": [],
            "document_type_guess": "other"
        }
    
    return result


async def extract_fields(ocr_text: str) -> dict:
    """
    Extract structured fields from OCR text using Claude
    """
    message = await client.messages.create(
        model=settings.CLAUDE_MODEL,
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"{FIELD_EXTRACTION_PROMPT}\n\nDocument text to analyze:\n{ocr_text}"
                    }
                ]
            }
        ]
    )
    
    response_text = message.content[0].text
    
    # Parse JSON response
    import json
    import re
    
    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
    if json_match:
        result = json.loads(json_match.group())
    else:
        result = {}
    
    return result


async def process_document(base64_image: str) -> tuple[dict, dict]:
    """
    Full document processing pipeline:
    1. OCR the image
    2. Extract structured fields
    
    Returns: (ocr_result, extracted_fields)
    """
    # Step 1: OCR
    ocr_result = await perform_ocr(base64_image)
    
    # Step 2: Extract fields
    extracted_fields = await extract_fields(ocr_result.get("extracted_text", ""))
    
    return ocr_result, extracted_fields
