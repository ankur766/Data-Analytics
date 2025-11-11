"""
Temporal Worker with MCP Integration
Registers all workflows and activities
"""
import asyncio
from temporalio.worker import Worker
from temporalio.client import Client

# Import workflows
from workflows.orchestrator_workflow import OrchestratorWorkflow
from workflows.mcp_analytics_workflow import MCPUploadWorkflow, MCPAnalyticsWorkflow
from workflows.visualization_agent_workflow import VisualizationAgentWorkflow

# Import MCP activities
from activities.mcp_activities import (
    # Upload activities
    mcp_validate_csv,
    mcp_infer_schema,
    mcp_create_table,
    mcp_load_csv_data,
    mcp_save_dataset_metadata,
    mcp_save_visualization,
    mcp_save_ai_narrative,
    
    # Query activities
    mcp_understand_query,
    mcp_generate_sql,
    mcp_execute_query,
    mcp_check_cache,
    
    # Visualization activities
    mcp_suggest_chart,
    mcp_generate_chart,
    
    # Narrative activities
    mcp_generate_narrative
)

# Import helper activities
from activities.database_activities import (
    get_available_tables,
    get_table_schema_activity
)

from activities.cache_activities import (
    store_query_cache
)

# Import orchestrator activities
from activities.orchestrator_activities import (
    llm_classify_request,
    llm_validate_request,
    llm_error_recovery,
    llm_validate_for_workflow,
    llm_extract_table_name,
    llm_decide_visualization
)

# Initialize MCP connector
from mcp_client.mcp_connector import initialize_mcp


async def main():
    """Start Temporal worker with MCP support"""
    
    # Initialize MCP connections first
    print("=" * 60)
    print("🔌 Initializing MCP Connections...")
    print("=" * 60)
    await initialize_mcp()
    
    # Connect to Temporal
    print("\n🔗 Connecting to Temporal server...")
    client = await Client.connect("localhost:7233")
    
    # Create worker
    print("👷 Creating worker...")
    worker = Worker(
        client,
        task_queue="multi-agent-task-queue",
        
        # Register workflows
        workflows=[
            OrchestratorWorkflow,
            MCPUploadWorkflow,
            MCPAnalyticsWorkflow,
            VisualizationAgentWorkflow
        ],
        
        # Register MCP activities
        activities=[
            # Upload activities
            mcp_validate_csv,
            mcp_infer_schema,
            mcp_create_table,
            mcp_load_csv_data,
            mcp_save_dataset_metadata,
            mcp_save_visualization,
            mcp_save_ai_narrative,
            
            # Query activities
            mcp_understand_query,
            mcp_generate_sql,
            mcp_execute_query,
            mcp_check_cache,
            
            # Visualization activities
            mcp_suggest_chart,
            mcp_generate_chart,
            
            # Narrative activities
            mcp_generate_narrative,
            
            # Helper activities
            get_available_tables,
            get_table_schema_activity,
            store_query_cache,
            
            # Orchestrator LLM activities
            llm_classify_request,
            llm_validate_request,
            llm_error_recovery,
            llm_validate_for_workflow,
            llm_extract_table_name,
            llm_decide_visualization
        ]
    )
    
    print("\n" + "=" * 60)
    print("🚀 MCP-Enabled Worker Started!")
    print("=" * 60)
    print("📊 Workflows registered:")
    print("   • OrchestratorWorkflow")
    print("   • MCPUploadWorkflow")
    print("   • MCPAnalyticsWorkflow")
    print("   • VisualizationAgentWorkflow")
    print("\n🔧 MCP Activities registered:")
    print("   Upload: 7 activities")
    print("   Query: 4 activities")
    print("   Visualization: 2 activities")
    print("   Narrative: 1 activity")
    print("   Helpers: 3 activities")
    print("   LLM Orchestrator: 6 activities (including llm_decide_visualization)")
    print("\n⏳ Waiting for workflows...")
    print("=" * 60)
    
    # Run worker
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())