from temporalio import activity
from database.db_client import db_client
from config.dspy_config import QueryUnderstandingCoT, NaturalLanguageToPostgresCoT
import traceback
import json
from datetime import datetime, date
import decimal

# Custom JSON encoder to handle datetime objects
class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        elif isinstance(obj, decimal.Decimal):
            return float(obj)
        return super().default(obj)


@activity.defn
async def understand_query_intent(user_query: str) -> dict:
    """Understand user query and identify target tables"""
    try:
        # Get available tables
        available_tables = await db_client.get_available_tables()
        
        if not available_tables:
            return {
                'success': False,
                'error': 'No datasets uploaded yet. Please upload a CSV file first.'
            }
        
        # Format table info for LLM
        tables_info = []
        for table in available_tables:
            columns_info = table.get('columns_info', {})
            if isinstance(columns_info, str):
                columns_info = json.loads(columns_info)
            
            tables_info.append(f"""
            Table: {table['table_name']}
            Filename: {table['filename']}
            Rows: {table['row_count']}
            Columns: {', '.join(columns_info.keys()) if columns_info else 'N/A'}
            """)
        
        available_tables_str = '\n'.join(tables_info)
        
        # Use LLM to understand query
        understander = QueryUnderstandingCoT()
        result = understander(
            user_query=user_query,
            available_tables=available_tables_str
        )
        
        activity.logger.info(f"[SUCCESS] Query intent: {result.query_intent}")
        
        return {
            'success': True,
            'query_intent': result.query_intent,
            'target_table': result.target_table,
            'key_columns': result.key_columns,
            'aggregation_needed': str(result.aggregation_needed).lower() in ['true', 'yes', '1'],
            'reasoning': result.reasoning
        }
        
    except Exception as e:
        activity.logger.error(f"Query understanding error: {e}")
        traceback.print_exc()
        return {'success': False, 'error': str(e)}


@activity.defn
async def generate_sql_query(query_info: dict, user_query: str) -> dict:
    """Convert natural language to PostgreSQL query"""
    try:
        target_table = query_info['target_table']
        
        # Get table schema
        schema_info = await db_client.get_table_schema(target_table)
        
        # Format schema for LLM
        columns_str = ', '.join([
            f"{col['column_name']} ({col['data_type']})" 
            for col in schema_info['columns']
        ])
        
        sample_data_str = json.dumps(schema_info['sample_data'][:3], indent=2, cls=DateTimeEncoder)
        
        # Generate SQL
        generator = NaturalLanguageToPostgresCoT()
        result = generator(
            user_query=user_query,
            table_schema=f"Table: {target_table}\nColumns: {columns_str}",
            sample_data=sample_data_str
        )
        
        activity.logger.info(f"[SEARCH] DSPy Result: {result}")
        
        # Extract SQL query
        sql_query = ""
        if hasattr(result, 'sql_query'):
            sql_query = result.sql_query.strip()
        elif hasattr(result, 'completions') and result.completions:
            # Sometimes DSPy returns completions
            sql_query = result.completions[0].sql_query.strip()
        else:
            activity.logger.error(f"[ERROR] No SQL query in result: {result}")
            return {
                'success': False,
                'error': f'No SQL query generated. Result: {result}'
            }
        
        # Remove markdown code blocks if present
        # "```sql\nSELECT * FROM employees WHERE dept = 'bfsi';\n```"
        sql_query = sql_query.replace('```sql', '').replace('```', '').strip()
        
        # Handle multiple statements - take only the first one
        if ';' in sql_query:
            statements = [stmt.strip() for stmt in sql_query.split(';') if stmt.strip()]
            if len(statements) > 1:
                activity.logger.warning(f"[WARNING] Multiple statements detected ({len(statements)} statements)")
                activity.logger.info(f"[SEARCH] All statements: {statements}")
                
                # Find the most relevant statement (prefer one with user's keywords)
                user_keywords = user_query.lower().split()
                best_statement = statements[0]  # Default to first
                
                for stmt in statements:
                    stmt_lower = stmt.lower()
                    # Score each statement by keyword matches
                    score = sum(1 for keyword in user_keywords if keyword in stmt_lower)
                    if score > 0:
                        best_statement = stmt
                        break
                
                sql_query = best_statement
                activity.logger.info(f"[TARGET] Selected statement: {sql_query}")
            else:
                # Remove trailing semicolon
                sql_query = sql_query.rstrip(';').strip()
        
        activity.logger.info(f"[CONFIG] Cleaned SQL: {sql_query}")
        
        # Ensure it's a SELECT query
        if not sql_query.upper().startswith('SELECT'):
            activity.logger.error(f"[ERROR] Not a SELECT query: {sql_query}")
            return {
                'success': False,
                'error': f'Generated query is not a SELECT statement. Got: {sql_query}'
            }
        
        # Validate SQL structure for common errors
        sql_upper = sql_query.upper()
        
        # Check for GROUP BY issues
        if 'GROUP BY' in sql_upper and 'SELECT' in sql_upper:
            # Extract SELECT and GROUP BY parts (basic validation)
            select_part = sql_query[sql_query.upper().find('SELECT')+6:sql_query.upper().find('FROM')].strip()
            if 'GROUP BY' in sql_upper:
                group_by_part = sql_query[sql_query.upper().find('GROUP BY')+8:].strip()
                # Remove ORDER BY and LIMIT from GROUP BY part
                for keyword in ['ORDER BY', 'LIMIT', 'HAVING']:
                    if keyword in group_by_part.upper():
                        group_by_part = group_by_part[:group_by_part.upper().find(keyword)].strip()
                
                activity.logger.info(f"[SEARCH] SELECT part: {select_part}")
                activity.logger.info(f"[SEARCH] GROUP BY part: {group_by_part}")
        
        # Add LIMIT if not present
        if 'LIMIT' not in sql_query.upper():
            sql_query += ' LIMIT 1000'
        
        activity.logger.info(f"[SUCCESS] Generated SQL: {sql_query}")
        
        return {
            'success': True,
            'sql_query': sql_query,
            'explanation': result.explanation,
            'confidence_score': result.confidence_score
        }
        
    except Exception as e:
        activity.logger.error(f"SQL generation error: {e}")
        traceback.print_exc()
        return {'success': False, 'error': str(e)}


@activity.defn
async def validate_sql_query(sql_query: str) -> dict:
    """Validate SQL for security"""
    try:
        dangerous_keywords = [
            'DROP', 'DELETE', 'TRUNCATE', 'ALTER', 'CREATE TABLE', 
            'INSERT', 'UPDATE', 'GRANT', 'REVOKE', 'EXECUTE'
        ]
        
        sql_upper = sql_query.upper()
        
        for keyword in dangerous_keywords:
            if keyword in sql_upper:
                return {
                    'is_valid': False,
                    'message': f"Dangerous keyword '{keyword}' not allowed"
                }
        
        if not sql_upper.strip().startswith('SELECT'):
            return {
                'is_valid': False,
                'message': 'Only SELECT queries are allowed'
            }
        
        # Check for multiple statements
        if ';' in sql_query.strip()[:-1]:  # Ignore trailing semicolon
            return {
                'is_valid': False,
                'message': 'Multiple statements not allowed'
            }
        
        return {
            'is_valid': True,
            'message': 'Query is valid'
        }
        
    except Exception as e:
        return {
            'is_valid': False,
            'message': f'Validation error: {str(e)}'
        }


def fix_common_sql_errors(sql_query: str, error_message: str) -> str:
    """Fix common SQL errors automatically"""
    
    if "must appear in the GROUP BY clause" in error_message:
        # Try to fix GROUP BY issues by ensuring proper aggregation
        sql_upper = sql_query.upper()
        
        # For queries asking for "top" items, ensure we use aggregation
        if any(word in sql_query.lower() for word in ['top', 'highest', 'most', 'maximum']):
            # Common pattern: SELECT col1, col2 FROM table GROUP BY col1 ORDER BY col2
            # Should be: SELECT col1, SUM(col2) as total_col2 FROM table GROUP BY col1 ORDER BY total_col2
            
            # Simple fix: wrap numeric columns in SUM()
            if 'sales' in sql_query.lower() and 'SUM(' not in sql_upper:
                # Replace sales column with SUM(sales)
                import re
                sql_query = re.sub(r'\btotal_sales\b', 'SUM(sales_amount) as total_sales', sql_query, flags=re.IGNORECASE)
                sql_query = re.sub(r'\bsales\b(?!\s*\()', 'SUM(sales) as total_sales', sql_query, flags=re.IGNORECASE)
    
    elif "syntax error at or near \"UNION\"" in error_message or "UNION" in sql_query.upper():
        # Fix UNION syntax errors by splitting and taking the first valid query
        if 'UNION' in sql_query.upper():
            # Split by UNION and take the first part
            parts = sql_query.split('UNION')
            if len(parts) > 1:
                first_query = parts[0].strip()
                # Remove any trailing ORDER BY/LIMIT that might interfere with UNION
                first_query = first_query.rstrip(';').strip()
                sql_query = first_query
                
                # Add LIMIT if not present
                if 'LIMIT' not in sql_query.upper():
                    sql_query += ' LIMIT 100'
    
    return sql_query


@activity.defn
async def execute_postgres_query(sql_query: str, user_query: str) -> dict:
    """Execute SQL query on Postgres"""
    try:
        results = await db_client.execute_query(sql_query)
        
        activity.logger.info(
            f"[SUCCESS] Query executed: {results['row_count']} rows in {results['execution_time_ms']}ms"
        )
        
        return {
            'success': True,
            'sql_query': sql_query,
            'user_query': user_query,
            'results': results,
            'execution_time_ms': results['execution_time_ms']
        }
        
    except Exception as e:
        error_message = str(e)
        activity.logger.error(f"[ERROR] Query execution error: {error_message}")
        
        # Try to fix common SQL errors
        if any(keyword in error_message for keyword in ['GROUP BY', 'aggregate function', 'grouping', 'UNION', 'syntax error']):
            error_type = "UNION syntax" if "UNION" in error_message else "GROUP BY"
            activity.logger.info(f"[CONFIG] Attempting to fix {error_type} error...")
            
            fixed_sql = fix_common_sql_errors(sql_query, error_message)
            if fixed_sql != sql_query:
                activity.logger.info(f"[CONFIG] Fixed SQL: {fixed_sql}")
                
                try:
                    # Retry with fixed query
                    results = await db_client.execute_query(fixed_sql)
                    activity.logger.info(f"[SUCCESS] Fixed query executed successfully!")
                    
                    return {
                        'success': True,
                        'sql_query': fixed_sql,
                        'original_query': sql_query,
                        'user_query': user_query,
                        'results': results,
                        'execution_time_ms': results['execution_time_ms'],
                        'was_auto_fixed': True,
                        'fix_type': error_type
                    }
                    
                except Exception as retry_error:
                    activity.logger.error(f"[ERROR] Fixed query also failed: {retry_error}")
            else:
                activity.logger.warning(f"🚫 Could not auto-fix {error_type} error")
        
        # If we reach here, the query couldn't be fixed
        activity.logger.error(f"Query execution error: {e}")
        traceback.print_exc()
        return {
            'success': False,
            'error': str(e),
            'sql_query': sql_query
        }