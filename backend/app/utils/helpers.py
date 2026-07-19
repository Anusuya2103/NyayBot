import re
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import hashlib
import json

def generate_correlation_id() -> str:
    """Generate a unique correlation ID"""
    return str(uuid.uuid4())

def sanitize_html(html: str) -> str:
    """Sanitize HTML content"""
    import html
    return html.escape(html)

def extract_phone_number(text: str) -> Optional[str]:
    """Extract phone number from text"""
    # Indian phone number pattern
    pattern = r'(\+91|0)?\s*[6-9]\d{9}'
    match = re.search(pattern, text)
    if match:
        return match.group()
    return None

def extract_email(text: str) -> Optional[str]:
    """Extract email from text"""
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    match = re.search(pattern, text)
    if match:
        return match.group()
    return None

def is_valid_pincode(pincode: str) -> bool:
    """Validate Indian PIN code"""
    return bool(re.match(r'^[1-9][0-9]{5}$', pincode))

def get_current_timestamp() -> datetime:
    """Get current UTC timestamp"""
    return datetime.now(timezone.utc)

def format_datetime(dt: datetime) -> str:
    """Format datetime for output"""
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")

def truncate_text(text: str, max_length: int = 500) -> str:
    """Truncate text to max length"""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."

def hash_text(text: str) -> str:
    """Generate SHA-256 hash of text"""
    return hashlib.sha256(text.encode()).hexdigest()

def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage"""
    # Remove any path components
    filename = filename.replace('/', '_').replace('\\', '_')
    # Remove any other problematic characters
    filename = re.sub(r'[^a-zA-Z0-9_.-]', '_', filename)
    return filename

def parse_json_safe(text: str) -> Optional[Dict[str, Any]]:
    """Parse JSON safely, return None if invalid"""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None

def merge_dicts(dict1: Dict, dict2: Dict, deep: bool = True) -> Dict:
    """Merge two dictionaries"""
    result = dict1.copy()
    for key, value in dict2.items():
        if deep and key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value, deep)
        else:
            result[key] = value
    return result