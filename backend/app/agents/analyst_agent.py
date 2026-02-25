import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
import json
import uuid
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path

from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from app.models.schemas import (
    AnalysisState, AnalysisResult, DataSummary, 
    Insight, ChartConfig, ReportConfig
)
from app.tools.data_loader import DataLoader, DataLoaderError
from app.config import settings

logger = logging.getLogger(__name__)


class AnalystAgentError(Exception):
    """Custom exception for agent failures."""
    pass


class AnalystAgent:
    """
    LangGraph-powered autonomous analysis agent.
    Orchestrates data loading → LLM analysis → chart recommendations.
    """
    
    def __init__(self):
        self.llm = ChatGroq(
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_MODEL,
            temperature=settings.TEMPERATURE,
            max_tokens=settings.MAX_TOKENS,
            timeout=settings.REQUEST_TIMEOUT
        )
        self.data_loader = DataLoader()
        self.workflow = self._build_workflow()
    
    def _build_workflow(self) -> StateGraph:
        """Construct LangGraph workflow with nodes and edges."""
        
        # Initialize graph with our state schema
        workflow = StateGraph(AnalysisState)
        
        # Add nodes
        workflow.add_node("load_data", self._node_load_data)
        workflow.add_node("analyze", self._node_analyze)
        workflow.add_node("recommend_charts", self._node_recommend_charts)
        
        # Define edges
        workflow.set_entry_point("load_data")
        
        # Conditional edge from load_data
        workflow.add_conditional_edges(
            "load_data",
            self._decide_after_load,
            {
                "analyze": "analyze",
                "error": END
            }
        )
        
        # Analyze → Recommend charts (always)
        workflow.add_edge("analyze", "recommend_charts")
        
        # End after recommendations
        workflow.add_edge("recommend_charts", END)
        
        return workflow.compile()
    
    def _node_load_data(self, state: AnalysisState) -> Dict[str, Any]:
        """
        Node 1: Load and validate data file.
        Updates state with DataFrame and DataSummary.
        """
        logger.info(f"Node: load_data - {state.file_path}")
        
        try:
            # Load data
            df, summary = self.data_loader.load(state.file_path)
            
            # Validate minimum requirements
            self.data_loader.validate_dataframe(df, min_rows=1, min_cols=1)
            
            return {
                "dataframe": df,
                "data_summary": summary,
                "current_step": "analyze",
                "errors": []
            }
            
        except DataLoaderError as e:
            logger.error(f"Data loading failed: {e}")
            return {
                "current_step": "error",
                "errors": [f"Data loading failed: {str(e)}"],
                "completed": False
            }
        except Exception as e:
            logger.error(f"Unexpected error in load_data: {e}")
            return {
                "current_step": "error",
                "errors": [f"Unexpected error: {str(e)}"],
                "completed": False
            }
    
    def _decide_after_load(self, state: AnalysisState) -> str:
        """Conditional edge: proceed to analyze or end on error."""
        if state.errors:
            return "error"
        return "analyze"
    
    def _node_analyze(self, state: AnalysisState) -> Dict[str, Any]:
        """
        Node 2: LLM-powered analysis of data summary.
        Generates insights, trends, and anomalies.
        """
        logger.info(f"Node: analyze - {state.data_summary.total_rows} rows")
        
        try:
            # Prepare context for LLM
            summary = state.data_summary
            
            context = f"""
You are a senior business analyst examining a dataset. Provide strategic insights.

DATASET OVERVIEW:
- Total Records: {summary.total_rows:,}
- Total Columns: {summary.total_columns}
- Columns: {', '.join(summary.column_names)}
- Data Types: {json.dumps(summary.column_types, indent=2)}
- Missing Values: {json.dumps(summary.missing_values, indent=2) if summary.missing_values else 'None'}

SAMPLE DATA (First 3 rows):
{json.dumps(summary.sample_data[:3], indent=2, default=str)}

ANALYSIS INSTRUCTIONS:
1. Identify 3-5 key insights about this data
2. Categorize each as: trend, anomaly, correlation, or recommendation
3. Provide confidence score (0.0-1.0) for each insight
4. Be specific and data-driven

Respond in valid JSON format:
{{
    "insights": [
        {{
            "category": "trend|anomaly|correlation|recommendation",
            "title": "Brief headline",
            "description": "Detailed explanation with specific numbers",
            "confidence": 0.95
        }}
    ],
    "recommended_charts": ["bar", "line", "pie", "scatter", "heatmap"]
}}
"""
            
            # Call LLM
            messages = [
                SystemMessage(content="You are an expert business analyst. Respond only with valid JSON."),
                HumanMessage(content=context)
            ]
            
            response = self.llm.invoke(messages)
            content = response.content
            
            # Extract JSON (handle potential markdown code blocks)
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            parsed = json.loads(content.strip())
            
            # Create insights
            insights = [
                Insight(
                    category=i.get("category", "summary"),
                    title=i.get("title", "Untitled Insight"),
                    description=i.get("description", ""),
                    confidence=i.get("confidence", 0.8)
                )
                for i in parsed.get("insights", [])
            ]
            
            # Create analysis result
            analysis_result = AnalysisResult(
                request_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
                filename=Path(state.file_path).name,
                data_summary=summary,
                insights=insights,
                recommended_charts=parsed.get("recommended_charts", ["bar", "line"]),
                raw_llm_response=content[:500]  # Truncate for debug
            )
            
            return {
                "analysis_result": analysis_result,
                "current_step": "recommend_charts"
            }
            
        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON: {e}")
            # Fallback insights
            return self._fallback_analysis(state)
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return self._fallback_analysis(state)
    
    def _fallback_analysis(self, state: AnalysisState) -> Dict[str, Any]:
        """Generate fallback analysis when LLM fails."""
        summary = state.data_summary
        
        fallback_insights = [
            Insight(
                category="summary",
                title=f"Dataset Overview: {summary.total_rows:,} Records",
                description=f"Dataset contains {summary.total_columns} columns: {', '.join(summary.column_names)}. "
                           f"Analysis generated with basic statistical summary due to processing constraints.",
                confidence=0.7
            )
        ]
        
        # Detect numeric columns for recommendations
        numeric_cols = [c for c, t in summary.column_types.items() 
                       if t in ['int64', 'float64']]
        
        recommended = ["bar", "line"] if len(numeric_cols) >= 2 else ["bar"]
        
        analysis_result = AnalysisResult(
            request_id=str(uuid.uuid4()),
            timestamp=datetime.utcnow(),
            filename=Path(state.file_path).name,
            data_summary=summary,
            insights=fallback_insights,
            recommended_charts=recommended
        )
        
        return {
            "analysis_result": analysis_result,
            "current_step": "recommend_charts"
        }
    
    def _node_recommend_charts(self, state: AnalysisState) -> Dict[str, Any]:
        """
        Node 3: Finalize chart recommendations and mark complete.
        """
        logger.info(f"Node: recommend_charts - {len(state.analysis_result.recommended_charts)} charts")
        
        # Mark workflow complete
        return {
            "current_step": "completed",
            "completed": True
        }
    
    def analyze(self, file_path: str | Path) -> AnalysisResult:
        """
        Main entry point: run complete analysis workflow on a file.
        
        Usage:
            agent = AnalystAgent()
            result = agent.analyze("data.csv")
        """
        file_path = Path(file_path)
        
        # Determine file type
        ext = file_path.suffix.lower().replace('.', '')
        
        # Initialize state
        initial_state = AnalysisState(
            file_path=file_path,
            file_type=ext,
            current_step="init"
        )
        
        # Execute workflow
        logger.info(f"Starting analysis workflow for: {file_path}")
        final_state = self.workflow.invoke(initial_state)
        
        if final_state.get("errors"):
            raise AnalystAgentError(f"Analysis failed: {final_state['errors']}")
        
        if not final_state.get("completed"):
            raise AnalystAgentError("Analysis incomplete - workflow did not finish")
        
        result = final_state.get("analysis_result")
        if not result:
            raise AnalystAgentError("No analysis result generated")
        
        logger.info(f"Analysis complete: {result.request_id}")
        return result


# === Convenience Function ===

def analyze_file(file_path: str | Path) -> AnalysisResult:
    """Quick access function - one-shot analysis."""
    agent = AnalystAgent()
    return agent.analyze(file_path)


if __name__ == "__main__":
    # Test the agent
    import tempfile
    import pandas as pd
    
    print("✅ AnalystAgent module loaded")
    print("   Initializing LangGraph workflow...")
    
    # Create test data
    test_csv = Path(tempfile.gettempdir()) / "agent_test.csv"
    test_data = pd.DataFrame({
        "product": ["Widget A", "Widget B", "Widget C", "Widget D", "Widget E"] * 10,
        "region": ["North", "South", "East", "West", "Central"] * 10,
        "units_sold": [150, 200, 175, 300, 225] * 10,
        "revenue": [1500, 4000, 2625, 9000, 5625] * 10,
        "customer_satisfaction": [4.2, 4.5, 4.1, 4.8, 4.3] * 10,
        "date": pd.date_range("2024-01-01", periods=50, freq="D")
    })
    test_data.to_csv(test_csv, index=False)
    
    try:
        print(f"\n🔄 Analyzing: {test_csv.name}")
        print("   Calling Groq LLM (this may take 5-10 seconds)...")
        
        # Run analysis
        result = analyze_file(test_csv)
        
        print(f"\n✅ Analysis Complete!")
        print(f"   Request ID: {result.request_id}")
        print(f"   File: {result.filename}")
        print(f"   Records: {result.data_summary.total_rows:,}")
        print(f"   Columns: {result.data_summary.total_columns}")
        print(f"\n📊 Insights Generated: {len(result.insights)}")
        
        for i, insight in enumerate(result.insights, 1):
            print(f"   {i}. [{insight.category.upper()}] {insight.title}")
            print(f"      Confidence: {insight.confidence:.0%}")
            print(f"      {insight.description[:80]}...")
        
        print(f"\n📈 Recommended Charts: {', '.join(result.recommended_charts)}")
        
        # Cleanup
        test_csv.unlink()
        print("\n✅ Test cleanup complete")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        
        # Cleanup on error
        if test_csv.exists():
            test_csv.unlink()