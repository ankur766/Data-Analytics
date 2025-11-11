"""
Test Script for Enhanced Orchestrator Workflow
Tests routing logic, error handling, and integration
"""
import asyncio
import json
import base64
from typing import Dict, Any
from datetime import datetime


class MockWorkflowInfo:
    """Mock workflow info for testing"""
    def workflow_id(self):
        return f"test-workflow-{datetime.now().strftime('%Y%m%d-%H%M%S')}"


class MockWorkflow:
    """Mock workflow context for testing"""
    def __init__(self):
        self._info = MockWorkflowInfo()
        
    def info(self):
        return self._info
        
    def now(self):
        return datetime.now()
        
    def logger(self):
        return MockLogger()


class MockLogger:
    """Mock logger for testing"""
    def info(self, message):
        print(f"[INFO] {message}")
        
    def error(self, message):
        print(f"[ERROR] {message}")


async def test_orchestrator_classification():
    """Test the request classification logic"""
    
    # Add the parent directory to sys.path to import workflows
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    
    try:
        # Mock the workflow context
        import workflows.orchestrator_workflow
        original_workflow = workflows.orchestrator_workflow.workflow
        workflows.orchestrator_workflow.workflow = MockWorkflow()
        
        from workflows.orchestrator_workflow import OrchestratorWorkflow
        
        orchestrator = OrchestratorWorkflow()
        
        # Test cases for classification
        test_cases = [
            # Upload scenarios
            {
                'request': 'Please upload this CSV file',
                'data': {'file_bytes': b'test,data\n1,2', 'filename': 'test.csv'},
                'expected': 'upload'
            },
            {
                'request': 'I want to import some data',
                'data': {'file_bytes': 'encoded_data', 'filename': 'data.csv'},
                'expected': 'upload'
            },
            
            # Analytics scenarios  
            {
                'request': 'Show me the top 10 customers by sales',
                'data': {},
                'expected': 'analytics'
            },
            {
                'request': 'What is the average order value?',
                'data': {},
                'expected': 'analytics'
            },
            {
                'request': 'Generate a chart showing revenue trends',
                'data': {},
                'expected': 'analytics'
            },
            {
                'request': 'How many products do we have?',
                'data': {},
                'expected': 'analytics'
            },
            
            # Edge cases
            {
                'request': 'Hello',
                'data': {},
                'expected': 'analytics'  # Default fallback
            },
            {
                'request': 'Upload and analyze this file',
                'data': {'file_bytes': 'data'},
                'expected': 'upload'  # Upload takes precedence
            }
        ]
        
        print("🧪 Testing Orchestrator Classification Logic\n")
        
        passed = 0
        failed = 0
        
        for i, test_case in enumerate(test_cases, 1):
            try:
                classification = await orchestrator._classify_request(
                    test_case['request'], 
                    test_case['data']
                )
                
                result = classification['type']
                expected = test_case['expected']
                
                status = "✅ PASS" if result == expected else "❌ FAIL"
                print(f"Test {i}: {status}")
                print(f"   Request: {test_case['request']}")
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
        
        print(f"📊 Test Results: {passed} passed, {failed} failed")
        return passed, failed
        
    finally:
        # Restore original workflow
        workflows.orchestrator_workflow.workflow = original_workflow


def test_input_validation():
    """Test input validation logic"""
    
    print("\n🔍 Testing Input Validation\n")
    
    # Add the parent directory to sys.path to import workflows
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    
    from workflows.orchestrator_workflow import OrchestratorWorkflow
    orchestrator = OrchestratorWorkflow()
    
    test_cases = [
        # Valid cases
        ('Valid request', {'data': 'test'}, True),
        ('Another valid request', {}, True),
        
        # Invalid cases
        ('', {}, False),  # Empty request
        ('   ', {}, False),  # Whitespace only
        ('ab', {}, False),  # Too short
        (None, {}, False),  # None request
        (123, {}, False),  # Non-string request
        ('Valid request', 'not_dict', False),  # Invalid data type
    ]
    
    passed = 0
    failed = 0
    
    for i, (request, data, expected_valid) in enumerate(test_cases, 1):
        try:
            # Since _validate_inputs is async, we need to run it
            async def run_test():
                return await orchestrator._validate_inputs(request, data)
            
            result = asyncio.run(run_test())
            is_valid = result['valid']
            
            status = "✅ PASS" if is_valid == expected_valid else "❌ FAIL"
            print(f"Validation Test {i}: {status}")
            print(f"   Input: request='{request}', data={type(data).__name__}")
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
    
    print(f"📊 Validation Results: {passed} passed, {failed} failed")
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


def demo_orchestrator_usage():
    """Demonstrate how to use the orchestrator workflow"""
    
    print("\n🚀 Orchestrator Workflow Usage Examples\n")
    
    # Example 1: File Upload
    print("📤 Example 1: CSV File Upload")
    upload_request = "Please upload this sales data CSV file"
    upload_data = {
        'file_bytes': create_sample_csv_data(),
        'filename': 'sales_data.csv'
    }
    
    print(f"Request: {upload_request}")
    print(f"Data: filename={upload_data['filename']}, file_size={len(upload_data['file_bytes'])} chars")
    print("Expected Route: MCPUploadWorkflow\n")
    
    # Example 2: Analytics Query
    print("📊 Example 2: Analytics Query")
    analytics_request = "Show me the top 5 employees by salary"
    analytics_data = {}
    
    print(f"Request: {analytics_request}")
    print(f"Data: {analytics_data}")
    print("Expected Route: MCPAnalyticsWorkflow\n")
    
    # Example 3: Complex Analytics
    print("📈 Example 3: Complex Analytics with Visualization")
    complex_request = "Generate a bar chart showing average salary by city and provide insights"
    complex_data = {'format': 'chart', 'type': 'visualization'}
    
    print(f"Request: {complex_request}")
    print(f"Data: {complex_data}")
    print("Expected Route: MCPAnalyticsWorkflow\n")
    
    # Example 4: Ambiguous Request
    print("❓ Example 4: Ambiguous Request")
    ambiguous_request = "Help me with data"
    ambiguous_data = {}
    
    print(f"Request: {ambiguous_request}")
    print(f"Data: {ambiguous_data}")
    print("Expected Route: MCPAnalyticsWorkflow (default fallback)\n")


async def main():
    """Main test execution"""
    
    print("=" * 60)
    print("🧪 ENHANCED ORCHESTRATOR WORKFLOW TESTS")
    print("=" * 60)
    
    # Run classification tests
    class_passed, class_failed = await test_orchestrator_classification()
    
    # Run validation tests  
    val_passed, val_failed = test_input_validation()
    
    # Show usage examples
    demo_orchestrator_usage()
    
    # Summary
    total_passed = class_passed + val_passed
    total_failed = class_failed + val_failed
    
    print("=" * 60)
    print("🏁 FINAL TEST SUMMARY")
    print("=" * 60)
    print(f"Total Tests: {total_passed + total_failed}")
    print(f"✅ Passed: {total_passed}")
    print(f"❌ Failed: {total_failed}")
    
    if total_failed == 0:
        print("\n🎉 ALL TESTS PASSED! Orchestrator is ready for use.")
    else:
        print(f"\n⚠️  {total_failed} tests failed. Please review implementation.")


if __name__ == "__main__":
    asyncio.run(main())