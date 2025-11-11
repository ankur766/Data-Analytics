"""
MCP Workflow Starter
Routes ALL requests through Orchestrator Workflow
"""
from temporalio.client import Client
from workflows.orchestrator_workflow import OrchestratorWorkflow
import asyncio


async def start_mcp_workflow(user_request: str, request_data: dict):
    """
    Start workflow through Orchestrator
    
    Args:
        user_request: User's request description (e.g., "Upload data", "Query data")
        request_data: Request data including file_bytes, query, etc.
        
    Returns:
        Workflow execution result
    """
    client = await Client.connect("localhost:7233")
    
    print(f"🚀 Starting workflow via Orchestrator")
    print(f"   Request: {user_request}")
    print(f"   Data keys: {list(request_data.keys())}")
    
    # ALWAYS route through Orchestrator
    result = await client.execute_workflow(
        OrchestratorWorkflow.run,
        args=(user_request, request_data),
        id=f"orchestrator-{int(asyncio.get_event_loop().time())}",
        task_queue="multi-agent-task-queue"
    )
    
    return result


# Alias for backward compatibility
start_workflow = start_mcp_workflow