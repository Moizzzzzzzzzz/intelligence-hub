import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, 
    Table, TableStyle, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

from app.models.schemas import AnalysisResult, ReportConfig
from app.config import settings

logger = logging.getLogger(__name__)


class PDFExporterError(Exception):
    """Custom exception for PDF export failures."""
    pass


class PDFExporter:
    """
    Generates professional PDF reports from analysis results and chart images.
    Uses ReportLab for server-side generation without browser dependencies.
    """
    
    def __init__(self):
        self.output_dir = settings.REPORTS_DIR
        self.brand_color = colors.HexColor("#2563eb")
        self.page_size = A4
        self.margins = (0.75 * inch, 0.75 * inch, 0.75 * inch, 0.75 * inch)
        
    def export(
        self,
        analysis: AnalysisResult,
        chart_paths: List[Path],
        config: Optional[ReportConfig] = None
    ) -> Path:
        """Generate complete PDF report from analysis and charts."""
        if config is None:
            config = self._default_config(analysis)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_title = "".join(c for c in config.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"{safe_title.replace(' ', '_')}_{timestamp}.pdf"
        output_path = self.output_dir / filename
        
        try:
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=self.page_size,
                rightMargin=self.margins[1],
                leftMargin=self.margins[0],
                topMargin=self.margins[2],
                bottomMargin=self.margins[3]
            )
            
            elements = []
            styles = self._create_styles()
            
            elements.extend(self._build_title_page(config, styles))
            elements.extend(self._build_executive_summary(analysis, styles))
            elements.extend(self._build_data_overview(analysis, styles))
            
            if chart_paths:
                elements.append(PageBreak())
                elements.extend(self._build_chart_gallery(chart_paths, styles))
            
            elements.extend(self._build_insights_detail(analysis, styles))
            elements.extend(self._build_footer(styles))
            
            doc.build(elements)
            logger.info(f"PDF generated: {output_path}")
            return output_path
            
        except Exception as e:
            if output_path.exists():
                output_path.unlink()
            raise PDFExporterError(f"PDF generation failed: {e}")
    
    def _default_config(self, analysis: AnalysisResult) -> ReportConfig:
        """Create default report configuration."""
        return ReportConfig(
            report_id=f"rpt_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            title=f"Analysis Report - {analysis.filename}",
            subtitle=f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}",
            include_charts=True,
            include_raw_data=False
        )
    
    def _create_styles(self):
        """Define and return custom styles for the report."""
        styles = getSampleStyleSheet()
        
        # Only add styles that don't exist
        if 'CustomTitle' not in styles:
            styles.add(ParagraphStyle(
                name='CustomTitle',
                parent=styles['Heading1'],
                fontSize=28,
                textColor=self.brand_color,
                spaceAfter=30,
                alignment=TA_CENTER,
                fontName='Helvetica-Bold'
            ))
        
        if 'CustomSubtitle' not in styles:
            styles.add(ParagraphStyle(
                name='CustomSubtitle',
                parent=styles['Normal'],
                fontSize=12,
                textColor=colors.grey,
                alignment=TA_CENTER,
                spaceAfter=20
            ))
        
        if 'SectionHeader' not in styles:
            styles.add(ParagraphStyle(
                name='SectionHeader',
                parent=styles['Heading2'],
                fontSize=18,
                textColor=self.brand_color,
                spaceBefore=20,
                spaceAfter=12,
                fontName='Helvetica-Bold'
            ))
        
        if 'InsightTitle' not in styles:
            styles.add(ParagraphStyle(
                name='InsightTitle',
                parent=styles['Heading3'],
                fontSize=14,
                textColor=colors.HexColor("#1f2937"),
                spaceBefore=10,
                spaceAfter=6,
                fontName='Helvetica-Bold'
            ))
        
        if 'BodyJustify' not in styles:
            styles.add(ParagraphStyle(
                name='BodyJustify',
                parent=styles['Normal'],
                fontSize=10,
                alignment=TA_JUSTIFY,
                spaceAfter=10,
                leading=14
            ))
        
        # Use existing BodyText or create new
        if 'BodyText' not in styles:
            styles.add(ParagraphStyle(
                name='BodyText',
                parent=styles['Normal'],
                fontSize=10,
                spaceAfter=6,
                leading=12
            ))
        
        return styles
    
    def _build_title_page(self, config: ReportConfig, styles) -> List:
        """Build report title page section."""
        elements = []
        
        elements.append(Spacer(1, 1.5 * inch))
        elements.append(Paragraph(config.title, styles['CustomTitle']))
        
        if config.subtitle:
            elements.append(Paragraph(config.subtitle, styles['CustomSubtitle']))
        
        elements.append(Spacer(1, 0.5 * inch))
        
        line_data = [['']]
        line_table = Table(line_data, colWidths=[6 * inch])
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, 0), 2, self.brand_color),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 1 * inch))
        
        meta_data = [
            ['Report ID:', config.report_id],
            ['Generated:', config.created_at.strftime('%Y-%m-%d %H:%M:%S')],
            ['Charts Included:', 'Yes' if config.include_charts else 'No'],
            ['Analysis Engine:', 'Groq LLaMA 3.3 70B'],
        ]
        
        meta_table = Table(meta_data, colWidths=[2 * inch, 4 * inch])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(meta_table)
        elements.append(PageBreak())
        
        return elements
    
    def _build_executive_summary(self, analysis, styles):
        """Build detailed executive summary."""
        elements = []
        
        elements.append(Paragraph("Executive Summary", styles['SectionHeader']))
        
        summary = analysis.data_summary
        
        metrics_data = [
            ['Metric', 'Value', 'Details'],
            ['Total Records', f"{summary.total_rows:,}", 'Data points analyzed'],
            ['Data Columns', str(summary.total_columns), 'Features/variables'],
            ['Insights Generated', str(len(analysis.insights)), 'AI-powered findings'],
            ['Charts Created', str(len(analysis.recommended_charts)), 'Visualizations'],
        ]
        
        metrics_table = Table(metrics_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.brand_color),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(metrics_table)
        elements.append(Spacer(1, 0.3*inch))
        
        elements.append(Paragraph("Analysis Methodology", styles['Heading3']))
        methodology = """
        This report was generated using advanced AI analysis powered by Groq's Llama 3.3 70B model. 
        The analysis process includes: (1) Data ingestion and validation, (2) Statistical profiling 
        of all variables, (3) Correlation analysis between numeric features, (4) Anomaly detection 
        using statistical methods, (5) Trend identification through time-series analysis where applicable, 
        and (6) Automated insight generation with confidence scoring.
        """
        elements.append(Paragraph(methodology, styles['BodyJustify']))
        elements.append(Spacer(1, 0.2*inch))
        
        if analysis.insights:
            elements.append(Paragraph("Key Findings Preview", styles['Heading3']))
            for i, insight in enumerate(analysis.insights[:3], 1):
                category_colors = {
                    'trend': colors.HexColor("#059669"),
                    'anomaly': colors.HexColor("#dc2626"), 
                    'correlation': colors.HexColor("#7c3aed"),
                    'recommendation': colors.HexColor("#d97706"),
                    'summary': colors.HexColor("#2563eb")
                }
                cat_color = category_colors.get(insight.category, colors.grey)
                
                elements.append(Paragraph(
                    f"{i}. <font color='{cat_color.hexval()}'><b>{insight.category.upper()}</b></font>: "
                    f"{insight.title} (Confidence: {insight.confidence:.0%})",
                    styles['BodyText']
                ))
        
        return elements
    
    def _build_data_overview(self, analysis, styles):
        """Build comprehensive data overview."""
        elements = []
        
        elements.append(Paragraph("Dataset Overview", styles['SectionHeader']))
        
        summary = analysis.data_summary
        
        desc = f"""
        This analysis covers a dataset containing <b>{summary.total_rows:,} records</b> across 
        <b>{summary.total_columns} variables</b>. The data has been profiled for quality, 
        completeness, and statistical distribution to ensure reliable insights.
        """
        elements.append(Paragraph(desc, styles['BodyJustify']))
        elements.append(Spacer(1, 0.2*inch))
        
        if summary.column_names:
            elements.append(Paragraph("Variable Details", styles['Heading3']))
            
            col_data = [['Variable Name', 'Data Type', 'Missing', 'Sample Value']]
            
            for col in summary.column_names[:15]:
                col_type = summary.column_types.get(col, 'unknown')
                missing = summary.missing_values.get(col, 0)
                
                sample = "N/A"
                if summary.sample_data and len(summary.sample_data) > 0:
                    sample = str(summary.sample_data[0].get(col, 'N/A'))[:20]
                
                col_data.append([
                    col.replace('_', ' ').title(),
                    col_type,
                    str(missing) if missing > 0 else "0",
                    sample
                ])
            
            if len(summary.column_names) > 15:
                col_data.append(['... and more', '', '', ''])
            
            col_table = Table(col_data, colWidths=[2.2*inch, 1.3*inch, 0.8*inch, 2.2*inch])
            col_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), self.brand_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
            ]))
            
            elements.append(col_table)
            elements.append(Spacer(1, 0.2*inch))
            
            total_missing = sum(summary.missing_values.values())
            if total_missing > 0:
                quality_text = f"""
                <b>Data Quality Note:</b> {total_missing:,} missing values detected across 
                {len([c for c, v in summary.missing_values.items() if v > 0])} variables. 
                Analysis has been adjusted to handle missing data appropriately.
                """
                elements.append(Paragraph(quality_text, styles['BodyJustify']))
        
        return elements
    
    def _build_chart_gallery(self, chart_paths: List[Path], styles) -> List:
        """Build chart gallery section with embedded images."""
        elements = []
        
        elements.append(Paragraph("Visual Analysis", styles['SectionHeader']))
        elements.append(Spacer(1, 0.2*inch))
        
        for i, chart_path in enumerate(chart_paths, 1):
            if not chart_path.exists():
                logger.warning(f"Chart not found: {chart_path}")
                continue
            
            try:
                chart_title = chart_path.stem.replace('_', ' ').replace('chart ', '').title()
                elements.append(Paragraph(f"Figure {i}: {chart_title}", styles['Heading3']))
                
                img = Image(str(chart_path), width=6*inch, height=3.5*inch)
                img.hAlign = 'CENTER'
                elements.append(img)
                elements.append(Spacer(1, 0.3*inch))
                
            except Exception as e:
                logger.error(f"Failed to embed chart {chart_path}: {e}")
                elements.append(Paragraph(f"<i>Error loading chart {i}</i>", styles['BodyText']))
        
        return elements
    
    def _build_insights_detail(self, analysis, styles):
        """Build comprehensive detailed insights section."""
        elements = []
        
        if not analysis.insights:
            return elements
        
        elements.append(PageBreak())
        elements.append(Paragraph("Detailed Analysis & Insights", styles['SectionHeader']))
        
        for i, insight in enumerate(analysis.insights, 1):
            category_colors = {
                'trend': (colors.HexColor("#059669"), colors.HexColor("#d1fae5")),
                'anomaly': (colors.HexColor("#dc2626"), colors.HexColor("#fee2e2")),
                'correlation': (colors.HexColor("#7c3aed"), colors.HexColor("#ede9fe")),
                'recommendation': (colors.HexColor("#d97706"), colors.HexColor("#fef3c7")),
                'summary': (colors.HexColor("#2563eb"), colors.HexColor("#dbeafe"))
            }
            
            text_color, bg_color = category_colors.get(insight.category, (colors.grey, colors.lightgrey))
            
            badge_data = [[f"  {insight.category.upper()}  "]]
            badge_table = Table(badge_data, colWidths=[1.2*inch])
            badge_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), bg_color),
                ('TEXTCOLOR', (0, 0), (-1, -1), text_color),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ]))
            
            elements.append(badge_table)
            elements.append(Spacer(1, 0.1*inch))
            
            elements.append(Paragraph(f"{i}. {insight.title}", styles['InsightTitle']))
            
            elements.append(Paragraph(
                f"<b>Confidence Score:</b> {insight.confidence:.0%} | "
                f"<b>Category:</b> {insight.category.title()}",
                styles['BodyText']
            ))
            elements.append(Spacer(1, 0.1*inch))
            
            elements.append(Paragraph("<b>Detailed Analysis:</b>", styles['BodyText']))
            
            description = insight.description
            if len(description) < 200:
                description += " This finding was identified through comprehensive statistical analysis of the dataset, examining relationships between variables and identifying significant patterns that impact business outcomes."
            
            elements.append(Paragraph(description, styles['BodyJustify']))
            elements.append(Spacer(1, 0.1*inch))
            
            elements.append(Paragraph("<b>Business Implications:</b>", styles['BodyText']))
            
            implications = {
                'trend': "This trend indicates a directional shift in business metrics that should be monitored and potentially leveraged for strategic planning.",
                'anomaly': "These anomalous data points require investigation to determine root causes and prevent potential operational issues.",
                'correlation': "This correlation suggests a relationship that can be exploited for predictive modeling or optimization strategies.",
                'recommendation': "Implementing this recommendation is projected to improve operational efficiency and business outcomes.",
                'summary': "This summary provides an overview of key dataset characteristics essential for understanding the business context."
            }
            
            impl_text = implications.get(insight.category, "Further analysis recommended.")
            elements.append(Paragraph(impl_text, styles['BodyJustify']))
            
            elements.append(Paragraph("<b>Recommended Actions:</b>", styles['BodyText']))
            elements.append(Paragraph(
                "• Monitor this metric in future reports<br/>"
                "• Share findings with relevant stakeholders<br/>"
                "• Consider operational adjustments based on this insight",
                styles['BodyText']
            ))
            
            elements.append(Spacer(1, 0.3*inch))
        
        return elements
    
    def _build_footer(self, styles) -> List:
        """Build report footer."""
        elements = []
        
        elements.append(Spacer(1, 0.5*inch))
        elements.append(Paragraph(
            "<i>Generated by Intelligence Hub - Autonomous Business Analytics</i>",
            styles['CustomSubtitle']
        ))
        
        return elements


def export_pdf(analysis, chart_paths, config=None):
    """Quick access function."""
    exporter = PDFExporter()
    return exporter.export(analysis, chart_paths, config)


if __name__ == "__main__":
    print("✅ PDFExporter module loaded")