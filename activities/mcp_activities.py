"""
Clean MCP Activities - Simple Bridge to MCP Tools
Each activity is a simple wrapper that calls the MCP tool
"""
from temporalio import activity
from typing import Dict
import json
import re


def serialize_datetime(data):
    """Convert datetime objects to ISO strings for Temporal"""
    if isinstance(data, dict):
        return {k: serialize_datetime(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [serialize_datetime(item) for item in data]
    elif hasattr(data, 'isoformat'):
        return data.isoformat()
    return data


def get_mcp_connector():
    """Lazy import MCP connector to avoid workflow sandbox issues"""
    from mcp_client.mcp_connector import mcp_connector
    return mcp_connector


# ============================================
# UPLOAD ACTIVITIES
# ============================================

@activity.defn
async def mcp_validate_csv(file_bytes: bytes, filename: str) -> Dict:
    """Validate CSV file"""
    import base64
    file_bytes_b64 = base64.b64encode(file_bytes).decode()
    
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'validate_csv_file', {
        'file_bytes_b64': file_bytes_b64,
        'filename': filename
    })

@activity.defn
async def mcp_infer_schema(columns: str, sample_data: str, filename: str) -> Dict:
    """Infer table schema"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'infer_table_schema', {
        'columns': columns,
        'sample_data': sample_data,
        'filename': filename
    })


@activity.defn
async def mcp_create_table(table_name: str, column_types: Dict) -> Dict:
    """Create PostgreSQL table"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'create_postgres_table', {
        'table_name': table_name,
        'column_types': json.dumps(column_types)
    })


@activity.defn
async def mcp_load_csv_data(table_name: str, file_bytes_b64: str, filename: str) -> Dict:
    """Load CSV data into table"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'load_csv_data_to_table', {
        'table_name': table_name,
        'file_bytes_b64': file_bytes_b64,
        'filename': filename
    })


@activity.defn
async def mcp_save_dataset_metadata(
    filename: str, table_name: str, row_count: int, column_count: int,
    columns_info: Dict, file_size_bytes: int, schema_info: Dict, 
    uploaded_by: str = "system"
) -> Dict:
    """Save dataset metadata"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'save_dataset_metadata', {
        'filename': filename,
        'table_name': table_name,
        'row_count': row_count,
        'column_count': column_count,
        'columns_info': json.dumps(columns_info),
        'file_size_bytes': file_size_bytes,
        'schema_info': json.dumps(schema_info),
        'uploaded_by': uploaded_by
    })


@activity.defn
async def mcp_save_visualization(
    cache_id: str, chart_type: str, chart_config: Dict,
    chart_data_base64: str, chart_html: str, dimensions: Dict, 
    file_size_bytes: int = 0
) -> Dict:
    """Save visualization to database"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'save_visualization', {
        'cache_id': cache_id,
        'chart_type': chart_type,
        'chart_config': json.dumps(chart_config),
        'chart_data_base64': chart_data_base64,
        'chart_html': chart_html,
        'dimensions': json.dumps(dimensions),
        'file_size_bytes': file_size_bytes
    })


@activity.defn
async def mcp_save_ai_narrative(
    cache_id: str, narrative_text: str, key_insights: list,
    recommendations: list, sentiment: str = "neutral",
    confidence_score: float = 0.8
) -> Dict:
    """Save AI narrative to database"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('upload', 'save_ai_narrative', {
        'cache_id': cache_id,
        'narrative_text': narrative_text,
        'key_insights': json.dumps(key_insights),
        'recommendations': json.dumps(recommendations),
        'sentiment': sentiment,
        'confidence_score': confidence_score
    })


# ============================================
# QUERY ACTIVITIES
# ============================================

@activity.defn
async def mcp_understand_query(user_query: str, available_tables: str) -> Dict:
    """Understand user's query intent"""
    print("\n" + "🔗" + "="*79)
    print("🧠 MCP ACTIVITY: Query Understanding")
    print("="*80)
    print(f"📝 Query: '{user_query}'")
    print(f"📋 Tables Available: {available_tables[:100]}{'...' if len(available_tables) > 100 else ''}")
    print("🔗 Calling Query Server via MCP...")
    
    mcp_connector = get_mcp_connector()
    result = await mcp_connector.call_tool('query', 'understand_user_query', {
        'user_query': user_query,
        'available_tables': available_tables
    })
    
    print(f"🔄 MCP Response Received: {result}")
    
    # ✅ FIX: Extract clean table name from DSPy's verbose response
    if result.get('success') and 'target_table' in result:
        target_table_raw = result['target_table']
        print(f"🎯 Raw table name from DSPy: '{target_table_raw}'")
        
        # Extract table name using regex
        # Look for pattern: "user_data_XXX" in the response
        table_match = re.search(r'user_data_\w+', target_table_raw)
        if table_match:
            result['target_table'] = table_match.group(0)
            print(f"✅ Cleaned table name (regex): '{result['target_table']}'")
            activity.logger.info(f"✅ Cleaned table name: {result['target_table']}")
        else:
            # Fallback: try to find any quoted table name
            quote_match = re.search(r'"([^"]+)"', target_table_raw)
            if quote_match:
                result['target_table'] = quote_match.group(1)
                print(f"✅ Cleaned table name (quotes): '{result['target_table']}'")
                activity.logger.info(f"✅ Cleaned table name from quotes: {result['target_table']}")
            else:
                # Last resort: remove common prefixes
                cleaned = target_table_raw.replace("The target table is ", "")
                cleaned = cleaned.replace('"', '').strip()
                if ' ' in cleaned:
                    cleaned = cleaned.split()[0]
                if cleaned.startswith('user_data_'):
                    result['target_table'] = cleaned
                    print(f"✅ Cleaned table name (fallback): '{result['target_table']}'")
                    activity.logger.info(f"✅ Cleaned table name (fallback): {result['target_table']}")
    
    print("🔗" + "="*79 + "\n")
    return result


@activity.defn
async def mcp_generate_sql(user_query: str, table_schema: str, sample_data: str) -> Dict:
    """Generate SQL from natural language"""
    print("\n" + "🔗" + "="*79)
    print("🔮 MCP ACTIVITY: SQL Generation")
    print("="*80)
    print(f"📝 Query: '{user_query}'")
    print("🔗 Calling Query Server for SQL generation...")
    
    mcp_connector = get_mcp_connector()
    result = await mcp_connector.call_tool('query', 'generate_sql_from_nl', {
        'user_query': user_query,
        'table_schema': table_schema,
        'sample_data': sample_data
    })
    
    print(f"🔄 SQL Generation Result: {result}")
    if result.get('success'):
        print(f"✅ Generated SQL: '{result.get('sql_query', 'N/A')}'")
        print(f"💡 Explanation: '{result.get('explanation', 'N/A')}'")
        print(f"📊 Confidence: {result.get('confidence_score', 'N/A')}")
    else:
        print(f"❌ SQL Generation Failed: {result.get('error', 'Unknown error')}")
    print("🔗" + "="*79 + "\n")
    
    return result


@activity.defn
async def mcp_execute_query(sql_query: str) -> Dict:
    """Execute SQL query"""
    mcp_connector = get_mcp_connector()
    result = await mcp_connector.call_tool('query', 'execute_sql_query', {
        'sql_query': sql_query
    })
    
    # Serialize datetime objects for Temporal
    return serialize_datetime(result)


# ✅ UPDATED: Use semantic cache directly from db_client
@activity.defn
async def mcp_check_cache(user_query: str) -> Dict:
    """
    Check if query is cached using semantic similarity
    
    This bypasses the MCP tool and directly uses the semantic cache
    for better performance and semantic matching.
    """
    from database.db_client import db_client
    
    try:
        # Use semantic cache from db_client
        result = await db_client.check_cache(user_query)
        
        if result:
            activity.logger.info(f"✅ SEMANTIC CACHE HIT!")
            activity.logger.info(f"   Similarity: {result.get('similarity_score', 'N/A')}")
            activity.logger.info(f"   Cache ID: {result.get('cache_id')}")
            # Serialize datetime objects for Temporal
            return serialize_datetime(result)
        else:
            activity.logger.info("❌ Semantic cache MISS - will execute query")
            return {'cache_hit': False}
            
    except Exception as e:
        activity.logger.error(f"⚠️ Cache check error: {e}")
        return {'cache_hit': False, 'error': str(e)}


# ============================================
# VISUALIZATION ACTIVITIES
# ============================================

@activity.defn
async def mcp_suggest_chart(data_summary: str, user_query: str) -> Dict:
    """Suggest best chart type"""
    print("\n" + "🔗" + "="*79)
    print("📊 MCP ACTIVITY: Chart Type Suggestion")
    print("="*80)
    print(f"📝 Query: '{user_query}'")
    print(f"📈 Data Summary: {data_summary[:100]}{'...' if len(data_summary) > 100 else ''}")
    print("🔗 Calling Visualization Server for chart suggestion...")
    
    mcp_connector = get_mcp_connector()
    result = await mcp_connector.call_tool('visualization', 'suggest_chart_type', {
        'data_summary': data_summary,
        'user_query': user_query
    })
    
    print(f"🔄 Chart Suggestion Result: {result}")
    if result.get('success'):
        print(f"📊 Selected Chart Type: '{result.get('chart_type', 'N/A')}'")
        print(f"⚙️  Chart Config: {result.get('chart_config', {})}")
        print(f"💭 Reasoning: '{result.get('reasoning', 'N/A')}'")
    else:
        print(f"❌ Chart Suggestion Failed: {result.get('error', 'Unknown error')}")
    print("🔗" + "="*79 + "\n")
    
    return result


@activity.defn
async def mcp_generate_chart(cache_id: str, chart_type: str, chart_config: Dict) -> Dict:
    """Generate chart from cached data"""
    mcp_connector = get_mcp_connector()
    return await mcp_connector.call_tool('visualization', 'generate_chart_from_cache', {
        'cache_id': cache_id,
        'chart_type': chart_type,
        'chart_config': json.dumps(chart_config)
    })


# ============================================
# NARRATIVE ACTIVITIES
# ============================================

@activity.defn
async def mcp_generate_narrative(cache_id: str, chart_type: str, user_query: str) -> Dict:
    """Generate AI narrative"""
    # Get data summary from cache
    from database.db_client import db_client
    await db_client.initialize()
    
    async with db_client.pool.acquire() as conn:
        row = await conn.fetchrow("""
            SELECT results_json FROM query_cache WHERE cache_id = $1
        """, cache_id)
        
        if not row:
            return {'success': False, 'error': 'Cache not found'}
        
        results = json.loads(row['results_json'])
    
    data_summary = json.dumps({
        'row_count': results.get('row_count', 0),
        'columns': results.get('columns', []),
        'summary_stats': results.get('summary_stats', {})
    })
    
    # Generate narrative
    mcp_connector = get_mcp_connector()
    result = await mcp_connector.call_tool('narrative', 'generate_narrative_from_data', {
        'data_summary': data_summary,
        'chart_type': chart_type,
        'user_query': user_query
    })
    
    # Store narrative if successful
    if result.get('success'):
        store_result = await mcp_connector.call_tool('narrative', 'store_narrative_to_db', {
            'cache_id': cache_id,
            'narrative_data': json.dumps(result)
        })
        
        if store_result.get('success'):
            result['narrative_id'] = store_result['narrative_id']
    
    return result