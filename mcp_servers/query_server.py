"""
MCP Server for Query Operations
Exposes query generation and execution as MCP tools via Streamable HTTP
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

mcp = FastMCP("QueryServer")

@mcp.tool()
async def understand_user_query(user_query: str, available_tables: str) -> Dict:
    """
    Understand user's natural language query intent
    
    Args:
        user_query: User's question in natural language
        available_tables: JSON string of available database tables
        
    Returns:
        Dict with query intent analysis
    """
    try:
        from config.dspy_config import QueryUnderstandingCoT
        
        print("\n" + "="*80)
        print("🧠 DSPy QUERY UNDERSTANDING - LIVE ANALYSIS")
        print("="*80)
        print(f"📝 User Query: '{user_query}'")
        print(f"📋 Available Tables: {available_tables[:200]}{'...' if len(available_tables) > 200 else ''}")
        print("-"*80)
        print("🚀 Calling DSPy QueryUnderstandingCoT module...")
        
        understander = QueryUnderstandingCoT()
        result = understander(
            user_query=user_query,
            available_tables=available_tables
        )
        
        print("\n🎯 DSPy QUERY UNDERSTANDING RESULTS:")
        print(f"   🔍 query_intent: '{result.query_intent}'")
        print(f"   🗂️  target_table: '{result.target_table}'")
        print(f"   📊 key_columns: '{result.key_columns}'")
        print(f"   🧮 aggregation_needed: {result.aggregation_needed}")
        print(f"   💭 reasoning: '{result.reasoning}'")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'query_intent': result.query_intent,
            'target_table': result.target_table,
            'key_columns': result.key_columns,
            'aggregation_needed': str(result.aggregation_needed).lower() in ['true', 'yes', '1'],
            'reasoning': result.reasoning
        }
    except Exception as e:
        print(f"❌ DSPy Query Understanding FAILED: {str(e)}")
        print("="*80 + "\n")
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def generate_sql_from_nl(user_query: str, table_schema: str, sample_data: str) -> Dict:
    """
    Convert natural language query to PostgreSQL
    
    Args:
        user_query: Natural language question
        table_schema: Table schema information
        sample_data: Sample data rows (JSON string)
        
    Returns:
        Dict with generated SQL query
    """
    try:
        from config.dspy_config import NaturalLanguageToPostgresCoT
        
        print("\n" + "="*80)
        print("🔮 DSPy NATURAL LANGUAGE TO SQL - LIVE GENERATION")
        print("="*80)
        print(f"📝 User Query: '{user_query}'")
        print(f"📋 Table Schema: {table_schema[:150]}{'...' if len(table_schema) > 150 else ''}")
        print(f"📊 Sample Data: {sample_data[:100]}{'...' if len(sample_data) > 100 else ''}")
        print("-"*80)
        print("🚀 Calling DSPy NaturalLanguageToPostgresCoT module...")
        
        generator = NaturalLanguageToPostgresCoT()
        result = generator(
            user_query=user_query,
            table_schema=table_schema,
            sample_data=sample_data
        )
        
        print("\n🎯 DSPy SQL GENERATION RESULTS:")
        print(f"   🔧 Raw SQL Query: '{result.sql_query}'")
        print(f"   💡 Explanation: '{result.explanation}'")
        print(f"   📊 Confidence Score: {result.confidence_score}")
        
        # Clean SQL query
        sql_query = result.sql_query.strip()
        sql_query = sql_query.replace('```sql', '').replace('```', '').strip()
        
        # Remove multiple statements
        if ';' in sql_query:
            statements = [stmt.strip() for stmt in sql_query.split(';') if stmt.strip()]
            sql_query = statements[0]
            print(f"   🧹 Cleaned (removed multiple statements): '{sql_query}'")
        
        # Add LIMIT if missing
        if 'LIMIT' not in sql_query.upper():
            sql_query += ' LIMIT 1000'
            print(f"   🔒 Added LIMIT: '{sql_query}'")
        
        print(f"   ✅ FINAL SQL: '{sql_query}'")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'sql_query': sql_query,
            'explanation': result.explanation,
            'confidence_score': result.confidence_score
        }
    except Exception as e:
        print(f"❌ DSPy SQL Generation FAILED: {str(e)}")
        print("="*80 + "\n")
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def execute_sql_query(sql_query: str) -> Dict:
    """
    Execute SQL query on PostgreSQL database
    
    Args:
        sql_query: Valid PostgreSQL SELECT statement
        
    Returns:
        Dict with query results
    """
    try:
        from database.db_client import db_client
        import time
        
        await db_client.initialize()
        
        start_time = time.time()
        
        async with db_client.pool.acquire() as conn:
            rows = await conn.fetch(sql_query)
        
        execution_time_ms = int((time.time() - start_time) * 1000)
        
        if not rows:
            return {
                'success': True,
                'columns': [],
                'data': [],
                'row_count': 0,
                'execution_time_ms': execution_time_ms
            }
        
        columns = list(rows[0].keys())
        data = [dict(row) for row in rows]
        
        return {
            'success': True,
            'columns': columns,
            'data': data,
            'row_count': len(data),
            'execution_time_ms': execution_time_ms
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def check_query_cache(user_query: str) -> Dict:
    """
    Check if query results are cached
    
    Args:
        user_query: User's natural language query
        
    Returns:
        Dict with cache status and results if cached
    """
    try:
        from database.db_client import db_client
        
        cached = await db_client.check_cache(user_query)
        
        if cached:
            return {
                'cache_hit': True,
                'cache_id': cached['cache_id'],
                'results': cached['results'],
                'hit_count': cached['hit_count'],
                'similarity_score': cached.get('similarity_score', 1.0)
            }
        else:
            return {
                'cache_hit': False
            }
    except Exception as e:
        return {
            'cache_hit': False,
            'error': str(e)
        }


@mcp.tool()
async def store_query_cache(user_query: str, sql_query: str, results: str, execution_time_ms: int) -> Dict:
    """
    Store query results in cache
    
    Args:
        user_query: User's natural language query
        sql_query: Executed SQL query
        results: Query results (JSON string)
        execution_time_ms: Execution time in milliseconds
        
    Returns:
        Dict with cache ID
    """
    try:
        from database.db_client import db_client
        
        results_dict = json.loads(results)
        
        cache_id = await db_client.store_query_results({
            'user_query': user_query,
            'sql_query': sql_query,
            'results': results_dict,
            'execution_time_ms': execution_time_ms
        })
        
        return {
            'success': True,
            'cache_id': cache_id
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


if __name__ == "__main__":
    import uvicorn
    
    HOST = "127.0.0.1"
    PORT = 8001
    
    print("=" * 60)
    print("QueryServer MCP - HTTP Server")
    print("=" * 60)
    print(f"Server URL: http://{HOST}:{PORT}")
    print("Tools:")
    print("   - understand_user_query")
    print("   - generate_sql_from_nl")
    print("   - execute_sql_query")
    print("   - check_query_cache")
    print("   - store_query_cache")
    print("=" * 60)
    
    # Use FastMCP's streamable HTTP ASGI app with uvicorn
    uvicorn.run(
        mcp.streamable_http_app,
        host=HOST,
        port=PORT,
        log_level="info"
    )