"""
Specialized Visualization Agent Workflow
Handles chart generation, narrative creation, and visualization storage
"""
from temporalio import workflow
from datetime import timedelta
import json


@workflow.defn
class VisualizationAgentWorkflow:
    """
    Dedicated workflow for visualization generation and management
    Separates visualization logic from main analytics workflow
    """
    
    @workflow.run
    async def run(self, cache_id: str, user_query: str, query_results: dict) -> dict:
        """
        Execute complete visualization pipeline
        
        Args:
            cache_id: UUID of cached query results
            user_query: User's original query
            query_results: Query execution results
            
        Returns:
            Dict with visualization results and metadata
        """
        workflow.logger.info(f"🎨 VisualizationAgentWorkflow Started")
        workflow.logger.info(f"   Cache ID: {cache_id}")
        workflow.logger.info(f"   Query: {user_query[:50]}...")
        workflow.logger.info(f"   Results: {query_results['row_count']} rows, {len(query_results['columns'])} columns")
        
        try:
            # Step 1: Generate chart suggestion
            workflow.logger.info("📊 Step 1: Generating chart suggestion...")
            
            from activities.mcp_activities import mcp_suggest_chart
            
            data_summary = json.dumps({
                'columns': query_results['columns'],
                'row_count': query_results['row_count'],
                'data_types': self._analyze_data_types(query_results),
                'sample_values': self._extract_sample_values(query_results)
            })
            
            chart_suggestion = await workflow.execute_activity(
                mcp_suggest_chart,
                args=(data_summary, user_query),
                start_to_close_timeout=timedelta(seconds=30)
            )
            
            if not chart_suggestion.get('success', True):
                workflow.logger.error(f"❌ Chart suggestion failed: {chart_suggestion.get('error')}")
                return self._create_error_response("chart_suggestion_failed", chart_suggestion.get('error', 'Unknown error'))
            
            workflow.logger.info(f"✅ Chart suggestion: {chart_suggestion['chart_type']}")
            
            # Step 2: Generate chart visualization
            workflow.logger.info("🎨 Step 2: Generating chart visualization...")
            
            from activities.mcp_activities import mcp_generate_chart
            
            chart_result = await workflow.execute_activity(
                mcp_generate_chart,
                args=(cache_id, chart_suggestion['chart_type'], chart_suggestion.get('chart_config', {})),
                start_to_close_timeout=timedelta(seconds=60)
            )
            
            if not chart_result.get('success', True):
                workflow.logger.error(f"❌ Chart generation failed: {chart_result.get('error')}")
                return self._create_error_response("chart_generation_failed", chart_result.get('error', 'Unknown error'))
            
            workflow.logger.info(f"✅ Chart generated: {len(chart_result.get('chart_html', ''))} chars HTML")
            
            # Step 3: Generate AI narrative
            workflow.logger.info("📝 Step 3: Generating AI narrative...")
            
            from activities.mcp_activities import mcp_generate_narrative
            
            narrative_result = await workflow.execute_activity(
                mcp_generate_narrative,
                args=(cache_id, chart_suggestion['chart_type'], user_query),
                start_to_close_timeout=timedelta(seconds=30)
            )
            
            if not narrative_result.get('success', True):
                workflow.logger.warning(f"⚠️ Narrative generation failed: {narrative_result.get('error')}")
                # Continue without narrative - not critical
                narrative_result = {
                    'narrative_text': f"Analysis results for: {user_query}",
                    'key_insights': [],
                    'recommendations': [],
                    'sentiment': 'neutral'
                }
            
            workflow.logger.info(f"✅ Narrative generated: {len(narrative_result.get('narrative_text', ''))} chars")
            
            # Step 4: Save visualization metadata
            workflow.logger.info("💾 Step 4: Saving visualization metadata...")
            
            from activities.mcp_activities import mcp_save_visualization
            
            viz_save = await workflow.execute_activity(
                mcp_save_visualization,
                args=(
                    cache_id, 
                    chart_suggestion['chart_type'], 
                    chart_suggestion.get('chart_config', {}),
                    chart_result.get('chart_base64', ''),
                    chart_result.get('chart_html', ''),
                    {'width': 800, 'height': 600},
                    len(chart_result.get('chart_html', '').encode('utf-8'))
                ),
                start_to_close_timeout=timedelta(seconds=30)
            )
            
            # Step 5: Save AI narrative
            workflow.logger.info("📖 Step 5: Saving AI narrative...")
            
            from activities.mcp_activities import mcp_save_ai_narrative
            
            narrative_save = await workflow.execute_activity(
                mcp_save_ai_narrative,
                args=(
                    cache_id,
                    narrative_result.get('narrative_text', ''),
                    narrative_result.get('key_insights', []),
                    narrative_result.get('recommendations', []),
                    narrative_result.get('sentiment', 'neutral'),
                    0.8
                ),
                start_to_close_timeout=timedelta(seconds=30)
            )
            
            workflow.logger.info(f"✅ VisualizationAgentWorkflow completed successfully")
            
            return {
                'success': True,
                'visualization': {
                    'chart_type': chart_suggestion['chart_type'],
                    'chart_html': chart_result.get('chart_html', ''),
                    'chart_config': chart_suggestion.get('chart_config', {}),
                    'chart_base64': chart_result.get('chart_base64', '')
                },
                'narrative': narrative_result,
                'metadata': {
                    'viz_save_id': viz_save.get('viz_id') if viz_save.get('success') else None,
                    'narrative_save_id': narrative_save.get('narrative_id') if narrative_save.get('success') else None,
                    'cache_id': cache_id,
                    'query': user_query
                },
                'performance_metrics': {
                    'total_execution_time': self._calculate_execution_time(),
                    'visualization_size_bytes': len(chart_result.get('chart_html', '').encode('utf-8')),
                    'narrative_length': len(narrative_result.get('narrative_text', ''))
                }
            }
            
        except Exception as e:
            workflow.logger.error(f"❌ VisualizationAgentWorkflow failed: {str(e)}")
            return self._create_error_response("visualization_workflow_failed", str(e))
    
    def _analyze_data_types(self, query_results: dict) -> dict:
        """Analyze data types from query results for better chart suggestions"""
        try:
            if not query_results.get('data') or len(query_results['data']) == 0:
                return {}
            
            first_row = query_results['data'][0]
            data_types = {}
            
            for column in query_results['columns']:
                value = first_row.get(column)
                if value is None:
                    data_types[column] = 'null'
                elif isinstance(value, (int, float)):
                    data_types[column] = 'numeric'
                elif isinstance(value, str):
                    # Try to detect if string represents a date or number
                    if value.replace('.', '').replace('-', '').isdigit():
                        data_types[column] = 'numeric_string'
                    else:
                        data_types[column] = 'categorical'
                else:
                    data_types[column] = 'other'
            
            return data_types
        except Exception:
            return {}
    
    def _extract_sample_values(self, query_results: dict) -> dict:
        """Extract sample values for better chart configuration"""
        try:
            if not query_results.get('data') or len(query_results['data']) == 0:
                return {}
            
            sample_values = {}
            data = query_results['data'][:5]  # First 5 rows
            
            for column in query_results['columns']:
                values = [row.get(column) for row in data if row.get(column) is not None]
                sample_values[column] = values[:3]  # First 3 non-null values
            
            return sample_values
        except Exception:
            return {}
    
    def _calculate_execution_time(self) -> float:
        """Calculate workflow execution time"""
        try:
            start_time = workflow.info().start_time
            current_time = workflow.now()
            return (current_time - start_time).total_seconds()
        except Exception:
            return 0.0
    
    def _create_error_response(self, error_type: str, error_message: str) -> dict:
        """Create standardized error response"""
        return {
            'success': False,
            'error_type': error_type,
            'error_message': error_message,
            'visualization': {
                'chart_type': 'table',
                'chart_html': '<div>Error generating visualization</div>',
                'chart_config': {},
                'chart_base64': ''
            },
            'narrative': {
                'narrative_text': f"Unable to generate visualization: {error_message}",
                'key_insights': [],
                'recommendations': [],
                'sentiment': 'neutral'
            },
            'metadata': {
                'viz_save_id': None,
                'narrative_save_id': None,
                'cache_id': None,
                'query': None
            }
        }