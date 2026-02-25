import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from app.models.schemas import AnalysisResult, ReportConfig, ChartConfig
from app.tools.chart_generator import ChartGenerator
from app.tools.pdf_exporter import PDFExporter
from app.config import settings

logger = logging.getLogger(__name__)


class ReportAgentError(Exception):
    """Custom exception for report generation failures."""
    pass


class ReportAgent:
    """
    Orchestrates chart generation and PDF compilation.
    Simple coordinator - heavy lifting done by specialized tools.
    """
    
    def __init__(self):
        self.chart_generator = ChartGenerator()
        self.pdf_exporter = PDFExporter()
    
    def generate(
        self,
        analysis: AnalysisResult,
        config: Optional[ReportConfig] = None,
        custom_charts: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Generate complete report: charts + PDF.
        
        Args:
            analysis: AnalysisResult from AnalystAgent
            config: Optional report configuration
            custom_charts: Optional list of specific ChartConfigs (overrides auto-gen)
        
        Returns:
            Dict with report_path, chart_paths, metadata
        """
        logger.info(f"ReportAgent: Generating report for {analysis.filename}")
        
        try:
            # Step 1: Generate charts
            if custom_charts:
                # Use provided chart configs
                from app.tools.data_loader import DataLoader
                df, _ = DataLoader().load(analysis.data_summary.sample_data[0].get("_file_path", ""))
                # Note: In real flow, DataFrame comes from earlier state
                # Here we reconstruct or use summary for auto-gen
                chart_paths = self.chart_generator.generate(df, custom_charts)
            else:
                # Auto-generate based on recommendations
                # Need to reload data - in production, pass DataFrame through state
                file_path = Path(analysis.filename)
                if not file_path.exists():
                    # Try uploads directory
                    file_path = settings.UPLOAD_DIR / analysis.filename
                
                if file_path.exists():
                    from app.tools.data_loader import load_data
                    df, summary = load_data(file_path)
                    chart_paths = self.chart_generator.auto_generate(
                        df, 
                        summary, 
                        analysis.recommended_charts
                    )
                else:
                    logger.warning("Source file not found for chart generation")
                    chart_paths = []
            
            # Step 2: Generate PDF
            if not config:
                config = ReportConfig(
                    report_id=f"RPT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    title=f"Analysis Report: {analysis.filename}",
                    subtitle=f"Generated {datetime.now().strftime('%B %d, %Y at %H:%M')}",
                    include_charts=len(chart_paths) > 0
                )
            
            pdf_path = self.pdf_exporter.export(analysis, chart_paths, config)
            
            return {
                "success": True,
                "report_path": pdf_path,
                "chart_paths": chart_paths,
                "chart_count": len(chart_paths),
                "report_id": config.report_id,
                "filename": pdf_path.name,
                "file_size_kb": pdf_path.stat().st_size / 1024
            }
            
        except Exception as e:
            logger.error(f"Report generation failed: {e}")
            raise ReportAgentError(f"Failed to generate report: {e}")
    
    def quick_report(self, analysis: AnalysisResult) -> Path:
        """
        One-shot report generation with defaults.
        
        Usage:
            report_path = agent.quick_report(analysis_result)
        """
        result = self.generate(analysis)
        return result["report_path"]


# === Convenience Function ===

def generate_report(analysis: AnalysisResult, config: Optional[ReportConfig] = None) -> Dict[str, Any]:
    """Quick access function."""
    agent = ReportAgent()
    return agent.generate(analysis, config)


if __name__ == "__main__":
    # Test report generation
    import tempfile
    import pandas as pd
    from datetime import datetime
    
    print("✅ ReportAgent module loaded")
    
    # Create test data and analysis
    test_csv = Path(tempfile.gettempdir()) / "report_test.csv"
    test_data = pd.DataFrame({
        "product": ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"] * 15,
        "category": ["Electronics", "Software", "Services", "Hardware", "Cloud"] * 15,
        "sales": [500, 750, 600, 900, 800] * 15,
        "profit": [100, 225, 180, 360, 320] * 15,
        "date": pd.date_range("2024-01-01", periods=75, freq="D")
    })
    test_data.to_csv(test_csv, index=False)
    
    try:
        print(f"\n🔄 Loading test data...")
        from app.tools.data_loader import load_data
        df, summary = load_data(test_csv)
        
        # Create mock analysis result (simulating AnalystAgent output)
        from app.models.schemas import Insight
        analysis = AnalysisResult(
            request_id="rpt-test-001",
            timestamp=datetime.utcnow(),
            filename="sales_performance_q1.csv",
            data_summary=summary,
            insights=[
                Insight(
                    category="trend",
                    title="Strong Profit Margins in Hardware",
                    description="Hardware category shows 40% profit margin, significantly above portfolio average of 25%.",
                    confidence=0.88
                ),
                Insight(
                    category="correlation",
                    title="Sales-Profit Linear Relationship",
                    description="Strong positive correlation (r=0.92) between sales volume and profit across all categories.",
                    confidence=0.91
                ),
                Insight(
                    category="recommendation",
                    title="Expand Hardware Inventory",
                    description="Given superior margins, recommend 20% inventory increase for Hardware category.",
                    confidence=0.75
                )
            ],
            recommended_charts=["bar", "line", "scatter"]
        )
        
        print(f"🔄 Generating report with {len(analysis.insights)} insights...")
        
        # Generate report
        agent = ReportAgent()
        result = agent.generate(analysis)
        
        print(f"\n✅ Report Generated Successfully!")
        print(f"   📄 File: {result['filename']}")
        print(f"   📊 Charts: {result['chart_count']}")
        print(f"   📈 Size: {result['file_size_kb']:.1f} KB")
        print(f"   🆔 Report ID: {result['report_id']}")
        
        # Verify file exists
        if result['report_path'].exists():
            print(f"   ✅ File verified at: {result['report_path']}")
        
        # Cleanup
        for chart in result['chart_paths']:
            if chart.exists():
                chart.unlink()
        if result['report_path'].exists():
            result['report_path'].unlink()
        test_csv.unlink()
        
        print("\n✅ All tests passed, cleanup complete")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        
        # Cleanup on error
        if 'test_csv' in locals() and test_csv.exists():
            test_csv.unlink()