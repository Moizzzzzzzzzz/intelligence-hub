import sys
import os

if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from pathlib import Path
from typing import Optional, List
from datetime import datetime
import uuid

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.config import settings
from app.models.schemas import (
    UploadResponse, AnalysisResponse, ErrorResponse, 
    ReportConfig, AnalysisResult
)
from app.agents.analyst_agent import AnalystAgent, AnalystAgentError
from app.agents.report_agent import ReportAgent, ReportAgentError
from app.tools.data_loader import DataLoader, DataLoaderError
from app.database import get_db

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    description="Autonomous Business Analytics Agent with Persistence",
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/reports", StaticFiles(directory=settings.REPORTS_DIR), name="reports")


@app.get("/health")
async def health_check():
    """System health and configuration status."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.VERSION,
        "groq_model": settings.GROQ_MODEL,
        "database": str(get_db().db_path.exists()),
        "timestamp": datetime.utcnow().isoformat()
    }


@app.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload a data file for analysis."""
    request_id = str(uuid.uuid4())[:8]
    
    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}"
        )
    
    contents = await file.read()
    max_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    
    if len(contents) > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large: {len(contents) / (1024*1024):.1f}MB"
        )
    
    safe_filename = f"{request_id}_{file.filename}"
    file_path = settings.UPLOAD_DIR / safe_filename
    
    try:
        with open(file_path, "wb") as f:
            f.write(contents)
        
        logger.info(f"Upload success: {safe_filename}")
        
        return UploadResponse(
            request_id=request_id,
            filename=file.filename,
            message=f"File uploaded: {len(contents) / 1024:.1f} KB",
            next_step=f"POST /analyze?file_path={safe_filename}"
        )
        
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"File save failed: {str(e)}")


@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_file(file_path: str, background_tasks: BackgroundTasks):
    """Run AI analysis on uploaded file and save to database."""
    full_path = settings.UPLOAD_DIR / file_path
    
    if not full_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
    
    try:
        logger.info(f"Starting analysis: {file_path}")
        
        agent = AnalystAgent()
        result = agent.analyze(full_path)
        
        # Save to database in background
        db = get_db()
        background_tasks.add_task(db.save_analysis, result)
        
        return AnalysisResponse(
            success=True,
            request_id=result.request_id,
            analysis=result,
            charts_generated=len(result.recommended_charts),
            report_url=None
        )
        
    except DataLoaderError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except AnalystAgentError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.post("/report")
async def generate_report(file: UploadFile = File(...), title: Optional[str] = None):
    """Complete pipeline: Upload → Analyze → Charts → PDF."""
    request_id = str(uuid.uuid4())[:8]
    
    ext = Path(file.filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported type: {ext}")
    
    safe_filename = f"{request_id}_{file.filename}"
    file_path = settings.UPLOAD_DIR / safe_filename
    
    try:
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        
        logger.info(f"Report pipeline started: {safe_filename}")
        
        # Analyze
        analyst = AnalystAgent()
        analysis = analyst.analyze(file_path)
        
        # Save to database
        db = get_db()
        db.save_analysis(analysis)
        
        # Generate report
        report_agent = ReportAgent()
        config = ReportConfig(
            report_id=f"RPT-{request_id}",
            title=title or f"Report: {file.filename}",
            subtitle=f"Generated {datetime.now().strftime('%B %d, %Y')}"
        ) if title else None
        
        report_result = report_agent.generate(analysis, config)
        
        # Cleanup
        file_path.unlink(missing_ok=True)
        
        return FileResponse(
            path=report_result["report_path"],
            filename=report_result["filename"],
            media_type="application/pdf"
        )
        
    except Exception as e:
        if file_path.exists():
            file_path.unlink()
        logger.error(f"Report pipeline failed: {e}")
        raise HTTPException(status_code=500, detail=f"Report failed: {str(e)}")


# === NEW: History Endpoints ===

@app.get("/history/analyses")
async def get_analysis_history(limit: int = 50):
    """Get history of all analyses from database."""
    db = get_db()
    analyses = db.list_analyses(limit)
    return {
        "count": len(analyses),
        "analyses": analyses
    }


@app.get("/history/analyses/{analysis_id}")
async def get_analysis_detail(analysis_id: str):
    """Get specific analysis details."""
    db = get_db()
    analysis = db.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@app.get("/system/stats")
async def get_system_stats():
    """Get system statistics."""
    db = get_db()
    
    analyses = db.list_analyses(10000)
    
    return {
        "total_analyses": len(analyses),
        "upload_directory": str(settings.UPLOAD_DIR),
        "reports_directory": str(settings.REPORTS_DIR),
        "database_path": str(db.db_path),
        "database_size_kb": db.db_path.stat().st_size / 1024 if db.db_path.exists() else 0
    }


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Global error: {exc}")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error_code="INTERNAL_ERROR",
            message="An unexpected error occurred",
            details=str(exc)
        ).dict()
    )


@app.on_event("startup")
async def startup_event():
    logger.info(f"🚀 {settings.APP_NAME} v{settings.VERSION} started")
    logger.info(f"   Database: {get_db().db_path}")


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )
    