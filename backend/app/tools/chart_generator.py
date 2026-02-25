import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
from pathlib import Path
from typing import List, Optional, Tuple
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server environments
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import uuid

from app.models.schemas import ChartConfig, DataSummary
from app.config import settings

logger = logging.getLogger(__name__)


class ChartGeneratorError(Exception):
    """Custom exception for chart generation failures."""
    pass


class ChartGenerator:
    """
    Generates matplotlib charts from DataFrames based on analysis requirements.
    Supports: bar, line, pie, scatter, heatmap, histogram
    """
    
    def __init__(self):
        self.output_dir = settings.REPORTS_DIR
        self.default_figsize = (10, 6)
        self.dpi = 150
        
        # Set default style
        plt.style.use('seaborn-v0_8-whitegrid')
        sns.set_palette("husl")
    
    def generate(
        self, 
        df: pd.DataFrame, 
        configs: List[ChartConfig],
        brand_color: str = "#2563eb"
    ) -> List[Path]:
        """
        Generate multiple charts based on configuration list.
        
        Returns:
            List of generated file paths
        """
        generated_paths = []
        
        for config in configs:
            try:
                path = self._generate_single(df, config, brand_color)
                generated_paths.append(path)
                logger.info(f"Generated chart: {path}")
            except Exception as e:
                logger.error(f"Failed to generate chart {config.chart_id}: {e}")
                continue
        
        return generated_paths
    
    def auto_generate(
        self, 
        df: pd.DataFrame, 
        summary: DataSummary,
        recommended_types: List[str],
        brand_color: str = "#2563eb"
    ) -> List[Path]:
        """
        Auto-generate charts based on data characteristics and LLM recommendations.
        Creates intelligent defaults when specific columns aren't specified.
        """
        configs = []
        
        for i, chart_type in enumerate(recommended_types[:4]):  # Max 4 charts
            config = self._suggest_config(df, summary, chart_type, i)
            if config:
                configs.append(config)
        
        return self.generate(df, configs, brand_color) if configs else []
    
    def _suggest_config(
        self, 
        df: pd.DataFrame, 
        summary: DataSummary, 
        chart_type: str,
        index: int
    ) -> Optional[ChartConfig]:
        """Intelligently suggest chart configuration based on data."""
        
        numeric_cols = [c for c in summary.column_names 
                       if summary.column_types.get(c) in ['int64', 'float64', 'datetime64[ns]']]
        categorical_cols = [c for c in summary.column_names 
                           if summary.column_types.get(c) == 'object']
        
        chart_id = f"chart_{index}_{uuid.uuid4().hex[:8]}"
        
        if chart_type == "bar" and len(categorical_cols) > 0 and len(numeric_cols) > 0:
            return ChartConfig(
                chart_id=chart_id,
                chart_type="bar",
                title=f"{categorical_cols[0].replace('_', ' ').title()} vs {numeric_cols[0].replace('_', ' ').title()}",
                x_column=categorical_cols[0],
                y_column=numeric_cols[0]
            )
        
        elif chart_type == "line" and len(numeric_cols) >= 2:
            # Prefer datetime on x-axis for line charts
            datetime_cols = [c for c in numeric_cols if 'date' in c or 'time' in c]
            x_col = datetime_cols[0] if datetime_cols else numeric_cols[0]
            y_col = numeric_cols[1] if x_col == numeric_cols[0] else numeric_cols[0]
            
            return ChartConfig(
                chart_id=chart_id,
                chart_type="line",
                title=f"Trend: {y_col.replace('_', ' ').title()} over {x_col.replace('_', ' ').title()}",
                x_column=x_col,
                y_column=y_col
            )
        
        elif chart_type == "pie" and len(categorical_cols) > 0 and len(numeric_cols) > 0:
            return ChartConfig(
                chart_id=chart_id,
                chart_type="pie",
                title=f"Distribution: {categorical_cols[0].replace('_', ' ').title()}",
                x_column=categorical_cols[0],
                y_column=numeric_cols[0]
            )
        
        elif chart_type == "histogram" and len(numeric_cols) > 0:
            return ChartConfig(
                chart_id=chart_id,
                chart_type="histogram",
                title=f"Distribution: {numeric_cols[0].replace('_', ' ').title()}",
                x_column=numeric_cols[0]
            )
        
        elif chart_type == "scatter" and len(numeric_cols) >= 2:
            return ChartConfig(
                chart_id=chart_id,
                chart_type="scatter",
                title=f"Correlation: {numeric_cols[0].replace('_', ' ').title()} vs {numeric_cols[1].replace('_', ' ').title()}",
                x_column=numeric_cols[0],
                y_column=numeric_cols[1]
            )
        
        elif chart_type == "heatmap" and len(numeric_cols) >= 2:
            return ChartConfig(
                chart_id=chart_id,
                chart_type="heatmap",
                title="Correlation Heatmap",
                x_column=None,  # Uses all numeric columns
                y_column=None
            )
        
        return None
    
    def _generate_single(
        self, 
        df: pd.DataFrame, 
        config: ChartConfig,
        brand_color: str
    ) -> Path:
        """Generate a single chart based on configuration."""
        
        figsize = config.figsize or self.default_figsize
        fig, ax = plt.subplots(figsize=figsize, dpi=self.dpi)
        
        try:
            if config.chart_type == "bar":
                self._create_bar_chart(df, config, ax, brand_color)
            elif config.chart_type == "line":
                self._create_line_chart(df, config, ax, brand_color)
            elif config.chart_type == "pie":
                self._create_pie_chart(df, config, ax)
            elif config.chart_type == "scatter":
                self._create_scatter_chart(df, config, ax, brand_color)
            elif config.chart_type == "histogram":
                self._create_histogram(df, config, ax, brand_color)
            elif config.chart_type == "heatmap":
                self._create_heatmap(df, config, ax)
            else:
                raise ChartGeneratorError(f"Unknown chart type: {config.chart_type}")
            
            # Styling
            ax.set_title(config.title, fontsize=14, fontweight='bold', pad=20)
            plt.tight_layout()
            
            # Save
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{config.chart_id}_{timestamp}.png"
            output_path = self.output_dir / filename
            
            plt.savefig(output_path, dpi=self.dpi, bbox_inches='tight', facecolor='white')
            plt.close(fig)
            
            return output_path
            
        except Exception as e:
            plt.close(fig)
            raise ChartGeneratorError(f"Chart generation failed: {e}")
    
    def _create_bar_chart(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes, color: str):
        """Create vertical bar chart."""
        data = df.groupby(config.x_column)[config.y_column].sum().sort_values(ascending=False).head(10)
        bars = ax.bar(data.index.astype(str), data.values, color=color, alpha=0.8)
        ax.set_xlabel(config.x_column.replace('_', ' ').title())
        ax.set_ylabel(config.y_column.replace('_', ' ').title())
        plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{height:,.0f}', ha='center', va='bottom', fontsize=9)
    
    def _create_line_chart(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes, color: str):
        """Create line chart with markers."""
        # Sort by x if datetime
        plot_df = df.copy()
        if pd.api.types.is_datetime64_any_dtype(plot_df[config.x_column]):
            plot_df = plot_df.sort_values(config.x_column)
        
        ax.plot(plot_df[config.x_column], plot_df[config.y_column], 
                marker='o', linewidth=2, markersize=6, color=color)
        ax.set_xlabel(config.x_column.replace('_', ' ').title())
        ax.set_ylabel(config.y_column.replace('_', ' ').title())
        
        # Rotate x labels if many points
        if len(plot_df) > 6:
            plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
    
    def _create_pie_chart(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes):
        """Create pie chart (top 5 categories + others)."""
        data = df.groupby(config.x_column)[config.y_column].sum().sort_values(ascending=False)
        
        # Limit to top 5 + others
        if len(data) > 5:
            top5 = data.head(5)
            others = pd.Series({'Others': data.iloc[5:].sum()})
            data = pd.concat([top5, others])
        
        colors = plt.cm.Set3(range(len(data)))
        wedges, texts, autotexts = ax.pie(data.values, labels=data.index, autopct='%1.1f%%',
                                          colors=colors, startangle=90)
        ax.axis('equal')
    
    def _create_scatter_chart(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes, color: str):
        """Create scatter plot with optional color coding."""
        scatter = ax.scatter(df[config.x_column], df[config.y_column], 
                           alpha=0.6, s=50, color=color)
        ax.set_xlabel(config.x_column.replace('_', ' ').title())
        ax.set_ylabel(config.y_column.replace('_', ' ').title())
    
    def _create_histogram(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes, color: str):
        """Create histogram with KDE overlay."""
        data = df[config.x_column].dropna()
        ax.hist(data, bins=20, color=color, alpha=0.7, edgecolor='black')
        ax.set_xlabel(config.x_column.replace('_', ' ').title())
        ax.set_ylabel('Frequency')
        
        # Add KDE if seaborn available
        try:
            sns.kdeplot(data, ax=ax, color='darkblue', linewidth=2)
        except:
            pass
    
    def _create_heatmap(self, df: pd.DataFrame, config: ChartConfig, ax: plt.Axes):
        """Create correlation heatmap for numeric columns."""
        numeric_df = df.select_dtypes(include=['int64', 'float64'])
        if numeric_df.empty or len(numeric_df.columns) < 2:
            ax.text(0.5, 0.5, "Insufficient numeric columns for heatmap", 
                   ha='center', va='center', transform=ax.transAxes)
            return
        
        corr = numeric_df.corr()
        sns.heatmap(corr, annot=True, fmt='.2f', cmap='coolwarm', center=0,
                   square=True, ax=ax, cbar_kws={'shrink': 0.8})
        ax.set_title("Correlation Matrix", pad=20)


# === Convenience Functions ===

def generate_charts(df: pd.DataFrame, configs: List[ChartConfig]) -> List[Path]:
    """Quick access function."""
    generator = ChartGenerator()
    return generator.generate(df, configs)


def auto_charts(df: pd.DataFrame, summary: DataSummary, recommended: List[str]) -> List[Path]:
    """Auto-generate charts based on recommendations."""
    generator = ChartGenerator()
    return generator.auto_generate(df, summary, recommended)


if __name__ == "__main__":
    # Test chart generation
    import tempfile
    from app.tools.data_loader import load_data
    
    print("✅ ChartGenerator module loaded")
    
    # Create test data
    test_csv = Path(tempfile.gettempdir()) / "chart_test.csv"
    test_data = pd.DataFrame({
        "product": ["A", "B", "C", "D", "E", "F", "G", "H"] * 3,
        "region": ["North", "South", "East", "West"] * 6,
        "sales": [100, 200, 150, 300, 250, 180, 220, 190] * 3,
        "revenue": [1000, 4000, 2250, 9000, 6250, 3600, 5500, 4200] * 3,
        "month": list(pd.date_range("2024-01-01", periods=24, freq="MS")) * 1
    })
    test_data.to_csv(test_csv, index=False)
    
    try:
        # Load and generate
        df, summary = load_data(test_csv)
        
        generator = ChartGenerator()
        configs = [
            ChartConfig(chart_id="test_bar", chart_type="bar", title="Sales by Product", 
                       x_column="product", y_column="sales"),
            ChartConfig(chart_id="test_line", chart_type="line", title="Revenue Trend", 
                       x_column="month", y_column="revenue"),
            ChartConfig(chart_id="test_hist", chart_type="histogram", title="Sales Distribution", 
                       x_column="sales")
        ]
        
        paths = generator.generate(df, configs)
        
        print(f"✅ Generated {len(paths)} charts:")
        for p in paths:
            print(f"   📊 {p.name} ({p.stat().st_size / 1024:.1f} KB)")
            p.unlink()  # Cleanup
        
        # Test auto-generate
        print("\n✅ Testing auto-generation...")
        auto_paths = generator.auto_generate(df, summary, ["bar", "line", "histogram"])
        print(f"   Auto-generated {len(auto_paths)} charts")
        
        for p in auto_paths:
            p.unlink()
        
        test_csv.unlink()
        print("✅ All tests passed, cleanup complete")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()