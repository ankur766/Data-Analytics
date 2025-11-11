"""
Enhanced Streamlit App with User Choice UI
User-friendly analytics platform with visualization preferences
"""
import streamlit as st
import pandas as pd
import asyncio
import nest_asyncio
from concurrent.futures import ThreadPoolExecutor

# Import enhanced UI components
from ui_components.query_interface import QueryInterface
from ui_components.response_renderer import ResponseRenderer
from ui_components.user_preferences import UserPreferences

# Import existing components
from starter_mcp import start_mcp_workflow as start_workflow
from database.db_client import db_client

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

# Page configuration
st.set_page_config(
    page_title="Enhanced Data Analytics Platform",
    page_icon="🚀", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced CSS
st.markdown("""
<style>
    /* Main styling */
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: #1f2937;
    }
    
    /* Header styling */
    .main-header {
        font-size: 3rem;
        font-weight: 800;
        text-align: center;
        color: #ffffff;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        margin-bottom: 0.5rem;
    }
    
    .subtitle {
        text-align: center;
        font-size: 1.2rem;
        color: #e5e7eb;
        margin-bottom: 2rem;
        font-weight: 300;
    }
    
    /* Main content area */
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        background: rgba(255, 255, 255, 0.95);
        border-radius: 20px;
        margin: 1rem;
        box-shadow: 0 10px 30px rgba(0,0,0,0.2);
    }
    
    /* Cards and sections */
    [data-testid="column"] {
        background: #f9fafb;
        padding: 2rem;
        border-radius: 15px;
        border: 1px solid #e5e7eb;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
    }
    
    /* Buttons */
    .stButton button {
        background: linear-gradient(45deg, #3b82f6, #1d4ed8);
        color: white;
        font-weight: 600;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 1.5rem;
        transition: all 0.3s ease;
        box-shadow: 0 2px 4px rgba(59, 130, 246, 0.3);
    }
    
    .stButton button:hover {
        background: linear-gradient(45deg, #1d4ed8, #1e40af);
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(59, 130, 246, 0.4);
    }
    
    /* Choice buttons */
    .choice-button {
        background: linear-gradient(45deg, #10b981, #059669);
        color: white !important;
        font-weight: 600;
        border-radius: 12px;
        padding: 1rem;
        margin: 0.5rem 0;
        text-align: center;
        cursor: pointer;
        transition: all 0.3s ease;
        box-shadow: 0 3px 6px rgba(16, 185, 129, 0.3);
    }
    
    .choice-button:hover {
        background: linear-gradient(45deg, #059669, #047857);
        transform: translateY(-3px);
        box-shadow: 0 6px 12px rgba(16, 185, 129, 0.4);
    }
    
    /* Metrics */
    [data-testid="stMetricValue"] {
        color: #1e40af !important;
        font-size: 1.8rem !important;
        font-weight: 800 !important;
    }
    
    [data-testid="stMetricLabel"] {
        color: #4b5563 !important;
        font-size: 0.9rem !important;
        font-weight: 600 !important;
    }
    
    /* Messages */
    .stSuccess {
        background: linear-gradient(90deg, #ecfdf5, #d1fae5) !important;
        border-left: 5px solid #10b981 !important;
        border-radius: 10px !important;
        color: #065f46 !important;
    }
    
    .stInfo {
        background: linear-gradient(90deg, #eff6ff, #dbeafe) !important;
        border-left: 5px solid #3b82f6 !important;
        border-radius: 10px !important;
        color: #1e40af !important;
    }
    
    .stError {
        background: linear-gradient(90deg, #fef2f2, #fecaca) !important;
        border-left: 5px solid #ef4444 !important;
        border-radius: 10px !important;
        color: #991b1b !important;
    }
    
    /* Sidebar */
    .css-1d391kg {
        background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
    }
    
    /* Expanders */
    .streamlit-expanderHeader {
        background: linear-gradient(90deg, #f3f4f6, #e5e7eb) !important;
        border-radius: 10px !important;
        border: 1px solid #d1d5db !important;
    }
    
    /* Input fields */
    .stTextArea textarea {
        border-radius: 10px !important;
        border: 2px solid #e5e7eb !important;
        font-size: 16px !important;
    }
    
    .stTextArea textarea:focus {
        border-color: #3b82f6 !important;
        box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1) !important;
    }
</style>
""", unsafe_allow_html=True)

# Initialize UI components
query_interface = QueryInterface()
response_renderer = ResponseRenderer()
user_prefs = UserPreferences()

# Header
st.markdown('<div class="main-header">🚀 Enhanced Analytics Platform</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Choose Your Response Style • Upload • Query • Analyze</div>', unsafe_allow_html=True)

# Initialize session state
if 'workflow_result' not in st.session_state:
    st.session_state.workflow_result = None
if 'last_query' not in st.session_state:
    st.session_state.last_query = ""
if 'last_preference' not in st.session_state:
    st.session_state.last_preference = "auto"

# Render user preferences in sidebar
user_prefs.render_preferences_sidebar()

# Main layout
col1, col2 = st.columns([1, 1], gap="large")

# LEFT: Upload Section
with col1:
    st.markdown("### 📤 Upload Data")
    
    upload_file = st.file_uploader(
        "Choose a CSV file",
        type=['csv'],
        help="Upload your dataset for analysis",
        key="enhanced_upload"
    )
    
    if upload_file:
        st.success(f"✓ **{upload_file.name}** selected")
        
        # Show preview
        try:
            upload_file.seek(0)
            preview = pd.read_csv(upload_file)
            
            with st.expander("📊 Data Preview", expanded=True):
                st.dataframe(preview.head(5), use_container_width=True)
                st.caption(f"📄 {len(preview):,} rows • 📋 {len(preview.columns)} columns")
        except Exception as e:
            st.error(f"⚠️ Preview error: {e}")
        
        # Upload button
        if st.button("🚀 Upload Dataset", type="primary", use_container_width=True):
            with st.spinner("📤 Uploading and processing..."):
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
                    st.success("✅ Upload completed!")
                    st.rerun()
                    
                except Exception as e:
                    st.error(f"❌ Upload failed: {str(e)}")

# RIGHT: Enhanced Query Section
with col2:
    # Get available datasets
    try:
        async def get_tables():
            return await db_client.get_available_tables()
        
        tables = run_async_safely(get_tables())
    except Exception as e:
        st.error(f"Database connection error: {e}")
        tables = []
    
    # Check for selected queries from history/favorites
    selected_query = None
    
    # Check history selection
    history_query = user_prefs.get_selected_history_query()
    if history_query:
        selected_query = history_query
        user_prefs.clear_selected_queries()
    
    # Check favorites selection
    favorite_query = user_prefs.get_selected_favorite_query()
    if favorite_query:
        selected_query = favorite_query
        user_prefs.clear_selected_queries()
    
    # Render enhanced query interface
    query_text, response_preference, query_options = query_interface.render_query_section(tables)
    
    # Use selected query if available
    if selected_query:
        query_text = selected_query
        st.info(f"📋 Using selected query: {query_text[:50]}...")
    
    # Handle query execution
    if query_text and response_preference != "auto":
        with st.spinner(f"🔄 Processing query with {response_preference.replace('_', ' ')} response..."):
            try:
                # Add to history
                user_prefs.add_to_query_history(query_text, response_preference)
                
                # Execute workflow with user preference
                if response_preference == "visualization":
                    workflow_data = {
                        "data": query_text,
                        "user_preference": "visualization"
                    }
                elif response_preference == "text_only":
                    workflow_data = {
                        "data": query_text, 
                        "user_preference": "text_only"
                    }
                else:  # auto
                    workflow_data = {
                        "data": query_text,
                        "user_preference": "auto"
                    }
                
                result = run_async_safely(
                    start_workflow("Enhanced query", workflow_data)
                )
                
                st.session_state.workflow_result = result
                st.session_state.last_query = query_text
                st.session_state.last_preference = response_preference
                
                # Show immediate feedback
                query_interface.show_preference_feedback(response_preference)
                
                st.rerun()
                
            except Exception as e:
                st.error(f"❌ Query execution error: {str(e)}")

# Query examples and favorites
with st.expander("💡 Need inspiration? Browse examples and favorites", expanded=False):
    query_interface.render_query_examples()
    
    # Add to favorites option
    if st.session_state.last_query:
        col1, col2 = st.columns(2)
        with col1:
            if st.button("⭐ Add Last Query to Favorites"):
                user_prefs.add_favorite_query(st.session_state.last_query)
                st.success("Added to favorites!")
        
        with col2:
            if st.button("📋 Use Last Query Again"):
                st.session_state.selected_history_query = st.session_state.last_query
                st.rerun()

# ENHANCED RESULTS DISPLAY
if st.session_state.workflow_result:
    st.markdown("---")
    
    # Render response using enhanced renderer
    response_renderer.render_response(
        st.session_state.workflow_result,
        st.session_state.last_preference
    )
    
    # Action buttons
    st.markdown("---")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔄 Run Another Query", use_container_width=True):
            st.session_state.workflow_result = None
            st.rerun()
    
    with col2:
        if st.button("📊 Switch to Visualization", use_container_width=True):
            if st.session_state.last_query:
                # Re-run with visualization preference
                with st.spinner("Generating visualization..."):
                    try:
                        result = run_async_safely(
                            start_workflow("Enhanced query", {
                                "data": st.session_state.last_query,
                                "user_preference": "visualization"
                            })
                        )
                        st.session_state.workflow_result = result
                        st.session_state.last_preference = "visualization"
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
    
    with col3:
        if st.button("📝 Switch to Text Only", use_container_width=True):
            if st.session_state.last_query:
                # Re-run with text-only preference
                with st.spinner("Getting text response..."):
                    try:
                        result = run_async_safely(
                            start_workflow("Enhanced query", {
                                "data": st.session_state.last_query,
                                "user_preference": "text_only"
                            })
                        )
                        st.session_state.workflow_result = result
                        st.session_state.last_preference = "text_only"
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")

# Footer info
st.markdown("---")
with st.expander("ℹ️ About Enhanced Analytics Platform"):
    st.markdown("""
    ### 🚀 Features
    - **🤖 AI-Driven Decisions**: Let AI choose the best response format
    - **👤 User Control**: Override AI with your preferred response type  
    - **📊 Rich Visualizations**: Interactive charts and graphs
    - **📝 Smart Text Responses**: Direct answers for simple queries
    - **📚 Query History**: Keep track of your recent queries
    - **⭐ Favorites**: Save and reuse your favorite queries
    - **🎨 Personalization**: Customizable preferences and settings
    
    ### 🔧 How It Works
    1. **Upload** your CSV data
    2. **Ask** your question in natural language
    3. **Choose** your preferred response style:
       - 🤖 **Let AI Decide**: AI analyzes your query and chooses the best format
       - 📊 **With Visualization**: Always get charts and graphs
       - 📝 **Text Only**: Get direct textual answers
    4. **Analyze** your results and gain insights!
    """)