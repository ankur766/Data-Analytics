"""
MCP Server for AI Narrative Generation
Exposes narrative generation as MCP tools via Streamable HTTP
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

mcp = FastMCP("NarrativeServer")


@mcp.tool()
async def generate_narrative_from_data(data_summary: str, chart_type: str, user_query: str) -> Dict:
    """
    Generate AI narrative from data insights
    
    Args:
        data_summary: Statistical summary of results (JSON string)
        chart_type: Type of visualization created
        user_query: Original user question
        
    Returns:
        Dict with narrative text, insights, and recommendations
    """
    try:
        from config.dspy_config import NarrativeGenerationCoT
        
        print("\n" + "="*80)
        print("📝 DSPy AI NARRATIVE GENERATION - LIVE CREATION")
        print("="*80)
        print(f"📝 User Query: '{user_query}'")
        print(f"📊 Chart Type: '{chart_type}'")
        print(f"📈 Data Summary: {data_summary[:150]}{'...' if len(data_summary) > 150 else ''}")
        print("-"*80)
        print("🚀 Calling DSPy NarrativeGenerationCoT module...")
        
        generator = NarrativeGenerationCoT()
        result = generator(
            data_summary=data_summary,
            chart_type=chart_type,
            user_query=user_query
        )
        
        print("\n🎯 DSPy NARRATIVE GENERATION RESULTS:")
        print(f"   📝 Raw narrative: '{result.narrative[:100]}{'...' if len(result.narrative) > 100 else ''}'")
        print(f"   🔍 Raw key_insights: {result.key_insights}")
        print(f"   💡 Raw recommendations: {result.recommendations}")
        print(f"   😊 Sentiment: '{result.sentiment}'")
        
        # Parse insights and recommendations
        try:
            key_insights = json.loads(result.key_insights) if isinstance(result.key_insights, str) else result.key_insights
            print(f"   ✅ Parsed key_insights: {key_insights}")
        except Exception as insights_error:
            insights_text = result.key_insights if result.key_insights else ""
            key_insights = [line.strip() for line in insights_text.split('\n') if line.strip()]
            print(f"   ⚠️  Failed to parse insights as JSON: {insights_error}")
            print(f"   🔄 Split by lines: {key_insights}")
        
        try:
            recommendations = json.loads(result.recommendations) if isinstance(result.recommendations, str) else result.recommendations
            print(f"   ✅ Parsed recommendations: {recommendations}")
        except Exception as rec_error:
            rec_text = result.recommendations if result.recommendations else ""
            recommendations = [line.strip() for line in rec_text.split('\n') if line.strip()]
            print(f"   ⚠️  Failed to parse recommendations as JSON: {rec_error}")
            print(f"   🔄 Split by lines: {recommendations}")
        
        sentiment = str(result.sentiment)[:50] if result.sentiment else 'neutral'
        
        print(f"   🏆 FINAL NARRATIVE SUMMARY:")
        print(f"   📝 Generated {len(result.narrative)} characters of narrative")
        print(f"   🔍 Found {len(key_insights)} key insights")
        print(f"   💡 Provided {len(recommendations)} recommendations")
        print(f"   😊 Detected sentiment: '{sentiment}'")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'narrative_text': result.narrative,
            'key_insights': key_insights,
            'recommendations': recommendations,
            'sentiment': sentiment
        }
    except Exception as e:
        print(f"❌ DSPy Narrative Generation FAILED: {str(e)}")
        print("="*80 + "\n")
        return {
            'success': False,
            'error': str(e),
            'narrative_text': 'Unable to generate insights at this time.',
            'key_insights': [],
            'recommendations': [],
            'sentiment': 'neutral'
        }


@mcp.tool()
async def store_narrative_to_db(cache_id: str, narrative_data: str) -> Dict:
    """
    Store AI narrative to database
    
    Args:
        cache_id: Cache ID of associated query results
        narrative_data: Narrative data as JSON string
        
    Returns:
        Dict with narrative_id and success status
    """
    try:
        from database.db_client import db_client
        import uuid
        
        narrative_dict = json.loads(narrative_data)
        
        await db_client.initialize()
        
        narrative_id = str(uuid.uuid4())
        
        async with db_client.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO ai_narratives (
                    narrative_id, cache_id, narrative_text, 
                    key_insights, recommendations, sentiment
                ) VALUES ($1, $2, $3, $4, $5, $6)
            """,
                narrative_id,
                cache_id,
                narrative_dict.get('narrative_text', ''),
                json.dumps(narrative_dict.get('key_insights', [])),
                json.dumps(narrative_dict.get('recommendations', [])),
                narrative_dict.get('sentiment', 'neutral')
            )
        
        return {
            'success': True,
            'narrative_id': narrative_id
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def get_narrative_from_cache(cache_id: str) -> Dict:
    """
    Retrieve narrative for a cached query
    
    Args:
        cache_id: Cache ID of query results
        
    Returns:
        Dict with narrative data or None
    """
    try:
        from database.db_client import db_client
        
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT narrative_id, narrative_text, key_insights, 
                       recommendations, sentiment
                FROM ai_narratives
                WHERE cache_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, cache_id)
            
            if row:
                return {
                    'success': True,
                    'narrative_id': str(row['narrative_id']),
                    'narrative_text': row['narrative_text'],
                    'key_insights': json.loads(row['key_insights']) if row['key_insights'] else [],
                    'recommendations': json.loads(row['recommendations']) if row['recommendations'] else [],
                    'sentiment': row['sentiment']
                }
            else:
                return {
                    'success': False,
                    'error': 'Narrative not found'
                }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


if __name__ == "__main__":
    import uvicorn
    
    HOST = "127.0.0.1"
    PORT = 8004
    
    print("=" * 60)
    print("NarrativeServer MCP - HTTP Server")
    print("=" * 60)
    print(f"Server URL: http://{HOST}:{PORT}")
    print("Tools:")
    print("   - generate_narrative_from_data")
    print("   - store_narrative_to_db")
    print("   - get_narrative_from_cache")
    print("=" * 60)
    
    # Use FastMCP's streamable HTTP ASGI app with uvicorn
    uvicorn.run(
        mcp.streamable_http_app,
        host=HOST,
        port=PORT,
        log_level="info"
    )