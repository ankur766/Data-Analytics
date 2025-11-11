from temporalio import activity
import traceback


def get_db_client():
    """Get database client with lazy import to avoid Temporal sandbox issues"""
    from database.db_client import db_client
    return db_client


@activity.defn
async def check_query_cache(user_query: str) -> dict:
    """Check if query results are cached using semantic similarity"""
    try:
        # ✅ Use semantic cache
        cached = await get_db_client().check_cache(user_query)
        
        if cached:
            activity.logger.info(f"[SUCCESS] Semantic Cache HIT: {cached['cache_id']}")
            activity.logger.info(f"  Similarity Score: {cached.get('similarity_score', 'N/A')}")
            return cached
        else:
            activity.logger.info("[INFO] Semantic Cache MISS")
            return {'cache_hit': False}
            
    except Exception as e:
        activity.logger.error(f"Cache check error: {e}")
        return {'cache_hit': False, 'error': str(e)}


@activity.defn
async def store_query_cache(query_data: dict) -> str:
    """Store query results in cache with semantic embedding"""
    try:
        # Extract source table from SQL
        sql_upper = query_data['sql_query'].upper()
        source_table = None
        
        if 'FROM' in sql_upper:
            parts = sql_upper.split('FROM')[1].split()
            if parts:
                source_table = parts[0].strip().lower()
        
        # ✅ Store with embedding (handled by db_client)
        cache_id = await get_db_client().store_query_results({
            'user_query': query_data['user_query'],
            'sql_query': query_data['sql_query'],
            'source_table': source_table,
            'results': query_data['results'],
            'execution_time_ms': query_data.get('execution_time_ms', 0),
            'query_type': 'analytics'
        })
        
        activity.logger.info(f"[SUCCESS] Cached query with embedding: {cache_id}")
        return cache_id
        
    except Exception as e:
        activity.logger.error(f"Cache storage error: {e}")
        traceback.print_exc()
        return f"error_{str(e)[:50]}"


@activity.defn
async def get_cached_results(cache_id: str) -> dict:
    """Get cached query results by cache_id"""
    try:
        async with get_db_client().pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT results_json FROM query_cache WHERE cache_id = $1
            """, cache_id)
            
            if row:
                import json
                results = json.loads(row['results_json'])
                activity.logger.info(f"[SUCCESS] Retrieved cached results for: {cache_id}")
                return {
                    'success': True,
                    'results': results
                }
            else:
                activity.logger.warning(f"[ERROR] Cache not found: {cache_id}")
                return {
                    'success': False,
                    'error': 'Cache not found'
                }
                
    except Exception as e:
        activity.logger.error(f"Cache retrieval error: {e}")
        return {
            'success': False,
            'error': str(e)
        }


@activity.defn
async def get_visualization(cache_id: str) -> dict:
    """Get visualization for a cache_id"""
    try:
        async with get_db_client().pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT viz_id, chart_type, chart_config, chart_data_base64, 
                       chart_html, dimensions, file_size_bytes
                FROM visualizations 
                WHERE cache_id = $1
            """, cache_id)
            
            if row:
                return dict(row)
            else:
                return None
                
    except Exception as e:
        activity.logger.error(f"Visualization retrieval error: {e}")
        return None


@activity.defn
async def get_narrative(cache_id: str) -> dict:
    """Get AI narrative for a cache_id"""
    try:
        async with get_db_client().pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT narrative_id, narrative_text, key_insights, 
                       recommendations, sentiment, confidence_score
                FROM ai_narratives 
                WHERE cache_id = $1
            """, cache_id)
            
            if row:
                return dict(row)
            else:
                return None
                
    except Exception as e:
        activity.logger.error(f"Narrative retrieval error: {e}")
        return None


@activity.defn
async def invalidate_table_cache(table_name: str) -> bool:
    """Invalidate cache when new data is uploaded"""
    try:
        await get_db_client().invalidate_cache_for_table(table_name)
        activity.logger.info(f"[SUCCESS] Invalidated cache for: {table_name}")
        return True
    except Exception as e:
        activity.logger.error(f"Cache invalidation error: {e}")
        return False