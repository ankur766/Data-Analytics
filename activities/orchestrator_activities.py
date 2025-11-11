"""
Orchestrator Activities for LLM-based routing and validation
Activities to handle DSPy operations outside the Temporal workflow sandbox
"""
from temporalio import activity
import json
from typing import Dict, Any


@activity.defn
async def llm_classify_request(user_request: str, request_context: str) -> dict:
    """Activity to classify request using LLM routing"""
    try:
        import json
        from config.dspy_config import configure_dspy, WorkflowRoutingCoT
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Initialize LLM-powered routing module
        workflow_router = WorkflowRoutingCoT()
        
        activity.logger.info(f"🤖 Using LLM for request classification...")
        
        # ✅ Enhanced logging for interview demonstration
        print("\n" + "="*80)
        print("🧠 DSPy LLM WORKFLOW ROUTING - LIVE DEMO")
        print("="*80)
        print(f"📝 User Request: '{user_request[:100]}{'...' if len(user_request) > 100 else ''}'")
        print(f"📋 Request Context: {request_context}")
        print(f"🔧 LLM Model: groq/llama-3.1-8b-instant (via DSPy)")
        print("-"*80)
        
        # ✅ Limit user request length to avoid token limits
        truncated_request = user_request[:1000] if len(user_request) > 1000 else user_request
        
        print("🚀 Calling DSPy WorkflowRoutingCoT module...")
        print(f"   Input: user_request='{truncated_request[:50]}...'")
        print(f"   Input: request_context='{request_context}'")
        
        # Use LLM-powered routing
        routing_result = workflow_router(
            user_request=truncated_request,
            request_context=request_context
        )
        
        print("\n🎯 DSPy LLM DECISION OUTPUT:")
        print(f"   ✅ workflow_type: '{routing_result.workflow_type}'")
        print(f"   📊 confidence_score: {routing_result.confidence_score}")
        print(f"   💭 reasoning: '{routing_result.reasoning}'")
        print(f"   📦 required_data: {routing_result.required_data}")
        print(f"   ⚠️  potential_issues: {routing_result.potential_issues}")
        
        activity.logger.info(f"🧠 LLM Classification Result:")
        activity.logger.info(f"   Type: {routing_result.workflow_type}")
        activity.logger.info(f"   Confidence: {routing_result.confidence_score}")
        activity.logger.info(f"   Reasoning: {routing_result.reasoning}")
        
        # Parse confidence score (handle both string and float)
        try:
            confidence = float(routing_result.confidence_score)
        except (ValueError, TypeError):
            confidence = 0.7  # Default confidence
        
        # ✅ CRITICAL: Validate workflow type
        workflow_type = str(routing_result.workflow_type).lower().strip()
        if workflow_type not in ['upload', 'analytics']:
            print(f"⚠️  WARNING: Invalid workflow type '{workflow_type}' from LLM!")
            print("🔄 Applying intelligent fallback logic...")
            activity.logger.warning(f"⚠️ Invalid workflow type '{workflow_type}' from LLM, applying fallback logic")
            
            # Fallback logic based on request context
            request_ctx = json.loads(request_context)
            if request_ctx.get('has_file_data', False) or request_ctx.get('has_filename', False):
                workflow_type = 'upload'
                confidence = 0.8
                print(f"✅ Fallback Decision: '{workflow_type}' (file data detected)")
            else:
                workflow_type = 'analytics' 
                confidence = 0.7
                print(f"✅ Fallback Decision: '{workflow_type}' (default for queries)")
        else:
            print(f"✅ VALID workflow type: '{workflow_type}'")
        
        print("-"*80)
        print(f"🎯 FINAL ROUTING DECISION: '{workflow_type.upper()}' (confidence: {confidence:.2f})")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'type': workflow_type,
            'confidence': confidence,
            'reasoning': routing_result.reasoning,
            'required_data': routing_result.required_data,
            'potential_issues': routing_result.potential_issues
        }
        
    except Exception as e:
        print("\n" + "="*80)
        print("❌ DSPy LLM CLASSIFICATION FAILED")
        print("="*80)
        print(f"🚫 Error: {str(e)}")
        
        activity.logger.error(f"⚠️ LLM classification failed: {str(e)}")
        
        # Check if it's a rate limit error and handle accordingly
        if "rate_limit_exceeded" in str(e) or "RateLimitError" in str(e):
            print("🚫 REASON: Groq API rate limit exceeded")
            activity.logger.warning("🚫 Groq rate limit exceeded, using enhanced fallback logic")
        else:
            print(f"🚫 REASON: {str(e)}")
        
        print("🔄 Switching to ENHANCED FALLBACK LOGIC...")
        print("-"*80)
        
        # Enhanced fallback logic
        try:
            import json
            request_ctx = json.loads(request_context) if request_context else {}
            
            print("📋 Analyzing request context for fallback decision:")
            print(f"   has_file_data: {request_ctx.get('has_file_data', False)}")
            print(f"   has_filename: {request_ctx.get('has_filename', False)}")
            print(f"   data_keys: {request_ctx.get('data_keys', [])}")
            
            # Determine workflow type based on available data
            has_file = request_ctx.get('has_file_data', False) or request_ctx.get('has_filename', False)
            
            # Check for upload indicators in the request text
            upload_indicators = ['upload', 'file', 'csv', 'data file', 'import', 'load']
            has_upload_keywords = any(indicator in user_request.lower() for indicator in upload_indicators)
            
            print(f"   upload_keywords_found: {has_upload_keywords}")
            print(f"   keywords_checked: {upload_indicators}")
            
            if has_file or has_upload_keywords:
                decision = 'upload'
                confidence = 0.8 if has_file else 0.6
                reasoning = f"Fallback classification: {'file data detected' if has_file else 'upload keywords found'}"
                print(f"✅ FALLBACK DECISION: '{decision}' (confidence: {confidence})")
                print(f"💭 REASONING: {reasoning}")
                
                result = {
                    'success': True,
                    'type': decision,
                    'confidence': confidence,
                    'reasoning': reasoning,
                    'required_data': ['file_bytes', 'filename'],
                    'potential_issues': ['LLM classification failed (possibly rate limited), using fallback logic'],
                    'fallback_used': True
                }
            else:
                decision = 'analytics'
                confidence = 0.7
                reasoning = 'Fallback classification: defaulting to analytics for queries'
                print(f"✅ FALLBACK DECISION: '{decision}' (confidence: {confidence})")
                print(f"💭 REASONING: {reasoning}")
                
                result = {
                    'success': True,
                    'type': decision,
                    'confidence': confidence,
                    'reasoning': reasoning,
                    'required_data': ['user_query'],
                    'potential_issues': ['LLM classification failed (possibly rate limited), using fallback logic'],
                    'fallback_used': True
                }
            
            print("="*80 + "\n")
            return result
                
        except Exception as fallback_error:
            activity.logger.error(f"❌ Fallback logic also failed: {str(fallback_error)}")
            return {
                'success': False,
                'error': f"Classification failed: {str(e)}, Fallback failed: {str(fallback_error)}",
                'fallback_used': True
            }


@activity.defn
async def llm_validate_request(user_request: str, request_data_keys: str, expected_workflow: str) -> dict:
    """Activity to validate request using LLM"""
    try:
        from config.dspy_config import configure_dspy, RequestValidationCoT
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Initialize LLM-powered validation module
        request_validator = RequestValidationCoT()
        
        print("\n" + "="*80)
        print("🔍 DSPy LLM REQUEST VALIDATION - LIVE DEMO")
        print("="*80)
        print(f"📝 User Request: '{user_request[:100]}{'...' if len(user_request) > 100 else ''}'")
        print(f"📋 Data Keys: {request_data_keys}")
        print(f"🎯 Expected Workflow: '{expected_workflow}'")
        print("-"*80)
        print("🚀 Calling DSPy RequestValidationCoT module...")
        
        validation_result = request_validator(
            user_request=user_request[:500],  # Truncate to avoid rate limits
            request_data=request_data_keys,
            expected_workflow=expected_workflow
        )
        
        print("\n🎯 DSPy VALIDATION OUTPUT:")
        print(f"   ✅ is_valid: {validation_result.is_valid}")
        print(f"   📊 validation_score: {getattr(validation_result, 'validation_score', 'N/A')}")
        print(f"   ❌ error_message: {getattr(validation_result, 'error_message', 'None')}")
        print(f"   💡 suggestions: {getattr(validation_result, 'suggestions', [])}")
        print(f"   📦 missing_elements: {getattr(validation_result, 'missing_elements', [])}")
        print("="*80 + "\n")
        
        return {
            'success': True,
            'is_valid': validation_result.is_valid in ["true", True, "True", "TRUE"],
            'validation_score': float(validation_result.validation_score) if hasattr(validation_result, 'validation_score') else 0.5,
            'error_message': validation_result.error_message if hasattr(validation_result, 'error_message') else None,
            'suggestions': validation_result.suggestions if hasattr(validation_result, 'suggestions') else [],
            'missing_elements': validation_result.missing_elements if hasattr(validation_result, 'missing_elements') else []
        }
        
    except Exception as e:
        activity.logger.error(f"⚠️ LLM validation failed: {str(e)}")
        
        # Enhanced fallback validation - be more permissive
        def basic_validation():
            if not user_request or len(user_request.strip()) < 3:
                return {
                    'success': True,
                    'is_valid': False,
                    'error_message': 'Request too short - please provide more details',
                    'suggestions': ['Provide a clear question or request'],
                    'missing_elements': ['meaningful user input'],
                    'validation_score': 0.1,
                    'fallback_used': True
                }
            
            # For analytics, any meaningful question is valid
            if expected_workflow in ['analytics', 'unknown']:
                return {
                    'success': True,
                    'is_valid': True,
                    'error_message': None,
                    'suggestions': [],
                    'missing_elements': [],
                    'validation_score': 0.8,
                    'fallback_used': True
                }
            
            # For upload, be permissive - just check if it mentions file/upload
            upload_keywords = ['upload', 'file', 'csv', 'data', 'import', 'load']
            has_upload_context = any(keyword in user_request.lower() for keyword in upload_keywords)
            
            return {
                'success': True,
                'is_valid': has_upload_context,
                'error_message': 'No file upload context detected' if not has_upload_context else None,
                'suggestions': ['Mention file upload or provide file data'] if not has_upload_context else [],
                'missing_elements': ['file context'] if not has_upload_context else [],
                'validation_score': 0.7 if has_upload_context else 0.4,
                'fallback_used': True
            }
        
        # Use enhanced fallback validation
        return basic_validation()


@activity.defn
async def llm_error_recovery(error_type: str, error_message: str, user_request: str, execution_context: str) -> dict:
    """Activity to generate error recovery strategies using LLM"""
    try:
        from config.dspy_config import configure_dspy, ErrorRecoveryCoT
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Initialize LLM-powered error recovery module
        error_recovery = ErrorRecoveryCoT()
        
        # ✅ Truncate inputs to avoid token limits
        recovery_result = error_recovery(
            error_type=error_type,
            error_message=error_message[:500],  # Limit error message length
            user_request=user_request[:500],    # Limit user request length
            execution_context=execution_context[:300]  # Limit context length
        )
        
        activity.logger.info(f"🔧 LLM Error Recovery:")
        activity.logger.info(f"   Strategy: {recovery_result.recovery_strategy}")
        activity.logger.info(f"   Alternative: {recovery_result.alternative_workflow}")
        activity.logger.info(f"   Retry possible: {recovery_result.retry_possible}")
        
        return {
            'success': True,
            'recovery_strategy': recovery_result.recovery_strategy,
            'alternative_workflow': recovery_result.alternative_workflow,
            'user_message': recovery_result.user_message,
            'retry_possible': recovery_result.retry_possible in ["true", True, "True", "TRUE"],
            'required_changes': recovery_result.required_changes
        }
        
    except Exception as e:
        activity.logger.error(f"⚠️ LLM error recovery failed: {str(e)}")
        return {
            'success': False,
            'error': str(e),
            'user_message': f"An error occurred: {error_message}",
            'recovery_strategy': "Please check your request and try again",
            'fallback_used': True
        }


@activity.defn
async def llm_validate_for_workflow(request_data_json: str, workflow_type: str, workflow_name: str) -> dict:
    """Activity to validate specific workflow requirements using LLM"""
    try:
        from config.dspy_config import configure_dspy, RequestValidationCoT
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Initialize LLM-powered validation module
        request_validator = RequestValidationCoT()
        
        # Parse request data to extract user request
        request_data = json.loads(request_data_json)
        user_request = request_data.get('user_request', 'Unknown request')
        
        # ✅ CRITICAL: Reduce payload size to avoid rate limits
        # Limit request data to essential keys only
        essential_keys = ['user_request', 'filename', 'file_size', 'query', 'data']
        filtered_data = {k: v for k, v in request_data.items() if k in essential_keys}
        
        # Truncate large values
        for key, value in filtered_data.items():
            if isinstance(value, str) and len(value) > 200:
                filtered_data[key] = value[:200] + "... (truncated)"
        
        validation_result = request_validator(
            user_request=user_request[:500],  # Limit user request length
            request_data=json.dumps(filtered_data),  # Use filtered data
            expected_workflow=workflow_type
        )
        
        return {
            'success': True,
            'valid': validation_result.is_valid in ["true", True, "True", "TRUE"],
            'error': validation_result.error_message if hasattr(validation_result, 'error_message') else None,
            'suggestions': validation_result.suggestions if hasattr(validation_result, 'suggestions') else [],
            'validation_score': float(validation_result.validation_score) if hasattr(validation_result, 'validation_score') else 0.5
        }
        
    except Exception as e:
        activity.logger.error(f"⚠️ LLM workflow validation failed for {workflow_type}: {str(e)}")
        
        # Enhanced fallback validation based on workflow type
        try:
            request_data = json.loads(request_data_json)
            if workflow_type == 'upload':
                # Check for multiple possible file data fields
                file_fields = ['file_bytes', 'file_data', 'data', 'content', 'fileBytes']
                has_file = any(request_data.get(field) for field in file_fields)
                
                # Also check for filename indicators
                filename_fields = ['filename', 'file_name', 'name']
                has_filename = any(request_data.get(field) for field in filename_fields)
                
                # Log what we found for debugging
                activity.logger.info(f"🔍 Upload validation check:")
                activity.logger.info(f"   Available keys: {list(request_data.keys())}")
                activity.logger.info(f"   Has file data: {has_file}")
                activity.logger.info(f"   Has filename: {has_filename}")
                
                if not has_file:
                    # Provide helpful error message about what's missing
                    available_keys = list(request_data.keys())
                    return {
                        'success': True,
                        'valid': False,
                        'error': f'File upload failed: missing required file_bytes data. Available fields: {available_keys}',
                        'suggestions': 'Please ensure that the file_bytes data is included in the request_data.',
                        'validation_score': 0.5,
                        'fallback_used': True
                    }
                
                return {
                    'success': True,
                    'valid': True,
                    'error': None,
                    'validation_score': 0.9,
                    'fallback_used': True
                }
            
            # For analytics, be very permissive
            return {
                'success': True,
                'valid': True,
                'error': None,
                'validation_score': 0.8,
                'fallback_used': True
            }
        except Exception as parse_error:
            activity.logger.error(f"Failed to parse request data JSON: {str(parse_error)}")
            return {
                'success': False,
                'valid': False,
                'error': f"Validation failed: {str(e)}. JSON parsing error: {str(parse_error)}"
            }


@activity.defn
async def llm_extract_table_name(raw_table_name: str, available_tables: str) -> dict:
    """Activity to intelligently extract and validate table names using LLM"""
    try:
        from config.dspy_config import configure_dspy
        import dspy
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Define signature for table name extraction
        class TableNameExtractionSignature(dspy.Signature):
            """Extract the correct table name from LLM output and validate against available tables"""
            raw_table_output = dspy.InputField(desc="Raw table name output from LLM")
            available_tables = dspy.InputField(desc="JSON string of available tables")
            
            extracted_table = dspy.OutputField(desc="Clean, exact table name that exists in the database")
            confidence = dspy.OutputField(desc="Confidence score 0-1 for the extraction")
            reasoning = dspy.OutputField(desc="Why this table was selected")
        
        # Create and use the extraction module
        extractor = dspy.ChainOfThought(TableNameExtractionSignature)
        
        result = extractor(
            raw_table_output=raw_table_name[:200],  # Limit table name length
            available_tables=available_tables[:2000] if len(available_tables) > 2000 else available_tables  # Limit tables list
        )
        
        activity.logger.info(f"🎯 LLM Table Extraction:")
        activity.logger.info(f"   Raw input: {raw_table_name}")
        activity.logger.info(f"   Extracted: {result.extracted_table}")
        activity.logger.info(f"   Confidence: {result.confidence}")
        
        return {
            'success': True,
            'table_name': result.extracted_table.strip(),
            'confidence': float(result.confidence) if result.confidence else 0.8,
            'reasoning': result.reasoning
        }
        
    except Exception as e:
        activity.logger.error(f"⚠️ LLM table extraction failed: {str(e)}")
        
        # Fallback to regex-based extraction
        import re
        import json
        
        try:
            # Try to parse available tables
            tables_list = json.loads(available_tables) if available_tables else []
            table_names = [t.get('table_name', '') for t in tables_list if isinstance(t, dict)]
            
            # Look for exact matches first
            for table_name in table_names:
                if table_name in raw_table_name:
                    return {
                        'success': True,
                        'table_name': table_name,
                        'confidence': 0.9,
                        'reasoning': 'Exact match found in available tables',
                        'fallback_used': True
                    }
            
            # Regex fallback
            table_match = re.search(r'user_data_\w+', raw_table_name)
            if table_match:
                return {
                    'success': True,
                    'table_name': table_match.group(0),
                    'confidence': 0.7,
                    'reasoning': 'Regex pattern match for user_data_* tables',
                    'fallback_used': True
                }
            
            # Quote extraction fallback
            quote_match = re.search(r'"([^"]+)"', raw_table_name)
            if quote_match:
                return {
                    'success': True,
                    'table_name': quote_match.group(1),
                    'confidence': 0.6,
                    'reasoning': 'Extracted from quotes',
                    'fallback_used': True
                }
            
            # Clean common prefixes
            cleaned = raw_table_name.replace("The target table is ", "")
            cleaned = cleaned.replace('"', '').strip()
            if ' ' in cleaned:
                cleaned = cleaned.split()[0]
            
            return {
                'success': True,
                'table_name': cleaned,
                'confidence': 0.5,
                'reasoning': 'Basic text cleaning applied',
                'fallback_used': True
            }
            
        except Exception as fallback_error:
            return {
                'success': False,
                'error': f"Table extraction failed: {str(e)}, Fallback failed: {str(fallback_error)}",
                'table_name': raw_table_name  # Return as-is as last resort
            }


@activity.defn
async def llm_decide_visualization(user_query: str, query_results_summary: str, sql_query: str) -> dict:
    """Activity to decide if query needs visualization using LLM analysis"""
    try:
        from config.dspy_config import configure_dspy, VisualizationDecisionCoT
        
        # Ensure DSPy is configured
        configure_dspy()
        
        # Initialize LLM-powered visualization decision module
        viz_decider = VisualizationDecisionCoT()
        
        activity.logger.info(f"🎨 Using LLM to decide if visualization is needed...")
        
        # Make the decision using LLM
        decision_result = viz_decider(
            user_query=user_query[:500],  # Truncate to avoid token limits
            query_results_summary=query_results_summary,
            sql_query=sql_query[:300]  # Truncate SQL to avoid token limits
        )
        
        # Parse the boolean result
        needs_viz = str(decision_result.needs_visualization).lower() in ['true', 'yes', '1']
        
        activity.logger.info(f"🎯 LLM Decision: {'Visualization NEEDED' if needs_viz else 'Text response ONLY'}")
        activity.logger.info(f"   Confidence: {decision_result.confidence_score}")
        activity.logger.info(f"   Reasoning: {decision_result.reasoning}")
        
        return {
            'success': True,
            'needs_visualization': needs_viz,
            'confidence_score': float(decision_result.confidence_score) if decision_result.confidence_score else 0.8,
            'reasoning': decision_result.reasoning,
            'suggested_response_type': decision_result.suggested_response_type,
            'textual_answer': getattr(decision_result, 'textual_answer', None)
        }
        
    except Exception as e:
        activity.logger.error(f"❌ LLM visualization decision failed: {str(e)}")
        
        # Fallback decision logic
        query_lower = user_query.lower()
        
        # Simple heuristics for fallback
        viz_keywords = ['show', 'display', 'chart', 'graph', 'plot', 'visualize', 'compare', 'trend', 'top', 'bottom']
        text_keywords = ['count', 'how many', 'what is', 'total', 'sum', 'average']
        
        if any(keyword in query_lower for keyword in viz_keywords):
            needs_viz = True
        elif any(keyword in query_lower for keyword in text_keywords):
            needs_viz = False
        else:
            needs_viz = True  # Default to visualization for exploratory queries
        
        return {
            'success': True,
            'needs_visualization': needs_viz,
            'confidence_score': 0.6,  # Lower confidence for fallback
            'reasoning': f"Fallback decision based on keyword analysis. Error: {str(e)}",
            'suggested_response_type': 'chart_with_text' if needs_viz else 'text_only',
            'textual_answer': None,
            'fallback_used': True
        }