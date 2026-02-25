import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import io
import json
import logging
from pathlib import Path
from typing import Union, Tuple, Optional
import pandas as pd
from PyPDF2 import PdfReader

from app.models.schemas import DataSummary, UploadRequest
from app.config import settings

logger = logging.getLogger(__name__)


class DataLoaderError(Exception):
    """Custom exception for data loading failures."""
    pass


class DataLoader:
    """
    Handles ingestion of PDF, CSV, Excel, and JSON files.
    Converts all inputs to Pandas DataFrames with metadata extraction.
    """
    
    def __init__(self):
        self.max_file_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024  # Convert to bytes
        self.allowed_extensions = settings.ALLOWED_EXTENSIONS
    
    def load(self, file_path: Union[str, Path], upload_meta: Optional[UploadRequest] = None) -> Tuple[pd.DataFrame, DataSummary]:
        """
        Main entry point: detects file type and routes to appropriate loader.
        
        Returns:
            Tuple of (DataFrame, DataSummary)
        """
        path = Path(file_path)
        
        if not path.exists():
            raise DataLoaderError(f"File not found: {path}")
        
        # Validate extension
        ext = path.suffix.lower()
        if ext not in self.allowed_extensions:
            raise DataLoaderError(f"Unsupported extension: {ext}. Allowed: {self.allowed_extensions}")
        
        # Check file size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            raise DataLoaderError(
                f"File too large: {file_size / (1024*1024):.1f}MB. "
                f"Max allowed: {settings.MAX_FILE_SIZE_MB}MB"
            )
        
        # Route to specific loader
        if ext == ".csv":
            return self._load_csv(path)
        elif ext == ".pdf":
            return self._load_pdf(path)
        elif ext == ".xlsx":
            return self._load_excel(path)
        elif ext == ".json":
            return self._load_json(path)
        else:
            raise DataLoaderError(f"No loader implemented for: {ext}")
    
    def _load_csv(self, path: Path) -> Tuple[pd.DataFrame, DataSummary]:
        """Load CSV with encoding detection and type inference."""
        logger.info(f"Loading CSV: {path}")
        
        # Try common encodings
        encodings = ["utf-8", "latin-1", "iso-8859-1", "cp1252"]
        df = None
        
        for encoding in encodings:
            try:
                df = pd.read_csv(path, encoding=encoding)
                logger.info(f"Successfully loaded with encoding: {encoding}")
                break
            except UnicodeDecodeError:
                continue
        
        if df is None:
            raise DataLoaderError("Could not decode CSV file. Try UTF-8 encoding.")
        
        # Clean column names
        df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
        
        # Infer types
        df = self._infer_types(df)
        
        summary = self._create_summary(df, path.name)
        return df, summary
    
    def _load_pdf(self, path: Path) -> Tuple[pd.DataFrame, DataSummary]:
        """Extract text from PDF. Attempts table detection."""
        logger.info(f"Loading PDF: {path}")
        
        try:
            reader = PdfReader(str(path))
            text_content = []
            
            for page_num, page in enumerate(reader.pages, 1):
                text = page.extract_text()
                if text:
                    text_content.append(f"--- Page {page_num} ---\n{text}")
            
            full_text = "\n\n".join(text_content)
            
            if not full_text.strip():
                raise DataLoaderError("PDF contains no extractable text (possibly scanned image)")
            
            # Create a simple DataFrame with the text content
            df = pd.DataFrame({
                "page": range(1, len(text_content) + 1),
                "content": [t.split("\n", 1)[1] if "\n" in t else t for t in text_content],
                "source_file": path.name
            })
            
            summary = self._create_summary(df, path.name, is_text=True, text_preview=full_text[:1000])
            return df, summary
            
        except Exception as e:
            raise DataLoaderError(f"PDF extraction failed: {str(e)}")
    
    def _load_excel(self, path: Path) -> Tuple[pd.DataFrame, DataSummary]:
        """Load Excel file (first sheet by default)."""
        logger.info(f"Loading Excel: {path}")
        
        try:
            # Read first sheet
            df = pd.read_excel(path, sheet_name=0)
            
            # Clean column names
            df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
            
            # Infer types
            df = self._infer_types(df)
            
            summary = self._create_summary(df, path.name)
            return df, summary
            
        except Exception as e:
            raise DataLoaderError(f"Excel loading failed: {str(e)}")
    
    def _load_json(self, path: Path) -> Tuple[pd.DataFrame, DataSummary]:
        """Load JSON file (array of objects or line-delimited)."""
        logger.info(f"Loading JSON: {path}")
        
        try:
            # Try standard JSON array
            with open(path, 'r', encoding='utf-8') as f:
                first_char = f.read(1)
                f.seek(0)
                
                if first_char == '[':
                    df = pd.read_json(f)
                else:
                    # Line-delimited JSON
                    df = pd.read_json(f, lines=True)
            
            # Clean column names
            df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
            
            summary = self._create_summary(df, path.name)
            return df, summary
            
        except Exception as e:
            raise DataLoaderError(f"JSON loading failed: {str(e)}")
    
    def _infer_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """Smart type inference for DataFrame columns."""
        for col in df.columns:
            # Try numeric conversion
            if df[col].dtype == "object":
                # Try datetime
                try:
                    df[col] = pd.to_datetime(df[col], infer_datetime_format=True)
                    continue
                except (ValueError, TypeError):
                    pass
                
                # Try numeric
                try:
                    df[col] = pd.to_numeric(df[col].str.replace("$", "").str.replace(",", "").str.replace("%", ""))
                    continue
                except (ValueError, AttributeError):
                    pass
        
        return df
    
    def _create_summary(
        self, 
        df: pd.DataFrame, 
        filename: str, 
        is_text: bool = False,
        text_preview: Optional[str] = None
    ) -> DataSummary:
        """Generate DataSummary from DataFrame."""
        
        if is_text:
            return DataSummary(
                total_rows=len(df),
                total_columns=len(df.columns),
                column_names=list(df.columns),
                column_types={col: str(df[col].dtype) for col in df.columns},
                missing_values={},
                sample_data=df.head(3).to_dict("records") if not df.empty else []
            )
        
        # Standard DataFrame summary
        missing = df.isnull().sum().to_dict()
        missing = {k: int(v) for k, v in missing.items() if v > 0}  # Only include columns with missing values
        
        return DataSummary(
            total_rows=len(df),
            total_columns=len(df.columns),
            column_names=list(df.columns),
            column_types={col: str(df[col].dtype) for col in df.columns},
            missing_values=missing,
            sample_data=df.head(5).to_dict("records") if not df.empty else []
        )
    
    def validate_dataframe(self, df: pd.DataFrame, min_rows: int = 1, min_cols: int = 1) -> bool:
        """Validate that DataFrame meets minimum requirements for analysis."""
        if df is None or df.empty:
            raise DataLoaderError("DataFrame is empty")
        
        if len(df) < min_rows:
            raise DataLoaderError(f"Insufficient rows: {len(df)} (min: {min_rows})")
        
        if len(df.columns) < min_cols:
            raise DataLoaderError(f"Insufficient columns: {len(df.columns)} (min: {min_cols})")
        
        return True


# === Convenience Functions ===

def load_data(file_path: Union[str, Path]) -> Tuple[pd.DataFrame, DataSummary]:
    """
    Quick access function - no need to instantiate DataLoader.
    
    Usage:
        df, summary = load_data("data.csv")
    """
    loader = DataLoader()
    return loader.load(file_path)


if __name__ == "__main__":
    # Test with sample data creation
    import tempfile
    
    print("✅ DataLoader module loaded")
    
    # Create test CSV
    test_csv = Path(tempfile.gettempdir()) / "test_data.csv"
    test_data = pd.DataFrame({
        "product": ["A", "B", "C", "D", "E"],
        "sales": [100, 200, 150, 300, 250],
        "revenue": [1000, 4000, 2250, 9000, 6250],
        "date": pd.date_range("2024-01-01", periods=5)
    })
    test_data.to_csv(test_csv, index=False)
    
    # Test loading
    try:
        df, summary = load_data(test_csv)
        print(f"✅ CSV loaded: {summary.total_rows} rows, {summary.total_columns} cols")
        print(f"   Columns: {summary.column_names}")
        print(f"   Types: {summary.column_types}")
        
        # Cleanup
        test_csv.unlink()
        print("✅ Test cleanup complete")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")