"""
User Preferences Component
Manages user preferences and session state for the analytics platform
"""
import streamlit as st
from typing import Dict, Any, Optional
from datetime import datetime, timedelta


class UserPreferences:
    """Manages user preferences and session state"""
    
    def __init__(self):
        self.preference_keys = {
            'last_response_type': 'user_last_response_type',
            'query_history': 'user_query_history', 
            'favorite_queries': 'user_favorite_queries',
            'ui_settings': 'user_ui_settings'
        }
        
        # Initialize default preferences
        self._initialize_defaults()
    
    def _initialize_defaults(self):
        """Initialize default user preferences"""
        
        defaults = {
            'last_response_type': 'auto',
            'query_history': [],
            'favorite_queries': [],
            'ui_settings': {
                'show_sql': True,
                'show_execution_time': True,
                'max_history_items': 10,
                'auto_cache': True,
                'theme': 'light'
            }
        }
        
        for key, default_value in defaults.items():
            session_key = self.preference_keys[key]
            if session_key not in st.session_state:
                st.session_state[session_key] = default_value
    
    def get_last_response_type(self) -> str:
        """Get user's last chosen response type"""
        return st.session_state.get(self.preference_keys['last_response_type'], 'auto')
    
    def set_response_type(self, response_type: str):
        """Save user's response type choice"""
        st.session_state[self.preference_keys['last_response_type']] = response_type
    
    def add_to_query_history(self, query: str, response_type: str, timestamp: datetime = None):
        """Add query to user's history"""
        
        if not query.strip():
            return
        
        if timestamp is None:
            timestamp = datetime.now()
        
        history = st.session_state.get(self.preference_keys['query_history'], [])
        
        # Create history entry
        entry = {
            'query': query.strip(),
            'response_type': response_type,
            'timestamp': timestamp.isoformat(),
            'session_id': st.session_state.get('session_id', 'unknown')
        }
        
        # Remove duplicate queries
        history = [h for h in history if h['query'] != query.strip()]
        
        # Add new entry at the beginning
        history.insert(0, entry)
        
        # Limit history size
        max_items = self.get_ui_setting('max_history_items', 10)
        history = history[:max_items]
        
        st.session_state[self.preference_keys['query_history']] = history
    
    def get_query_history(self, limit: int = None) -> list:
        """Get user's query history"""
        
        history = st.session_state.get(self.preference_keys['query_history'], [])
        
        if limit:
            return history[:limit]
        
        return history
    
    def add_favorite_query(self, query: str, description: str = None):
        """Add query to favorites"""
        
        if not query.strip():
            return
        
        favorites = st.session_state.get(self.preference_keys['favorite_queries'], [])
        
        # Check if already exists
        for fav in favorites:
            if fav['query'] == query.strip():
                return  # Already in favorites
        
        # Add new favorite
        favorite = {
            'query': query.strip(),
            'description': description or query.strip()[:50] + "...",
            'added_at': datetime.now().isoformat(),
            'usage_count': 0
        }
        
        favorites.append(favorite)
        st.session_state[self.preference_keys['favorite_queries']] = favorites
    
    def get_favorite_queries(self) -> list:
        """Get user's favorite queries"""
        return st.session_state.get(self.preference_keys['favorite_queries'], [])
    
    def remove_favorite_query(self, query: str):
        """Remove query from favorites"""
        
        favorites = st.session_state.get(self.preference_keys['favorite_queries'], [])
        favorites = [fav for fav in favorites if fav['query'] != query]
        st.session_state[self.preference_keys['favorite_queries']] = favorites
    
    def increment_favorite_usage(self, query: str):
        """Increment usage count for a favorite query"""
        
        favorites = st.session_state.get(self.preference_keys['favorite_queries'], [])
        
        for fav in favorites:
            if fav['query'] == query:
                fav['usage_count'] = fav.get('usage_count', 0) + 1
                break
        
        st.session_state[self.preference_keys['favorite_queries']] = favorites
    
    def get_ui_setting(self, setting: str, default: Any = None) -> Any:
        """Get UI setting value"""
        
        ui_settings = st.session_state.get(self.preference_keys['ui_settings'], {})
        return ui_settings.get(setting, default)
    
    def set_ui_setting(self, setting: str, value: Any):
        """Set UI setting value"""
        
        ui_settings = st.session_state.get(self.preference_keys['ui_settings'], {})
        ui_settings[setting] = value
        st.session_state[self.preference_keys['ui_settings']] = ui_settings
    
    def render_preferences_sidebar(self):
        """Render user preferences in sidebar"""
        
        with st.sidebar:
            st.markdown("### ⚙️ User Preferences")
            
            # Response type default
            current_default = self.get_last_response_type()
            new_default = st.selectbox(
                "Default Response Type",
                options=['auto', 'visualization', 'text_only'],
                index=['auto', 'visualization', 'text_only'].index(current_default),
                format_func=lambda x: {
                    'auto': '🤖 Let AI Decide',
                    'visualization': '📊 With Visualization', 
                    'text_only': '📝 Text Only'
                }[x]
            )
            
            if new_default != current_default:
                self.set_response_type(new_default)
            
            # UI Settings
            st.markdown("#### 🎨 Display Settings")
            
            show_sql = st.checkbox(
                "Show SQL Queries",
                value=self.get_ui_setting('show_sql', True)
            )
            self.set_ui_setting('show_sql', show_sql)
            
            show_execution_time = st.checkbox(
                "Show Execution Metrics",
                value=self.get_ui_setting('show_execution_time', True)
            )
            self.set_ui_setting('show_execution_time', show_execution_time)
            
            # Query History
            self._render_query_history_sidebar()
            
            # Favorites
            self._render_favorites_sidebar()
    
    def _render_query_history_sidebar(self):
        """Render query history in sidebar"""
        
        history = self.get_query_history(5)  # Last 5 queries
        
        if history:
            st.markdown("#### 📚 Recent Queries")
            
            for i, entry in enumerate(history):
                query = entry['query']
                response_type = entry['response_type']
                timestamp = datetime.fromisoformat(entry['timestamp'])
                
                # Format display
                short_query = query[:30] + "..." if len(query) > 30 else query
                time_ago = self._format_time_ago(timestamp)
                
                icon = {
                    'auto': '🤖',
                    'visualization': '📊',
                    'text_only': '📝'
                }.get(response_type, '❓')
                
                if st.button(
                    f"{icon} {short_query}",
                    key=f"history_{i}",
                    help=f"Used {time_ago}\nFull query: {query}"
                ):
                    # Set this query as current
                    st.session_state.selected_history_query = query
                    st.rerun()
    
    def _render_favorites_sidebar(self):
        """Render favorite queries in sidebar"""
        
        favorites = self.get_favorite_queries()
        
        if favorites:
            st.markdown("#### ⭐ Favorite Queries")
            
            for i, fav in enumerate(favorites[:3]):  # Top 3 favorites
                query = fav['query']
                usage_count = fav.get('usage_count', 0)
                
                short_query = query[:25] + "..." if len(query) > 25 else query
                
                col1, col2 = st.columns([4, 1])
                
                with col1:
                    if st.button(
                        f"⭐ {short_query}",
                        key=f"fav_{i}",
                        help=f"Used {usage_count} times\nFull query: {query}"
                    ):
                        self.increment_favorite_usage(query)
                        st.session_state.selected_favorite_query = query
                        st.rerun()
                
                with col2:
                    if st.button("🗑️", key=f"del_fav_{i}", help="Remove favorite"):
                        self.remove_favorite_query(query)
                        st.rerun()
    
    def get_selected_history_query(self) -> Optional[str]:
        """Get query selected from history"""
        return st.session_state.get('selected_history_query')
    
    def get_selected_favorite_query(self) -> Optional[str]:
        """Get query selected from favorites"""
        return st.session_state.get('selected_favorite_query')
    
    def clear_selected_queries(self):
        """Clear selected queries from session state"""
        if 'selected_history_query' in st.session_state:
            del st.session_state['selected_history_query']
        if 'selected_favorite_query' in st.session_state:
            del st.session_state['selected_favorite_query']
    
    def _format_time_ago(self, timestamp: datetime) -> str:
        """Format timestamp as time ago"""
        
        now = datetime.now()
        diff = now - timestamp
        
        if diff.days > 0:
            return f"{diff.days} day{'s' if diff.days > 1 else ''} ago"
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f"{hours} hour{'s' if hours > 1 else ''} ago"
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f"{minutes} min ago"
        else:
            return "Just now"