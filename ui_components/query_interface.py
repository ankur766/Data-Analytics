"""
Enhanced Query Interface Component
Provides user choice between visualization and text-only responses
"""
import streamlit as st
import pandas as pd
from typing import Dict, Any, Optional, Tuple


class QueryInterface:
    """Enhanced query interface with user visualization preferences"""
    
    def __init__(self):
        self.response_types = {
            'auto': '🤖 Let AI Decide',
            'visualization': '📊 With Visualization', 
            'text_only': '📝 Text Only'
        }
    
    def render_query_section(self, available_datasets: list) -> Tuple[str, str, Dict[str, Any]]:
        """
        Render the enhanced query section with user choices
        
        Returns:
            Tuple of (query_text, response_preference, query_options)
        """
        st.markdown("### 💬 Query Your Data")
        
        # Show available datasets
        if available_datasets:
            st.success(f"✓ {len(available_datasets)} dataset(s) available")
            with st.expander("📋 View Available Datasets"):
                for dataset in available_datasets:
                    st.write(f"• **{dataset.get('filename', 'Unknown')}** ({dataset.get('row_count', 0):,} rows)")
        else:
            st.info("📤 Upload a dataset first to get started")
            return "", "auto", {}
        
        # Query input
        query_text = st.text_area(
            "🔍 Ask your question",
            placeholder="e.g., Find the total transaction amount per customer occupation",
            height=100,
            help="Enter your data analysis question in natural language",
            key="enhanced_query_input"
        )
        
        # Response preference selection
        st.markdown("#### 🎯 How would you like your answer?")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button(
                "🤖 Let AI Decide",
                help="AI will determine the best response format",
                use_container_width=True,
                type="secondary"
            ):
                return query_text.strip(), "auto", self._get_query_options()
        
        with col2:
            if st.button(
                "📊 With Visualization", 
                help="Always include charts and graphs",
                use_container_width=True,
                type="primary"
            ):
                return query_text.strip(), "visualization", self._get_query_options()
        
        with col3:
            if st.button(
                "📝 Text Only",
                help="Just give me the answer in text",
                use_container_width=True,
                type="secondary"
            ):
                return query_text.strip(), "text_only", self._get_query_options()
        
        # Advanced options (collapsed by default)
        with st.expander("⚙️ Advanced Options"):
            query_options = self._render_advanced_options()
        
        # If no advanced options selected, use defaults
        if 'query_options' not in locals():
            query_options = self._get_query_options()
        
        return "", "auto", query_options
    
    def _render_advanced_options(self) -> Dict[str, Any]:
        """Render advanced query options"""
        
        col1, col2 = st.columns(2)
        
        with col1:
            include_sql = st.checkbox(
                "Show SQL Query", 
                value=True,
                help="Display the generated SQL query"
            )
            
            include_raw_data = st.checkbox(
                "Show Raw Data",
                value=False, 
                help="Include raw query results in response"
            )
        
        with col2:
            max_rows = st.number_input(
                "Max Rows to Display",
                min_value=10,
                max_value=10000,
                value=1000,
                step=100,
                help="Maximum number of rows to return"
            )
            
            cache_preference = st.selectbox(
                "Cache Usage",
                ["Auto", "Force Fresh", "Cache Only"],
                help="How to handle cached results"
            )
        
        return {
            "include_sql": include_sql,
            "include_raw_data": include_raw_data,
            "max_rows": max_rows,
            "cache_preference": cache_preference.lower().replace(" ", "_")
        }
    
    def _get_query_options(self) -> Dict[str, Any]:
        """Get default query options"""
        return {
            "include_sql": True,
            "include_raw_data": False,
            "max_rows": 1000,
            "cache_preference": "auto"
        }
    
    def show_preference_feedback(self, chosen_preference: str, llm_recommendation: str = None):
        """Show feedback about user's choice vs AI recommendation"""
        
        if chosen_preference == "auto":
            if llm_recommendation:
                st.info(f"🤖 AI recommends: {llm_recommendation}")
            return
        
        preference_icons = {
            'visualization': '📊',
            'text_only': '📝'
        }
        
        icon = preference_icons.get(chosen_preference, '❓')
        st.success(f"{icon} You chose: {chosen_preference.replace('_', ' ').title()}")
        
        if llm_recommendation and llm_recommendation != chosen_preference:
            st.info(f"💡 AI would have suggested: {llm_recommendation}")
    
    def render_query_examples(self):
        """Render example queries for user inspiration"""
        
        st.markdown("#### 💡 Example Queries")
        
        examples = {
            "📊 Visualization Examples": [
                "Show top 10 products by revenue",
                "Display sales trends over the last 6 months", 
                "Compare performance across different regions",
                "Visualize customer distribution by age groups"
            ],
            "📝 Text-Only Examples": [
                "What is the total transaction amount?",
                "How many customers do we have?",
                "What was the highest single transaction?",
                "Count of orders placed today"
            ]
        }
        
        for category, queries in examples.items():
            with st.expander(category):
                for query in queries:
                    if st.button(f"📋 {query}", key=f"example_{query[:20]}", help="Click to use this query"):
                        st.session_state.example_query = query
                        st.rerun()
    
    def get_example_query(self) -> Optional[str]:
        """Get selected example query"""
        return st.session_state.get('example_query')