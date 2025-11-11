"""
MCP Connector using LangChain MCP Adapters
Clean, simple implementation using MultiServerMCPClient
"""
from langchain_mcp_adapters.client import MultiServerMCPClient
from typing import Dict, Any
import asyncio


class MCPConnector:
    """MCP Connector using LangChain MultiServerMCPClient"""
    
    def __init__(self):
        self.client = None
        self.tools = None
        self._initialized = False
        
        # Server configuration
        self.server_config = {
            "upload": {
                "url": "http://localhost:8002/mcp",
                "transport": "streamable_http",
            },
            "query": {
                "url": "http://localhost:8001/mcp",
                "transport": "streamable_http",
            },
            "visualization": {
                "url": "http://localhost:8003/mcp",
                "transport": "streamable_http",
            },
            "narrative": {
                "url": "http://localhost:8004/mcp",
                "transport": "streamable_http",
            }
        }
    
    async def initialize(self):
        """Initialize MCP client and load tools"""
        if self._initialized:
            return
        
        print("=" * 60)
        print("🔌 Initializing MCP Connector (LangChain)")
        print("=" * 60)
        
        try:
            # Create MultiServerMCPClient
            self.client = MultiServerMCPClient(self.server_config)
            
            # Get all available tools
            self.tools = await self.client.get_tools()
            
            print(f"✅ Connected to {len(self.server_config)} MCP servers")
            print(f"📦 Loaded {len(self.tools)} tools total")
            
            # Group tools by server
            tools_by_server = {}
            for tool in self.tools:
                # Extract server name from tool name or metadata
                server_name = self._extract_server_name(tool.name)
                if server_name not in tools_by_server:
                    tools_by_server[server_name] = []
                tools_by_server[server_name].append(tool.name)
            
            # Print tools by server
            for server, tool_names in tools_by_server.items():
                print(f"\n{server.upper()} Server ({len(tool_names)} tools):")
                for tool_name in tool_names:
                    print(f"   • {tool_name}")
            
            self._initialized = True
            print("=" * 60)
            
        except Exception as e:
            print(f"❌ Failed to initialize MCP connector: {e}")
            raise
    
    def _extract_server_name(self, tool_name: str) -> str:
        """Extract server name from tool name"""
        # Tool names are typically prefixed with server name
        # e.g., "upload_validate_csv_file" -> "upload"
        for server in self.server_config.keys():
            if tool_name.startswith(server):
                return server
        return "unknown"
    
    async def call_tool(self, server_name: str, tool_name: str, arguments: Dict[str, Any]) -> Dict:
        """
        Call an MCP tool
        
        Args:
            server_name: Server name (upload, query, visualization, narrative)
            tool_name: Tool name without server prefix
            arguments: Tool arguments as dictionary
            
        Returns:
            Tool execution result
        """
        if not self._initialized:
            await self.initialize()
        
        # Construct full tool name (server_toolname)
        full_tool_name = f"{server_name}_{tool_name}"
        
        # Find the tool
        tool = None
        for t in self.tools:
            if t.name == full_tool_name or t.name == tool_name:
                tool = t
                break
        
        if not tool:
            return {
                'success': False,
                'error': f"Tool '{tool_name}' not found in server '{server_name}'"
            }
        
        try:
            # Invoke the tool with LangChain
            result = await tool.ainvoke(arguments)
            
            # Parse result
            if isinstance(result, dict):
                return result
            elif isinstance(result, str):
                import json
                try:
                    return json.loads(result)
                except:
                    return {'success': True, 'result': result}
            else:
                return {'success': True, 'result': result}
                
        except Exception as e:
            return {
                'success': False,
                'error': f"Tool execution error: {str(e)}"
            }
    
    async def close(self):
        """Close MCP client connections"""
        if self.client:
            # MultiServerMCPClient handles cleanup automatically
            self._initialized = False
            print("✅ MCP connector closed")
    
    def list_servers(self) -> Dict[str, str]:
        """List all configured servers"""
        return {
            name: config["url"] 
            for name, config in self.server_config.items()
        }
    
    def list_tools(self) -> Dict[str, list]:
        """List all available tools grouped by server"""
        if not self._initialized or not self.tools:
            return {}
        
        tools_by_server = {}
        for tool in self.tools:
            server_name = self._extract_server_name(tool.name)
            if server_name not in tools_by_server:
                tools_by_server[server_name] = []
            tools_by_server[server_name].append({
                'name': tool.name,
                'description': tool.description if hasattr(tool, 'description') else 'No description'
            })
        
        return tools_by_server


# Global singleton instance
mcp_connector = MCPConnector()


# Convenience functions
async def initialize_mcp():
    """Initialize MCP connector"""
    await mcp_connector.initialize()


async def call_mcp_tool(server: str, tool: str, **kwargs) -> Dict:
    """
    Call MCP tool with keyword arguments
    
    Example:
        result = await call_mcp_tool('query', 'execute_sql_query', sql_query='SELECT * FROM users')
    """
    return await mcp_connector.call_tool(server, tool, kwargs)


async def shutdown_mcp():
    """Shutdown MCP connector"""
    await mcp_connector.close()


# Test function
async def test_mcp_connector():
    """Test MCP connector"""
    print("\n" + "=" * 60)
    print("🧪 Testing MCP Connector")
    print("=" * 60)
    
    # Initialize
    await initialize_mcp()
    
    # List servers
    print("\n📡 Configured Servers:")
    servers = mcp_connector.list_servers()
    for name, url in servers.items():
        print(f"   {name:15} → {url}")
    
    # List tools
    print("\n🔧 Available Tools:")
    tools = mcp_connector.list_tools()
    for server, tool_list in tools.items():
        print(f"\n   {server.upper()} ({len(tool_list)} tools):")
        for tool in tool_list:
            print(f"      • {tool['name']}")
    
    # Test a simple tool call (cache check)
    print("\n🔬 Testing tool call...")
    try:
        result = await call_mcp_tool(
            'query',
            'check_query_cache',
            user_query='test query'
        )
        print(f"   Result: {result}")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Cleanup
    await shutdown_mcp()
    
    print("\n" + "=" * 60)
    print("✅ Test Complete")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_mcp_connector())