"""
Simple Clean Streamlit App with MCP Integration
"""
import streamlit as st
import streamlit.components.v1
import asyncio
import nest_asyncio
from starter_mcp import start_mcp_workflow as start_workflow 
import pandas as pd
from database.db_client import db_client
from concurrent.futures import ThreadPoolExecutor

nest_asyncio.apply()

def run_async_safely(coro):
    """Run async coroutine safely in Streamlit"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
        else:
            return loop.run_until_complete(coro)
    except Exception:
        with ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result()

st.set_page_config(
    page_title="Data Analytics Platform",
    page_icon="📊", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Simple Clean CSS
st.markdown("""
<style>
    /* Clean White Background */
    .stApp {
        background: #ffffff;
        color: #1f2937;
    }
    
    /* Header */
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        text-align: center;
        color: #1f2937;
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        text-align: center;
        font-size: 1rem;
        color: #6b7280;
        margin-bottom: 2rem;
    }
    
    /* Cards */
    [data-testid="column"] {
        background: #f9fafb;
        padding: 1.5rem;
        border-radius: 8px;
        border: 1px solid #e5e7eb;
    }
    
    /* Buttons */
    .stButton button {
        background: #3b82f6;
        color: white;
        font-weight: 600;
        border: none;
        border-radius: 6px;
        padding: 0.5rem 1rem;
    }
    
    .stButton button:hover {
        background: #2563eb;
    }
    
    /* File Uploader */
    .stFileUploader {
        background: #f9fafb;
        border-radius: 8px;
        padding: 1rem;
        border: 2px dashed #d1d5db;
    }
    
    /* Text Area */
    .stTextArea textarea {
        background: #ffffff !important;
        border: 1px solid #d1d5db !important;
        border-radius: 6px !important;
        color: #1f2937 !important;
    }
    
    /* Metrics */
    [data-testid="stMetricValue"] {
        color: #3b82f6 !important;
        font-size: 1.5rem !important;
        font-weight: 700 !important;
    }
    
    [data-testid="stMetricLabel"] {
        color: #6b7280 !important;
        font-size: 0.875rem !important;
    }
    
    /* Messages */
    .stSuccess {
        background: #ecfdf5 !important;
        border-left: 4px solid #10b981 !important;
        color: #065f46 !important;
    }
    
    .stError {
        background: #fef2f2 !important;
        border-left: 4px solid #ef4444 !important;
        color: #991b1b !important;
    }
    
    .stWarning {
        background: #fffbeb !important;
        border-left: 4px solid #f59e0b !important;
        color: #92400e !important;
    }
    
    .stInfo {
        background: #eff6ff !important;
        border-left: 4px solid #3b82f6 !important;
        color: #1e40af !important;
    }
    
    /* Dataframe */
    .stDataFrame {
        border: 1px solid #e5e7eb;
        border-radius: 6px;
    }
    
    /* Expander */
    .streamlit-expanderHeader {
        background: #f9fafb !important;
        border-radius: 6px !important;
        border: 1px solid #e5e7eb !important;
    }
    
    /* Section Headers */
    h3, h4 {
        color: #1f2937 !important;
        font-weight: 600 !important;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">📊 Data Analytics Platform</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Upload • Query • Analyze</div>', unsafe_allow_html=True)

if 'workflow_result' not in st.session_state:
    st.session_state.workflow_result = None
if 'uploaded_file_data' not in st.session_state:
    st.session_state.uploaded_file_data = None

# Main Layout
col1, col2 = st.columns(2, gap="large")

# LEFT: Upload Section
with col1:
    st.markdown("### 📤 Upload Data")
    
    upload_file = st.file_uploader(
        "Choose a CSV file",
        type=['csv'],
        help="Upload your dataset",
        key="mcp_upload"
    )
    
    if upload_file:
        st.success(f"✓ {upload_file.name}")
        
        upload_file.seek(0)
        preview = pd.read_csv(upload_file)
        st.dataframe(preview.head(5), use_container_width=True)
        st.caption(f"{len(preview):,} rows • {len(preview.columns)} columns")
        
        if st.button("Upload Dataset", type="primary", use_container_width=True):
            with st.spinner("Uploading..."):
                try:
                    upload_file.seek(0)
                    file_bytes = upload_file.read()
                    
                    result = run_async_safely(
                        start_workflow("Upload data", {
                            "file_bytes": file_bytes,
                            "filename": upload_file.name
                        })
                    )
                    
                    st.session_state.workflow_result = result
                    st.rerun()
                except Exception as e:
                    st.error(f"Upload failed: {str(e)}")

# RIGHT: Query Section
with col2:
    st.markdown("### 💬 Query Data")
    
    # Show available datasets
    try:
        async def get_tables():
            return await db_client.get_available_tables()
        
        tables = run_async_safely(get_tables())
        
        if tables:
            st.success(f"✓ {len(tables)} dataset(s) available")
            with st.expander("View datasets"):
                for table in tables:
                    st.write(f"• {table['filename']} ({table['row_count']:,} rows)")
        else:
            st.info("Upload a dataset to get started")
    except:
        st.info("No datasets available")
    
    query_text = st.text_area(
        "Ask a question",
        placeholder="e.g., Show top 10 products by revenue",
        height=100,
        key="mcp_query"
    )
    
    col_btn1, col_btn2 = st.columns(2)
    
    with col_btn1:
        if st.button("Execute Query", type="primary", use_container_width=True):
            if query_text.strip():
                with st.spinner("Processing..."):
                    try:
                        result = run_async_safely(
                            start_workflow("Query data", {"data": query_text})
                        )
                        st.session_state.workflow_result = result
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
            else:
                st.warning("Please enter a query")
    
    # with col_btn2:
    #     if st.button("AI Analysis", use_container_width=True):
    #         if query_text.strip():
    #             with st.spinner("Analyzing..."):
    #                 try:
    #                     result = run_async_safely(
    #                         start_workflow("Intelligent analysis", {"data": query_text})
    #                     )
    #                     st.session_state.workflow_result = result
    #                     st.rerun()
    #                 except Exception as e:
    #                     st.error(f"Error: {str(e)}")
    #         else:
    #             st.warning("Please enter a query")

# RESULTS DISPLAY
if st.session_state.workflow_result:
    st.markdown("---")
    st.markdown("## Results")
    
    result = st.session_state.workflow_result
    workflow_type = result.get('selected_workflow', 'unknown')
    
    # MCP UPLOAD RESULTS
    if workflow_type == 'mcp_upload':
        upload_result = result.get('result', {})
        
        if upload_result.get('success'):
            st.success("Dataset uploaded successfully!")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Table", upload_result.get('table_name', 'N/A'))
            with col2:
                st.metric("Rows", f"{upload_result.get('row_count', 0):,}")
            with col3:
                st.metric("Columns", upload_result.get('column_count', 0))
        else:
            st.error(f"Upload failed: {upload_result.get('error', 'Unknown error')}")
    
    # MCP ANALYTICS RESULTS
    elif workflow_type == 'mcp_analytics':
        analytics_result = result.get('result', {})
        
        if analytics_result.get('success'):
            response_type = analytics_result.get('response_type', 'visualization')
            
            if response_type == 'text_only':
                # TEXT-ONLY RESPONSE
                st.success("Query executed - Text response provided!")
                
                # Show LLM decision info
                llm_decision = analytics_result.get('llm_decision', {})
                st.info(f"🤖 LLM Decision: No visualization needed (Confidence: {llm_decision.get('confidence_score', 0):.2f})")
                with st.expander("View LLM Reasoning"):
                    st.write(llm_decision.get('reasoning', 'No reasoning provided'))
                
                # Metrics
                col1, col2, col3 = st.columns(3)
                with col1:
                    cached = analytics_result.get('cached', False)
                    st.metric("Source", "Cache" if cached else "Fresh")
                with col2:
                    rows = analytics_result.get('results', {}).get('row_count', 0)
                    st.metric("Rows", f"{rows:,}")
                with col3:
                    cols = len(analytics_result.get('results', {}).get('columns', []))
                    st.metric("Columns", cols)
                
                # Display textual answer
                textual_answer = analytics_result.get('textual_answer', '')
                if textual_answer:
                    st.markdown("### Answer")
                    st.markdown(textual_answer)
                else:
                    st.warning("No textual answer provided")
                
                # Show SQL and raw data
                if analytics_result.get('sql_query'):
                    with st.expander("View SQL", expanded=False):
                        st.code(analytics_result['sql_query'], language='sql')
                
                results_data = analytics_result.get('results', {}).get('data', [])
                if results_data:
                    with st.expander("View Raw Data", expanded=False):
                        df = pd.DataFrame(results_data)
                        st.dataframe(df, use_container_width=True)
            
            else:
                # VISUALIZATION RESPONSE
                st.success("Query executed with visualization!")
                
                # Show LLM decision info
                llm_decision = analytics_result.get('llm_decision', {})
                st.info(f"🎨 LLM Decision: Visualization needed (Confidence: {llm_decision.get('confidence_score', 0):.2f})")
                with st.expander("View LLM Reasoning"):
                    st.write(llm_decision.get('reasoning', 'No reasoning provided'))
                
                # Metrics
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    cached = analytics_result.get('cached', False)
                    st.metric("Source", "Cache" if cached else "Fresh")
                with col2:
                    exec_time = analytics_result.get('results', {}).get('execution_time_ms', 0) if not cached else 0
                    st.metric("Time", f"{exec_time}ms")
                with col3:
                    rows = analytics_result.get('results', {}).get('row_count', 0)
                    st.metric("Rows", f"{rows:,}")
                with col4:
                    chart_type = analytics_result.get('visualization', {}).get('chart_type', 'N/A')
                    st.metric("Chart Type", chart_type.title())
                
                # SQL Query
                if analytics_result.get('sql_query'):
                    with st.expander("View SQL", expanded=False):
                        st.code(analytics_result['sql_query'], language='sql')
                
                # Chart visualization
                chart_html = analytics_result.get('visualization', {}).get('chart_html', '')
                
                if chart_html and chart_html.strip():
                    st.markdown("### 📊 Visualization")
                    
                    enhanced_html = f"""
                    <!DOCTYPE html>
                    <html>
                    <head>
                        <meta charset="utf-8">
                        <style>
                            body {{ margin: 0; padding: 10px; }}
                            .plotly-graph-div {{ width: 100% !important; height: 500px !important; }}
                        </style>
                    </head>
                    <body>
                        {chart_html.replace('<html>', '').replace('</html>', '').replace('<body>', '').replace('</body>', '')}
                    </body>
                    </html>
                    """
                    
                    try:
                        st.components.v1.html(enhanced_html, height=600, scrolling=False)
                    except Exception as e:
                        st.error(f"Chart error: {e}")
                else:
                    st.warning("No visualization generated")
                
                # AI Narrative
                narrative = analytics_result.get('narrative', {})
                if narrative and narrative.get('narrative_text'):
                    st.markdown("### 📝 AI Analysis")
                    st.markdown(narrative['narrative_text'])
                    
                    # Key insights
                    if narrative.get('key_insights'):
                        st.markdown("**Key Insights:**")
                        for insight in narrative['key_insights']:
                            if insight and insight.strip():
                                st.markdown(f"- {insight}")
                    
                    # Recommendations
                    if narrative.get('recommendations'):
                        st.markdown("**Recommendations:**")
                        for rec in narrative['recommendations']:
                            if rec and rec.strip():
                                st.markdown(f"- {rec}")
                
                # Results data
                results_data = analytics_result.get('results', {}).get('data', [])
                if results_data:
                    with st.expander("View Raw Data", expanded=False):
                        df = pd.DataFrame(results_data)
                        st.dataframe(df, use_container_width=True)
        else:
            st.error(f"Query failed: {analytics_result.get('error', 'Unknown error')}")
    
    # MCP INTELLIGENT RESULTS
    elif workflow_type == 'mcp_intelligent':
        intelligent_result = result.get('result', {})
        
        if intelligent_result.get('success'):
            st.success("Analysis completed!")
            
            tools_used = intelligent_result.get('tools_used', [])
            if tools_used:
                st.info(f"Tools used: {', '.join(tools_used)}")
            
            if intelligent_result.get('execution_plan'):
                with st.expander("Execution Plan", expanded=True):
                    st.markdown(intelligent_result['execution_plan'])
            
            if intelligent_result.get('final_answer'):
                st.markdown("### Answer")
                st.markdown(intelligent_result['final_answer'])
            
            if intelligent_result.get('key_insights'):
                st.markdown("**Key Insights:**")
                for insight in intelligent_result['key_insights']:
                    if insight and insight.strip():
                        st.markdown(f"- {insight}")
            
            if intelligent_result.get('next_steps'):
                st.markdown("**Next Steps:**")
                for step in intelligent_result['next_steps']:
                    if step and step.strip():
                        st.markdown(f"- {step}")
        else:
            error_msg = intelligent_result.get('error', 'Unknown error')
            st.error(f"Analysis failed: {error_msg}")
    
    # LEGACY WORKFLOWS
    else:
        st.info(f"Workflow: {workflow_type}")
        with st.expander("View Details"):
            st.json(result)
    
    # Clear button
    st.markdown("---")
    if st.button("Clear Results", use_container_width=True):
        st.session_state.workflow_result = None
        st.session_state.uploaded_file_data = None
        st.rerun()