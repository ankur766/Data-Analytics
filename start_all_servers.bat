@echo off
echo Starting all MCP servers...

start "Query Server" cmd /k "cd /d C:\Users\KIIT\Downloads\Data_Analytics\Data_Analysis_Main - MCP-IMPL && python -m mcp_servers.query_server"
timeout 2 >nul

start "Upload Server" cmd /k "cd /d C:\Users\KIIT\Downloads\Data_Analytics\Data_Analysis_Main - MCP-IMPL && python -m mcp_servers.upload_server"
timeout 2 >nul

start "Visualization Server" cmd /k "cd /d C:\Users\KIIT\Downloads\Data_Analytics\Data_Analysis_Main - MCP-IMPL && python -m mcp_servers.visualization_server"
timeout 2 >nul

start "Narrative Server" cmd /k "cd /d C:\Users\KIIT\Downloads\Data_Analytics\Data_Analysis_Main - MCP-IMPL - MCP-IMPL && python -m mcp_servers.narrative_server"

echo All MCP servers started!
echo Query Server: http://localhost:8001
echo Upload Server: http://localhost:8002
echo Visualization Server: http://localhost:8003  
echo Narrative Server: http://localhost:8004
pause