"""
Semantic Cache for Query Results
Uses embeddings to find semantically similar queries
"""
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import Optional, Dict
import asyncpg
import json
import uuid
from datetime import datetime, timedelta


class SemanticQueryCache:
    """
    Semantic cache that uses embeddings to match similar queries
    """
    
    def __init__(self, similarity_threshold: float = 0.85):
        """
        Initialize semantic cache
        
        Args:
            similarity_threshold: Minimum cosine similarity (0-1) to consider a cache hit
        """
        self.model = SentenceTransformer('all-MiniLM-L6-v2')  # Fast, lightweight model
        self.similarity_threshold = similarity_threshold
        print(f"✅ Semantic cache initialized with threshold: {similarity_threshold}")
    
    def _normalize_query(self, query: str) -> str:
        """Normalize query text for better matching"""
        # Convert to lowercase
        query = query.lower().strip()
        
        # Remove common filler words that don't change meaning
        fillers = ['hey', 'hi', 'hello', 'please', 'can you', 'could you', 
                   'would you', 'let me know', 'tell me', 'show me']
        
        for filler in fillers:
            query = query.replace(filler, '')
        
        # Remove extra whitespace
        query = ' '.join(query.split())
        
        return query
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Generate embedding for text"""
        normalized_text = self._normalize_query(text)
        embedding = self.model.encode(normalized_text, convert_to_numpy=True)
        return embedding
    
    def calculate_similarity(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        """Calculate cosine similarity between two embeddings"""
        similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
        return float(similarity)
    
    async def find_similar_query(self, pool: asyncpg.Pool, user_query: str) -> Optional[Dict]:
        """
        Find semantically similar cached query
        
        Args:
            pool: Database connection pool
            user_query: User's natural language query
            
        Returns:
            Cached query data if similar query found, None otherwise
        """
        try:
            # ✅ Validate pool before using
            if not pool or pool._closed:
                print("⚠️ Database pool is closed or invalid")
                return None
            
            # ✅ Test pool connectivity before proceeding
            try:
                async with pool.acquire() as test_conn:
                    await test_conn.fetchval("SELECT 1")
            except Exception as pool_error:
                print(f"⚠️ Pool connectivity test failed: {pool_error}")
                return None
                
            # Generate embedding for new query
            query_embedding = self.get_embedding(user_query)
            
            best_match = None
            best_similarity = 0.0
            
            # ✅ FIX: Keep connection open for both SELECT and UPDATE
            async with pool.acquire() as conn:
                # Get all non-expired cached queries with embeddings
                cached_queries = await conn.fetch("""
                    SELECT 
                        cache_id, user_query, query_embedding, sql_query,
                        source_table, results_json, row_count, execution_time_ms,
                        cached_at, hit_count
                    FROM query_cache
                    WHERE expires_at > NOW() 
                      AND query_embedding IS NOT NULL
                    ORDER BY cached_at DESC
                    LIMIT 100
                """)
                
                # Compare with each cached query
                for row in cached_queries:
                    try:
                        # Parse stored embedding
                        cached_embedding = np.array(json.loads(row['query_embedding']))
                        
                        # Calculate similarity
                        similarity = self.calculate_similarity(query_embedding, cached_embedding)
                        
                        # Check if this is the best match so far
                        if similarity > best_similarity and similarity >= self.similarity_threshold:
                            best_similarity = similarity
                            best_match = row
                            
                    except Exception as e:
                        print(f"⚠️ Error comparing with cached query: {e}")
                        continue
                
                # ✅ FIX: Update hit count within the same connection context
                if best_match:
                    try:
                        await conn.execute("""
                            UPDATE query_cache 
                            SET hit_count = hit_count + 1, last_accessed = NOW()
                            WHERE cache_id = $1
                        """, best_match['cache_id'])
                        
                        print(f"✅ SEMANTIC CACHE HIT! Similarity: {best_similarity:.3f}")
                        print(f"   Original: '{best_match['user_query']}'")
                        print(f"   New query: '{user_query}'")
                        
                        return {
                            'cache_hit': True,
                            'cache_id': str(best_match['cache_id']),
                            'sql_query': best_match['sql_query'],
                            'source_table': best_match['source_table'],
                            'results': json.loads(best_match['results_json']),
                            'row_count': best_match['row_count'],
                            'execution_time_ms': best_match['execution_time_ms'],
                            'cached_at': best_match['cached_at'].isoformat(),
                            'hit_count': best_match['hit_count'] + 1,
                            'similarity_score': best_similarity
                        }
                    except Exception as e:
                        print(f"⚠️ Error updating hit count: {e}")
                        # Still return the cached result even if update fails
                        return {
                            'cache_hit': True,
                            'cache_id': str(best_match['cache_id']),
                            'sql_query': best_match['sql_query'],
                            'source_table': best_match['source_table'],
                            'results': json.loads(best_match['results_json']),
                            'row_count': best_match['row_count'],
                            'execution_time_ms': best_match['execution_time_ms'],
                            'cached_at': best_match['cached_at'].isoformat(),
                            'hit_count': best_match['hit_count'],
                            'similarity_score': best_similarity
                        }
        
            print(f"❌ No semantic match found (best similarity: {best_similarity:.3f})")
            return None
            
        except Exception as e:
            print(f"⚠️ Semantic cache error: {e}")
            return None


# Singleton instance
semantic_cache = SemanticQueryCache(similarity_threshold=0.85)