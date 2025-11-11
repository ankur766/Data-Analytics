"""
MCP Server for CSV Upload Operations
Exposes upload activities as MCP tools via Streamable HTTP
"""
from mcp.server.fastmcp import FastMCP
from typing import Dict
import pandas as pd
import io
import json
import re
import os
import sys

# Ensure project root is on sys.path so imports like `database.*` work
# even when this module is executed with cwd set to `mcp_servers`

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def get_db_client():
    """Robustly import and return the singleton db_client.

    This handles cases where the process CWD or sys.path isn't set up
    to find the project root (e.g., when FastMCP runs tools from a
    different working directory).
    """
    try:
        from database.db_client import db_client
        return db_client
    except Exception:
        # Attempt to repair sys.path and import again
        import importlib
        proj_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        if proj_root not in sys.path:
            sys.path.insert(0, proj_root)
        db_mod = importlib.import_module('database.db_client')
        return db_mod.db_client

mcp = FastMCP("UploadServer")


@mcp.tool()
async def validate_csv_file(file_bytes_b64: str, filename: str) -> Dict:
    """
    Validate and parse uploaded CSV file
    
    Args:
        file_bytes_b64: Base64 encoded file bytes
        filename: Name of the uploaded file
        
    Returns:
        Dict with validation results and file metadata
    """
    try:
        # Decode base64
        import base64
        file_bytes = base64.b64decode(file_bytes_b64)
        
        # Parse CSV
        df = pd.read_csv(io.BytesIO(file_bytes))
        
        # Clean column names
        df.columns = [re.sub(r'[^a-zA-Z0-9_]', '_', col.lower().strip()) 
                      for col in df.columns]
        
        # Get column info
        columns_info = {}
        for col in df.columns:
            dtype = str(df[col].dtype)
            columns_info[col] = {
                'dtype': dtype,
                'null_count': int(df[col].isnull().sum()),
                'unique_count': int(df[col].nunique())
            }
        
        return {
            'success': True,
            'filename': filename,
            'row_count': len(df),
            'column_count': len(df.columns),
            'columns': df.columns.tolist(),
            'columns_info': columns_info,
            'sample_data': df.head(5).to_dict('records'),
            'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()}
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def infer_table_schema(columns: str, sample_data: str, filename: str) -> Dict:
    """
    Infer optimal PostgreSQL table schema from CSV data
    
    Args:
        columns: Comma-separated column names
        sample_data: JSON string of sample rows
        filename: CSV filename
        
    Returns:
        Dict with table name and column type mappings
    """
    try:
        column_list = columns.split(',')
        sample_rows = json.loads(sample_data)
        
        # Generate table name
        base_name = re.sub(r'[^a-zA-Z0-9_]', '_', filename.split('.')[0].lower())
        table_name = f"user_data_{base_name}"
        
        # Infer column types from sample data
        column_types = {}
        if sample_rows:
            first_row = sample_rows[0]
            for col in column_list:
                col_clean = col.strip()
                if col_clean in first_row:
                    value = first_row[col_clean]
                    
                    # Type inference
                    if isinstance(value, (int, float)):
                        if isinstance(value, int):
                            column_types[col_clean] = 'INTEGER'
                        else:
                            column_types[col_clean] = 'DOUBLE PRECISION'
                    elif isinstance(value, bool):
                        column_types[col_clean] = 'BOOLEAN'
                    else:
                        column_types[col_clean] = 'TEXT'
                else:
                    column_types[col_clean] = 'TEXT'
        
        return {
            'success': True,
            'table_name': table_name,
            'column_types': column_types,
            'reasoning': f'Inferred schema for {filename}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def create_postgres_table(table_name: str, column_types: str) -> Dict:
    """
    Create PostgreSQL table with inferred schema
    
    Args:
        table_name: Name of table to create
        column_types: JSON string mapping columns to SQL types
        
    Returns:
        Dict with creation status
    """
    try:
        db_client = get_db_client()

        types_dict = json.loads(column_types)
        
        # Build CREATE TABLE statement
        columns_def = []
        for col, col_type in types_dict.items():
            columns_def.append(f"{col} {col_type}")
        
        create_table_sql = f"""
        CREATE TABLE IF NOT EXISTS {table_name} (
            id SERIAL PRIMARY KEY,
            {', '.join(columns_def)},
            uploaded_at TIMESTAMP DEFAULT NOW()
        )
        """
        
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            await conn.execute(create_table_sql)
        
        return {
            'success': True,
            'table_name': table_name,
            'message': f'Table {table_name} created successfully'
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }


@mcp.tool()
async def save_dataset_metadata(filename: str, table_name: str, row_count: int, column_count: int, 
                               columns_info: str, file_size_bytes: int, schema_info: str, uploaded_by: str = "system") -> Dict:
    """
    Save dataset metadata to datasets table
    
    Args:
        filename: Name of the uploaded file
        table_name: Name of the created table
        row_count: Number of rows in dataset
        column_count: Number of columns in dataset
        columns_info: JSON string of column information
        file_size_bytes: Size of the file in bytes
        schema_info: JSON string of schema information (table_name, column_types, etc.)
        uploaded_by: User who uploaded the file
        
    Returns:
        Dict with save status and dataset_id
    """
    try:
        db_client = get_db_client()

        await db_client.initialize()
        
        # Insert dataset metadata
        insert_sql = """
            INSERT INTO uploaded_datasets (
                filename, table_name, row_count, column_count, 
                columns_info, file_size_bytes, uploaded_by, status, metadata
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING dataset_id
        """
        
        # Parse columns_info if it's a string
        if isinstance(columns_info, str):
            columns_info_json = json.loads(columns_info)
        else:
            columns_info_json = columns_info
        
        # Parse schema_info if it's a string
        if isinstance(schema_info, str):
            schema_info_json = json.loads(schema_info)
        else:
            schema_info_json = schema_info
            
        # Create metadata with schema_info and upload_status
        metadata_json = {
            "schema_info": schema_info_json,
            "upload_status": "completed"
        }
        
        async with db_client.pool.acquire() as conn:
            result = await conn.fetchrow(
                insert_sql,
                filename, table_name, row_count, column_count,
                json.dumps(columns_info_json), file_size_bytes, uploaded_by, 
                "active", json.dumps(metadata_json)
            )
            
            dataset_id = result['dataset_id']
        
        return {
            'success': True,
            'dataset_id': str(dataset_id),
            'message': f'Dataset metadata saved with ID: {dataset_id}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Failed to save dataset metadata: {str(e)}'
        }


@mcp.tool()
async def load_csv_data_to_table(table_name: str, file_bytes_b64: str, filename: str) -> Dict:
    """
    Load CSV data into PostgreSQL table
    
    Args:
        table_name: Name of existing table
        file_bytes_b64: Base64 encoded CSV file bytes
        filename: Name of the uploaded file
        
    Returns:
        Dict with loading status and row count
    """
    try:
        db_client = get_db_client()
        import base64
        
        # Decode and parse CSV
        file_bytes = base64.b64decode(file_bytes_b64)
        df = pd.read_csv(io.BytesIO(file_bytes))
        
        # Clean column names (same as validation step)
        df.columns = [re.sub(r'[^a-zA-Z0-9_]', '_', col.lower().strip()) 
                      for col in df.columns]
        
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            # Get table schema to match columns
            table_columns = await conn.fetch("""
                SELECT column_name FROM information_schema.columns 
                WHERE table_name = $1 AND column_name != 'id' AND column_name != 'uploaded_at'
                ORDER BY ordinal_position
            """, table_name)
            
            db_columns = [row['column_name'] for row in table_columns]
            
            # Filter DataFrame to match table columns
            matching_columns = [col for col in df.columns if col in db_columns]
            df_filtered = df[matching_columns]
            
            # Prepare INSERT statement
            placeholders = ', '.join([f'${i+1}' for i in range(len(matching_columns))])
            columns_str = ', '.join(matching_columns)
            
            insert_sql = f"""
                INSERT INTO {table_name} ({columns_str})
                VALUES ({placeholders})
            """
            
            # Insert data in batches
            rows_inserted = 0
            for _, row in df_filtered.iterrows():
                values = [row[col] for col in matching_columns]
                await conn.execute(insert_sql, *values)
                rows_inserted += 1
        
        return {
            'success': True,
            'table_name': table_name,
            'rows_inserted': rows_inserted,
            'message': f'Successfully loaded {rows_inserted} rows into {table_name}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Failed to load data: {str(e)}'
        }


@mcp.tool()
async def save_visualization(cache_id: str, chart_type: str, chart_config: str, 
                           chart_data_base64: str, chart_html: str, 
                           dimensions: str, file_size_bytes: int = 0) -> Dict:
    """
    Save visualization data to visualizations table
    
    Args:
        cache_id: UUID of the cache entry
        chart_type: Type of chart (bar, line, pie, etc.)
        chart_config: JSON string of chart configuration
        chart_data_base64: Base64 encoded chart data
        chart_html: HTML content of the chart
        dimensions: JSON string of chart dimensions
        file_size_bytes: Size of the visualization file in bytes
        
    Returns:
        Dict with save status and viz_id
    """
    try:
        db_client = get_db_client()

        await db_client.initialize()
        
        # Insert visualization data
        insert_sql = """
            INSERT INTO visualizations (
                cache_id, chart_type, chart_config, chart_data_base64,
                chart_html, dimensions, file_size_bytes
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING viz_id
        """
        
        # Parse JSON strings if they are strings
        chart_config_json = json.loads(chart_config) if isinstance(chart_config, str) else chart_config
        dimensions_json = json.loads(dimensions) if isinstance(dimensions, str) else dimensions
        
        async with db_client.pool.acquire() as conn:
            result = await conn.fetchrow(
                insert_sql,
                cache_id, chart_type, json.dumps(chart_config_json),
                chart_data_base64, chart_html, json.dumps(dimensions_json),
                file_size_bytes
            )
            
            viz_id = result['viz_id']
        
        return {
            'success': True,
            'viz_id': str(viz_id),
            'message': f'Visualization saved with ID: {viz_id}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Failed to save visualization: {str(e)}'
        }


@mcp.tool()
async def save_ai_narrative(cache_id: str, narrative_text: str, key_insights: str,
                          recommendations: str, sentiment: str = "neutral", 
                          confidence_score: float = 0.0) -> Dict:
    """
    Save AI narrative data to ai_narratives table
    
    Args:
        cache_id: UUID of the cache entry
        narrative_text: Generated narrative text
        key_insights: JSON string of key insights
        recommendations: JSON string of recommendations
        sentiment: Sentiment analysis result
        confidence_score: Confidence score of the analysis
        
    Returns:
        Dict with save status and narrative_id
    """
    try:
        db_client = get_db_client()

        await db_client.initialize()
        
        # Insert AI narrative data
        insert_sql = """
            INSERT INTO ai_narratives (
                cache_id, narrative_text, key_insights, recommendations,
                sentiment, confidence_score
            ) VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING narrative_id
        """
        
        # Parse JSON strings if they are strings
        key_insights_json = json.loads(key_insights) if isinstance(key_insights, str) else key_insights
        recommendations_json = json.loads(recommendations) if isinstance(recommendations, str) else recommendations
        
        async with db_client.pool.acquire() as conn:
            result = await conn.fetchrow(
                insert_sql,
                cache_id, narrative_text, json.dumps(key_insights_json),
                json.dumps(recommendations_json), sentiment, confidence_score
            )
            
            narrative_id = result['narrative_id']
        
        return {
            'success': True,
            'narrative_id': str(narrative_id),
            'message': f'AI narrative saved with ID: {narrative_id}'
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Failed to save AI narrative: {str(e)}'
        }


if __name__ == "__main__":
    import uvicorn
    
    HOST = "127.0.0.1"
    PORT = 8002
    
    print("=" * 60)
    print("UploadServer MCP - HTTP Server")
    print("=" * 60)
    print(f"Server URL: http://{HOST}:{PORT}")
    print("Available tools:")
    print("   - validate_csv_file")
    print("   - infer_table_schema")
    print("   - create_postgres_table")
    print("   - save_dataset_metadata")
    print("   - load_csv_data_to_table")
    print("   - save_visualization")
    print("   - save_ai_narrative")
    print("=" * 60)
    
    # Use FastMCP's streamable HTTP ASGI app with uvicorn
    uvicorn.run(
        mcp.streamable_http_app,
        host=HOST,
        port=PORT,
        log_level="info"
    )