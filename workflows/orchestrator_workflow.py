"""
Enhanced Temporal Orchestrator Workflow with MCP Integration
Intelligent routing between MCPUploadWorkflow and MCPAnalyticsWorkflow
"""
from temporalio import workflow
from datetime import timedelta
from typing import Dict, Any, Optional
import json
import re


@workflow.defn
class OrchestratorWorkflow:
    """
    Main orchestrator workflow that intelligently routes requests to appropriate MCP workflows
    
    Routing Logic:
    1. File Upload Detection: Routes to MCPUploadWorkflow
    2. Analytics Query Detection: Routes to MCPAnalyticsWorkflow
    3. Error Handling: Comprehensive error recovery and fallbacks
    4. Logging: Detailed workflow execution tracking
    """
    
    def __init__(self):
        # No DSPy imports in workflow sandbox - moved to activities
        pass
    
    @workflow.run
    async def run(self, user_request: str, request_data: dict) -> dict:
        """
        Main orchestrator entry point that routes requests based on content analysis
        
        Args:
            user_request: The natural language request from user
            request_data: Associated data (file uploads, parameters, etc.)
            
        Returns:
            Dict containing workflow results and routing information
        """
        workflow_start_time = workflow.now()
        workflow.logger.info(f"🎯 Orchestrator Workflow Started")
        workflow.logger.info(f"   Request: {user_request[:100]}...")
        workflow.logger.info(f"   Data Keys: {list(request_data.keys())}")
        
        try:
            # Step 1: Validate inputs using LLM
            validation_result = await self._validate_inputs(user_request, request_data)
            if not validation_result['valid']:
                return await self._handle_workflow_error(
                    'input_validation_failed', 
                    validation_result['error'],
                    user_request,
                    'input validation',
                    workflow_start_time
                )
            
            # Step 2: Classify request type using LLM and route accordingly
            classification = await self._classify_request(user_request, request_data)
            workflow.logger.info(f"📋 Request classified as: {classification['type']}")
            workflow.logger.info(f"   Confidence: {classification['confidence']:.2f}")
            workflow.logger.info(f"   Reasoning: {classification['reasoning']}")
            
            # Add user_request to request_data for error handling
            request_data['user_request'] = user_request
            
            # Step 3: Route to appropriate workflow with LLM-enhanced handling
            if classification['type'] == 'upload':
                return await self._handle_upload_workflow(request_data, workflow_start_time)
            elif classification['type'] == 'analytics':
                return await self._handle_analytics_workflow(user_request, request_data, workflow_start_time)
            else:
                # LLM suggested unknown workflow - try analytics as fallback
                workflow.logger.info("⚠️  Unknown workflow type from LLM, defaulting to analytics")
                return await self._handle_analytics_workflow(user_request, request_data, workflow_start_time)
                
        except Exception as e:
            workflow.logger.error(f"❌ Orchestrator workflow failed: {str(e)}")
            return await self._handle_workflow_error(
                'orchestrator_failure', 
                f"Unexpected error in orchestrator: {str(e)}",
                user_request,
                'orchestrator main execution',
                workflow_start_time
            )
    
    async def _validate_inputs(self, user_request: str, request_data: dict) -> dict:
        """Validate input parameters using LLM-based validation"""
        
        # Basic type checks first
        if not user_request or not isinstance(user_request, str):
            return {'valid': False, 'error': 'Invalid or empty user request'}
        
        if not isinstance(request_data, dict):
            return {'valid': False, 'error': 'Request data must be a dictionary'}
        
        # Use LLM activity for intelligent validation
        try:
            from activities.orchestrator_activities import llm_validate_request
            
            validation_result = await workflow.execute_activity(
                llm_validate_request,
                args=(user_request, json.dumps(list(request_data.keys())), "unknown"),
                start_to_close_timeout=timedelta(seconds=60)
            )
            
            if validation_result['success'] and validation_result['is_valid']:
                return {'valid': True, 'error': None, 'suggestions': validation_result.get('suggestions', [])}
            else:
                return {
                    'valid': False, 
                    'error': validation_result.get('error_message', 'Validation failed'),
                    'suggestions': validation_result.get('suggestions', []),
                    'missing_elements': validation_result.get('missing_elements', [])
                }
                
        except Exception as e:
            workflow.logger.warning(f"LLM validation activity failed, using fallback: {str(e)}")
            # Fallback to basic validation
            if len(user_request.strip()) < 3:
                return {'valid': False, 'error': 'User request too short'}
            return {'valid': True, 'error': None}
    
    def _normalize_upload_data(self, request_data: dict) -> dict:
        """Normalize upload data to match MCPUploadWorkflow expectations"""
        normalized = {}
        
        # Map file data fields to 'file_bytes'
        file_fields = ['file_bytes', 'file_data', 'data', 'content', 'fileBytes']
        for field in file_fields:
            if field in request_data and request_data[field]:
                normalized['file_bytes'] = request_data[field]
                break
        
        # Map filename fields to 'filename'  
        filename_fields = ['filename', 'file_name', 'name']
        for field in filename_fields:
            if field in request_data and request_data[field]:
                normalized['filename'] = request_data[field]
                break
        
        # Copy over other important fields
        other_fields = ['user_request', 'content_type', 'file_size']
        for field in other_fields:
            if field in request_data:
                normalized[field] = request_data[field]
        
        workflow.logger.info(f"🔄 Data normalization:")
        workflow.logger.info(f"   Original keys: {list(request_data.keys())}")
        workflow.logger.info(f"   Normalized keys: {list(normalized.keys())}")
        workflow.logger.info(f"   Has file_bytes: {'file_bytes' in normalized}")
        workflow.logger.info(f"   Has filename: {'filename' in normalized}")
        
        return normalized
    
    async def _classify_request(self, user_request: str, request_data: dict) -> dict:
        """
        Classify the request type using LLM-based analysis
        
        Returns:
            Dict with type ('upload' or 'analytics'), confidence score, and reasoning
        """
        try:
            # Prepare context for LLM analysis
            request_context = {
                'data_keys': list(request_data.keys()),
                'has_file_data': bool(request_data.get('file_bytes')),
                'has_filename': bool(request_data.get('filename')),
                'request_length': len(user_request),
                'data_size': len(request_data)
            }
            
            workflow.logger.info(f"🤖 Using LLM activity for request classification...")
            
            # Use LLM activity for routing
            from activities.orchestrator_activities import llm_classify_request
            
            classification_result = await workflow.execute_activity(
                llm_classify_request,
                args=(user_request, json.dumps(request_context)),
                start_to_close_timeout=timedelta(seconds=60)
            )
            
            if classification_result['success']:
                # ✅ Enhanced workflow logging for demos
                print(f"\n🎯 ORCHESTRATOR RECEIVED LLM DECISION:")
                print(f"   📋 Workflow Type: {classification_result['type'].upper()}")
                print(f"   📊 Confidence: {classification_result['confidence']:.2f}")
                print(f"   💭 LLM Reasoning: {classification_result['reasoning']}")
                print(f"   📦 Required Data: {classification_result.get('required_data', [])}")
                if 'fallback_used' in classification_result:
                    print(f"   🔄 Used Fallback: {classification_result['fallback_used']}")
                print(f"   🚀 Routing to: {classification_result['type'].upper()} WORKFLOW\n")
                
                workflow.logger.info(f"🧠 LLM Classification Result:")
                workflow.logger.info(f"   Type: {classification_result['type']}")
                workflow.logger.info(f"   Confidence: {classification_result['confidence']}")
                workflow.logger.info(f"   Reasoning: {classification_result['reasoning']}")
                
                return {
                    'type': classification_result['type'],
                    'confidence': classification_result['confidence'],
                    'reasoning': classification_result['reasoning'],
                    'required_data': classification_result.get('required_data', []),
                    'potential_issues': classification_result.get('potential_issues', [])
                }
            else:
                workflow.logger.warning(f"⚠️ LLM classification activity failed: {classification_result.get('error')}")
                raise Exception(classification_result.get('error', 'LLM classification failed'))
            
        except Exception as e:
            workflow.logger.warning(f"⚠️ LLM classification failed, using fallback: {str(e)}")
            
            # Fallback to simple heuristics  
            upload_score = 0.5 if request_data.get('file_bytes') else 0.0
            
            if upload_score > 0.4:
                return {
                    'type': 'upload',
                    'confidence': upload_score,
                    'reasoning': 'Fallback classification based on file_bytes presence',
                    'required_data': ['file_bytes', 'filename'],
                    'potential_issues': []
                }
            else:
                return {
                    'type': 'analytics',
                    'confidence': 0.6,
                    'reasoning': 'Fallback classification - default to analytics',
                    'required_data': ['user_query'],
                    'potential_issues': []
                }

    async def _validate_for_workflow(self, request_data: dict, workflow_type: str, workflow_name: str) -> dict:
        """LLM-enhanced validation for specific workflow requirements"""
        try:
            from activities.orchestrator_activities import llm_validate_for_workflow
            
            validation_result = await workflow.execute_activity(
                llm_validate_for_workflow,
                args=(json.dumps(request_data, default=str), workflow_type, workflow_name),
                start_to_close_timeout=timedelta(seconds=60)
            )
            
            if validation_result['success']:
                return validation_result
            else:
                return {'valid': False, 'error': validation_result.get('error', 'Validation failed')}
                
        except Exception as e:
            workflow.logger.warning(f"LLM validation activity failed for {workflow_type}: {str(e)}")
            # Enhanced fallback validation
            if workflow_type == 'upload':
                # Check for multiple possible file data fields
                file_fields = ['file_bytes', 'file_data', 'data', 'content', 'fileBytes']
                has_file = any(request_data.get(field) for field in file_fields)
                
                workflow.logger.info(f"🔍 Fallback upload validation:")
                workflow.logger.info(f"   Available keys: {list(request_data.keys())}")
                workflow.logger.info(f"   Has file data: {has_file}")
                
                if not has_file:
                    return {
                        'valid': False, 
                        'error': f'File upload failed: missing required file_bytes data. Available fields: {list(request_data.keys())}',
                        'suggestions': 'Please ensure that the file_bytes data is included in the request_data.'
                    }
                
                return {'valid': True, 'error': None}
            return {'valid': True, 'error': None}

    async def _handle_workflow_error(self, error_type: str, error_message: str, user_request: str, 
                                   execution_context: str, start_time) -> dict:
        """LLM-powered error handling with recovery suggestions"""
        try:
            from activities.orchestrator_activities import llm_error_recovery
            
            recovery_result = await workflow.execute_activity(
                llm_error_recovery,
                args=(error_type, error_message, user_request, execution_context),
                start_to_close_timeout=timedelta(seconds=60)
            )
            
            if recovery_result['success']:
                workflow.logger.info(f"🔧 LLM Error Recovery:")
                workflow.logger.info(f"   Strategy: {recovery_result['recovery_strategy']}")
                workflow.logger.info(f"   Alternative: {recovery_result.get('alternative_workflow', 'none')}")
                workflow.logger.info(f"   Retry possible: {recovery_result['retry_possible']}")
                
                return self._create_error_response(
                    error_type,
                    recovery_result['user_message'],
                    start_time,
                    {
                        'recovery_strategy': recovery_result['recovery_strategy'],
                        'alternative_workflow': recovery_result.get('alternative_workflow', ''),
                        'retry_possible': recovery_result['retry_possible'],
                        'required_changes': recovery_result.get('required_changes', [])
                    }
                )
            else:
                workflow.logger.warning(f"LLM error recovery activity failed: {recovery_result.get('error')}")
                return self._create_error_response(error_type, recovery_result['user_message'], start_time)
                
        except Exception as e:
            workflow.logger.warning(f"LLM error recovery activity failed: {str(e)}")
            return self._create_error_response(error_type, error_message, start_time)
    
    async def _handle_upload_workflow(self, request_data: dict, start_time) -> dict:
        """Handle file upload workflow execution with LLM-enhanced error handling"""
        workflow.logger.info("📤 Routing to MCPUploadWorkflow")
        
        try:
            # LLM-based validation for upload requirements
            upload_validation = await self._validate_for_workflow(
                request_data, "upload", "MCPUploadWorkflow"
            )
            
            if not upload_validation['valid']:
                return await self._handle_workflow_error(
                    'upload_validation_failed',
                    upload_validation['error'],
                    request_data.get('user_request', ''),
                    'upload workflow validation',
                    start_time
                )
            
            # ✅ Normalize the data format for MCPUploadWorkflow
            normalized_data = self._normalize_upload_data(request_data)
            workflow.logger.info(f"📋 Normalized upload data keys: {list(normalized_data.keys())}")
            
            # Import and execute upload workflow with normalized data
            from workflows.mcp_analytics_workflow import MCPUploadWorkflow
            
            result = await workflow.execute_child_workflow(
                MCPUploadWorkflow.run,
                args=(normalized_data,),
                id=f"mcp-upload-{workflow.info().workflow_id}"
            )
            
            workflow.logger.info("✅ MCPUploadWorkflow completed successfully")
            
            return self._create_success_response(
                'mcp_upload',
                result,
                start_time,
                {'file_size': len(request_data.get('file_bytes', ''))}
            )
            
        except Exception as e:
            workflow.logger.error(f"❌ MCPUploadWorkflow failed: {str(e)}")
            return await self._handle_workflow_error(
                'upload_workflow_failed',
                f"Upload workflow execution failed: {str(e)}",
                request_data.get('user_request', ''),
                'upload workflow execution',
                start_time
            )
    
    async def _handle_analytics_workflow(self, user_request: str, request_data: dict, start_time) -> dict:
        """Handle analytics query workflow execution with LLM-enhanced error handling"""
        workflow.logger.info("📊 Routing to MCPAnalyticsWorkflow")
        
        try:
            # Extract query from request data or use raw request
            user_query = request_data.get('data', request_data.get('query', user_request))
            
            if not user_query or not isinstance(user_query, str):
                user_query = user_request
            
            # LLM-based validation for analytics requirements
            analytics_validation = await self._validate_for_workflow(
                {'query': user_query, **request_data}, "analytics", "MCPAnalyticsWorkflow"
            )
            
            if not analytics_validation['valid']:
                return await self._handle_workflow_error(
                    'analytics_validation_failed',
                    analytics_validation['error'],
                    user_request,
                    'analytics workflow validation',
                    start_time
                )
            
            workflow.logger.info(f"   Analytics Query: {user_query[:100]}...")
            
            # Import and execute analytics workflow
            from workflows.mcp_analytics_workflow import MCPAnalyticsWorkflow
            
            result = await workflow.execute_child_workflow(
                MCPAnalyticsWorkflow.run,
                args=(user_query,),
                id=f"mcp-analytics-{workflow.info().workflow_id}"
            )
            
            workflow.logger.info("✅ MCPAnalyticsWorkflow completed successfully")
            
            return self._create_success_response(
                'mcp_analytics',
                result,
                start_time,
                {'query_length': len(user_query)}
            )
            
        except Exception as e:
            workflow.logger.error(f"❌ MCPAnalyticsWorkflow failed: {str(e)}")
            return await self._handle_workflow_error(
                'analytics_workflow_failed',
                f"Analytics workflow execution failed: {str(e)}",
                user_request,
                'analytics workflow execution',
                start_time
            )
    
    def _create_success_response(self, workflow_type: str, result: dict, start_time, metrics: dict = None) -> dict:
        """Create standardized success response"""
        execution_time = (workflow.now() - start_time).total_seconds()
        
        response = {
            'success': True,
            'selected_workflow': workflow_type,
            'result': result,
            'execution_info': {
                'workflow_id': workflow.info().workflow_id,
                'execution_time_seconds': execution_time,
                'start_time': start_time.isoformat(),
                'end_time': workflow.now().isoformat()
            }
        }
        
        if metrics:
            response['execution_info']['metrics'] = metrics
            
        return response
    
    def _create_error_response(self, error_type: str, error_message: str, start_time, details: dict = None) -> dict:
        """Create standardized error response"""
        execution_time = (workflow.now() - start_time).total_seconds()
        
        response = {
            'success': False,
            'error_type': error_type,
            'error_message': error_message,
            'execution_info': {
                'workflow_id': workflow.info().workflow_id,
                'execution_time_seconds': execution_time,
                'start_time': start_time.isoformat(),
                'end_time': workflow.now().isoformat()
            }
        }
        
        if details:
            response['error_details'] = details
            
        return response