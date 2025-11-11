"""
MCP Server for Visualization Operations
Exposes chart generation as MCP tools
"""
from mcp.server.fastmcp import FastMCP
from typing import Dict
import json
import os
import sys

# Ensure project root is on sys.path so imports like `config.*` work
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

mcp = FastMCP("VisualizationServer")


@mcp.tool()
async def suggest_chart_type(data_summary: str, user_query: str) -> Dict:
    """
    Suggest optimal chart type for data
    
    Args:
        data_summary: Summary of data columns and statistics (JSON string)
        user_query: User's original query
        
    Returns:
        Dict with suggested chart type and configuration
    """
    try:
        from config.dspy_config import ChartTypeSuggestionCoT
        
        print("\n" + "="*80)
        print("📊 DSPy CHART TYPE SUGGESTION - LIVE ANALYSIS")
        print("="*80)
        print(f"📝 User Query: '{user_query}'")
        print(f"📈 Data Summary: {data_summary[:150]}{'...' if len(data_summary) > 150 else ''}")
        print("-"*80)
        print("🚀 Calling DSPy ChartTypeSuggestionCoT module...")
        
        suggester = ChartTypeSuggestionCoT()
        result = suggester(
            data_summary=data_summary,
            user_query=user_query
        )
        
        print("\n🎯 DSPy CHART SUGGESTION RESULTS:")
        print(f"   📊 Raw chart_type: '{result.chart_type}'")
        print(f"   ⚙️  Raw chart_config: {result.chart_config}")
        print(f"   💭 Reasoning: '{result.reasoning}'")
        
        chart_type = result.chart_type.lower().strip()
        
        # Validate chart type
        valid_types = ['bar', 'line', 'scatter', 'pie', 'heatmap', 'table']
        original_chart_type = chart_type
        if chart_type not in valid_types:
            chart_type = 'bar'
            print(f"   ⚠️  Invalid chart type '{original_chart_type}' → defaulting to 'bar'")
        else:
            print(f"   ✅ Valid chart type: '{chart_type}'")
        
        try:
            chart_config = json.loads(result.chart_config) if isinstance(result.chart_config, str) else result.chart_config
            print(f"   ✅ Parsed chart_config: {chart_config}")
        except Exception as config_error:
            chart_config = {}
            print(f"   ⚠️  Failed to parse chart_config: {config_error} → using empty config")
        
        print(f"   🏆 FINAL CHART DECISION: '{chart_type}' with config {chart_config}")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'chart_type': chart_type,
            'chart_config': chart_config,
            'reasoning': result.reasoning
        }
    except Exception as e:
        print(f"❌ DSPy Chart Suggestion FAILED: {str(e)}")
        print("="*80 + "\n")
        return {
            'success': False,
            'chart_type': 'table',
            'chart_config': {},
            'error': str(e)
        }


@mcp.tool()
async def generate_chart_from_cache(cache_id: str, chart_type: str, chart_config: str) -> Dict:
    """
    Generate visualization from cached data
    
    Args:
        cache_id: UUID of cached query results
        chart_type: Type of chart (bar, line, scatter, pie, heatmap, table)
        chart_config: Chart configuration (JSON string)
        
    Returns:
        Dict with generated chart data
    """
    try:
        from database.db_client import db_client
        import pandas as pd
        import plotly.express as px
        import base64
        
        # Fetch cached data
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT results_json FROM query_cache WHERE cache_id = $1
            """, cache_id)
            
            if not row:
                return {'success': False, 'error': 'Cache not found'}
            
            results = json.loads(row['results_json'])
        
        df = pd.DataFrame(results['data'])
        
        if len(df) == 0:
            return {'success': False, 'error': 'No data to visualize'}
        
        config = json.loads(chart_config) if isinstance(chart_config, str) else chart_config
        
        # Generate chart based on type
        chart_html = ""
        chart_base64 = ""
        
        if chart_type == 'bar':
            x_col = df.columns[0]
            numeric_cols = df.select_dtypes(include=['number']).columns
            y_col = numeric_cols[0] if len(numeric_cols) > 0 else df.columns[1]
            
            # Ensure data is properly cleaned for visualization
            df_clean = df.head(20).copy()
            
            # Convert any byte columns to string
            for col in df_clean.columns:
                if df_clean[col].dtype == 'object':
                    df_clean[col] = df_clean[col].astype(str)
            
            # Handle categorical x-axis properly
            if df_clean[x_col].dtype == 'object':
                # For categorical data, ensure proper string representation
                df_clean[x_col] = df_clean[x_col].astype(str).str.replace(r'[^\w\s-]', '', regex=True)
            
            fig = px.bar(df_clean, x=x_col, y=y_col, 
                        title=config.get('title', f'{y_col} by {x_col}'))
            
            # Enhance chart layout
            fig.update_layout(
                xaxis_title=x_col,
                yaxis_title=y_col,
                showlegend=True,
                height=500,
                width=800
            )
            
            chart_html = fig.to_html(include_plotlyjs='cdn', div_id="chart-container")
            
            # Only generate base64 if needed
            try:
                img_bytes = fig.to_image(format='png')
                chart_base64 = base64.b64encode(img_bytes).decode()
            except:
                chart_base64 = ""
        
        elif chart_type == 'line':
            x_col = df.columns[0]
            y_cols = df.select_dtypes(include=['number']).columns.tolist()
            
            # Clean data for visualization
            df_clean = df.copy()
            for col in df_clean.columns:
                if df_clean[col].dtype == 'object':
                    df_clean[col] = df_clean[col].astype(str)
            
            import plotly.graph_objects as go
            fig = go.Figure()
            for y_col in y_cols[:3]:
                fig.add_trace(go.Scatter(
                    x=df_clean[x_col], 
                    y=df_clean[y_col], 
                    mode='lines+markers', 
                    name=y_col
                ))
            
            fig.update_layout(
                title=config.get('title', 'Line Chart'),
                xaxis_title=x_col,
                height=500,
                width=800
            )
            chart_html = fig.to_html(include_plotlyjs='cdn', div_id="chart-container")
            
            # Only generate base64 if needed
            try:
                img_bytes = fig.to_image(format='png')
                chart_base64 = base64.b64encode(img_bytes).decode()
            except:
                chart_base64 = ""
        
        else:  # Default to table
            df_display = df.head(100).copy()
            
            # Clean any binary data for display
            for col in df_display.columns:
                if df_display[col].dtype == 'object':
                    df_display[col] = df_display[col].astype(str)
                    # Remove any non-printable characters
                    df_display[col] = df_display[col].str.replace(r'[^\x20-\x7E]', '', regex=True)
            
            chart_html = f"""
            <div style="overflow-x: auto; max-height: 500px;">
                <h3>Data Table ({len(df_display)} rows)</h3>
                {df_display.to_html(classes='table table-striped', border=0, index=False, escape=False)}
            </div>
            """
        
        # Store visualization
        viz_id = await db_client.store_visualization({
            'cache_id': cache_id,
            'chart_type': chart_type,
            'chart_config': config,
            'chart_data_base64': chart_base64,
            'chart_html': chart_html,
            'dimensions': config.get('dimensions', {'width': 800, 'height': 600}),
            'file_size_bytes': len(chart_base64)
        })
        
        return {
            'success': True,
            'viz_id': viz_id,
            'chart_type': chart_type,
            'chart_base64': chart_base64,
            'chart_html': chart_html
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


if __name__ == "__main__":
    import uvicorn
    
    HOST = "127.0.0.1"
    PORT = 8003
    
    print("=" * 60)
    print("VisualizationServer MCP - HTTP Server")
    print("=" * 60)
    print(f"Server URL: http://{HOST}:{PORT}")
    print("Available tools:")
    print("   - suggest_chart_type")
    print("   - generate_chart_from_cache")
    print("=" * 60)
    
    # Use FastMCP's streamable HTTP ASGI app with uvicorn
    uvicorn.run(
        mcp.streamable_http_app,
        host=HOST,
        port=PORT,
        log_level="info"
    )