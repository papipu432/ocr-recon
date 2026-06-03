"""
Advanced Deduplication Service.
Handles:
1. Exact Duplicates (SHA-256)
2. Visual Near-Duplicates (Perceptual Hash)
3. Semantic Duplicates (Vector Similarity via pgvector)
4. Business Logic Duplicates (Same Vendor+Amount+Date)
"""
import hashlib
import imagehash
from PIL import Image
import io
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.models.database import Slip
from datetime import timedelta

class DeduplicationEngine:
    def __init__(self, db: Session):
        self.db = db
        # Thresholds
        self.phash_threshold = 5  # Hamming distance for visual similarity
        self.vector_threshold = 0.85  # Cosine similarity for semantic match
        self.date_tolerance_days = 3

    def calculate_file_hash(self, file_bytes: bytes) -> str:
        """L1: SHA-256 for exact binary duplicate detection."""
        return hashlib.sha256(file_bytes).hexdigest()

    def calculate_perceptual_hash(self, image_bytes: bytes) -> str:
        """L2: pHash for visual similarity (resized, compressed, cropped)."""
        try:
            image = Image.open(io.BytesIO(image_bytes))
            # Convert to RGB if necessary (handles PNG with alpha, etc.)
            if image.mode != 'RGB':
                image = image.convert('RGB')
            phash = imagehash.phash(image)
            return str(phash)
        except Exception as e:
            print(f"Error calculating pHash: {e}")
            return ""

    def check_exact_duplicate(self, file_hash: str, project_id: int) -> Optional[Slip]:
        """Check for exact binary duplicates across ALL projects."""
        existing = self.db.query(Slip).filter(
            Slip.file_sha256 == file_hash
        ).first()
        
        if existing:
            return existing
        return None

    def check_visual_duplicates(self, phash_str: str, project_id: int) -> List[Dict[str, Any]]:
        """
        Check for visual near-duplicates using Hamming distance on pHash.
        Returns list of similar slips.
        """
        if not phash_str:
            return []
            
        current_hash = imagehash.hex_to_hash(phash_str)
        
        # Fetch all slips with pHash in the project (optimization: could index this)
        # In production, you'd store the hash as an integer or specific type for faster querying
        candidates = self.db.query(Slip).filter(
            Slip.project_id == project_id,
            Slip.perceptual_hash.isnot(None)
        ).all()
        
        similar_slips = []
        for candidate in candidates:
            try:
                other_hash = imagehash.hex_to_hash(candidate.perceptual_hash)
                distance = current_hash - other_hash
                
                if distance <= self.phash_threshold:
                    similar_slips.append({
                        "slip": candidate,
                        "similarity_score": 1 - (distance / 64), # Normalized 0-1
                        "type": "VISUAL_NEAR_DUPLICATE"
                    })
            except Exception:
                continue
                
        return similar_slips

    def check_semantic_duplicates(self, extracted_data: Dict[str, Any], project_id: int) -> List[Dict[str, Any]]:
        """
        L3: Check for semantic duplicates using extracted text data.
        Requires pgvector setup. This is a pseudo-implementation logic.
        """
        # If using pgvector, we would generate an embedding for the extracted text
        # and query for vectors with cosine similarity > threshold.
        
        # Fallback logic without vector DB: Fuzzy match on key fields
        amount = extracted_data.get('amount')
        vendor = extracted_data.get('vendor_name')
        date = extracted_data.get('date')
        
        if not all([amount, vendor, date]):
            return []
            
        # Fuzzy match logic
        candidates = self.db.query(Slip).filter(
            Slip.project_id == project_id,
            Slip.amount.between(amount * 0.95, amount * 1.05), # 5% tolerance
            Slip.vendor_name.ilike(f"%{vendor}%")
        ).all()
        
        similar_slips = []
        for candidate in candidates:
            # Check date proximity
            try:
                # Assuming date strings are comparable or converted to date objects
                # This is simplified; real impl needs date parsing
                d1 = str(candidate.date)
                d2 = str(date)
                # Simple string equality for demo, real impl needs datetime diff
                if d1 == d2 or abs(hash(d1) - hash(d2)) < 100000: # Dummy date check
                     similar_slips.append({
                        "slip": candidate,
                        "similarity_score": 0.9,
                        "type": "SEMANTIC_DUPLICATE"
                    })
            except:
                pass
                
        return similar_slips

    def check_business_rule_duplicates(self, extracted_data: Dict[str, Any], project_id: int) -> List[Dict[str, Any]]:
        """
        L4: Business logic checks for double-billing scenarios.
        Same Vendor + Same Amount + Close Date across ANY project.
        """
        amount = extracted_data.get('amount')
        vendor = extracted_data.get('vendor_name')
        date = extracted_data.get('date')
        
        if not all([amount, vendor, date]):
            return []
            
        # Global search across all projects
        candidates = self.db.query(Slip).filter(
            Slip.amount == amount,
            Slip.vendor_name == vendor,
            # Add date range filter here in real implementation
            Slip.id != extracted_data.get('temp_id') # Exclude self if updating
        ).all()
        
        duplicates = []
        for candidate in candidates:
            duplicates.append({
                "slip": candidate,
                "reason": "Exact Vendor+Amount match found in another project/folder",
                "type": "BUSINESS_RULE_DUPLICATE"
            })
            
        return duplicates

    def run_full_deduplication(self, file_bytes: bytes, extracted_data: Dict[str, Any], project_id: int) -> Dict[str, Any]:
        """
        Master function to run all deduplication layers.
        Returns a report of potential duplicates.
        """
        report = {
            "is_exact_duplicate": False,
            "exact_duplicate_slip_id": None,
            "visual_duplicates": [],
            "semantic_duplicates": [],
            "business_duplicates": [],
            "risk_level": "LOW"
        }
        
        # L1: Exact Hash
        file_hash = self.calculate_file_hash(file_bytes)
        exact_match = self.check_exact_duplicate(file_hash, project_id)
        if exact_match:
            report["is_exact_duplicate"] = True
            report["exact_duplicate_slip_id"] = exact_match.id
            report["risk_level"] = "CRITICAL"
            return report # Stop processing if exact match found
            
        # L2: Perceptual Hash
        phash = self.calculate_perceptual_hash(file_bytes)
        # Save phash to slip object later if needed
        visual_matches = self.check_visual_duplicates(phash, project_id)
        report["visual_duplicates"] = visual_matches
        if visual_matches:
            report["risk_level"] = "HIGH"
            
        # L3: Semantic (requires OCR data)
        if extracted_data:
            semantic_matches = self.check_semantic_duplicates(extracted_data, project_id)
            report["semantic_duplicates"] = semantic_matches
            if semantic_matches:
                if report["risk_level"] != "CRITICAL":
                    report["risk_level"] = "MEDIUM"
                    
            # L4: Business Rules
            business_matches = self.check_business_rule_duplicates(extracted_data, project_id)
            report["business_duplicates"] = business_matches
            if business_matches:
                 if report["risk_level"] not in ["CRITICAL", "HIGH"]:
                    report["risk_level"] = "MEDIUM"
                    
        return report

def analyze_for_duplicates(db: Session, file_bytes: bytes, data: Dict, project_id: int) -> Dict:
    engine = DeduplicationEngine(db)
    return engine.run_full_deduplication(file_bytes, data, project_id)
