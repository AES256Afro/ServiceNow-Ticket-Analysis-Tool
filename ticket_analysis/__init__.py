"""Helpdesk ticket analysis: rules-based classification and exploration of incident exports."""
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
DEFAULT_RULES_DIR = PACKAGE_DIR / 'rules'
CACHE_DIR = PROJECT_DIR / '.cache'

__version__ = '1.1.0'
