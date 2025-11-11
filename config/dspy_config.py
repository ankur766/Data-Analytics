import dspy
from dotenv import load_dotenv
import os
import threading
import re

load_dotenv()

# Global flag to track if DSPy has been configured
_dspy_configured = False
_config_lock = threading.Lock()

def configure_dspy():
    """Initialize DSPy with Groq LLM - Thread-safe configuration"""
    global _dspy_configured
    
    with _config_lock:
        if _dspy_configured:
            return  # Already configured, skip
        
        try:
            GROQ_API_KEY = os.getenv("GROQ_API_KEY")
            
            # Only configure if not already done
            if not hasattr(dspy.settings, 'lm') or dspy.settings.lm is None:
                dspy.configure(
                    lm=dspy.LM(
                        model="groq/llama-3.1-8b-instant",
                        api_key=GROQ_API_KEY or "dummy-key"  # Fallback for missing key
                    )
                )
            _dspy_configured = True
        except Exception as e:
            print(f"Warning: DSPy configuration failed: {e}")
            _dspy_configured = True  # Mark as configured to avoid retries


# ============= ORCHESTRATOR SIGNATURES =============
class ClassifyRequestSignature(dspy.Signature):
    """Classify user request to determine appropriate workflow"""
    user_request = dspy.InputField(desc="The user's request text")
    workflow = dspy.OutputField(desc="One of: email_support, data_analysis, or content_generation")
    confidence = dspy.OutputField(desc="Confidence score between 0 and 1")
    reasoning = dspy.OutputField(desc="Brief explanation of classification decision")


class WorkflowRoutingSignature(dspy.Signature):
    """Intelligently route user requests to appropriate MCP workflow based on content analysis
    
    CRITICAL INSTRUCTIONS:
    - workflow_type MUST be EXACTLY one of: 'upload' or 'analytics'
    - DO NOT use any other values like 'data_upload', 'query', 'analysis', etc.
    - 'upload' is for file upload requests with file_bytes data
    - 'analytics' is for data analysis, querying, visualization requests
    """
    user_request = dspy.InputField(desc="The user's natural language request")
    request_context = dspy.InputField(desc="Additional context including data keys and metadata")
    
    workflow_type = dspy.OutputField(desc="EXACTLY 'upload' or 'analytics' only - no other values allowed")
    confidence_score = dspy.OutputField(desc="Confidence score between 0.0 and 1.0 for the routing decision")
    reasoning = dspy.OutputField(desc="Detailed explanation of why this workflow was selected")
    required_data = dspy.OutputField(desc="List of required data elements for successful execution")
    potential_issues = dspy.OutputField(desc="Potential issues or missing requirements identified")


class RequestValidationSignature(dspy.Signature):
    """Dynamically validate user requests and provide contextual error messages
    
    VALIDATION RULES:
    - Upload requests: MUST have file data (file_bytes, file_data, data, content, or fileBytes) AND filename info
    - Analytics requests: Any meaningful question is valid (>3 characters)
    - Unknown requests: Be permissive, allow most requests through
    - Only reject clearly invalid or empty requests
    
    UPLOAD VALIDATION SPECIFICS:
    - Look for file data in: file_bytes, file_data, data, content, fileBytes
    - Look for filename in: filename, file_name, name
    - Both file data AND filename info must be present for uploads
    """
    user_request = dspy.InputField(desc="The user's request text")
    request_data = dspy.InputField(desc="Available request data as JSON string")
    expected_workflow = dspy.InputField(desc="The workflow type this request is intended for: 'upload', 'analytics', or 'unknown'")
    
    is_valid = dspy.OutputField(desc="EXACTLY 'true' or 'false' - boolean validation result. Be permissive - only reject clearly invalid requests")
    validation_score = dspy.OutputField(desc="Validation confidence score between 0.0 and 1.0")
    error_message = dspy.OutputField(desc="Clear, helpful error message if validation fails")
    suggestions = dspy.OutputField(desc="Actionable suggestions to fix validation issues")
    missing_elements = dspy.OutputField(desc="List of missing required elements")


class ErrorRecoverySignature(dspy.Signature):
    """Generate intelligent error recovery strategies based on failure context"""
    error_type = dspy.InputField(desc="Type of error encountered")
    error_message = dspy.InputField(desc="Detailed error message")
    user_request = dspy.InputField(desc="Original user request")
    execution_context = dspy.InputField(desc="Context about what was being attempted")
    
    recovery_strategy = dspy.OutputField(desc="Recommended recovery approach")
    alternative_workflow = dspy.OutputField(desc="Alternative workflow to try, if applicable")
    user_message = dspy.OutputField(desc="Clear explanation to show the user")


class VisualizationDecisionSignature(dspy.Signature):
    """Intelligently decide whether a query needs visualization or just textual answer
    
    DECISION CRITERIA:
    - Data queries (show, display, list, compare, top, trend): Usually need visualization
    - Simple factual questions (count, sum, what is): May just need textual answer
    - Exploratory analysis: Definitely needs visualization
    - Single value queries: Usually just textual answer
    """
    user_query = dspy.InputField(desc="User's natural language query")
    query_results_summary = dspy.InputField(desc="Summary of query results including columns, row count, data types")
    sql_query = dspy.InputField(desc="The generated SQL query that was executed")
    
    needs_visualization = dspy.OutputField(desc="EXACTLY 'true' or 'false' - whether this query needs visualization")
    confidence_score = dspy.OutputField(desc="Confidence score between 0.0 and 1.0 for the decision")
    reasoning = dspy.OutputField(desc="Detailed explanation of why visualization is/isn't needed")
    suggested_response_type = dspy.OutputField(desc="One of: 'chart_only', 'text_only', 'chart_with_text', 'table_only'")
    textual_answer = dspy.OutputField(desc="If no visualization needed, provide a clear textual answer to the user's question")
    retry_possible = dspy.OutputField(desc="Boolean: whether retry is recommended")
    required_changes = dspy.OutputField(desc="Changes needed for successful retry")


# ============= DATA ANALYSIS SIGNATURES =============
class AnalyzeDatasetSignature(dspy.Signature):
    """Analyze dataset characteristics and create analysis plan"""
    filename = dspy.InputField(desc="Name of the uploaded file")
    rows = dspy.InputField(desc="Number of rows in dataset")
    columns = dspy.InputField(desc="Number of columns")
    column_names = dspy.InputField(desc="List of column names")
    numeric_columns = dspy.InputField(desc="List of numeric columns")
    user_question = dspy.InputField(desc="User's analysis question")
    analysis_type = dspy.OutputField(desc="Type of analysis: descriptive, comparative, trend, correlation, or predictive")
    key_metrics = dspy.OutputField(desc="List of 3-5 key metrics to focus on")
    visualizations = dspy.OutputField(desc="Recommended visualization types")
    insights_focus = dspy.OutputField(desc="Key areas to investigate for insights")
    methodology = dspy.OutputField(desc="Step-by-step analysis methodology")


class GenerateDataReportSignature(dspy.Signature):
    """Generate comprehensive data analysis report"""
    user_question = dspy.InputField(desc="Original user question")
    filename = dspy.InputField(desc="Dataset filename")
    rows = dspy.InputField(desc="Number of records")
    column_names = dspy.InputField(desc="Column names")
    analysis_results = dspy.InputField(desc="Statistical analysis results")
    analysis_type = dspy.InputField(desc="Type of analysis performed")
    executive_summary = dspy.OutputField(desc="High-level summary of findings (2-3 sentences)")
    key_findings = dspy.OutputField(desc="List of 5-7 most important discoveries with specific numbers")
    detailed_insights = dspy.OutputField(desc="In-depth analysis of patterns, trends, and relationships")
    data_quality = dspy.OutputField(desc="Assessment of data completeness, accuracy, and reliability")
    recommendations = dspy.OutputField(desc="3-5 actionable recommendations based on findings")
    next_steps = dspy.OutputField(desc="Suggested follow-up analyses or actions")


# ============= CONTENT GENERATION SIGNATURES =============
class PlanContentSignature(dspy.Signature):
    """Create strategic content plan"""
    topic = dspy.InputField(desc="Content topic or subject")
    sections = dspy.OutputField(desc="List of main sections/headings")
    tone = dspy.OutputField(desc="Content tone: professional, casual, technical, creative")
    word_count = dspy.OutputField(desc="Target word count")
    key_points = dspy.OutputField(desc="Key points to cover in each section")
    target_audience = dspy.OutputField(desc="Intended audience description")
    content_angle = dspy.OutputField(desc="Unique angle or perspective to take")


class WriteContentSignature(dspy.Signature):
    """Generate high-quality content"""
    topic = dspy.InputField(desc="Content topic")
    sections = dspy.InputField(desc="Content sections")
    tone = dspy.InputField(desc="Writing tone")
    word_count = dspy.InputField(desc="Target word count")
    key_points = dspy.InputField(desc="Key points to cover")
    content = dspy.OutputField(desc="Complete, engaging content with introduction, body, and conclusion")


class ReviewContentSignature(dspy.Signature):
    """Review content quality and provide feedback"""
    content = dspy.InputField(desc="Content to review (first 500 chars)")
    topic = dspy.InputField(desc="Original topic")
    target_word_count = dspy.InputField(desc="Target word count")
    score = dspy.OutputField(desc="Quality score from 1-10")
    strengths = dspy.OutputField(desc="List of content strengths")
    weaknesses = dspy.OutputField(desc="List of areas for improvement")
    approved = dspy.OutputField(desc="Boolean: true if approved, false if needs revision")
    feedback = dspy.OutputField(desc="Specific constructive feedback")


# ============= INTELLIGENT QUERY SIGNATURES =============
class UnderstandQuerySignature(dspy.Signature):
    """Understand user's natural language query and extract search intent"""
    user_query = dspy.InputField(desc="User's natural language question about data")
    search_intent = dspy.OutputField(desc="What user wants: comparison, trend_analysis, specific_report, summary, question")
    keywords = dspy.OutputField(desc="Key terms to search for in filenames and queries (comma-separated)")
    time_references = dspy.OutputField(desc="Time periods mentioned: Q1, Q2, Q3, Q4, months, years, dates")
    analysis_focus = dspy.OutputField(desc="What aspect to analyze: sales, performance, trends, metrics, regions")


class QueryComplexitySignature(dspy.Signature):
    """Determine query complexity and data requirements"""
    user_query = dspy.InputField(desc="User's question")
    is_metadata_query = dspy.OutputField(desc="Boolean: true if asking about metadata/status")
    estimated_rows = dspy.OutputField(desc="Estimated result rows: small, medium, large")
    requires_aggregation = dspy.OutputField(desc="Boolean: needs GROUP BY/aggregation")
    time_range_days = dspy.OutputField(desc="Time range in days, 0 if not time-based")
    complexity_score = dspy.OutputField(desc="1-10 complexity score")


class ChartTypeSignature(dspy.Signature):
    """Suggest optimal chart type for data"""
    data_summary = dspy.InputField(desc="Summary of data columns and row count")
    user_query = dspy.InputField(desc="Original user question")
    chart_type = dspy.OutputField(desc="bar, line, scatter, heatmap, pie, or table")
    chart_config = dspy.OutputField(desc="Chart configuration as JSON string")
    reasoning = dspy.OutputField(desc="Why this chart type is optimal")


class NarrativeGenerationSignature(dspy.Signature):
    """Generate insights narrative from data"""
    data_summary = dspy.InputField(desc="Statistical summary of results")
    chart_type = dspy.InputField(desc="Type of visualization created")
    user_query = dspy.InputField(desc="Original user question")
    narrative = dspy.OutputField(desc="Professional narrative with insights")
    key_insights = dspy.OutputField(desc="List of 3-5 key findings")
    recommendations = dspy.OutputField(desc="Actionable recommendations")
    sentiment = dspy.OutputField(desc="positive, neutral, or negative")


# ============= DSPY MODULES =============

# Orchestrator
class ClassifyRequestCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.classify = dspy.ChainOfThought(ClassifyRequestSignature)
    def forward(self, user_request):
        return self.classify(user_request=user_request)


class WorkflowRoutingCoT(dspy.Module):
    """Intelligent workflow routing using LLM reasoning instead of hardcoded keywords"""
    def __init__(self):
        super().__init__()
        self.route = dspy.ChainOfThought(WorkflowRoutingSignature)
    
    def forward(self, user_request, request_context):
        print("📡 Sending to LLM...")
        print(f"   Prompt: Analyze request '{user_request[:50]}...' with context {request_context[:100]}...")
        
        result = self.route(user_request=user_request, request_context=request_context)
        
        print("🔮 Raw LLM Response received:")
        print(f"   workflow_type: {result.workflow_type}")
        print(f"   confidence_score: {result.confidence_score}")
        print(f"   reasoning: {result.reasoning}")
        print(f"   required_data: {result.required_data}")
        print(f"   potential_issues: {result.potential_issues}")
        
        return result


class RequestValidationCoT(dspy.Module):
    """Dynamic request validation with contextual error messages"""
    def __init__(self):
        super().__init__()
        self.validate = dspy.ChainOfThought(RequestValidationSignature)
    
    def forward(self, user_request, request_data, expected_workflow):
        print("📡 Sending validation request to LLM...")
        print(f"   Validating: '{user_request[:30]}...' for workflow '{expected_workflow}'")
        
        result = self.validate(
            user_request=user_request, 
            request_data=request_data,
            expected_workflow=expected_workflow
        )
        
        print("🔮 Raw LLM Validation Response:")
        print(f"   is_valid: {result.is_valid}")
        print(f"   validation_score: {getattr(result, 'validation_score', 'N/A')}")
        print(f"   error_message: {getattr(result, 'error_message', 'None')}")
        
        return result


class ErrorRecoveryCoT(dspy.Module):
    """Intelligent error recovery and alternative workflow suggestion"""
    def __init__(self):
        super().__init__()
        self.recover = dspy.ChainOfThought(ErrorRecoverySignature)
    
    def forward(self, error_type, error_message, user_request, execution_context):
        return self.recover(
            error_type=error_type,
            error_message=error_message,
            user_request=user_request,
            execution_context=execution_context
        )


class VisualizationDecisionCoT(dspy.Module):
    """Intelligent decision making for visualization requirements"""
    def __init__(self):
        super().__init__()
        self.decide = dspy.ChainOfThought(VisualizationDecisionSignature)
    
    def forward(self, user_query, query_results_summary, sql_query):
        print("\n" + "="*80)
        print("🎨 DSPy VISUALIZATION DECISION - LIVE ANALYSIS")
        print("="*80)
        print(f"📝 User Query: '{user_query}'")
        print(f"📊 Results Summary: {query_results_summary[:150]}{'...' if len(query_results_summary) > 150 else ''}")
        print(f"🔍 SQL Query: {sql_query[:100]}{'...' if len(sql_query) > 100 else ''}")
        print("-"*80)
        print("🚀 Calling DSPy VisualizationDecisionCoT module...")
        
        result = self.decide(
            user_query=user_query,
            query_results_summary=query_results_summary,
            sql_query=sql_query
        )
        
        print("\n🎯 DSPy VISUALIZATION DECISION RESULTS:")
        print(f"   🎨 needs_visualization: {result.needs_visualization}")
        print(f"   📊 suggested_response_type: {result.suggested_response_type}")
        print(f"   💭 reasoning: '{result.reasoning}'")
        print(f"   📈 confidence_score: {result.confidence_score}")
        if hasattr(result, 'textual_answer') and result.textual_answer:
            print(f"   💬 textual_answer: '{result.textual_answer[:200]}{'...' if len(result.textual_answer) > 200 else ''}'")
        print("="*80 + "\n")
        
        return result


# Data Analysis
class AnalyzeDatasetCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.analyze = dspy.ChainOfThought(AnalyzeDatasetSignature)
    def forward(self, filename, rows, columns, column_names, numeric_columns, user_question):
        return self.analyze(
            filename=filename, rows=str(rows), columns=str(columns),
            column_names=str(column_names), numeric_columns=str(numeric_columns),
            user_question=user_question
        )


class DataAnalysisReAct(dspy.Module):
    def __init__(self):
        super().__init__()
        self.react = dspy.ReAct(AnalyzeDatasetSignature)
    def forward(self, filename, rows, columns, column_names, numeric_columns, user_question):
        return self.react(
            filename=filename, rows=str(rows), columns=str(columns),
            column_names=str(column_names), numeric_columns=str(numeric_columns),
            user_question=user_question
        )


class GenerateDataReportCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(GenerateDataReportSignature)
    def forward(self, user_question, filename, rows, column_names, analysis_results, analysis_type):
        return self.generate(
            user_question=user_question, filename=filename, rows=str(rows),
            column_names=str(column_names), analysis_results=analysis_results,
            analysis_type=analysis_type
        )


# Content Generation
class PlanContentCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.plan = dspy.ChainOfThought(PlanContentSignature)
    def forward(self, topic):
        return self.plan(topic=topic)


class WriteContentCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.write = dspy.ChainOfThought(WriteContentSignature)
    def forward(self, topic, sections, tone, word_count, key_points):
        return self.write(
            topic=topic, sections=str(sections), tone=tone,
            word_count=str(word_count), key_points=str(key_points)
        )


class ReviewContentCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.review = dspy.ChainOfThought(ReviewContentSignature)
    def forward(self, content, topic, target_word_count):
        content_preview = content[:500] + "..." if len(content) > 500 else content
        return self.review(
            content=content_preview, topic=topic,
            target_word_count=str(target_word_count)
        )


# Intelligent Query
class UnderstandQueryCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.understand = dspy.ChainOfThought(UnderstandQuerySignature)
    def forward(self, user_query):
        return self.understand(user_query=user_query)


class QueryComplexityCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        try:
            self.analyze = dspy.ChainOfThought(QueryComplexitySignature)
        except Exception as e:
            print(f"Warning: DSPy ChainOfThought initialization failed: {e}")
            self.analyze = None
    
    def forward(self, user_query):
        try:
            if self.analyze:
                return self.analyze(user_query=user_query)
            else:
                # Fallback response
                return self._create_fallback_response()
        except Exception as e:
            print(f"Warning: DSPy forward failed: {e}")
            return self._create_fallback_response()
    
    def _create_fallback_response(self):
        """Create a fallback response when DSPy is not available"""
        class FallbackResult:
            is_metadata_query = "false"
            estimated_rows = "medium"
            requires_aggregation = "true"  
            time_range_days = "7"
            complexity_score = "5"
        return FallbackResult()
    
    def __call__(self, user_query):
        """Allow direct calling"""
        return self.forward(user_query)


class ChartTypeSuggestionCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.suggest = dspy.ChainOfThought(ChartTypeSignature)
    def forward(self, data_summary, user_query):
        print("\n=== ChartTypeSuggestionCoT Debug ===")
        print(f"🔍 User Query: {user_query}")
        print(f"📊 Data Summary: {data_summary}")
        print("🤔 DSPy is suggesting chart type...")
        
        result = self.suggest(data_summary=data_summary, user_query=user_query)
        
        print(f"📈 DSPy Suggested Chart Type: {result.chart_type}")
        print(f"⚙️ DSPy Chart Config: {result.chart_config}")
        print(f"💭 DSPy Reasoning: {result.reasoning}")
        print("========================================\n")
        return result


class NarrativeGenerationCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(NarrativeGenerationSignature)
    def forward(self, data_summary, chart_type, user_query):
        print("\n=== NarrativeGenerationCoT Debug ===")
        print(f"🔍 User Query: {user_query}")
        print(f"📊 Chart Type: {chart_type}")
        print(f"📈 Data Summary: {data_summary[:150]}...")
        print("🤔 DSPy is generating narrative...")
        
        result = self.generate(
            data_summary=data_summary, chart_type=chart_type, user_query=user_query
        )
        
        print(f"📝 DSPy Generated Narrative: {result.narrative[:150]}...")
        print(f"🔍 DSPy Key Insights: {result.key_insights}")
        print(f"💡 DSPy Recommendations: {result.recommendations}")
        print(f"😊 DSPy Sentiment: {result.sentiment}")
        print("=======================================\n")
        
        return result


class TableSchemaInferenceCoT(dspy.Module):
    """Infers optimal table structure for uploaded CSV"""
    
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(
            "csv_headers, sample_rows, filename -> table_name, column_types, primary_key, indexes, reasoning"
        )
    
    def forward(self, csv_headers: str, sample_rows: str, filename: str):
        result = self.generate(
            csv_headers=csv_headers,
            sample_rows=sample_rows,
            filename=filename
        )
        return result


# ============= QUERY UNDERSTANDING SIGNATURE (FIXED) =============
class QueryUnderstandingSignature(dspy.Signature):
    """Understand user query intent and identify target table
    
    CRITICAL INSTRUCTIONS:
    - target_table must be ONLY the exact table name, nothing else
    - DO NOT include explanations or descriptions
    - Examples of CORRECT responses: "user_data_sales_data_2025", "user_data_fraud"
    - Examples of WRONG responses: "The target table is user_data_sales_data_2025", "user_data_sales_data_2025 contains the data"
    """
    user_query = dspy.InputField(desc="User's natural language question")
    available_tables = dspy.InputField(desc="JSON string of available tables with columns")
    
    query_intent = dspy.OutputField(desc="What the user wants to find")
    target_table = dspy.OutputField(desc="ONLY the exact table name (e.g., 'user_data_sales_data_2025'), no explanations")
    key_columns = dspy.OutputField(desc="Which columns are needed for this query")
    aggregation_needed = dspy.OutputField(desc="true or false")
    reasoning = dspy.OutputField(desc="Brief explanation of why this table and columns were chosen")


class QueryUnderstandingCoT(dspy.Module):
    """Understands user query intent and extracts key information"""
    
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(QueryUnderstandingSignature)
    
    def forward(self, user_query: str, available_tables: str):
        print("\n=== QueryUnderstandingCoT Debug ===")
        print(f"🔍 User Query: {user_query}")
        print(f"📋 Available Tables: {available_tables[:200]}...")
        print("🤔 DSPy is analyzing...")
        
        result = self.generate(
            user_query=user_query,
            available_tables=available_tables
        )
        
        # ✅ FIX: Clean up the target_table response
        if hasattr(result, 'target_table'):
            target_table_raw = result.target_table
            
            # Extract clean table name using regex
            table_match = re.search(r'user_data_\w+', target_table_raw)
            if table_match:
                result.target_table = table_match.group(0)
            else:
                # Try to extract from quotes
                quote_match = re.search(r'"([^"]+)"', target_table_raw)
                if quote_match:
                    result.target_table = quote_match.group(1)
                else:
                    # Last resort: strip common prefixes
                    cleaned = target_table_raw.replace("The target table is ", "")
                    cleaned = cleaned.replace('"', '').strip()
                    if cleaned.startswith('user_data_'):
                        result.target_table = cleaned.split()[0]
        
        print(f"🎯 DSPy Selected Table: {result.target_table}")
        print(f"🔑 DSPy Query Intent: {result.query_intent}")
        print(f"📊 DSPy Key Columns: {result.key_columns}")
        print(f"🧮 DSPy Aggregation Needed: {result.aggregation_needed}")
        print(f"💭 DSPy Reasoning: {result.reasoning}")
        print("=====================================\n")
        return result


# ============= SQL GENERATION SIGNATURE =============
class GenerateSQLSignature(dspy.Signature):
    """Generate PostgreSQL query from natural language - MUST USE EXACT COLUMN NAMES FROM SCHEMA
    
    CRITICAL REQUIREMENTS:
    1. Generate ONLY ONE SELECT statement - never multiple statements
    2. Use ONLY the exact column names provided in table_schema - DO NOT invent column names
    3. If table_schema shows: transaction_id, accountbalance, date - use these EXACT names
    4. DO NOT use generic names like "name", "value", "id" unless they exist in the schema
    5. For GROUP BY queries, all non-aggregate columns must be in GROUP BY clause
    6. Use aggregate functions like SUM(), AVG(), COUNT() when grouping
    7. For top N queries, use ORDER BY ... DESC LIMIT N
    8. Always validate column names against the provided schema
    9. NO UNION statements - focus on one question at a time
    
    SCHEMA VALIDATION:
    - Read table_schema carefully to see available columns
    - Use exact column names, case-sensitive
    
    EXAMPLES for sales table with columns: date, total_sales, region:
    - Maximum sales: SELECT date, total_sales FROM user_data_sales_data_2025 ORDER BY total_sales DESC LIMIT 1
    - By date: SELECT date, total_sales FROM user_data_sales_data_2025 WHERE date = '2023-01-01'
    - Count records: SELECT COUNT(*) FROM user_data_sales_data_2025
    """
    user_query = dspy.InputField(desc="User's natural language query")
    table_schema = dspy.InputField(desc="EXACT table schema with column names and data types - USE THESE EXACT NAMES")
    sample_data = dspy.InputField(desc="Sample data rows showing actual column values")
    
    sql_query = dspy.OutputField(desc="Valid PostgreSQL SELECT query using ONLY the exact column names from table_schema")
    explanation = dspy.OutputField(desc="Explanation of what the query does and which columns are used")
    confidence_score = dspy.OutputField(desc="Confidence score between 0-1")


class NaturalLanguageToPostgresCoT(dspy.Module):
    """Converts natural language to PostgreSQL query"""
    
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(GenerateSQLSignature)
    
    def forward(self, user_query: str, table_schema: str, sample_data: str):
        print("\n=== NaturalLanguageToPostgresCoT Debug ===")
        print(f"🔍 User Query: {user_query}")
        print(f"📋 Table Schema: {table_schema[:200]}...")
        print(f"📊 Sample Data: {sample_data[:200]}...")
        
        result = self.generate(
            user_query=user_query,
            table_schema=table_schema,
            sample_data=sample_data
        )
        
        print(f"🚀 Generated SQL: {result.sql_query}")
        print(f"💡 Explanation: {result.explanation}")
        print(f"📈 Confidence: {result.confidence_score}")
        print("==========================================\n")
        
        return result


# ============= CSV UPLOAD SIGNATURES =============
class DetectCSVSchemaSignature(dspy.Signature):
    """Detect data type from CSV columns"""
    column_names = dspy.InputField(desc="List of CSV column names")
    sample_data = dspy.InputField(desc="First 3 rows of data")
    
    data_type = dspy.OutputField(desc="sales, loan, or generic")
    target_table = dspy.OutputField(desc="Suggested table name")
    column_mapping = dspy.OutputField(desc="Map CSV columns to database columns")
    confidence = dspy.OutputField(desc="Confidence score 0-1")


class ListAvailableTablesSignature(dspy.Signature):
    """List available tables for query context"""
    user_query = dspy.InputField(desc="User's natural language query")
    
    relevant_tables = dspy.OutputField(desc="List of table names to consider")
    reasoning = dspy.OutputField(desc="Why these tables are relevant")


# ============= DSPy MODULES =============
class DetectCSVSchemaCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.detect = dspy.ChainOfThought(DetectCSVSchemaSignature)
    
    def forward(self, column_names, sample_data):
        return self.detect(
            column_names=str(column_names),
            sample_data=str(sample_data)
        )


class ListAvailableTablesCoT(dspy.Module):
    def __init__(self):
        super().__init__()
        self.list_tables = dspy.ChainOfThought(ListAvailableTablesSignature)
    
    def forward(self, user_query):
        return self.list_tables(user_query=user_query)


# Initialize DSPy only if not already configured
def safe_init():
    """Safely initialize DSPy configuration"""
    try:
        configure_dspy()
    except Exception as e:
        print(f"DSPy initialization failed: {e}")


# Call safe initialization
safe_init()