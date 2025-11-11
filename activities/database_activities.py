"""
Database Activities for Temporal Workflows
"""
from temporalio import activity
import json


@activity.defn
async def get_available_tables() -> dict:
    """
    Get list of all user-uploaded tables from database
    
    Returns:
        Dict with list of tables and their metadata
    """
    try:
        from database.db_client import db_client
        
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            # Get all user_data tables
            tables_result = await conn.fetch("""
                SELECT 
                    table_name,
                    (SELECT COUNT(*) FROM information_schema.columns 
                     WHERE columns.table_name = tables.table_name) as column_count
                FROM information_schema.tables
                WHERE table_schema = 'public' 
                AND table_name LIKE 'user_data_%'
                ORDER BY table_name
            """)
            
            tables_list = []
            for table_row in tables_result:
                table_name = table_row['table_name']
                
                # Get columns for this table
                columns_result = await conn.fetch("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_name = $1
                    AND column_name NOT IN ('id', 'uploaded_at')
                    ORDER BY ordinal_position
                """, table_name)
                
                columns = [row['column_name'] for row in columns_result]
                
                # Get row count
                count_result = await conn.fetchval(f"SELECT COUNT(*) FROM {table_name}")
                
                tables_list.append({
                    'table_name': table_name,
                    'columns': columns,
                    'row_count': count_result
                })
            
            return {
                'success': True,
                'tables': tables_list,
                'tables_json': json.dumps(tables_list)
            }
            
    except Exception as e:
        print(f"❌ Error in get_available_tables: {str(e)}")
        return {
            'success': False,
            'error': str(e),
            'tables': [],
            'tables_json': '[]'
        }


@activity.defn
async def get_table_schema_activity(table_name: str) -> dict:
    """
    Get table schema and sample data with robust error handling
    
    Args:
        table_name: Name of the table (will be cleaned if needed)
        
    Returns:
        Dict with table schema and sample data
    """
    try:
        from database.db_client import db_client
        import re
        
        # ✅ FIX: Clean the table name if it has extra text
        # Extract actual table name from any verbose text
        table_match = re.search(r'user_data_\w+', table_name)
        if table_match:
            clean_table_name = table_match.group(0)
        else:
            # Try to extract from quotes
            quote_match = re.search(r'"([^"]+)"', table_name)
            if quote_match:
                clean_table_name = quote_match.group(1)
            else:
                # Remove common prefixes and clean
                clean_table_name = table_name.replace("The target table is ", "")
                clean_table_name = clean_table_name.replace('"', '').strip()
                # Take only the first word if multiple words
                if ' ' in clean_table_name:
                    clean_table_name = clean_table_name.split()[0]
        
        print(f"🔍 Original table_name: {table_name}")
        print(f"✨ Cleaned table_name: {clean_table_name}")
        
        await db_client.initialize()
        
        async with db_client.pool.acquire() as conn:
            # Get column information
            columns_result = await conn.fetch("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_name = $1
                AND column_name NOT IN ('id', 'uploaded_at')
                ORDER BY ordinal_position
            """, clean_table_name)
            
            if not columns_result:
                return {
                    'success': False,
                    'error': f'Table "{clean_table_name}" not found or has no columns',
                    'table_schema': f'Table: {clean_table_name}\nColumns: (table not found)',
                    'sample_data': '[]'
                }
            
            # Build schema string
            columns_info = []
            column_names = []
            for row in columns_result:
                col_name = row['column_name']
                col_type = row['data_type']
                nullable = 'NULL' if row['is_nullable'] == 'YES' else 'NOT NULL'
                columns_info.append(f"{col_name} {col_type} {nullable}")
                column_names.append(col_name)
            
            schema_str = f"Table: {clean_table_name}\nColumns: {', '.join(column_names)}\n\nColumn Details:\n" + '\n'.join(columns_info)
            
            # Get sample data
            sample_query = f'SELECT * FROM {clean_table_name} LIMIT 5'
            sample_rows = await conn.fetch(sample_query)
            sample_data = [dict(row) for row in sample_rows]
            
            print(f"✅ Schema retrieved successfully for {clean_table_name}")
            print(f"   Columns: {', '.join(column_names)}")
            print(f"   Sample rows: {len(sample_data)}")
            
            return {
                'success': True,
                'table_name': clean_table_name,
                'table_schema': schema_str,
                'sample_data': json.dumps(sample_data, default=str),
                'column_count': len(columns_result),
                'columns': column_names
            }
            
    except Exception as e:
        print(f"❌ Error in get_table_schema_activity: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'success': False,
            'error': str(e),
            'table_schema': f'Table: {table_name}\nError: {str(e)}',
            'sample_data': '[]'
        }