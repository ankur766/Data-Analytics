from temporalio import activity
from config.dspy_config import ChartTypeSuggestionCoT
from database.db_client import db_client
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
import base64
from io import BytesIO
import json
import traceback


@activity.defn
async def suggest_chart_type(data_summary: dict, user_query: str) -> dict:
    """Use LLM to suggest optimal chart type"""
    try:
        summary_text = f"""
        Columns: {', '.join(data_summary.get('columns', []))}
        Row count: {data_summary.get('row_count', 0)}
        Numeric columns stats: {json.dumps(data_summary.get('summary_stats', {}), indent=2)}
        """
        
        suggester = ChartTypeSuggestionCoT()
        result = suggester(
            data_summary=summary_text,
            user_query=user_query
        )
        
        try:
            chart_config = json.loads(result.chart_config) if isinstance(result.chart_config, str) else {}
        except:
            chart_config = {}
        
        chart_type = result.chart_type.lower().strip()
        
        # Map to valid chart types
        valid_types = ['bar', 'line', 'scatter', 'pie', 'heatmap', 'table']
        if chart_type not in valid_types:
            chart_type = 'bar'  # Default
        
        activity.logger.info(f"[SUCCESS] Suggested chart: {chart_type}")
        
        return {
            'chart_type': chart_type,
            'chart_config': chart_config,
            'reasoning': result.reasoning
        }
    except Exception as e:
        activity.logger.error(f"Chart suggestion error: {e}")
        return {
            'chart_type': 'table',
            'chart_config': {},
            'reasoning': 'Fallback to table view'
        }


@activity.defn
async def generate_chart(cache_id: str, chart_type: str, chart_config: dict) -> dict:
    """Generate visualization from cached data"""
    try:
        # Fetch cached results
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
        
        chart_base64 = ""
        chart_html = ""
        
        # Generate chart based on type
        if chart_type == 'bar':
            chart_base64, chart_html = _generate_bar_chart(df, chart_config)
        elif chart_type == 'line':
            chart_base64, chart_html = _generate_line_chart(df, chart_config)
        elif chart_type == 'scatter':
            chart_base64, chart_html = _generate_scatter_chart(df, chart_config)
        elif chart_type == 'heatmap':
            chart_base64, chart_html = _generate_heatmap(df, chart_config)
        elif chart_type == 'pie':
            chart_base64, chart_html = _generate_pie_chart(df, chart_config)
        else:
            chart_base64, chart_html = _generate_table_view(df)
        
        # Store visualization
        viz_id = await db_client.store_visualization({
            'cache_id': cache_id,
            'chart_type': chart_type,
            'chart_config': chart_config,
            'chart_data_base64': chart_base64,
            'chart_html': chart_html,
            'dimensions': chart_config.get('dimensions', {'width': 800, 'height': 600}),
            'file_size_bytes': len(chart_base64)
        })
        
        activity.logger.info(f"[SUCCESS] Generated visualization: {viz_id}")
        
        return {
            'success': True,
            'viz_id': viz_id,
            'chart_type': chart_type,
            'chart_base64': chart_base64,
            'chart_html': chart_html
        }
        
    except Exception as e:
        activity.logger.error(f"Visualization error: {e}")
        traceback.print_exc()
        return {'success': False, 'error': str(e)}


def _generate_bar_chart(df: pd.DataFrame, config: dict):
    """Generate bar chart"""
    x_col = df.columns[0]
    numeric_cols = df.select_dtypes(include=['int64', 'float64', 'number']).columns
    y_col = numeric_cols[0] if len(numeric_cols) > 0 else df.columns[1]
    
    fig = px.bar(
        df.head(20), 
        x=x_col, 
        y=y_col, 
        title=config.get('title', 'Bar Chart'),
        color=y_col, 
        color_continuous_scale='Blues'
    )
    fig.update_layout(
        width=config.get('width', 800), 
        height=config.get('height', 500), 
        template='plotly_white'
    )
    
    img_bytes = fig.to_image(format='png')
    img_base64 = base64.b64encode(img_bytes).decode()
    html = fig.to_html(include_plotlyjs='cdn')
    
    return img_base64, html


def _generate_line_chart(df: pd.DataFrame, config: dict):
    """Generate line chart"""
    x_col = df.columns[0]
    y_cols = df.select_dtypes(include=['number']).columns.tolist()
    
    fig = go.Figure()
    for y_col in y_cols[:3]:
        fig.add_trace(go.Scatter(
            x=df[x_col], 
            y=df[y_col], 
            mode='lines+markers', 
            name=y_col
        ))
    
    fig.update_layout(
        title=config.get('title', 'Line Chart'),
        width=config.get('width', 800), 
        height=config.get('height', 500), 
        template='plotly_white'
    )
    
    img_bytes = fig.to_image(format='png')
    img_base64 = base64.b64encode(img_bytes).decode()
    html = fig.to_html(include_plotlyjs='cdn')
    
    return img_base64, html


def _generate_scatter_chart(df: pd.DataFrame, config: dict):
    """Generate scatter plot"""
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    if len(numeric_cols) < 2:
        return _generate_table_view(df)
    
    fig = px.scatter(
        df, 
        x=numeric_cols[0], 
        y=numeric_cols[1],
        title=config.get('title', 'Scatter Plot')
    )
    fig.update_layout(
        width=config.get('width', 800), 
        height=config.get('height', 500), 
        template='plotly_white'
    )
    
    img_bytes = fig.to_image(format='png')
    img_base64 = base64.b64encode(img_bytes).decode()
    html = fig.to_html(include_plotlyjs='cdn')
    
    return img_base64, html


def _generate_heatmap(df: pd.DataFrame, config: dict):
    """Generate correlation heatmap"""
    numeric_df = df.select_dtypes(include=['number'])
    if numeric_df.empty:
        return _generate_table_view(df)
    
    plt.figure(figsize=(10, 8))
    sns.heatmap(numeric_df.corr(), annot=True, cmap='coolwarm', center=0, fmt='.2f')
    plt.title(config.get('title', 'Correlation Heatmap'))
    plt.tight_layout()
    
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode()
    plt.close()
    
    html = f"<img src='data:image/png;base64,{img_base64}' style='max-width: 100%;' />"
    return img_base64, html


def _generate_pie_chart(df: pd.DataFrame, config: dict):
    """Generate pie chart"""
    labels_col = df.columns[0]
    numeric_cols = df.select_dtypes(include=['number']).columns
    values_col = numeric_cols[0] if len(numeric_cols) > 0 else df.columns[1]
    
    # Limit to top 10 for readability
    df_top = df.nlargest(10, values_col)
    
    fig = px.pie(
        df_top, 
        names=labels_col, 
        values=values_col,
        title=config.get('title', 'Distribution')
    )
    fig.update_layout(
        width=config.get('width', 800), 
        height=config.get('height', 500)
    )
    
    img_bytes = fig.to_image(format='png')
    img_base64 = base64.b64encode(img_bytes).decode()
    html = fig.to_html(include_plotlyjs='cdn')
    
    return img_base64, html


def _generate_table_view(df: pd.DataFrame):
    """Generate HTML table"""
    html = df.head(100).to_html(
        classes='dataframe table table-striped', 
        border=0, 
        index=False
    )
    return "", html