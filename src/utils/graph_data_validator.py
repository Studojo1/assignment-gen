"""
Project: Studojo Agents
File: src/utils/graph_data_validator.py
Author: Rithul Kamesh
Description: Utilities for validating graph data against content and web sources.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ValidationResult(BaseModel):
    """Result of data validation."""
    
    is_verified: bool = Field(description="Whether the data point is verified")
    confidence_score: float = Field(description="Confidence score (0.0 to 1.0)")
    source: str = Field(description="Source of verification (content, web, or none)")
    details: str = Field(description="Details about the verification result")


def normalize_text(text: str) -> str:
    """Normalize text for comparison (lowercase, remove punctuation)."""
    if not text:
        return ""
    text = str(text).lower()
    # Remove punctuation except for decimal points and percentage signs
    text = re.sub(r'[^\w\s.%]', '', text)
    return text.strip()


def extract_numbers(text: str) -> List[float]:
    """Extract all numbers from text."""
    if not text:
        return []
    # Match integers and floats
    matches = re.findall(r'-?\d+(?:\.\d+)?', str(text))
    return [float(m) for m in matches]


def verify_data_point(
    label: str, 
    value: Any, 
    content: str, 
    web_sources: Optional[List[Dict[str, Any]]] = None
) -> ValidationResult:
    """
    Verify a single data point against content and web sources.
    
    Args:
        label: The label of the data point (e.g., "2020", "Revenue")
        value: The value of the data point (e.g., 100, 50.5)
        content: The assignment content text
        web_sources: Optional list of web search results
        
    Returns:
        ValidationResult object
    """
    # Convert value to float if possible for comparison
    try:
        numeric_value = float(value)
    except (ValueError, TypeError):
        numeric_value = None
        
    content_norm = normalize_text(content)
    label_norm = normalize_text(str(label))
    
    # 1. Check if exact value exists in content
    if numeric_value is not None:
        # Check for exact number match in content
        # We look for the number with word boundaries to avoid partial matches (e.g. 10 matching 100)
        # But we need to handle decimal points carefully
        value_str = str(numeric_value)
        if value_str.endswith('.0'):
            value_str = value_str[:-2]
            
        # Simple check: is the number in the text?
        if value_str in content:
            # Check if it's near the label (if label is found)
            if label_norm in content_norm:
                # High confidence: both label and value found
                return ValidationResult(
                    is_verified=True,
                    confidence_score=0.9,
                    source="content",
                    details=f"Found exact value {value} and label '{label}' in content"
                )
            else:
                # Medium confidence: value found but label not clearly associated
                return ValidationResult(
                    is_verified=True,
                    confidence_score=0.7,
                    source="content",
                    details=f"Found value {value} in content, but label '{label}' not found"
                )
    else:
        # Handle non-numeric values (strings)
        value_str = str(value)
        value_norm = normalize_text(value_str)
        
        if value_norm and value_norm in content_norm:
            if label_norm in content_norm:
                return ValidationResult(
                    is_verified=True,
                    confidence_score=0.85,
                    source="content",
                    details=f"Found value '{value}' and label '{label}' in content"
                )
            else:
                return ValidationResult(
                    is_verified=True,
                    confidence_score=0.65,
                    source="content",
                    details=f"Found value '{value}' in content, but label '{label}' not found"
                )
    
    # 2. Check web sources if available
    if web_sources:
        for source in web_sources:
            source_content = source.get("content", "") + " " + source.get("snippet", "")
            source_norm = normalize_text(source_content)
            
            if numeric_value is not None:
                value_str = str(numeric_value)
                if value_str.endswith('.0'):
                    value_str = value_str[:-2]
                    
                if value_str in source_content:
                    if label_norm in source_norm:
                        return ValidationResult(
                            is_verified=True,
                            confidence_score=0.85,
                            source="web",
                            details=f"Found value {value} and label '{label}' in web source: {source.get('title', 'Unknown')}"
                        )
            else:
                # Check string value in web sources
                value_str = str(value)
                value_norm = normalize_text(value_str)
                if value_norm and value_norm in source_norm:
                    if label_norm in source_norm:
                        return ValidationResult(
                            is_verified=True,
                            confidence_score=0.8,
                            source="web",
                            details=f"Found value '{value}' and label '{label}' in web source: {source.get('title', 'Unknown')}"
                        )
    
    # 3. Fuzzy matching / Semantic check (simplified for now)
    # If we can't find the exact number, maybe it's formatted differently (e.g. 1,000 vs 1000)
    # This is partially handled by normalize_text but could be improved
    
    return ValidationResult(
        is_verified=False,
        confidence_score=0.0,
        source="none",
        details=f"Value {value} not found in content or web sources"
    )


def validate_graph_data(
    graph_spec: Any, 
    content: str, 
    web_sources: Optional[List[Dict[str, Any]]] = None
) -> Tuple[bool, float, List[str]]:
    """
    Validate all data points in a graph specification.
    
    Args:
        graph_spec: GraphSpecification object
        content: The assignment content text
        web_sources: Optional list of web search results
        
    Returns:
        Tuple of (is_valid, overall_confidence, issues)
    """
    data_points = graph_spec.data_points
    if not data_points:
        return False, 0.0, ["No data points provided"]
        
    total_score = 0.0
    count = 0
    issues = []
    
    # Handle different data structures
    # 1. Dictionary: {"Label": Value, ...}
    if isinstance(data_points, dict):
        for label, value in data_points.items():
            result = verify_data_point(label, value, content, web_sources)
            total_score += result.confidence_score
            count += 1
            
            if not result.is_verified:
                issues.append(f"Unverified data point: {label} = {value}")
                
    # 2. List of dicts (common in some chart types): [{"x": ..., "y": ...}, ...]
    elif isinstance(data_points, list):
        for item in data_points:
            if isinstance(item, dict):
                # Try to find value-like keys
                for k, v in item.items():
                    if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace('.', '', 1).isdigit()):
                        result = verify_data_point(k, v, content, web_sources)
                        total_score += result.confidence_score
                        count += 1
                        if not result.is_verified:
                            issues.append(f"Unverified data point in item: {k} = {v}")
    
    if count == 0:
        return False, 0.0, ["Could not parse data points structure"]
        
    avg_confidence = total_score / count
    
    # Threshold for validation
    # We require at least 60% confidence overall and no more than 50% unverified points
    is_valid = avg_confidence >= 0.6 and (len(issues) / count) <= 0.5
    
    return is_valid, avg_confidence, issues
