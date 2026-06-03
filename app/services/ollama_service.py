import httpx
import base64
import json
import logging
from typing import Optional, List, Dict, Any
from app.core.config import settings

logger = logging.getLogger(__name__)

class OllamaService:
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.vision_model = settings.OLLAMA_VISION_MODEL
        self.logic_model = settings.OLLAMA_LOGIC_MODEL
        self.timeout = 120.0  # Long timeout for image processing

    async def _post(self, endpoint: str, payload: dict) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(f"{self.base_url}{endpoint}", json=payload)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError as e:
                logger.error(f"Ollama API error: {e}")
                raise Exception(f"Ollama service unavailable: {str(e)}")

    def _encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    async def extract_slip_data(self, image_path: str) -> Dict[str, Any]:
        """
        Step 1: Vision Extraction using qwen2-vl
        Returns structured JSON data from the slip image.
        """
        base64_image = self._encode_image(image_path)
        
        prompt = """
You are an expert accounting AI specialized in Indonesian tax documents. 
Analyze this image of a payment/travel slip (may contain handwriting).

Extract the following fields strictly:
- date (YYYY-MM-DD)
- vendor_name (string)
- total_amount (float, remove currency symbols)
- currency (string, e.g., IDR, USD)
- tax_amount (float, if visible, else null)
- description (brief summary of items)
- slip_type (classify as: 'payment', 'travel', 'invoice', 'receipt', 'other')
- confidence_score (0.0 to 1.0 based on image clarity and handwriting legibility)

Rules:
1. Output ONLY valid JSON. No markdown, no backticks, no explanations.
2. If a field is unreadable, set it to null.
3. For amounts, assume IDR if no currency is specified but context is Indonesian.
4. Be extremely careful with handwritten numbers.
        """

        payload = {
            "model": self.vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                    "images": [base64_image]
                }
            ],
            "options": {
                "temperature": 0.1,  # Low temperature for deterministic extraction
                "num_predict": 1024
            },
            "stream": False
        }

        try:
            response = await self._post("/api/generate", payload) # Using generate for simpler control or chat
            # Note: Ollama /api/chat supports images in newer versions, but /api/generate is often more stable for strict JSON
            # Let's use /api/chat structure if using latest ollama, but adjust for image format
            
            # Correction: Ollama REST API for images usually expects base64 in the message content for /api/chat
            # Let's retry with /api/chat structure which is standard for multimodal
            chat_payload = {
                "model": self.vision_model,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt,
                        "images": [base64_image]
                    }
                ],
                "options": {"temperature": 0.1},
                "stream": False
            }
            response = await self._post("/api/chat", chat_payload)
            
            content = response.get("message", {}).get("content", "")
            
            # Clean potential markdown artifacts
            content = content.replace("```json", "").replace("```", "").strip()
            
            try:
                data = json.loads(content)
                # Ensure confidence score exists
                if "confidence_score" not in data:
                    data["confidence_score"] = 0.5
                return data
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON from VLM: {content}")
                # Fallback: Return raw text with low confidence
                return {
                    "raw_text": content,
                    "confidence_score": 0.1,
                    "error": "JSON parsing failed"
                }

        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            raise

    async def analyze_reconciliation(self, slip_data: dict, gl_candidates: List[dict]) -> Dict[str, Any]:
        """
        Step 3: Reconciliation Logic using qwen2.5
        Analyzes extracted slip data against potential GL entries to find matches or discrepancies.
        """
        
        prompt = f"""
You are a senior auditor AI. Your task is to reconcile a processed slip against General Ledger (GL) entries.

SLIP DATA (Extracted from Image):
{json.dumps(slip_data, indent=2)}

CANDIDATE GL ENTRIES (Found via fuzzy search on amount/date):
{json.dumps(gl_candidates, indent=2)}

TASK:
1. Determine if there is a MATCH, MISMATCH, or MISSING entry.
2. If MATCH: Identify the specific GL entry ID.
3. If MISMATCH: Explain the discrepancy (e.g., tax difference, partial payment).
4. If MISSING: Suggest that the GL entry is missing.
5. Provide a confidence score (0-1) for your conclusion.

Output STRICTLY as JSON:
{{
    "status": "MATCH" | "MISMATCH" | "MISSING" | "DUPLICATE",
    "matched_gl_id": "id_string" or null,
    "discrepancy_reason": "string explanation",
    "confidence_score": 0.0-1.0,
    "suggested_action": "AUTO_APPROVE" | "MANUAL_REVIEW"
}}
        """

        payload = {
            "model": self.logic_model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "options": {"temperature": 0.2},
            "stream": False
        }

        try:
            response = await self._post("/api/chat", payload)
            content = response.get("message", {}).get("content", "")
            content = content.replace("```json", "").replace("```", "").strip()
            return json.loads(content)
        except Exception as e:
            logger.error(f"Reconciliation analysis failed: {e}")
            return {
                "status": "ERROR",
                "discrepancy_reason": str(e),
                "confidence_score": 0.0,
                "suggested_action": "MANUAL_REVIEW"
            }

    async def generate_markdown_summary(self, slip_data: dict) -> str:
        """
        Generate a human-readable Markdown summary from extracted data.
        """
        prompt = f"""
        Convert the following JSON slip data into a clean, professional Markdown summary for an audit file.
        Include a section for 'Extracted Details', 'Tax Implications', and 'Validation Status'.
        
        Data: {json.dumps(slip_data)}
        """
        
        payload = {
            "model": self.logic_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False
        }
        
        response = await self._post("/api/chat", payload)
        return response.get("message", {}).get("content", "")

# Singleton instance
ollama_service = OllamaService()
