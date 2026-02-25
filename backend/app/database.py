import sys
import os

if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

from app.config import settings

logger = logging.getLogger(__name__)


class Database:
    """SQLite database for persistence."""
    
    def __init__(self):
        self.db_path = settings.BASE_DIR / "intelligence_hub.db"
        self._init_db()
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    def _init_db(self):
        """Initialize database tables."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    request_id TEXT UNIQUE,
                    filename TEXT,
                    timestamp TEXT,
                    data_summary TEXT,
                    insights TEXT,
                    recommended_charts TEXT,
                    created_at TEXT
                )
            """)
            
            logger.info("Database initialized")
    
    def save_analysis(self, analysis) -> str:
        """Save analysis result."""
        analysis_id = f"ana_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO analyses 
                (id, request_id, filename, timestamp, data_summary, insights, recommended_charts, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                analysis_id,
                analysis.request_id,
                analysis.filename,
                analysis.timestamp.isoformat(),
                json.dumps(analysis.data_summary.dict(), default=str),
                json.dumps([i.dict() for i in analysis.insights]),
                json.dumps(analysis.recommended_charts),
                datetime.utcnow().isoformat()
            ))
        
        return analysis_id
    
    # === MISSING METHODS - NOW ADDED ===
    
    def list_analyses(self, limit: int = 50) -> List[Dict]:
        """List recent analyses."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?",
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def get_analysis(self, analysis_id: str) -> Optional[Dict]:
        """Retrieve analysis by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,))
            row = cursor.fetchone()
            return dict(row) if row else None


# Singleton
_db_instance = None

def get_db():
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance


if __name__ == "__main__":
    print("✅ Database module loaded")
    db = get_db()
    print(f"   Database path: {db.db_path}")
    
    # Test the new methods
    print(f"   List test: {len(db.list_analyses())} analyses")
    print("✅ Database test passed")