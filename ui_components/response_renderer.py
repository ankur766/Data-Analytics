"""
Response Renderer Component  
Handles rendering of different response types (visualization vs text-only)
"""
import streamlit as st
import pandas as pd
from typing import Dict, Any, Optional
import plotly.graph_objects as go


class ResponseRenderer:
    """Renders query responses based on type and user preferences"""
    
    def __init__(self):
        self.response_handlers = {
            'visualization': self._render_visualization_response,
            'text_only': self._render_text_only_response,
            'auto': self._render_auto_response
        }
    
    def render_response(self, result: Dict[str, Any], user_preference: str = "auto") -> None:
        """
        Main method to render query response
        
        Args:
            result: Workflow execution result
            user_preference: User's chosen response type
        """
        
        if not result or not result.get('success'):
            self._render_error_response(result)
            return
        
        # Get the actual result data
        analytics_result = result.get('result', {})
        
        if not analytics_result.get('success'):
            self._render_error_response(analytics_result)
            return
        
        # Show execution info
        self._render_execution_info(analytics_result, user_preference)
        
        # Render based on actual response type or user preference
        actual_response_type = analytics_result.get('response_type', 'auto')
        
        # Use user preference if specified, otherwise use actual response type
        render_type = user_preference if user_preference != "auto" else actual_response_type
        
        # Call appropriate renderer
        renderer = self.response_handlers.get(render_type, self._render_auto_response)
        renderer(analytics_result, user_preference)
    
    def _render_execution_info(self, result: Dict[str, Any], user_preference: str):
        """Render execution information and LLM decision details"""
        
        st.markdown("## 📊 Query Results")
        
        # User choice vs AI recommendation
        llm_decision = result.get('llm_decision', {})
        actual_response_type = result.get('response_type', 'auto')
        
        col1, col2 = st.columns(2)
        
        with col1:
            if user_preference == "auto":
                ai_choice = "Visualization" if llm_decision.get('needs_visualization') else "Text Only"
                st.info(f"🤖 **AI Choice:** {ai_choice}")
            else:
                user_choice = user_preference.replace('_', ' ').title()
                st.success(f"👤 **Your Choice:** {user_choice}")
        
        with col2:
            if llm_decision.get('confidence_score'):
                confidence = float(llm_decision['confidence_score'])
                st.metric("🎯 AI Confidence", f"{confidence:.2f}")
        
        # Show LLM reasoning
        if llm_decision.get('reasoning'):
            with st.expander("🧠 AI Reasoning", expanded=False):
                st.write(llm_decision['reasoning'])
        
        # Execution metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            cached = result.get('cached', False)
            st.metric("📚 Source", "Cache" if cached else "Fresh")
        
        with col2:
            rows = result.get('results', {}).get('row_count', 0)
            st.metric("📄 Rows", f"{rows:,}")
        
        with col3:
            cols = len(result.get('results', {}).get('columns', []))
            st.metric("📋 Columns", cols)
        
        with col4:
            exec_time = result.get('results', {}).get('execution_time_ms', 0)
            st.metric("⏱️ Time", f"{exec_time}ms")
    
    def _render_visualization_response(self, result: Dict[str, Any], user_preference: str):
        """Render response with visualization"""
        
        # Show SQL query
        if result.get('sql_query'):
            with st.expander("🔍 SQL Query", expanded=False):
                st.code(result['sql_query'], language='sql')
        
        # Show visualization
        visualization = result.get('visualization', {})
        chart_html = visualization.get('chart_html', '')
        
        if chart_html and chart_html.strip():
            st.markdown("### 📊 Visualization")
            
            # Enhanced HTML for better rendering
            enhanced_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>
                    body {{ 
                        margin: 0; 
                        padding: 10px; 
                        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
                    }}
                    .plotly-graph-div {{ 
                        width: 100% !important; 
                        height: 500px !important; 
                    }}
                </style>
            </head>
            <body>
                {self._clean_html(chart_html)}
            </body>
            </html>
            """
            
            try:
                st.components.v1.html(enhanced_html, height=600, scrolling=False)
                
                chart_type = visualization.get('chart_type', 'unknown')
                st.caption(f"📈 Chart Type: {chart_type.title()}")
                
            except Exception as e:
                st.error(f"❌ Chart rendering error: {e}")
                self._render_fallback_table(result)
        else:
            st.warning("⚠️ No visualization generated")
            self._render_fallback_table(result)
        
        # Show AI narrative
        self._render_narrative(result)
        
        # Show raw data if requested
        self._render_raw_data_option(result)
    
    def _render_text_only_response(self, result: Dict[str, Any], user_preference: str):
        """Render text-only response"""
        
        # Show textual answer prominently
        textual_answer = result.get('textual_answer', '')
        
        if textual_answer:
            st.markdown("### 💬 Answer")
            
            # Style the answer box
            st.markdown(f"""
            <div style="
                background: linear-gradient(90deg, #f0f9ff 0%, #e0f2fe 100%);
                padding: 20px;
                border-radius: 10px;
                border-left: 5px solid #3b82f6;
                margin: 10px 0;
            ">
                <h4 style="margin: 0 0 10px 0; color: #1e40af;">📝 Response</h4>
                <p style="margin: 0; font-size: 16px; line-height: 1.6; color: #1f2937;">
                    {textual_answer}
                </p>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.warning("⚠️ No textual answer provided")
            self._render_fallback_summary(result)
        
        # Show SQL query
        if result.get('sql_query'):
            with st.expander("🔍 SQL Query", expanded=False):
                st.code(result['sql_query'], language='sql')
        
        # Show raw data option
        self._render_raw_data_option(result)
    
    def _render_auto_response(self, result: Dict[str, Any], user_preference: str):
        """Render response based on AI decision"""
        
        llm_decision = result.get('llm_decision', {})
        needs_viz = llm_decision.get('needs_visualization', True)
        
        if needs_viz:
            self._render_visualization_response(result, user_preference)
        else:
            self._render_text_only_response(result, user_preference)
    
    def _render_narrative(self, result: Dict[str, Any]):
        """Render AI narrative if available"""
        
        narrative = result.get('narrative', {})
        
        if narrative and narrative.get('narrative_text'):
            st.markdown("### 📝 AI Analysis")
            st.markdown(narrative['narrative_text'])
            
            # Key insights
            insights = narrative.get('key_insights', [])
            if insights:
                st.markdown("**🔍 Key Insights:**")
                for insight in insights:
                    if insight and insight.strip():
                        st.markdown(f"• {insight}")
            
            # Recommendations  
            recommendations = narrative.get('recommendations', [])
            if recommendations:
                st.markdown("**💡 Recommendations:**")
                for rec in recommendations:
                    if rec and rec.strip():
                        st.markdown(f"• {rec}")
    
    def _render_raw_data_option(self, result: Dict[str, Any]):
        """Render raw data in expandable section"""
        
        results_data = result.get('results', {}).get('data', [])
        
        if results_data:
            with st.expander(f"📊 Raw Data ({len(results_data)} rows)", expanded=False):
                df = pd.DataFrame(results_data)
                st.dataframe(df, use_container_width=True)
                
                # Download option
                csv = df.to_csv(index=False)
                st.download_button(
                    "📥 Download CSV",
                    csv,
                    "query_results.csv",
                    "text/csv",
                    key="download-csv"
                )
    
    def _render_fallback_table(self, result: Dict[str, Any]):
        """Render fallback table when visualization fails"""
        
        results_data = result.get('results', {}).get('data', [])
        
        if results_data:
            st.markdown("### 📊 Data Table")
            df = pd.DataFrame(results_data)
            st.dataframe(df, use_container_width=True)
    
    def _render_fallback_summary(self, result: Dict[str, Any]):
        """Render fallback summary when no textual answer available"""
        
        results = result.get('results', {})
        row_count = results.get('row_count', 0)
        columns = results.get('columns', [])
        
        st.markdown("### 📄 Query Summary")
        st.write(f"Query returned **{row_count:,} rows** with columns: {', '.join(columns)}")
    
    def _render_error_response(self, result: Dict[str, Any]):
        """Render error response"""
        
        error_msg = result.get('error', 'Unknown error occurred') if result else 'No result data'
        
        st.error(f"❌ **Query Failed:** {error_msg}")
        
        # Show helpful suggestions
        st.markdown("### 💡 Troubleshooting Tips")
        st.markdown("""
        - Check if your query references existing table columns
        - Verify the dataset has been uploaded successfully  
        - Try a simpler query to test connectivity
        - Contact support if the issue persists
        """)
    
    def _clean_html(self, html: str) -> str:
        """Clean HTML for better rendering"""
        
        # Remove problematic tags
        cleaned = html.replace('<html>', '').replace('</html>', '')
        cleaned = cleaned.replace('<body>', '').replace('</body>', '')
        
        return cleaned