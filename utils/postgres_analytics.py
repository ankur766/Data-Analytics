# PostgreSQL Database Connection for Analytics
import psycopg2
import pandas as pd
import json
from typing import Dict, Any, List
import hashlib

class PostgresAnalytics:
    """Simple PostgreSQL analytics engine to replace Hive complexity"""
    
    def __init__(self):
        self.connection_params = {
            'host': 'localhost',
            'port': 5434,
            'database': 'analytics',
            'user': 'analytics',
            'password': 'analyticspass'
        }
    
    def get_connection(self):
        """Get database connection"""
        return psycopg2.connect(**self.connection_params)
    
    def execute_query(self, query: str) -> pd.DataFrame:
        """Execute query and return DataFrame"""
        try:
            with self.get_connection() as conn:
                return pd.read_sql_query(query, conn)
        except Exception as e:
            print(f"Query execution error: {e}")
            return pd.DataFrame()
    
    def cache_query_result(self, query: str, result_data: Dict[Any, Any]):
        """Cache query results for faster subsequent access"""
        try:
            query_hash = hashlib.md5(query.encode()).hexdigest()
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO query_cache (query_hash, query_text, result_data) VALUES (%s, %s, %s) ON CONFLICT (query_hash) DO UPDATE SET result_data = %s, created_at = CURRENT_TIMESTAMP",
                        (query_hash, query, json.dumps(result_data), json.dumps(result_data))
                    )
        except Exception as e:
            print(f"Caching error: {e}")
    
    def get_cached_result(self, query: str) -> Dict[Any, Any]:
        """Get cached query result"""
        try:
            query_hash = hashlib.md5(query.encode()).hexdigest()
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT result_data FROM query_cache WHERE query_hash = %s",
                        (query_hash,)
                    )
                    result = cursor.fetchone()
                    return json.loads(result[0]) if result else None
        except Exception as e:
            print(f"Cache retrieval error: {e}")
            return None
    
    def get_sales_summary(self) -> pd.DataFrame:
        """Get sales data summary"""
        query = """
        SELECT 
            region,
            COUNT(*) as total_transactions,
            SUM(sales_amount) as total_sales,
            AVG(sales_amount) as avg_sales
        FROM sales_data 
        GROUP BY region 
        ORDER BY total_sales DESC
        """
        return self.execute_query(query)
    
    def insert_data(self, table: str, data: Dict[str, Any]):
        """Insert data into table"""
        try:
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    columns = list(data.keys())
                    values = list(data.values())
                    placeholders = ','.join(['%s'] * len(values))
                    query = f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders})"
                    cursor.execute(query, values)
        except Exception as e:
            print(f"Insert error: {e}")

# Test the connection
if __name__ == "__main__":
    analytics = PostgresAnalytics()
    try:
        df = analytics.get_sales_summary()
        print("[SUCCESS] PostgreSQL Analytics Engine Ready!")
        print(f"[DATA] Sample data: {len(df)} regions found")
        print(df)
    except Exception as e:
        print(f"[ERROR] Connection error: {e}")