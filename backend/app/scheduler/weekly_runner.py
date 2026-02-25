import sys
import os

# Add project root to Python path when running file directly
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
from pathlib import Path
from typing import Dict, List, Optional, Callable
from datetime import datetime
from dataclasses import dataclass, asdict
import json

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from app.config import settings
from app.agents.analyst_agent import AnalystAgent
from app.agents.report_agent import ReportAgent
from app.models.schemas import ReportConfig

logger = logging.getLogger(__name__)


@dataclass
class ScheduledJob:
    """Definition of a scheduled analysis job."""
    job_id: str
    name: str
    file_path: str  # Path to data file to analyze
    schedule_day: str  # mon, tue, wed, thu, fri, sat, sun
    schedule_time: str  # HH:MM format
    report_title: Optional[str] = None
    email_recipients: List[str] = None
    enabled: bool = True
    last_run: Optional[datetime] = None
    last_status: Optional[str] = None
    
    def to_dict(self):
        return asdict(self)


class SchedulerManager:
    """
    Manages scheduled weekly report generation using APScheduler.
    Background execution - non-blocking for main application.
    """
    
    def __init__(self):
        self.scheduler = BackgroundScheduler(timezone=settings.SCHEDULER_TIMEZONE)
        self.jobs: Dict[str, ScheduledJob] = {}
        self.analyst = AnalystAgent()
        self.reporter = ReportAgent()
        
        # Add listeners for job events
        self.scheduler.add_listener(
            self._on_job_executed, 
            EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
        )
    
    def _on_job_executed(self, event):
        """Handle job completion events."""
        job_id = event.job_id
        if event.exception:
            logger.error(f"Job {job_id} failed: {event.exception}")
            if job_id in self.jobs:
                self.jobs[job_id].last_status = f"failed: {str(event.exception)}"
        else:
            logger.info(f"Job {job_id} completed successfully")
            if job_id in self.jobs:
                self.jobs[job_id].last_status = "success"
                self.jobs[job_id].last_run = datetime.now()
    
    def add_job(self, job: ScheduledJob) -> bool:
        """
        Add a new scheduled analysis job.
        
        Args:
            job: ScheduledJob configuration
        
        Returns:
            True if added successfully
        """
        if not job.enabled:
            logger.info(f"Job {job.job_id} is disabled, skipping")
            self.jobs[job.job_id] = job
            return True
        
        try:
            # Parse day and time
            day_map = {
                'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3,
                'fri': 4, 'sat': 5, 'sun': 6
            }
            day_of_week = day_map.get(job.schedule_day.lower(), 0)
            
            hour, minute = map(int, job.schedule_time.split(':'))
            
            # Define the job function
            def job_func():
                self._run_analysis_job(job)
            
            # Add to scheduler
            trigger = CronTrigger(
                day_of_week=day_of_week,
                hour=hour,
                minute=minute
            )
            
            self.scheduler.add_job(
                func=job_func,
                trigger=trigger,
                id=job.job_id,
                name=job.name,
                replace_existing=True
            )
            
            self.jobs[job.job_id] = job
            
            logger.info(
                f"Scheduled job '{job.name}' ({job.job_id}): "
                f"{job.schedule_day}s at {job.schedule_time}"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to add job {job.job_id}: {e}")
            return False
    
    def _run_analysis_job(self, job: ScheduledJob):
        """Execute the full analysis pipeline for a scheduled job."""
        logger.info(f"Executing scheduled job: {job.name}")
        
        file_path = Path(job.file_path)
        
        # Check if file exists (could be updated weekly)
        if not file_path.exists():
            # Try uploads directory
            file_path = settings.UPLOAD_DIR / job.file_path
        
        if not file_path.exists():
            raise FileNotFoundError(f"Data file not found: {job.file_path}")
        
        # Run analysis
        analysis = self.analyst.analyze(file_path)
        
        # Generate report
        config = ReportConfig(
            report_id=f"SCHED-{job.job_id}-{datetime.now().strftime('%Y%m%d')}",
            title=job.report_title or f"Scheduled Report: {job.name}",
            subtitle=f"Auto-generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}"
        )
        
        result = self.reporter.generate(analysis, config)
        
        logger.info(
            f"Scheduled report generated: {result['filename']} "
            f"({result['file_size_kb']:.1f} KB)"
        )
        
        # TODO: Email delivery would go here
        if job.email_recipients:
            logger.info(f"Would email to: {', '.join(job.email_recipients)}")
        
        return result
    
    def remove_job(self, job_id: str) -> bool:
        """Remove a scheduled job."""
        try:
            self.scheduler.remove_job(job_id)
            if job_id in self.jobs:
                del self.jobs[job_id]
            logger.info(f"Removed job: {job_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove job {job_id}: {e}")
            return False
    
    def start(self):
        """Start the scheduler background thread."""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Scheduler started")
        else:
            logger.info("Scheduler already running")
    
    def shutdown(self):
        """Gracefully shutdown scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler shutdown")
    
    def get_jobs(self) -> List[Dict]:
        """Get list of all scheduled jobs."""
        return [job.to_dict() for job in self.jobs.values()]
    
    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Get status of specific job."""
        if job_id not in self.jobs:
            return None
        
        job = self.jobs[job_id]
        scheduler_job = self.scheduler.get_job(job_id)
        
        return {
            **job.to_dict(),
            "next_run": str(scheduler_job.next_run_time) if scheduler_job else None,
            "scheduler_state": "active" if scheduler_job else "inactive"
        }


# === Convenience Functions ===

def create_scheduler() -> SchedulerManager:
    """Factory function to create and start scheduler."""
    manager = SchedulerManager()
    manager.start()
    return manager


# === Test/Demo ===

if __name__ == "__main__":
    import tempfile
    import pandas as pd
    import time
    
    print("✅ SchedulerManager module loaded")
    print(f"   Timezone: {settings.SCHEDULER_TIMEZONE}")
    
    # Create test data file
    test_csv = Path(tempfile.gettempdir()) / "weekly_sales.csv"
    test_data = pd.DataFrame({
        "product": ["A", "B", "C", "D"] * 25,
        "sales": [100, 200, 150, 300] * 25,
        "revenue": [1000, 4000, 2250, 9000] * 25,
        "date": pd.date_range("2024-01-01", periods=100, freq="D")
    })
    test_data.to_csv(test_csv, index=False)
    
    try:
        # Create scheduler
        scheduler = create_scheduler()
        
        # Add a test job (runs every minute for demo)
        test_job = ScheduledJob(
            job_id="demo-weekly-sales",
            name="Weekly Sales Analysis",
            file_path=str(test_csv),
            schedule_day="mon",  # Monday
            schedule_time="09:00",
            report_title="Weekly Sales Performance Report",
            email_recipients=["admin@company.com"]
        )
        
        # For demo: override to run in 10 seconds
        print("\n🔄 Adding test job (runs in 10 seconds for demo)...")
        
        # Manually trigger for testing instead of waiting
        scheduler.add_job(test_job)
        
        print(f"   Job ID: {test_job.job_id}")
        print(f"   File: {test_csv}")
        print(f"   Scheduled: {test_job.schedule_day}s at {test_job.schedule_time}")
        
        # Show jobs
        print(f"\n📋 Scheduled Jobs: {len(scheduler.get_jobs())}")
        for job in scheduler.get_jobs():
            print(f"   - {job['name']} ({job['job_id']})")
        
        # Manually run once for testing
        print("\n🚀 Manually triggering job execution...")
        try:
            result = scheduler._run_analysis_job(test_job)
            print(f"✅ Job executed successfully!")
            print(f"   Report: {result['filename']}")
            print(f"   Size: {result['file_size_kb']:.1f} KB")
            print(f"   Path: {result['report_path']}")
            
            # Cleanup generated files
            for chart in result['chart_paths']:
                if chart.exists():
                    chart.unlink()
            if result['report_path'].exists():
                result['report_path'].unlink()
                
        except Exception as e:
            print(f"❌ Job execution failed: {e}")
        
        # Shutdown
        scheduler.shutdown()
        
        # Cleanup test file
        test_csv.unlink()
        print("\n✅ Scheduler test complete, cleanup done")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        
        if 'test_csv' in locals() and test_csv.exists():
            test_csv.unlink()
