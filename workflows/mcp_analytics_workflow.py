"""
Enhanced MCP-Enabled Analytics Workflow
User-friendly implementation with LLM-driven visualization decisions
"""
from temporalio import workflow
from datetime import timedelta
import json


@workflow.defn
class MCPAnalyticsWorkflow:
    """
    Enhanced Analytics workflow with intelligent visualization decisions
    
    Flow:
    1. Check cache for existing results
    2. If cache miss: Get tables → Understand query → Extract table → Generate SQL → Execute
    3. Store results in cache
    4. LLM decides: Visualization needed or text-only response?
    5. If visualization needed: Call VisualizationAgentWorkflow
    6. Return appropriate response to user
    """
    
    @workflow.run
    async def run(self, user_query: str, user_preference: str = "auto") -> dict:
        workflow.logger.info(f"🚀 Enhanced MCPAnalyticsWorkflow Started")
        workflow.logger.info(f"   Query: {user_query}")
        workflow.logger.info(f"   User Preference: {user_preference}")
        
        # Step 1: Check cache for existing results
        workflow.logger.info("🔍 Step 1: Checking cache...")
        
        from activities.mcp_activities import mcp_check_cache
        
        cache_result = await workflow.execute_activity(
            mcp_check_cache,
            args=(user_query,),
            start_to_close_timeout=timedelta(seconds=10)
        )
        
        if cache_result.get('cache_hit'):
            workflow.logger.info(f"✅ Cache HIT - Retrieved cached results")
            cached_results = cache_result['results']
            cache_id = cache_result['cache_id']
            
            # Even for cached results, use LLM to decide on visualization
            return await self._handle_results_with_intelligent_visualization(
                user_query, cached_results, cache_id, user_preference=user_preference, is_cached=True
            )
        
        # Cache miss - execute full analytics pipeline
        workflow.logger.info(f"❌ Cache MISS - Executing full analytics pipeline")
        
        # Step 2: Get available tables
        workflow.logger.info("📋 Step 2: Getting available tables...")
        
        from activities.database_activities import get_available_tables
        
        tables_result = await workflow.execute_activity(
            get_available_tables,
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not tables_result['success']:
            return {'success': False, 'error': 'Failed to get available tables'}
        
        available_tables_str = tables_result['tables_json']
        workflow.logger.info(f"✅ Found {len(json.loads(available_tables_str))} available tables")
        
        # Step 3: Understand user query
        workflow.logger.info("🧠 Step 3: Understanding user query...")
        
        from activities.mcp_activities import mcp_understand_query
        
        query_understanding = await workflow.execute_activity(
            mcp_understand_query,
            args=(user_query, available_tables_str),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not query_understanding['success']:
            return {'success': False, 'error': 'Failed to understand query'}
        
        workflow.logger.info(f"✅ Query intent: {query_understanding['query_intent']}")
        workflow.logger.info(f"   Target table: {query_understanding['target_table']}")
        
        # Step 4: Extract and validate table name
        workflow.logger.info("🎯 Step 4: Extracting table name...")
        
        from activities.orchestrator_activities import llm_extract_table_name
        
        table_extraction = await workflow.execute_activity(
            llm_extract_table_name,
            args=(query_understanding['target_table'], available_tables_str),
            start_to_close_timeout=timedelta(seconds=45)
        )
        
        if not table_extraction['success']:
            return {'success': False, 'error': f"Failed to extract table name: {table_extraction.get('error')}"}
        
        target_table = table_extraction['table_name']
        workflow.logger.info(f"✅ Using table: {target_table} (confidence: {table_extraction['confidence']})")
        
        # Step 5: Get table schema and sample data
        workflow.logger.info("📊 Step 5: Getting table schema...")
        
        from activities.database_activities import get_table_schema_activity
        
        schema_result = await workflow.execute_activity(
            get_table_schema_activity,
            args=(target_table,),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not schema_result['success']:
            return {'success': False, 'error': f"Failed to get table schema: {schema_result.get('error')}"}
        
        table_schema = schema_result['table_schema']
        sample_data = schema_result['sample_data']
        workflow.logger.info(f"✅ Got schema for table: {schema_result['table_name']}")
        
        # Step 6: Generate SQL query
        workflow.logger.info("🔧 Step 6: Generating SQL query...")
        
        from activities.mcp_activities import mcp_generate_sql
        
        sql_result = await workflow.execute_activity(
            mcp_generate_sql,
            args=(user_query, table_schema, sample_data),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not sql_result['success']:
            return {'success': False, 'error': f"Failed to generate SQL: {sql_result.get('error')}"}
        
        workflow.logger.info(f"✅ Generated SQL: {sql_result['sql_query'][:100]}...")
        
        # Step 7: Execute SQL query
        workflow.logger.info("⚡ Step 7: Executing SQL query...")
        
        from activities.mcp_activities import mcp_execute_query
        
        query_result = await workflow.execute_activity(
            mcp_execute_query,
            args=(sql_result['sql_query'],),
            start_to_close_timeout=timedelta(seconds=60)
        )
        
        if not query_result['success']:
            return {'success': False, 'error': f"Failed to execute query: {query_result.get('error')}"}
        
        workflow.logger.info(f"✅ Query executed: {query_result['row_count']} rows returned")
        
        # Step 8: Store results in cache
        workflow.logger.info("💾 Step 8: Storing results in cache...")
        
        from activities.cache_activities import store_query_cache
        
        cache_id = await workflow.execute_activity(
            store_query_cache,
            args=({
                'user_query': user_query,
                'sql_query': sql_result['sql_query'],
                'results': query_result,
                'execution_time_ms': query_result.get('execution_time_ms', 0)
            },),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        workflow.logger.info(f"✅ Results cached with ID: {cache_id}")
        
        # Step 9: Intelligent decision on visualization vs text response
        return await self._handle_results_with_intelligent_visualization(
            user_query, query_result, cache_id, user_preference=user_preference, sql_query=sql_result['sql_query'], is_cached=False
        )
    
    async def _handle_results_with_intelligent_visualization(
        self, 
        user_query: str, 
        query_results: dict, 
        cache_id: str, 
        user_preference: str = "auto",
        sql_query: str = None,
        is_cached: bool = False
    ) -> dict:
        """
        Use LLM to intelligently decide whether to generate visualization or return text-only response
        """
        workflow.logger.info(f"🎨 Step: Deciding on response type (User preference: {user_preference})...")
        
        # Determine final response type based on user preference and LLM decision
        if user_preference == "visualization":
            # User explicitly wants visualization
            workflow.logger.info("👤 User chose: Force visualization")
            needs_visualization = True
            viz_decision = {
                'needs_visualization': True,
                'confidence_score': 1.0,
                'reasoning': 'User explicitly requested visualization',
                'suggested_response_type': 'chart_with_text',
                'user_override': True
            }
        elif user_preference == "text_only":
            # User explicitly wants text-only
            workflow.logger.info("👤 User chose: Force text-only response")
            needs_visualization = False
            viz_decision = {
                'needs_visualization': False,
                'confidence_score': 1.0,
                'reasoning': 'User explicitly requested text-only response',
                'suggested_response_type': 'text_only',
                'user_override': True
            }
        else:
            # Let AI decide (auto mode)
            workflow.logger.info("🤖 Using AI decision for response type...")
            
            # Prepare results summary for LLM analysis
            results_summary = json.dumps({
                'columns': query_results['columns'],
                'row_count': query_results['row_count'],
                'data_preview': query_results['data'][:3] if query_results.get('data') else [],
                'execution_time_ms': query_results.get('execution_time_ms', 0)
            })
            
            # Use LLM to decide if visualization is needed
            from activities.orchestrator_activities import llm_decide_visualization
            
            viz_decision = await workflow.execute_activity(
                llm_decide_visualization,
                args=(user_query, results_summary, sql_query or ""),
                start_to_close_timeout=timedelta(seconds=30)
            )
            
            needs_visualization = viz_decision['needs_visualization']
        
        workflow.logger.info(f"🎯 Final Decision: {'Visualization NEEDED' if needs_visualization else 'Text response ONLY'}")
        workflow.logger.info(f"   Confidence: {viz_decision['confidence_score']}")
        workflow.logger.info(f"   Reasoning: {viz_decision['reasoning']}")
        
        # Based on final decision, either generate visualization or return text response
        if needs_visualization:
            workflow.logger.info("🎨 Generating visualization via VisualizationAgentWorkflow...")
            
            # Call separate VisualizationAgentWorkflow for complete visualization pipeline
            from workflows.visualization_agent_workflow import VisualizationAgentWorkflow
            
            viz_result = await workflow.execute_child_workflow(
                VisualizationAgentWorkflow.run,
                args=(cache_id, user_query, query_results),
                id=f"viz-agent-{workflow.info().workflow_id}"
            )
            
            # Return complete response with visualization
            return {
                'success': True,
                'cached': is_cached,
                'response_type': 'visualization',
                'user_preference': user_preference,
                'sql_query': sql_query,
                'results': query_results,
                'visualization': viz_result.get('visualization', {}),
                'narrative': viz_result.get('narrative', {}),
                'llm_decision': viz_decision,
                'metadata': {
                    'cache_id': cache_id,
                    'workflow_type': 'mcp_analytics_with_visualization',
                    'visualization_workflow_result': viz_result
                }
            }
        else:
            workflow.logger.info("📝 Returning text-only response (no visualization needed)")
            
            # Generate simple textual response
            textual_response = self._generate_textual_response(
                user_query, query_results, viz_decision.get('textual_answer')
            )
            
            return {
                'success': True,
                'cached': is_cached,
                'response_type': 'text_only',
                'user_preference': user_preference,
                'sql_query': sql_query,
                'results': query_results,
                'textual_answer': textual_response,
                'llm_decision': viz_decision,
                'metadata': {
                    'cache_id': cache_id,
                    'workflow_type': 'mcp_analytics_text_only'
                }
            }
    
    def _generate_textual_response(self, user_query: str, query_results: dict, llm_answer: str = None) -> str:
        """Generate a clear textual response for queries that don't need visualization"""
        
        if llm_answer and llm_answer.strip():
            return llm_answer
        
        # Fallback response generation
        row_count = query_results.get('row_count', 0)
        columns = query_results.get('columns', [])
        data = query_results.get('data', [])
        
        if row_count == 0:
            return f"No results found for your query: '{user_query}'"
        
        if row_count == 1 and len(columns) == 1:
            # Single value response
            value = data[0].get(columns[0]) if data else "N/A"
            return f"Answer: {value}"
        
        if row_count <= 5:
            # Small result set - show all results
            response = f"Found {row_count} result(s):\n\n"
            for i, row in enumerate(data, 1):
                response += f"{i}. "
                for col in columns:
                    response += f"{col}: {row.get(col, 'N/A')} | "
                response = response.rstrip(" | ") + "\n"
            return response
        else:
            # Large result set - show summary
            return f"Found {row_count} results matching your query. The data includes columns: {', '.join(columns)}. Use visualization for better insights."


@workflow.defn
class MCPUploadWorkflow:
    """Upload workflow using MCP tools"""
    
    @workflow.run
    async def run(self, file_data: dict) -> dict:
        workflow.logger.info(f"📤 MCPUploadWorkflow Started")
        workflow.logger.info(f"   File: {file_data.get('filename', 'unknown')}")
        
        # Debug logging for file data
        workflow.logger.info(f"🔍 MCPUploadWorkflow received data keys: {list(file_data.keys())}")
        workflow.logger.info(f"   Has file_bytes: {'file_bytes' in file_data}")
        workflow.logger.info(f"   Has filename: {'filename' in file_data}")
        
        # Validate required fields first
        missing_fields = []
        if 'file_bytes' not in file_data or not file_data['file_bytes']:
            missing_fields.append('file_bytes')
        if 'filename' not in file_data or not file_data['filename']:
            missing_fields.append('filename')
        
        if missing_fields:
            return {
                'success': False, 
                'error': f'MCPUploadWorkflow: Missing required fields: {missing_fields}. Available fields: {list(file_data.keys())}. This indicates a data normalization issue in the orchestrator.'
            }
        
        # Step 1: Validate CSV
        from activities.mcp_activities import mcp_validate_csv
        
        csv_info = await workflow.execute_activity(
            mcp_validate_csv,
            args=(file_data['file_bytes'], file_data['filename']),
            start_to_close_timeout=timedelta(seconds=60)
        )
        
        if not csv_info['success']:
            return {'success': False, 'error': 'CSV validation failed'}
        
        workflow.logger.info(f"✅ CSV validated: {csv_info['row_count']} rows")
        
        # Step 2: Infer schema
        from activities.mcp_activities import mcp_infer_schema
        
        columns = ','.join(csv_info['columns'])
        sample_data = json.dumps(csv_info['sample_data'])
        
        schema_info = await workflow.execute_activity(
            mcp_infer_schema,
            args=(columns, sample_data, file_data['filename']),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not schema_info['success']:
            return {'success': False, 'error': 'Schema inference failed'}
        
        workflow.logger.info(f"✅ Schema inferred: {schema_info['table_name']}")
        
        # Step 3: Create table
        from activities.mcp_activities import mcp_create_table
        
        create_result = await workflow.execute_activity(
            mcp_create_table,
            args=(schema_info['table_name'], schema_info['column_types']),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        if not create_result['success']:
            return {'success': False, 'error': 'Table creation failed'}
        
        workflow.logger.info(f"✅ Table created: {schema_info['table_name']}")
        
        # Step 4: Load data
        from activities.mcp_activities import mcp_load_csv_data
        import base64
        
        file_bytes_data = file_data['file_bytes']
        if isinstance(file_bytes_data, list):
            file_bytes_data = bytes(file_bytes_data)
        
        if not isinstance(file_bytes_data, str):
            file_bytes_b64 = base64.b64encode(file_bytes_data).decode()
        else:
            file_bytes_b64 = file_bytes_data
        
        load_result = await workflow.execute_activity(
            mcp_load_csv_data,
            args=(schema_info['table_name'], file_bytes_b64, file_data['filename']),
            start_to_close_timeout=timedelta(seconds=120)
        )
        
        if not load_result['success']:
            return {'success': False, 'error': 'Data loading failed'}
        
        workflow.logger.info(f"✅ Data loaded: {load_result.get('rows_inserted', 0)} rows")
        
        # Step 5: Save metadata
        from activities.mcp_activities import mcp_save_dataset_metadata
        
        file_size_bytes = len(file_bytes_data) if isinstance(file_bytes_data, bytes) else len(file_bytes_b64.encode())
        
        metadata_result = await workflow.execute_activity(
            mcp_save_dataset_metadata,
            args=(
                file_data['filename'],
                schema_info['table_name'],
                load_result.get('rows_inserted', csv_info['row_count']),
                csv_info['column_count'],
                csv_info['columns_info'],
                file_size_bytes,
                schema_info,
                "system"
            ),
            start_to_close_timeout=timedelta(seconds=30)
        )
        
        workflow.logger.info(f"✅ Upload workflow completed")
        
        return {
            'success': True,
            'table_name': schema_info['table_name'],
            'row_count': load_result.get('rows_inserted', csv_info['row_count']),
            'column_count': csv_info['column_count'],
            'dataset_id': metadata_result.get('dataset_id'),
            'message': f"Successfully uploaded {load_result.get('rows_inserted', 0)} rows"
        }