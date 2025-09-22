fix/full-stack-synchronization fix/full-stack-synchronization"""
Job Manager for asynchronous portfolio generation.
Implements background processing to solve browser timeout issues.
"""

import asyncio
import uuid
import time
import logging
import json
import os
from typing import Dict, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing" 
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class JobProgress:
    """Job progress tracking."""
    current_step: str
    total_steps: int
    completed_steps: int
    estimated_time_remaining: Optional[int] = None  # seconds
    details: Optional[Dict[str, Any]] = None


class JobResult:
    """Job result container."""
    
    def __init__(
        self,
        job_id: str,
        status: JobStatus,
        created_at: datetime,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        progress: Optional[JobProgress] = None,
        result_data: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.job_id = job_id
        self.status = status
        self.created_at = created_at
        self.started_at = started_at
        self.completed_at = completed_at
        self.progress = progress
        self.result_data = result_data
        self.error_message = error_message
        self.metadata = metadata
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "progress": asdict(self.progress) if self.progress else None,
            "result_data": self.result_data,
            "error_message": self.error_message,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JobResult':
        """Create from dictionary (JSON deserialization)."""
        job = cls(
            job_id=data["job_id"],
            status=JobStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            result_data=data.get("result_data"),
            error_message=data.get("error_message"),
            metadata=data.get("metadata")
        )
        
        # Reconstruct progress if exists
        if data.get("progress"):
            progress_data = data["progress"]
            job.progress = JobProgress(
                current_step=progress_data["current_step"],
                total_steps=progress_data["total_steps"],
                completed_steps=progress_data["completed_steps"],
                estimated_time_remaining=progress_data.get("estimated_time_remaining"),
                details=progress_data.get("details")
            )
        
        return job


class JobManager:
    """
    Persistent job manager for asynchronous portfolio generation.
    Provides non-blocking user experience through background processing.
    Maintains state across server restarts via disk persistence.
    """
    
    def __init__(self, max_concurrent_jobs: int = 5, job_timeout: int = 300, persistence_file: str = "jobs_db.json"):
        """
        Initialize job manager with disk persistence.
        
        Args:
            max_concurrent_jobs: Maximum number of concurrent background jobs
            job_timeout: Job timeout in seconds (default 5 minutes)
            persistence_file: File path for job state persistence
        """
        self.jobs: Dict[str, JobResult] = {}
        self.active_tasks: Dict[str, asyncio.Task] = {}
        self.max_concurrent_jobs = max_concurrent_jobs
        self.job_timeout = job_timeout
        self.persistence_file = persistence_file
        self.semaphore = None  # Will be created in startup()
        
        # Background task will be created in startup()
        self._cleanup_task = None
        
        # Load existing jobs from disk
        self._load_jobs()
        
        logger.info(f"JobManager initialized with {max_concurrent_jobs} max concurrent jobs, persistence: {persistence_file}")
    
    def _save_jobs(self):
        """Save current job state to disk."""
        try:
            # Only save completed, failed, or cancelled jobs for persistence
            # Active jobs will be marked as failed on restart
            persistent_jobs = {}
            for job_id, job in self.jobs.items():
                if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                    persistent_jobs[job_id] = job.to_dict()
                elif job.status in [JobStatus.PENDING, JobStatus.PROCESSING]:
                    # Mark interrupted jobs as failed
                    job_copy = JobResult.from_dict(job.to_dict())
                    job_copy.status = JobStatus.FAILED
                    job_copy.error_message = "Job interrupted by server restart"
                    job_copy.completed_at = datetime.now()
                    persistent_jobs[job_id] = job_copy.to_dict()
            
            # Write to temp file first, then rename for atomic operation
            temp_file = f"{self.persistence_file}.tmp"
            with open(temp_file, 'w') as f:
                json.dump(persistent_jobs, f, indent=2)
            
            # Atomic rename
            os.rename(temp_file, self.persistence_file)
            logger.debug(f"Saved {len(persistent_jobs)} jobs to {self.persistence_file}")
            
        except Exception as e:
            logger.error(f"Failed to save jobs to disk: {e}")
    
    def _load_jobs(self):
        """Load job state from disk."""
        try:
            if os.path.exists(self.persistence_file):
                with open(self.persistence_file, 'r') as f:
                    jobs_data = json.load(f)
                
                for job_id, job_data in jobs_data.items():
                    self.jobs[job_id] = JobResult.from_dict(job_data)
                
                logger.info(f"Loaded {len(self.jobs)} jobs from {self.persistence_file}")
            else:
                logger.info(f"No persistence file found at {self.persistence_file}, starting fresh")
                
        except Exception as e:
            logger.error(f"Failed to load jobs from disk: {e}")
            self.jobs = {}  # Start fresh on load failure
    
    def create_job(self, metadata: Optional[Dict[str, Any]] = None) -> str:
        """
        Create a new job and return its ID.
        
        Args:
            metadata: Optional metadata for the job
            
        Returns:
            Unique job ID
        """
        job_id = str(uuid.uuid4())
        
        job_result = JobResult(
            job_id=job_id,
            status=JobStatus.PENDING,
            created_at=datetime.now(),
            metadata=metadata or {}
        )
        
        self.jobs[job_id] = job_result
        
        # Save to disk
        self._save_jobs()
        
        logger.info(f"Created job {job_id}")
        
        return job_id
    
    async def start_job(
        self, 
        job_id: str, 
        job_function: Callable,
        *args,
        **kwargs
    ) -> bool:
        """
        Start a background job.
        
        Args:
            job_id: The job ID to start
            job_function: The async function to execute
            *args: Arguments for the job function
            **kwargs: Keyword arguments for the job function
            
        Returns:
            True if job started successfully, False otherwise
        """
        if job_id not in self.jobs:
            logger.error(f"Job {job_id} not found")
            return False
        
        if len(self.active_tasks) >= self.max_concurrent_jobs:
            logger.warning(f"Maximum concurrent jobs reached. Job {job_id} remains pending.")
            return False
        
        # Update job status
        self.jobs[job_id].status = JobStatus.PROCESSING
        self.jobs[job_id].started_at = datetime.now()
        
        # Create and start the background task
        task = asyncio.create_task(
            self._execute_job_with_timeout(job_id, job_function, *args, **kwargs)
        )
        self.active_tasks[job_id] = task
        
        logger.info(f"Started background job {job_id}")
        return True
    
    async def _execute_job_with_timeout(
        self, 
        job_id: str, 
        job_function: Callable,
        *args,
        **kwargs
    ):
        """Execute job with timeout and error handling."""
        async with self.semaphore:
            try:
                # Execute job with timeout
                result = await asyncio.wait_for(
                    job_function(job_id, *args, **kwargs),
                    timeout=self.job_timeout
                )
                
                # Update job with result
                self.jobs[job_id].status = JobStatus.COMPLETED
                self.jobs[job_id].completed_at = datetime.now()
                self.jobs[job_id].result_data = result
                
                # Save to disk
                self._save_jobs()
                
                logger.info(f"Job {job_id} completed successfully")
                
            except asyncio.TimeoutError:
                self.jobs[job_id].status = JobStatus.FAILED
                self.jobs[job_id].error_message = f"Job timed out after {self.job_timeout} seconds"
                self.jobs[job_id].completed_at = datetime.now()
                self._save_jobs()
                logger.error(f"Job {job_id} timed out")
                
            except Exception as e:
                self.jobs[job_id].status = JobStatus.FAILED
                self.jobs[job_id].error_message = str(e)
                self.jobs[job_id].completed_at = datetime.now()
                self._save_jobs()
                logger.error(f"Job {job_id} failed: {e}")
                
            finally:
                # Clean up active task
                if job_id in self.active_tasks:
                    del self.active_tasks[job_id]
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get current job status and progress.
        
        Args:
            job_id: The job ID to check
            
        Returns:
            Job status dictionary or None if job not found
        """
        if job_id not in self.jobs:
            return None
        
        job = self.jobs[job_id]
        
        status_dict = {
            "job_id": job.job_id,
            "status": job.status.value,
            "created_at": job.created_at.isoformat(),
            "metadata": job.metadata
        }
        
        if job.started_at:
            status_dict["started_at"] = job.started_at.isoformat()
        
        if job.completed_at:
            status_dict["completed_at"] = job.completed_at.isoformat()
            status_dict["duration"] = (job.completed_at - job.started_at).total_seconds() if job.started_at else None
        
        if job.progress:
            status_dict["progress"] = asdict(job.progress)
        
        if job.error_message:
            status_dict["error"] = job.error_message
        
        return status_dict
    
    def get_job_result(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get job result if completed.
        
        Args:
            job_id: The job ID to get results for
            
        Returns:
            Job result dictionary or None if not found/not completed
        """
        if job_id not in self.jobs:
            return None
        
        job = self.jobs[job_id]
        
        if job.status != JobStatus.COMPLETED:
            return None
        
        return {
            "job_id": job.job_id,
            "status": job.status.value,
            "result": job.result_data,
            "completed_at": job.completed_at.isoformat(),
            "duration": (job.completed_at - job.started_at).total_seconds() if job.started_at else None,
            "metadata": job.metadata
        }
    
    def set_job_progress(
        self, 
        job_id: str, 
        current_step: str,
        completed_steps: int,
        total_steps: int,
        estimated_time_remaining: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Update job progress.
        
        Args:
            job_id: The job ID to update
            current_step: Description of current step
            completed_steps: Number of completed steps
            total_steps: Total number of steps
            estimated_time_remaining: Estimated seconds remaining
            details: Additional progress details
        """
        if job_id not in self.jobs:
            return
        
        progress = JobProgress(
            current_step=current_step,
            total_steps=total_steps,
            completed_steps=completed_steps,
            estimated_time_remaining=estimated_time_remaining,
            details=details
        )
        
        self.jobs[job_id].progress = progress
        logger.debug(f"Job {job_id} progress: {current_step} ({completed_steps}/{total_steps})")
    
    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a running job.
        
        Args:
            job_id: The job ID to cancel
            
        Returns:
            True if job was cancelled, False otherwise
        """
        if job_id not in self.jobs:
            return False
        
        # Cancel active task
        if job_id in self.active_tasks:
            task = self.active_tasks[job_id]
            task.cancel()
            del self.active_tasks[job_id]
        
        # Update job status
        self.jobs[job_id].status = JobStatus.CANCELLED
        self.jobs[job_id].completed_at = datetime.now()
        
        # Save to disk
        self._save_jobs()
        
        logger.info(f"Cancelled job {job_id}")
        return True
    
    def get_all_jobs(self, status_filter: Optional[JobStatus] = None) -> Dict[str, Dict[str, Any]]:
        """
        Get all jobs, optionally filtered by status.
        
        Args:
            status_filter: Optional status to filter by
            
        Returns:
            Dictionary of job statuses
        """
        result = {}
        
        for job_id, job in self.jobs.items():
            if status_filter is None or job.status == status_filter:
                result[job_id] = self.get_job_status(job_id)
        
        return result
    
    def cleanup_old_jobs(self, max_age_hours: int = 24):
        """
        Clean up old completed/failed jobs.
        
        Args:
            max_age_hours: Maximum age in hours before cleanup
        """
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        jobs_to_remove = []
        
        for job_id, job in self.jobs.items():
            if (job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED] and
                job.created_at < cutoff_time):
                jobs_to_remove.append(job_id)
        
        for job_id in jobs_to_remove:
            del self.jobs[job_id]
            logger.debug(f"Cleaned up old job {job_id}")
        
        if jobs_to_remove:
            # Save to disk after cleanup
            self._save_jobs()
            logger.info(f"Cleaned up {len(jobs_to_remove)} old jobs")
    
    async def startup(self):
        """
        Startup lifecycle method - called by FastAPI lifespan.
        Creates semaphore and background cleanup task.
        """
        self.semaphore = asyncio.Semaphore(self.max_concurrent_jobs)
        self._start_time = time.time()
        
        # Start cleanup task
        self._start_cleanup_task()
        
        logger.info("JobManager started with async lifecycle management")
    
    async def shutdown(self):
        """
        Shutdown lifecycle method - called by FastAPI lifespan.
        Cancels background tasks and cleans up resources.
        """
        # Cancel cleanup task
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Cancel all active jobs
        for job_id, task in self.active_tasks.items():
            if not task.done():
                task.cancel()
                self.jobs[job_id].status = JobStatus.CANCELLED
                logger.info(f"Cancelled job {job_id} during shutdown")
        
        # Save final state to disk
        self._save_jobs()
        
        # Wait for tasks to complete cancellation
        if self.active_tasks:
            await asyncio.gather(*self.active_tasks.values(), return_exceptions=True)
        
        logger.info("JobManager shutdown complete")
    
    def _start_cleanup_task(self):
        """Start periodic cleanup task."""
        async def cleanup_loop():
            while True:
                try:
                    await asyncio.sleep(3600)  # Run every hour
                    self.cleanup_old_jobs()
                except Exception as e:
                    logger.error(f"Cleanup task error: {e}")
        
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(cleanup_loop())
    
    def get_stats(self) -> Dict[str, Any]:
        """Get job manager statistics."""
        total_jobs = len(self.jobs)
        status_counts = {}
        
        for status in JobStatus:
            status_counts[status.value] = sum(
                1 for job in self.jobs.values() if job.status == status
            )
        
        return {
            "total_jobs": total_jobs,
            "active_jobs": len(self.active_tasks),
            "max_concurrent_jobs": self.max_concurrent_jobs,
            "status_breakdown": status_counts,
            "uptime_seconds": time.time() - getattr(self, '_start_time', time.time())
        }


# Global job manager instance
job_manager = JobManager()
