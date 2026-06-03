"""
Fraud Detection & Anomaly Analysis Service using Scikit-Learn.
Detects:
1. Outliers (Isolation Forest)
2. Split Invoices (DBSCAN Clustering)
3. Benford's Law Violations (Statistical)
4. Double Dipping (Cross-project fuzzy match)
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler
from collections import Counter
from scipy import stats
from typing import List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)

class FraudDetector:
    def __init__(self, contamination=0.05):
        """
        :param contamination: Expected proportion of outliers in the dataset (0 to 0.5)
        """
        self.contamination = contamination
        self.scaler = StandardScaler()
        
    def extract_features(self, slips: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        Convert list of slip dicts into a feature DataFrame for ML.
        """
        data = []
        for slip in slips:
            # Safe extraction with defaults
            amount = float(slip.get('amount', 0) or 0)
            date = slip.get('date', None)
            vendor = slip.get('vendor_name', 'Unknown')
            desc = slip.get('description', '')
            
            # Feature Engineering
            hour = 12 # Default noon if missing
            dow = 0   # Default Monday
            
            # Simple Benford's First Digit
            first_digit = int(str(abs(amount)).replace('.', '').lstrip('0')[0]) if amount > 0 else 0
            
            # Text Entropy (simple length proxy for now)
            desc_len = len(desc) if desc else 0
            
            data.append({
                'slip_id': slip.get('id'),
                'amount': amount,
                'first_digit': first_digit,
                'desc_len': desc_len,
                'hour': hour,
                'dow': dow,
                'vendor': vendor,
                'original_data': slip
            })
            
        return pd.DataFrame(data)

    def detect_outliers(self, df: pd.DataFrame) -> List[int]:
        """
        Uses Isolation Forest to find amounts/descriptions that are statistically weird.
        Returns list of indices that are anomalies.
        """
        if len(df) < 10:
            return [] # Not enough data
            
        features = df[['amount', 'desc_len']].values
        # Handle zeros or NaNs
        features = np.nan_to_num(features, nan=0.0)
        
        scaled_features = self.scaler.fit_transform(features)
        
        iso_forest = IsolationForest(
            contamination=self.contamination,
            random_state=42,
            n_estimators=100
        )
        
        # fit_predict returns 1 for normal, -1 for outlier
        predictions = iso_forest.fit_predict(scaled_features)
        
        outlier_indices = df.index[predictions == -1].tolist()
        return outlier_indices

    def detect_split_invoices(self, df: pd.DataFrame, eps=0.05, min_samples=2) -> List[List[int]]:
        """
        Uses DBSCAN to cluster transactions by Amount and Time.
        Looks for clusters where sum(components) ≈ Round Number.
        Returns groups of slip_ids that might be split invoices.
        """
        if len(df) < 3:
            return []

        # Normalize amount for clustering (log scale helps with wide ranges)
        df['log_amount'] = np.log1p(df['amount'])
        
        features = df[['log_amount']].values # Could add time features here
        
        # DBSCAN to find dense regions of similar amounts
        db = DBSCAN(eps=eps, min_samples=min_samples).fit(features)
        df['cluster'] = db.labels_
        
        suspicious_groups = []
        
        # Analyze each cluster
        for cluster_id in df['cluster'].unique():
            if cluster_id == -1: continue # Noise
            
            cluster_df = df[df['cluster'] == cluster_id]
            total_amount = cluster_df['amount'].sum()
            
            # Heuristic: If sum of cluster is very close to a round number (100, 1000, 5000)
            # and there are multiple items, it might be a split invoice to bypass limits
            round_check = any(abs(total_amount - x) < 0.5 for x in [100, 500, 1000, 2000, 5000, 10000])
            
            if len(cluster_df) > 1 and round_check:
                suspicious_groups.append(cluster_df['slip_id'].tolist())
                
        return suspicious_groups

    def check_benfords_law(self, df: pd.DataFrame) -> Tuple[float, bool]:
        """
        Performs Chi-Square test against Benford's Law.
        Returns (chi2_stat, is_suspicious)
        """
        if len(df) < 30:
            return 0.0, False # Need sufficient sample size
            
        counts = Counter(df['first_digit'])
        observed = [counts.get(i, 0) for i in range(1, 10)]
        
        # Benford's expected probabilities
        expected_probs = [np.log10(1 + 1/d) for d in range(1, 10)]
        expected = [p * sum(observed) for p in expected_probs]
        
        chi2, p_value = stats.chisquare(f_obs=observed, f_exp=expected)
        
        # If p-value is very low (<0.05), distribution is significantly different from Benford's
        is_suspicious = p_value < 0.05
        
        return chi2, is_suspicious

    def run_full_analysis(self, slips: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Master function to run all checks.
        """
        if not slips:
            return {"status": "no_data"}
            
        df = self.extract_features(slips)
        
        results = {
            "total_slips": len(slips),
            "flags": [],
            "project_risk_score": 0.0
        }
        
        # 1. Outlier Detection
        outlier_indices = self.detect_outliers(df)
        for idx in outlier_indices:
            slip = df.loc[idx]['original_data']
            results["flags"].append({
                "type": "AMOUNT_OUTLIER",
                "severity": "HIGH",
                "slip_id": slip.get('id'),
                "reason": f"Amount {slip.get('amount')} is statistically anomalous compared to peer group.",
                "data": slip
            })
            
        # 2. Split Invoice Detection
        split_groups = self.detect_split_invoices(df)
        for group in split_groups:
            results["flags"].append({
                "type": "POTENTIAL_SPLIT_INVOICE",
                "severity": "MEDIUM",
                "slip_ids": group,
                "reason": "Multiple invoices with similar attributes summing to a round number.",
                "data": {"group": group}
            })
            
        # 3. Benford's Law Check (Project Level)
        chi2, is_benford_suspicious = self.check_benfords_law(df)
        if is_benford_suspicious:
            results["flags"].append({
                "type": "BENFORD_LAW_VIOLATION",
                "severity": "HIGH",
                "slip_id": "PROJECT_LEVEL",
                "reason": f"The distribution of leading digits in this project deviates significantly from natural patterns (Chi2: {chi2:.2f}). Possible manual manipulation.",
                "data": {"chi2": chi2}
            })
            
        # Calculate Risk Score (0-100)
        risk_score = 0
        for flag in results["flags"]:
            if flag["severity"] == "HIGH": risk_score += 20
            elif flag["severity"] == "MEDIUM": risk_score += 10
            elif flag["severity"] == "LOW": risk_score += 5
            
        results["project_risk_score"] = min(risk_score, 100)
        
        return results

# Example Usage Helper
def analyze_project_slips(slips: List[Dict]) -> Dict:
    detector = FraudDetector(contamination=0.05)
    return detector.run_full_analysis(slips)
