# # Import from general activities


# # Import from query intelligence activities
# from .query_intelligence_activities import (
#     analyze_query_complexity,
#     check_postgres_cache
# )

# # Import from intelligent query activities
# from .intelligent_query_activities import (
#     understand_user_query,
#     intelligent_database_search,
#     generate_intelligent_answer
# )

# # Import from other activity files if they exist


# try:
#     from .visualization_activities import generate_chart
# except ImportError:
#     from temporalio import activity
    
#     @activity.defn
#     async def generate_chart(data: dict) -> dict:
#         return {"success": False, "error": "Visualization not configured"}

# try:
#     from .narrative_activities import generate_narrative
# except ImportError:
#     from temporalio import activity
    
#     @activity.defn
#     async def generate_narrative(data: dict) -> dict:
#         return {"success": False, "error": "Narrative generation not configured"}

# # Add missing email support functions
# from temporalio import activity
# import logging

# @activity.defn
# async def classify_email(email_text: str) -> dict:
#     """Classify email type and priority"""
#     try:
#         email_lower = email_text.lower()
        
#         # Simple classification logic
#         if any(word in email_lower for word in ['complaint', 'angry', 'frustrated', 'terrible']):
#             return {
#                 "classification": "complaint",
#                 "priority": "high",
#                 "sentiment": "negative",
#                 "key_issues": ["customer dissatisfaction"]
#             }
#         elif any(word in email_lower for word in ['question', 'help', 'how', 'what', 'when']):
#             return {
#                 "classification": "query",
#                 "priority": "medium", 
#                 "sentiment": "neutral",
#                 "key_issues": ["information request"]
#             }
#         else:
#             return {
#                 "classification": "feedback",
#                 "priority": "low",
#                 "sentiment": "positive", 
#                 "key_issues": ["general feedback"]
#             }
#     except Exception as e:
#         logging.error(f"Email classification error: {e}")
#         return {
#             "classification": "query",
#             "priority": "medium",
#             "sentiment": "neutral",
#             "key_issues": ["classification error"]
#         }

# @activity.defn
# async def generate_reply(email_text: str, classification: str, priority: str, sentiment: str, key_issues: list) -> dict:
#     """Generate professional email response"""
#     try:
#         if classification == "complaint":
#             reply = f"""Dear Valued Customer,

# Thank you for reaching out to us. We sincerely apologize for any inconvenience you may have experienced. 

# We take all feedback seriously and would like to address your concerns promptly. Our customer service team will investigate this matter and respond within 24 hours.

# Please don't hesitate to contact us if you need immediate assistance.

# Best regards,
# Customer Support Team"""
#         elif classification == "query":
#             reply = f"""Dear Customer,

# Thank you for your inquiry. We're here to help!

# Based on your question, our team will provide you with the information you need. Please expect a detailed response within 2-3 business hours.

# If you have any urgent questions, please feel free to contact our support line.

# Best regards,
# Support Team"""
#         else:
#             reply = f"""Dear Customer,

# Thank you for taking the time to share your feedback with us. We truly appreciate hearing from our customers.

# Your input helps us improve our services and better serve you in the future.

# Best regards,
# Customer Relations Team"""
        
#         return {
#             "reply": reply,
#             "tone": "professional",
#             "estimated_response_time": "2-24 hours"
#         }
#     except Exception as e:
#         logging.error(f"Reply generation error: {e}")
#         return {
#             "reply": "Thank you for contacting us. We will respond shortly.",
#             "tone": "professional", 
#             "estimated_response_time": "24 hours"
#         }

# @activity.defn
# async def send_email(reply_data: dict, recipient: str = "customer@example.com") -> dict:
#     """Mock email sending function"""
#     try:
#         # In real implementation, this would send actual email
#         return {
#             "status": "sent",
#             "message_id": "mock_msg_12345",
#             "recipient": recipient,
#             "sent_at": "2024-10-05T12:00:00Z"
#         }
#     except Exception as e:
#         logging.error(f"Email sending error: {e}")
#         return {
#             "status": "failed",
#             "error": str(e)
#         }

# # Add missing data analysis functions
# @activity.defn
# async def process_excel_file(file_data: dict) -> dict:
#     """Process Excel file for analysis"""
#     try:
#         return {
#             "rows": 1000,
#             "columns": 10,
#             "column_names": ["col1", "col2", "col3"],
#             "status": "processed"
#         }
#     except Exception as e:
#         return {"status": "error", "error": str(e)}

# @activity.defn
# async def analyze_data_with_llm(data: dict) -> dict:
#     """Analyze data using LLM"""
#     try:
#         return {
#             "analysis_type": "descriptive",
#             "key_metrics": ["mean", "median", "mode"],
#             "insights": "Data shows normal distribution"
#         }
#     except Exception as e:
#         return {"status": "error", "error": str(e)}

# @activity.defn
# async def perform_analysis(data: dict) -> dict:
#     """Perform statistical analysis"""
#     try:
#         return {
#             "statistics": {"mean": 100, "std": 15},
#             "correlations": {},
#             "status": "completed"
#         }
#     except Exception as e:
#         return {"status": "error", "error": str(e)}

# @activity.defn
# async def generate_data_report(analysis_results: dict) -> dict:
#     """Generate comprehensive data report"""
#     try:
#         return {
#             "executive_summary": "Data analysis completed successfully",
#             "key_findings": ["Finding 1", "Finding 2"],
#             "recommendations": ["Recommendation 1", "Recommendation 2"],
#             "status": "completed"
#         }
#     except Exception as e:
#         return {"status": "error", "error": str(e)}

# @activity.defn
# async def store_analysis_to_postgres(report_data: dict) -> str:
#     """Store analysis results to PostgreSQL"""
#     try:
#         # Mock storage - replace with actual database operation
#         return "report_id_12345"
#     except Exception as e:
#         logging.error(f"Storage error: {e}")
#         return ""

# @activity.defn
# async def query_historical_reports(search_query: str) -> list:
#     """Query historical reports from database"""
#     try:
#         # Mock query - replace with actual database query
#         return [
#             {"id": "1", "title": "Sample Report", "date": "2024-10-01"},
#             {"id": "2", "title": "Another Report", "date": "2024-09-28"}
#         ]
#     except Exception as e:
#         logging.error(f"Query error: {e}")
#         return []

# @activity.defn
# async def compare_historical_data(report_ids: list) -> dict:
#     """Compare historical data reports"""
#     try:
#         return {
#             "comparison": "Reports show similar trends",
#             "differences": ["Minor variation in Q3"],
#             "status": "completed"
#         }
#     except Exception as e:
#         return {"status": "error", "error": str(e)}

# # Wiki generation functions
# @activity.defn
# async def plan_wiki_page(topic: str) -> dict:
#     """Plan Wiki page structure"""
#     return {
#         "main_sections": ["Overview", "Technical Details", "Examples", "References"],
#         "key_components": ["Code samples", "Diagrams"],
#         "technical_depth": "intermediate"
#     }

# @activity.defn
# async def generate_wiki_page(plan: dict, topic: str) -> str:
#     """Generate Wiki page content"""
#     return f"""# {topic}

# ## Overview
# This page covers {topic}.

# ## Technical Details
# Detailed technical information about {topic}.

# ## Examples
# Code examples and use cases.

# ## References
# Related documentation and links.
# """

# @activity.defn
# async def review_wiki_page(content: str, topic: str) -> dict:
#     """Review Wiki page quality"""
#     return {
#         "completeness_score": 8,
#         "has_mermaid_diagram": False,
#         "technical_accuracy": "Good",
#         "improvements": ["Add more examples"],
#         "approved": True
#     }

# # Content generation functions
# @activity.defn
# async def plan_content(topic: str) -> dict:
#     """Plan content structure"""
#     return {
#         "sections": ["Introduction", "Main Content", "Conclusion"],
#         "tone": "professional",
#         "word_count": 500,
#         "key_points": ["Key point 1", "Key point 2", "Key point 3"]
#     }

# @activity.defn
# async def write_content(plan: dict, topic: str) -> str:
#     """Write content based on plan"""
#     try:
#         content = f"""# {topic}

# ## Introduction
# This is an analysis based on your query.

# ## Main Content
# {topic}

# ## Conclusion
# Analysis completed successfully.
# """
#         return content
#     except Exception as e:
#         return f"Content generation error: {str(e)}"

# @activity.defn
# async def review_content(content: str) -> dict:
#     """Review generated content"""
#     return {
#         "score": 8,
#         "strengths": ["Clear structure", "Professional tone"],
#         "weaknesses": ["Could be more detailed"],
#         "approved": True,
#         "feedback": "Good quality content"
#     }

# @activity.defn
# async def validate_and_detect_schema(file_content: str, filename: str) -> dict:
#     """Validate file and detect its schema"""
#     try:
#         import pandas as pd
#         from io import StringIO
        
#         # Try to read the file content
#         if filename.endswith('.csv'):
#             # Read CSV content
#             df = pd.read_csv(StringIO(file_content))
#         elif filename.endswith(('.xls', '.xlsx')):
#             # For Excel files, we'd need different handling
#             return {
#                 "valid": False,
#                 "error": "Excel files not supported in this function",
#                 "schema": None
#             }
#         else:
#             return {
#                 "valid": False,
#                 "error": f"Unsupported file type: {filename}",
#                 "schema": None
#             }
        
#         # Extract schema information
#         schema = {
#             "columns": list(df.columns),
#             "dtypes": df.dtypes.astype(str).to_dict(),
#             "row_count": len(df),
#             "sample_data": df.head(3).to_dict('records') if len(df) > 0 else []
#         }
        
#         return {
#             "valid": True,
#             "schema": schema,
#             "file_type": "csv",
#             "message": f"Successfully validated {filename} with {len(df)} rows and {len(df.columns)} columns"
#         }
        
#     except Exception as e:
#         return {
#             "valid": False,
#             "error": str(e),
#             "schema": None
#         }

# # Make all functions available
# __all__ = [
#     'classify_request',
#     'classify_email',
#     'generate_reply',
#     'send_email',
#     'process_excel_file',
#     'analyze_data_with_llm',
#     'perform_analysis',
#     'generate_data_report',
#     'store_analysis_to_postgres',
#     'query_historical_reports',
#     'compare_historical_data',
#     'plan_wiki_page',
#     'generate_wiki_page',
#     'review_wiki_page',
#     'analyze_query_complexity',
#     'check_postgres_cache',
#     'understand_user_query',
#     'intelligent_database_search',
#     'generate_intelligent_answer',
#     'execute_hive_query',
#     'generate_chart',
#     'generate_narrative',
#     'plan_content',
#     'write_content',
#     'review_content',
#     'validate_and_detect_schema',
# ]