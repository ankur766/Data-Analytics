"""
UI Components Package
Enhanced user interface components for the analytics platform
"""

# Version info
__version__ = "1.0.0"
__author__ = "Analytics Platform Team"

# Import main UI components
from .query_interface import QueryInterface
from .response_renderer import ResponseRenderer
from .user_preferences import UserPreferences

__all__ = [
    "QueryInterface",
    "ResponseRenderer", 
    "UserPreferences"
]