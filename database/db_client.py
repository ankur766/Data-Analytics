"""
PostgreSQL Database Client with Semantic Caching
"""
import asyncpg
import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from config.postgres_config import POSTGRES_CONFIG, CACHE_EXPIRY_HOURS


class PostgresAnalyticsClient:
    """Enhanced Postgres client for analytics with semantic caching"""
    
    def __init__(self, connection_string: str = None):
        self.connection_string = connection_string or POSTGRES_CONFIG['url']
        self.pool = None
        self._semantic_cache = None
    
    @property
    def semantic_cache(self):
        """Lazy load semantic cache to avoid import issues"""
        if self._semantic_cache is None:
            from database.semantic_cache import semantic_cache
            self._semantic_cache = semantic_cache
        return self._semantic_cache
    
    async def initialize(self):
        """Initialize connection pool"""
        if not self.pool:
            try:
                self.pool = await asyncpg.create_pool(
                    self.connection_string,
                    min_size=POSTGRES_CONFIG['min_pool_size'],
                    max_size=POSTGRES_CONFIG['max_pool_size'],
                    command_timeout=POSTGRES_CONFIG['command_timeout']
                )
                print("[SUCCESS] Postgres connection pool initialized")
            except Exception as e:
                print(f"[ERROR] Failed to initialize Postgres connection pool: {e}")
                raise
    
    async def is_pool_healthy(self) -> bool:
        """Check if the connection pool is healthy"""
        try:
            if not self.pool or self.pool._closed:
                return False
            
            # Test connection with a simple query
            async with self.pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
            
        except Exception as e:
            print(f"[WARNING] Pool health check failed: {e}")
            return False
    
    async def close(self):
        """Close connection pool"""
        if self.pool:
            await self.pool.close()
            print("Postgres connection pool closed")
    
    async def ensure_tables(self):
        """Create necessary tables if they don't exist"""
        await self.initialize()
        
        with open('database/postgres_schema.sql', 'r') as f:
            schema_sql = f.read()
        
        async with self.pool.acquire() as conn:
            await conn.execute(schema_sql)
        
        print("[SUCCESS] Database tables initialized successfully")
    
    # ============ DATASET MANAGEMENT ============
    
    async def register_dataset(self, dataset_info: Dict) -> str:
        """Register uploaded dataset metadata"""
        await self.initialize()
        
        dataset_id = str(uuid.uuid4())
        
        async with self.pool.acquire() as conn:
            try:
                # First, try to insert the new dataset
                await conn.execute("""
                    INSERT INTO uploaded_datasets (
                        dataset_id, filename, table_name, row_count, 
                        column_count, columns_info, file_size_bytes, metadata
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                    dataset_id,
                    dataset_info['filename'],
                    dataset_info['table_name'],
                    dataset_info['row_count'],
                    dataset_info['column_count'],
                    json.dumps(dataset_info.get('columns_info', {}), default=self._json_serialize_helper),
                    dataset_info.get('file_size_bytes', 0),
                    json.dumps(dataset_info.get('metadata', {}), default=self._json_serialize_helper)
                )
                
                print(f"[SUCCESS] Registered new dataset: {dataset_id}")
                return dataset_id
                
            except asyncpg.UniqueViolationError:
                # If table name already exists, update the existing record
                print(f"[WARNING] Table name '{dataset_info['table_name']}' already exists, updating existing record...")
                
                existing_row = await conn.fetchrow("""
                    SELECT dataset_id FROM uploaded_datasets 
                    WHERE table_name = $1
                """, dataset_info['table_name'])
                
                if existing_row:
                    existing_dataset_id = str(existing_row['dataset_id'])
                    
                    # Update the existing record
                    await conn.execute("""
                        UPDATE uploaded_datasets SET
                            filename = $2,
                            row_count = $3,
                            column_count = $4,
                            columns_info = $5,
                            file_size_bytes = $6,
                            metadata = $7,
                            updated_at = NOW()
                        WHERE dataset_id = $1
                    """,
                        existing_dataset_id,
                        dataset_info['filename'],
                        dataset_info['row_count'],
                        dataset_info['column_count'],
                        json.dumps(dataset_info.get('columns_info', {}), default=self._json_serialize_helper),
                        dataset_info.get('file_size_bytes', 0),
                        json.dumps(dataset_info.get('metadata', {}), default=self._json_serialize_helper)
                    )
                    
                    print(f"[SUCCESS] Updated existing dataset: {existing_dataset_id}")
                    return existing_dataset_id
                else:
                    # This shouldn't happen, but fallback to creating new ID
                    raise Exception(f"Could not find existing dataset with table name: {dataset_info['table_name']}")
        
        return dataset_id
    
    async def get_available_tables(self) -> List[Dict]:
        """Get list of all uploaded datasets"""
        await self.initialize()
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT 
                    dataset_id, filename, table_name, row_count,
                    column_count, columns_info, upload_timestamp
                FROM uploaded_datasets
                WHERE status = 'active'
                ORDER BY upload_timestamp DESC
            """)
        
        return [dict(row) for row in rows]
    
    async def get_table_schema(self, table_name: str) -> Dict:
        """Get schema information for a specific table"""
        await self.initialize()
        
        async with self.pool.acquire() as conn:
            # Get column information from information_schema
            columns = await conn.fetch("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_name = $1
                ORDER BY ordinal_position
            """, table_name)
            
            # Get sample data
            sample_data = await conn.fetch(f"""
                SELECT * FROM {table_name} LIMIT 5
            """)
        
        return {
            'table_name': table_name,
            'columns': [dict(col) for col in columns],
            'sample_data': [dict(row) for row in sample_data]
        }
    
    # ============ SEMANTIC CACHE MANAGEMENT ============
    
    def _generate_query_hash(self, user_query: str) -> str:
        """Generate hash for query caching (backup method)"""
        normalized = user_query.lower().strip()
        return hashlib.md5(normalized.encode()).hexdigest()
    
    async def check_cache(self, user_query: str) -> Optional[Dict]:
        """
        Check if query results are cached using semantic similarity
        
        Args:
            user_query: User's natural language query
            
        Returns:
            Cached results if similar query found, None otherwise
        """
        try:
            # ✅ Ensure connection pool is initialized and healthy
            await self.initialize()
            
            # ✅ Check pool health and reinitialize if needed
            if not await self.is_pool_healthy():
                print("[WARNING] Connection pool is unhealthy, reinitializing...")
                if self.pool:
                    try:
                        await self.pool.close()
                    except:
                        pass  # Ignore errors during cleanup
                self.pool = None
                await self.initialize()
            
            # ✅ Use semantic cache to find similar queries
            result = await self.semantic_cache.find_similar_query(self.pool, user_query)
            
            return result
            
        except Exception as e:
            print(f"[ERROR] Cache check failed: {e}")
            # Try to reinitialize pool in case of connection issues
            try:
                if self.pool:
                    await self.pool.close()
                self.pool = None
                await self.initialize()
                print("[SUCCESS] Reconnected to database after error")
                
                # Retry once with fresh connection
                result = await self.semantic_cache.find_similar_query(self.pool, user_query)
                return result
                
            except Exception as reinit_error:
                print(f"[ERROR] Failed to reinitialize database: {reinit_error}")
            
            # Return cache miss instead of throwing error
            return None
    
    async def store_query_results(self, query_data: Dict) -> str:
        """
        Store query results in cache with semantic embedding
        
        Args:
            query_data: Dict containing user_query, sql_query, results, etc.
            
        Returns:
            cache_id: UUID of the cached entry
        """
        await self.initialize()
        
        cache_id = str(uuid.uuid4())
        query_hash = self._generate_query_hash(query_data['user_query'])
        expires_at = datetime.now() + timedelta(hours=CACHE_EXPIRY_HOURS)
        
        # ✅ Generate embedding for semantic search
        query_embedding = self.semantic_cache.get_embedding(query_data['user_query'])
        embedding_json = json.dumps(query_embedding.tolist())  # Convert numpy array to JSON
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO query_cache (
                    cache_id, query_hash, query_embedding, user_query, sql_query,
                    source_table, results_json, row_count, 
                    execution_time_ms, expires_at, query_type
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (query_hash) DO UPDATE SET
                    query_embedding = EXCLUDED.query_embedding,
                    results_json = EXCLUDED.results_json,
                    execution_time_ms = EXCLUDED.execution_time_ms,
                    cached_at = NOW(),
                    expires_at = EXCLUDED.expires_at,
                    hit_count = 0
            """,
                cache_id,
                query_hash,
                embedding_json,  # ✅ Store embedding
                query_data['user_query'],
                query_data['sql_query'],
                query_data.get('source_table'),
                json.dumps(query_data['results'], default=self._json_serialize_helper),
                query_data['results'].get('row_count', 0),
                query_data.get('execution_time_ms', 0),
                expires_at,
                query_data.get('query_type', 'analytics')
            )
        
        print(f"[SUCCESS] Cached query results with embedding: {cache_id}")
        return cache_id
    
    async def invalidate_cache_for_table(self, table_name: str):
        """Invalidate all cached queries for a specific table"""
        await self.initialize()
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                DELETE FROM query_cache WHERE source_table = $1
            """, table_name)
        
        print(f"[SUCCESS] Invalidated cache for table: {table_name}")
    
    # ============ VISUALIZATION STORAGE ============
    
    async def store_visualization(self, viz_data: Dict) -> str:
        """Store visualization data"""
        await self.initialize()
        
        viz_id = str(uuid.uuid4())
        
        async with self.pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO visualizations (
                    viz_id, cache_id, chart_type, chart_config,
                    chart_data_base64, chart_html, dimensions, file_size_bytes
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
                viz_id,
                viz_data['cache_id'],
                viz_data['chart_type'],
                json.dumps(viz_data.get('chart_config', {}), default=self._json_serialize_helper),
                viz_data.get('chart_data_base64', ''),
                viz_data.get('chart_html', ''),
                json.dumps(viz_data.get('dimensions', {}), default=self._json_serialize_helper),
                viz_data.get('file_size_bytes', 0)
            )
        
        print(f"[SUCCESS] Stored visualization: {viz_id}")
        return viz_id
    
    async def get_visualization(self, cache_id: str) -> Optional[Dict]:
        """Get visualization for a cached query"""
        await self.initialize()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT viz_id, chart_type, chart_config, 
                       chart_data_base64, chart_html, dimensions
                FROM visualizations
                WHERE cache_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, uuid.UUID(cache_id))
            
            if row:
                return dict(row)
        
        return None
    
    # ============ NARRATIVE STORAGE ============
    
    async def store_narrative(self, narrative_data: Dict) -> str:
        """Store AI-generated narrative"""
        await self.initialize()
        
        narrative_id = str(uuid.uuid4())
        
        # Prepare data with proper constraints
        cache_id = narrative_data['cache_id']
        narrative_text = narrative_data['narrative_text'] or ""
        key_insights_json = json.dumps(narrative_data.get('key_insights', []), default=self._json_serialize_helper)
        recommendations_json = json.dumps(narrative_data.get('recommendations', []), default=self._json_serialize_helper)
        sentiment = str(narrative_data.get('sentiment', 'neutral'))[:50]  # Truncate to 50 chars
        
        print(f"[DEBUG] Storing narrative with lengths:")
        print(f"  narrative_id: {len(narrative_id)} chars")
        print(f"  cache_id: {len(cache_id)} chars") 
        print(f"  narrative_text: {len(narrative_text)} chars")
        print(f"  key_insights_json: {len(key_insights_json)} chars")
        print(f"  recommendations_json: {len(recommendations_json)} chars")
        print(f"  sentiment: '{sentiment}' ({len(sentiment)} chars)")
        
        async with self.pool.acquire() as conn:
            try:
                await conn.execute("""
                    INSERT INTO ai_narratives (
                        narrative_id, cache_id, narrative_text, 
                        key_insights, recommendations, sentiment
                    ) VALUES ($1, $2, $3, $4, $5, $6)
                """,
                    narrative_id,
                    cache_id,
                    narrative_text,
                    key_insights_json,
                    recommendations_json,
                    sentiment
                )
            except Exception as e:
                print(f"[ERROR] Database insertion error: {e}")
                print(f"[DEBUG] Data being inserted:")
                print(f"  narrative_id: {narrative_id}")
                print(f"  cache_id: {cache_id}")
                print(f"  sentiment: {sentiment}")
                raise
        
        print(f"[SUCCESS] Stored narrative: {narrative_id}")
        return narrative_id
    
    async def get_narrative(self, cache_id: str) -> Optional[Dict]:
        """Get AI narrative for a cached query"""
        await self.initialize()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT narrative_id, narrative_text, key_insights, 
                       recommendations, sentiment
                FROM ai_narratives
                WHERE cache_id = $1
                ORDER BY created_at DESC
                LIMIT 1
            """, uuid.UUID(cache_id))
            
            if row:
                return {
                    'narrative_id': str(row['narrative_id']),
                    'narrative_text': row['narrative_text'],
                    'key_insights': json.loads(row['key_insights']) if row['key_insights'] else [],
                    'recommendations': json.loads(row['recommendations']) if row['recommendations'] else [],
                    'sentiment': row['sentiment']
                }
        
        return None
    
    # ============ QUERY EXECUTION ============
    
    def _serialize_value(self, value):
        """Convert non-JSON serializable values to JSON serializable format"""
        if isinstance(value, datetime):
            return value.isoformat()
        elif hasattr(value, 'isoformat'):  # Handle other date/time objects
            return value.isoformat()
        elif isinstance(value, (bytes, bytearray)):
            return value.decode('utf-8', errors='ignore')
        elif hasattr(value, '__dict__'):  # Handle custom objects
            return str(value)
        else:
            return value
    
    def _serialize_row(self, row_dict: Dict) -> Dict:
        """Serialize a single row to be JSON compatible"""
        return {key: self._serialize_value(value) for key, value in row_dict.items()}
    
    def _json_serialize_helper(self, obj):
        """Helper for json.dumps to handle non-serializable objects"""
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif hasattr(obj, 'isoformat'):
            return obj.isoformat()
        elif isinstance(obj, (bytes, bytearray)):
            return obj.decode('utf-8', errors='ignore')
        else:
            return str(obj)
    
    async def execute_query(self, sql_query: str) -> Dict:
        """Execute SQL query and return results"""
        await self.initialize()
        
        import time
        start_time = time.time()
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(sql_query)
        
        execution_time_ms = int((time.time() - start_time) * 1000)
        
        if not rows:
            return {
                'columns': [],
                'data': [],
                'row_count': 0,
                'execution_time_ms': execution_time_ms
            }
        
        columns = list(rows[0].keys())
        # Serialize each row to handle datetime and other non-JSON types
        data = [self._serialize_row(dict(row)) for row in rows]
        
        # Calculate summary stats for numeric columns
        summary_stats = {}
        if data:
            import pandas as pd
            try:
                df = pd.DataFrame(data)
                numeric_cols = df.select_dtypes(include=['int64', 'float64', 'number']).columns
                
                for col in numeric_cols:
                    if not df[col].empty:
                        summary_stats[col] = {
                            'mean': float(df[col].mean()) if pd.notna(df[col].mean()) else 0,
                            'sum': float(df[col].sum()) if pd.notna(df[col].sum()) else 0,
                            'min': float(df[col].min()) if pd.notna(df[col].min()) else 0,
                            'max': float(df[col].max()) if pd.notna(df[col].max()) else 0,
                            'median': float(df[col].median()) if pd.notna(df[col].median()) else 0
                        }
            except Exception as e:
                print(f"[WARNING] Warning: Could not generate summary stats: {e}")
                summary_stats = {}
        
        return {
            'columns': columns,
            'data': data,
            'row_count': len(data),
            'summary_stats': summary_stats,
            'execution_time_ms': execution_time_ms
        }


# Singleton instance
db_client = PostgresAnalyticsClient()

# ✅ Convenience function to ensure database is ready
async def ensure_database_ready():
    """Ensure database is initialized and healthy"""
    try:
        await db_client.initialize()
        if not await db_client.is_pool_healthy():
            print("[WARNING] Database pool is not healthy after initialization")
            return False
        print("[SUCCESS] Database is ready and healthy")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to initialize database: {e}")
        return False