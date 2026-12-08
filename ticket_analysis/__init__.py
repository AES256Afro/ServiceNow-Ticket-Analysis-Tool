"""ServiceNow Ticket Analysis Tool: rules-based classification and exploration of incident exports."""
import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
DEFAULT_RULES_DIR = PACKAGE_DIR / 'rules'
# Overridable so scripted runs (screenshots) leave the user's cached runs and "Reopen last files" alone.
CACHE_DIR = Path(os.environ.get('TICKET_ANALYSIS_CACHE') or PROJECT_DIR / '.cache')

APP_NAME = 'ServiceNow Ticket Analysis Tool'
__version__ = '1.1.0'
