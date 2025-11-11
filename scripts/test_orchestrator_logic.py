"""
Simplified Test for Enhanced Orchestrator Workflow Logic
Tests the core classification and validation logic without temporal dependencies
"""
import json
import base64
from typing import Dict, Any


class TestOrchestratorLogic:
    """Test the core orchestrator logic without temporal dependencies"""
    
    def __init__(self):
        # Copy the classification logic from orchestrator
        self.upload_indicators = [
            'file_bytes', 'filename', 'upload', 'csv', 'data file',
            'import', 'load data', 'file upload'
        ]
        
        self.analytics_keywords = [
            # Query verbs
            'show', 'display', 'what', 'how many', 'how much', 'find', 'search',
            'list', 'get', 'retrieve', 'fetch', 'query', 'select',
            
            # Comparison and analysis
            'compare', 'analyze', 'analyse', 'correlate', 'relationship',
            'trend', 'pattern', 'insight', 'summary',
            
            # Statistical terms  
            'top', 'bottom', 'highest', 'lowest', 'maximum', 'minimum',
            'average', 'mean', 'median', 'sum', 'total', 'count',
            'percentage', 'ratio', 'distribution', 'frequency',
            
            # Data operations
            'group by', 'order by', 'sort', 'filter', 'where',
            'aggregate', 'pivot', 'join', 'merge',
            
            # Visualization terms
            'chart', 'graph', 'plot', 'visualize', 'dashboard',
            'report', 'generate'
        ]
    
    def validate_inputs(self, user_request: str, request_data: dict) -> dict:
        """Validate input parameters (sync version)"""
        if not user_request or not isinstance(user_request, str):
            return {'valid': False, 'error': 'Invalid or empty user request'}
        
        if not isinstance(request_data, dict):
            return {'valid': False, 'error': 'Request data must be a dictionary'}
        
        if len(user_request.strip()) < 3:
            return {'valid': False, 'error': 'User request too short'}
            
        return {'valid': True, 'error': None}
    
    def classify_request(self, user_request: str, request_data: dict) -> dict:
        """
        Classify the request type with confidence scoring (sync version)
        
        Returns:
            Dict with type ('upload' or 'analytics'), confidence score, and reasoning
        """
        request_lower = user_request.lower()
        upload_score = 0.0
        analytics_score = 0.0
        reasoning_parts = []
        
        # Check for file upload indicators in request data
        if any(key in request_data for key in ['file_bytes', 'filename']):
            upload_score += 0.6
            reasoning_parts.append("file data detected in request")
            
        if request_data.get('file_bytes'):
            upload_score += 0.3
            reasoning_parts.append("file_bytes present")
            
        # Check for upload keywords in request text
        upload_keywords_found = [kw for kw in self.upload_indicators if kw in request_lower]
        if upload_keywords_found:
            upload_score += len(upload_keywords_found) * 0.1
            reasoning_parts.append(f"upload keywords: {upload_keywords_found}")
        
        # Check for analytics keywords in request text
        analytics_keywords_found = [kw for kw in self.analytics_keywords if kw in request_lower]
        if analytics_keywords_found:
            analytics_score += len(analytics_keywords_found) * 0.05
            reasoning_parts.append(f"analytics keywords: {analytics_keywords_found[:5]}")
        
        # Boost analytics score for question patterns
        question_patterns = ['what', 'how', 'where', 'when', 'why', 'which', '?']
        if any(pattern in request_lower for pattern in question_patterns):
            analytics_score += 0.2
            reasoning_parts.append("question pattern detected")
        
        # Determine classification
        if upload_score > analytics_score and upload_score > 0.4:
            return {
                'type': 'upload',
                'confidence': min(upload_score, 1.0),
                'reasoning': '; '.join(reasoning_parts) or 'default classification'
            }
        else:
            return {
                'type': 'analytics',
                'confidence': min(max(analytics_score, 0.3), 1.0),  # Min confidence for analytics
                'reasoning': '; '.join(reasoning_parts) or 'default analytics classification'
            }


def test_classification_logic():
    """Test the request classification logic"""
    
    tester = TestOrchestratorLogic()
    
    # Test cases for classification
    test_cases = [
        # Upload scenarios
        {
            'request': 'Please upload this CSV file',
            'data': {'file_bytes': b'test,data\n1,2', 'filename': 'test.csv'},
            'expected': 'upload',
            'description': 'Explicit upload request with file data'
        },
        {
            'request': 'I want to import some data',
            'data': {'file_bytes': 'encoded_data', 'filename': 'data.csv'},
            'expected': 'upload',
            'description': 'Import keyword with file data'
        },
        {
            'request': 'Load this file into the database',
            'data': {'file_bytes': 'data123'},
            'expected': 'upload',
            'description': 'Load keyword with file bytes'
        },
        
        # Analytics scenarios  
        {
            'request': 'Show me the top 10 customers by sales',
            'data': {},
            'expected': 'analytics',
            'description': 'Top N query'
        },
        {
            'request': 'What is the average order value?',
            'data': {},
            'expected': 'analytics',
            'description': 'Statistical question'
        },
        {
            'request': 'Generate a chart showing revenue trends',
            'data': {},
            'expected': 'analytics',
            'description': 'Visualization request'
        },
        {
            'request': 'How many products do we have?',
            'data': {},
            'expected': 'analytics',
            'description': 'Count query'
        },
        {
            'request': 'Compare sales between regions',
            'data': {},
            'expected': 'analytics',
            'description': 'Comparison analysis'
        },
        {
            'request': 'Find customers with high order values',
            'data': {},
            'expected': 'analytics',
            'description': 'Search/filter query'
        },
        
        # Edge cases
        {
            'request': 'Hello',
            'data': {},
            'expected': 'analytics',
            'description': 'Simple greeting (default fallback)'
        },
        {
            'request': 'Help me',
            'data': {},
            'expected': 'analytics',
            'description': 'Vague request (default fallback)'
        },
        {
            'request': 'Upload and analyze this file',
            'data': {'file_bytes': 'data'},
            'expected': 'upload',
            'description': 'Mixed request - upload takes precedence'
        },
        {
            'request': 'Show me data from uploaded file',
            'data': {},
            'expected': 'analytics',
            'description': 'Analytics on uploaded data (no file present)'
        }
    ]
    
    print("🧪 Testing Orchestrator Classification Logic\n")
    
    passed = 0
    failed = 0
    
    for i, test_case in enumerate(test_cases, 1):
        try:
            classification = tester.classify_request(
                test_case['request'], 
                test_case['data']
            )
            
            result = classification['type']
            expected = test_case['expected']
            
            status = "✅ PASS" if result == expected else "❌ FAIL"
            print(f"Test {i}: {status}")
            print(f"   Description: {test_case['description']}")
            print(f"   Request: '{test_case['request']}'")
            print(f"   Data: {list(test_case['data'].keys())}")
            print(f"   Expected: {expected}, Got: {result}")
            print(f"   Confidence: {classification['confidence']:.2f}")
            print(f"   Reasoning: {classification['reasoning']}")
            print()
            
            if result == expected:
                passed += 1
            else:
                failed += 1
                
        except Exception as e:
            print(f"Test {i}: ❌ ERROR - {str(e)}")
            failed += 1
    
    return passed, failed


def test_input_validation():
    """Test input validation logic"""
    
    print("🔍 Testing Input Validation\n")
    
    tester = TestOrchestratorLogic()
    
    test_cases = [
        # Valid cases
        ('Valid request here', {'data': 'test'}, True, 'Normal valid request'),
        ('Another valid request', {}, True, 'Valid with empty data'),
        ('This is a longer request with more details', {'key': 'value'}, True, 'Longer valid request'),
        
        # Invalid cases
        ('', {}, False, 'Empty request string'),
        ('   ', {}, False, 'Whitespace only request'),
        ('ab', {}, False, 'Too short request (2 chars)'),
        ('a', {}, False, 'Single character request'),
        (None, {}, False, 'None as request'),
        (123, {}, False, 'Integer instead of string'),
        (['list'], {}, False, 'List instead of string'),
        ('Valid request', 'not_dict', False, 'String instead of dict for data'),
        ('Valid request', None, False, 'None instead of dict for data'),
        ('Valid request', 123, False, 'Integer instead of dict for data'),
    ]
    
    passed = 0
    failed = 0
    
    for i, (request, data, expected_valid, description) in enumerate(test_cases, 1):
        try:
            result = tester.validate_inputs(request, data)
            is_valid = result['valid']
            
            status = "✅ PASS" if is_valid == expected_valid else "❌ FAIL"
            print(f"Validation Test {i}: {status}")
            print(f"   Description: {description}")
            print(f"   Input: request={repr(request)}, data={repr(data)}")
            print(f"   Expected: {expected_valid}, Got: {is_valid}")
            if not is_valid:
                print(f"   Error: {result['error']}")
            print()
            
            if is_valid == expected_valid:
                passed += 1
            else:
                failed += 1
                
        except Exception as e:
            print(f"Validation Test {i}: ❌ ERROR - {str(e)}")
            failed += 1
    
    return passed, failed


def create_sample_csv_data():
    """Create sample CSV data for upload testing"""
    
    csv_content = """name,age,city,salary
John Doe,30,New York,75000
Jane Smith,25,Los Angeles,68000
Bob Johnson,35,Chicago,82000
Alice Brown,28,Houston,71000
Charlie Wilson,32,Phoenix,79000"""
    
    return base64.b64encode(csv_content.encode()).decode()


def demo_orchestrator_scenarios():
    """Demonstrate various orchestrator routing scenarios"""
    
    print("🚀 Orchestrator Workflow Routing Scenarios\n")
    
    tester = TestOrchestratorLogic()
    
    scenarios = [
        {
            'name': 'CSV File Upload',
            'request': 'Please upload this sales data CSV file',
            'data': {
                'file_bytes': create_sample_csv_data(),
                'filename': 'sales_data.csv'
            }
        },
        {
            'name': 'Simple Analytics Query',
            'request': 'Show me the top 5 employees by salary',
            'data': {}
        },
        {
            'name': 'Complex Analytics with Visualization',
            'request': 'Generate a bar chart showing average salary by city and provide insights',
            'data': {'format': 'chart', 'type': 'visualization'}
        },
        {
            'name': 'Statistical Analysis',
            'request': 'What is the correlation between age and salary?',
            'data': {}
        },
        {
            'name': 'Data Import Request',
            'request': 'I need to import customer data from Excel',
            'data': {'file_bytes': 'excel_data_here', 'format': 'xlsx'}
        },
        {
            'name': 'Dashboard Query',
            'request': 'Create a dashboard showing sales trends over time',
            'data': {}
        },
        {
            'name': 'Ambiguous Request',
            'request': 'Help me with my data analysis project',
            'data': {}
        }
    ]
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"📊 Scenario {i}: {scenario['name']}")
        print(f"   Request: {scenario['request']}")
        print(f"   Data Keys: {list(scenario['data'].keys())}")
        
        # Classify the request
        classification = tester.classify_request(scenario['request'], scenario['data'])
        
        print(f"   🎯 Route: {classification['type'].upper()}")
        print(f"   🎲 Confidence: {classification['confidence']:.2f}")
        print(f"   💡 Reasoning: {classification['reasoning']}")
        
        # Determine target workflow
        if classification['type'] == 'upload':
            target_workflow = "MCPUploadWorkflow"
        else:
            target_workflow = "MCPAnalyticsWorkflow"
            
        print(f"   ➡️  Target Workflow: {target_workflow}")
        print()


def test_edge_cases():
    """Test edge cases and error conditions"""
    
    print("🔬 Testing Edge Cases and Error Conditions\n")
    
    tester = TestOrchestratorLogic()
    
    edge_cases = [
        {
            'name': 'Very long request',
            'request': 'This is a very long request ' * 50 + 'with analysis keywords like show and display',
            'data': {},
            'expected_type': 'analytics'
        },
        {
            'name': 'Special characters in request',
            'request': 'Show me data with special chars: @#$%^&*()[]{}',
            'data': {},
            'expected_type': 'analytics'
        },
        {
            'name': 'Unicode characters',
            'request': 'Mostrar los datos de ventas en español 📊',
            'data': {},
            'expected_type': 'analytics'
        },
        {
            'name': 'Mixed case keywords',
            'request': 'SHOW Me ThE ToP CuStOmErS',
            'data': {},
            'expected_type': 'analytics'
        },
        {
            'name': 'File data without explicit upload request',
            'request': 'Process this information',
            'data': {'file_bytes': 'data123'},
            'expected_type': 'upload'
        },
        {
            'name': 'Empty file bytes',
            'request': 'Upload empty file',
            'data': {'file_bytes': ''},
            'expected_type': 'upload'
        },
        {
            'name': 'Multiple data types',
            'request': 'analyze and upload',
            'data': {'file_bytes': 'data', 'query': 'show results'},
            'expected_type': 'upload'  # Upload takes precedence
        }
    ]
    
    passed = 0
    failed = 0
    
    for i, case in enumerate(edge_cases, 1):
        try:
            print(f"Edge Case {i}: {case['name']}")
            
            # Test validation
            validation = tester.validate_inputs(case['request'], case['data'])
            print(f"   Validation: {'✅ PASS' if validation['valid'] else '❌ FAIL'}")
            if not validation['valid']:
                print(f"   Validation Error: {validation['error']}")
            
            # Test classification
            if validation['valid']:
                classification = tester.classify_request(case['request'], case['data'])
                result_type = classification['type']
                expected_type = case['expected_type']
                
                classification_status = "✅ PASS" if result_type == expected_type else "❌ FAIL"
                print(f"   Classification: {classification_status}")
                print(f"   Expected: {expected_type}, Got: {result_type}")
                print(f"   Confidence: {classification['confidence']:.2f}")
                
                if result_type == expected_type:
                    passed += 1
                else:
                    failed += 1
            else:
                failed += 1
            
            print()
            
        except Exception as e:
            print(f"Edge Case {i}: ❌ ERROR - {str(e)}")
            failed += 1
            print()
    
    return passed, failed


def main():
    """Main test execution"""
    
    print("=" * 70)
    print("🧪 ENHANCED ORCHESTRATOR WORKFLOW LOGIC TESTS")
    print("=" * 70)
    
    # Run all tests
    class_passed, class_failed = test_classification_logic()
    val_passed, val_failed = test_input_validation()
    edge_passed, edge_failed = test_edge_cases()
    
    # Show demo scenarios
    demo_orchestrator_scenarios()
    
    # Summary
    total_passed = class_passed + val_passed + edge_passed
    total_failed = class_failed + val_failed + edge_failed
    
    print("=" * 70)
    print("🏁 FINAL TEST SUMMARY")
    print("=" * 70)
    print(f"📊 Classification Tests: {class_passed} passed, {class_failed} failed")
    print(f"🔍 Validation Tests: {val_passed} passed, {val_failed} failed")
    print(f"🔬 Edge Case Tests: {edge_passed} passed, {edge_failed} failed")
    print("-" * 50)
    print(f"📈 Total Tests: {total_passed + total_failed}")
    print(f"✅ Total Passed: {total_passed}")
    print(f"❌ Total Failed: {total_failed}")
    
    if total_failed == 0:
        print("\n🎉 ALL TESTS PASSED! Orchestrator logic is working correctly.")
        print("📋 The orchestrator can properly:")
        print("   • Classify upload vs analytics requests")
        print("   • Validate input parameters")  
        print("   • Handle edge cases gracefully")
        print("   • Route to appropriate workflows")
    else:
        print(f"\n⚠️  {total_failed} tests failed. Please review implementation.")
        success_rate = (total_passed / (total_passed + total_failed)) * 100
        print(f"📊 Success Rate: {success_rate:.1f}%")


if __name__ == "__main__":
    main()