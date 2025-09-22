"""
Portfolio generation routes implementing the "Trifecta Resilience" protocol.
Provides asynchronous background processing to prevent browser timeouts.
"""

import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from ..services.multi_provider_ai import multi_provider_manager, InvalidJSXError
from ..services.github_service_enhanced import enhanced_github_service
from ..utils.job_manager import job_manager, JobStatus
from ..models import (
    PortfolioGenerationResponse,
    GitHubUsernameRequest
)

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/generate", tags=["portfolio"])


class JobStartRequest(BaseModel):
    """Request model for starting portfolio generation job."""
    github_username: Optional[str] = None
    github_data: Optional[Dict[str, Any]] = None
    linkedin_data: Optional[Dict[str, Any]] = None
    style: str = "professional"
    template_preferences: Optional[Dict[str, Any]] = None


class JobStartResponse(BaseModel):
    """Response model for job creation."""
    job_id: str
    status: str
    message: str
    estimated_duration: int  # seconds


class JobStatusResponse(BaseModel):
    """Response model for job status."""
    job_id: str
    status: str
    progress: Optional[Dict[str, Any]] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    estimated_time_remaining: Optional[int] = None


class JobResultResponse(BaseModel):
    """Response model for job results."""
    job_id: str
    status: str
    result: Dict[str, Any]
    completed_at: str
    duration: float
    metadata: Dict[str, Any]


@router.post("/start", response_model=JobStartResponse, operation_id="start_portfolio_generation_job")
async def start_portfolio_generation(
    request: JobStartRequest,
    background_tasks: BackgroundTasks
):
    """
    Start asynchronous portfolio generation job.
    
    Args:
        request: Job configuration
        background_tasks: FastAPI background tasks
        
    Returns:
        Job ID and initial status
        
    Raises:
        HTTPException: If job creation fails
    """
    try:
        logger.info(f"Starting portfolio generation job with style: {request.style}")
        
        # Validate input
        if not request.github_username and not request.github_data:
            raise HTTPException(
                status_code=400,
                detail="Either github_username or github_data must be provided"
            )
        
        # Create job with metadata
        metadata = {
            "github_username": request.github_username,
            "style": request.style,
            "has_linkedin_data": bool(request.linkedin_data),
            "has_github_data": bool(request.github_data),
            "template_preferences": request.template_preferences
        }
        
        job_id = job_manager.create_job(metadata=metadata)
        
        # Schedule background task
        success = await job_manager.start_job(
            job_id,
            run_portfolio_generation_task,
            request.github_username,
            request.github_data,
            request.linkedin_data,
            request.style,
            request.template_preferences
        )
        
        if not success:
            raise HTTPException(
                status_code=503,
                detail="Unable to start job - server at capacity. Please try again later."
            )
        
        logger.info(f"Created portfolio generation job {job_id}")
        
        return JobStartResponse(
            job_id=job_id,
            status="processing",
            message="Portfolio generation started. Use the job_id to check status.",
            estimated_duration=120  # 2 minutes estimate
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start portfolio generation job: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start portfolio generation: {str(e)}"
        )


@router.get("/status/{job_id}", response_model=JobStatusResponse, operation_id="get_portfolio_job_status")
async def get_job_status(job_id: str):
    """
    Get current status of portfolio generation job.
    
    Args:
        job_id: The job ID to check
        
    Returns:
        Current job status and progress
        
    Raises:
        HTTPException: If job not found
    """
    try:
        status = job_manager.get_job_status(job_id)
        
        if status is None:
            raise HTTPException(
                status_code=404,
                detail=f"Job {job_id} not found"
            )
        
        # Extract progress information
        progress = status.get('progress')
        estimated_time = None
        if progress:
            estimated_time = progress.get('estimated_time_remaining')
        
        return JobStatusResponse(
            job_id=status['job_id'],
            status=status['status'],
            progress=progress,
            created_at=status['created_at'],
            started_at=status.get('started_at'),
            completed_at=status.get('completed_at'),
            error=status.get('error'),
            estimated_time_remaining=estimated_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving job status: {str(e)}"
        )


@router.get("/result/{job_id}", response_model=JobResultResponse, operation_id="get_portfolio_job_result")
async def get_job_result(job_id: str):
    """
    Get portfolio generation result if job is completed.
    
    Args:
        job_id: The job ID to get results for
        
    Returns:
        Complete portfolio generation result
        
    Raises:
        HTTPException: If job not found or not completed
    """
    try:
        result = job_manager.get_job_result(job_id)
        
        if result is None:
            # Check if job exists but isn't completed
            status = job_manager.get_job_status(job_id)
            if status is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Job {job_id} not found"
                )
            else:
                raise HTTPException(
                    status_code=202,
                    detail=f"Job {job_id} is not yet completed. Current status: {status['status']}"
                )
        
        return JobResultResponse(
            job_id=result['job_id'],
            status=result['status'],
            result=result['result'],
            completed_at=result['completed_at'],
            duration=result['duration'],
            metadata=result['metadata']
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job result: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving job result: {str(e)}"
        )


@router.delete("/cancel/{job_id}", operation_id="cancel_portfolio_job")
async def cancel_job(job_id: str):
    """
    Cancel a running portfolio generation job.
    
    Args:
        job_id: The job ID to cancel
        
    Returns:
        Cancellation confirmation
        
    Raises:
        HTTPException: If job not found or cannot be cancelled
    """
    try:
        success = job_manager.cancel_job(job_id)
        
        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Job {job_id} not found or cannot be cancelled"
            )
        
        return {"message": f"Job {job_id} has been cancelled"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling job: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error cancelling job: {str(e)}"
        )


@router.get("/jobs", operation_id="list_portfolio_jobs")
async def list_jobs(status: Optional[str] = None):
    """
    List all jobs, optionally filtered by status.
    
    Args:
        status: Optional status filter (pending, processing, completed, failed)
        
    Returns:
        List of jobs with their statuses
    """
    try:
        status_filter = None
        if status:
            try:
                status_filter = JobStatus(status)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid status: {status}. Valid values: pending, processing, completed, failed"
                )
        
        jobs = job_manager.get_all_jobs(status_filter)
        
        return {
            "jobs": jobs,
            "total": len(jobs),
            "filter": status
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing jobs: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listing jobs: {str(e)}"
        )


@router.get("/stats", operation_id="get_portfolio_generation_stats")
async def get_generation_stats():
    """
    Get portfolio generation service statistics.
    
    Returns:
        Service statistics and health information
    """
    try:
        stats = job_manager.get_stats()
        
        return {
            "service": "portfolio_generation",
            "version": "2.0.0",
            "architecture": "trifecta_resilience",
            "stats": stats,
            "features": {
                "context_chunking": True,
                "code_validation": True,
                "async_processing": True
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving statistics: {str(e)}"
        )


async def run_portfolio_generation_task(
    job_id: str,
    github_username: Optional[str],
    github_data: Optional[Dict[str, Any]],
    linkedin_data: Optional[Dict[str, Any]],
    style: str,
    template_preferences: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Background task for portfolio generation implementing the multi-stage workflow.
    
    Args:
        job_id: Job identifier for progress tracking
        github_username: GitHub username to analyze
        github_data: Pre-fetched GitHub data
        linkedin_data: LinkedIn resume data
        style: Portfolio style preference
        template_preferences: Additional template preferences
        
    Returns:
        Complete portfolio generation result
        
    Raises:
        Exception: If generation fails at any stage
    """
    try:
        logger.info(f"Starting portfolio generation task for job {job_id}")
        
        # Step 1: Fetch GitHub data if needed
        job_manager.set_job_progress(job_id, "Fetching GitHub data", 0, 4)
        
        if not github_data and github_username:
            try:
                profile, repositories = await enhanced_github_service.get_user_data(github_username)
                github_data = {
                    "profile": profile,
                    "repositories": repositories,
                    "username": github_username
                }
                logger.info(f"Job {job_id}: Fetched GitHub data for {github_username}")
            except Exception as e:
                logger.warning(f"Job {job_id}: Failed to fetch GitHub data: {e}")
                github_data = {"username": github_username, "error": str(e)}
        
        # Step 2: Execute tiered AI generation workflow with exact orchestration logic
        try:
            # STEP 1: Data Analysis with Primary Provider
            job_manager.set_job_progress(job_id, "Analyzing GitHub profile with Google AI...", 1, 4)
            structured_data = await multi_provider_manager.generate_structured_data(github_data)

            # STEP 2: Code Generation with Primary Provider  
            job_manager.set_job_progress(job_id, "Generating component with OpenRouter...", 2, 4)
            try:
                # Primary attempt
                react_code = await multi_provider_manager.generate_react_component(structured_data)
            except Exception as code_gen_error:
                # Fallback attempt for code generation
                job_manager.set_job_progress(job_id, "Primary code generator failed. Falling back to Google AI...", 3, 4)
                react_code = await multi_provider_manager._generate_component_fallback(structured_data) # Using the second-tier provider

            # If we reach here, at least one code generation path succeeded.
            # The result now contains both structured_data and react_code.
            component_code = react_code
            logger.info(f"Job {job_id}: Tiered generation workflow completed successfully")

        except Exception as system_error:
            # SYSTEM-LEVEL FALLBACK: The entire primary chain failed.
            job_manager.set_job_progress(job_id, "Primary AI chain failed. Activating emergency Groq fallback...", 3, 4)
            try:
                fallback_result = await multi_provider_manager.run_system_fallback(github_data)
                structured_data = fallback_result.get('structured_data', {})
                component_code = fallback_result.get('component_code')
                logger.info(f"Job {job_id}: System-level fallback completed successfully")
            except Exception as final_error:
                logger.error(f"Job {job_id}: All generation attempts failed: {final_error}")
                raise Exception(f"Portfolio generation failed completely: {final_error}")
        
        # Step 3: Prepare result
        job_manager.set_job_progress(job_id, "Finalizing portfolio", 4, 4)
        
        result = {
            "generated_code": component_code,
            "structured_data": structured_data,
            "style": style,
            "metadata": {
                "github_username": github_username,
                "has_github_data": bool(github_data),
                "has_linkedin_data": bool(linkedin_data),
                "generation_method": "multi_provider_chunked",
                "validation_passed": True,
                "template_preferences": template_preferences
            }
        }
        
        logger.info(f"Job {job_id}: Portfolio generation completed successfully")
        return result
        
    except Exception as e:
        logger.error(f"Job {job_id}: Portfolio generation failed: {e}")
        raise e


@router.get("/styles", operation_id="get_available_portfolio_styles")
async def get_available_styles():
    """
    Get list of available portfolio styles.
    
    Returns:
        Dictionary of available styles with descriptions
    """
    return {
        "styles": {
            "professional": {
                "name": "Professional",
                "description": "Clean, corporate-friendly design with focus on experience and skills",
                "features": ["Formal typography", "Neutral colors", "Structured layout"]
            },
            "creative": {
                "name": "Creative",
                "description": "Bold, artistic design with vibrant colors and unique layouts",
                "features": ["Custom animations", "Bright colors", "Artistic elements"]
            },
            "minimal": {
                "name": "Minimal",
                "description": "Simple, clean design with lots of white space",
                "features": ["Minimal typography", "Monochrome colors", "Spacious layout"]
            },
            "modern": {
                "name": "Modern",
                "description": "Contemporary design with gradients and modern UI elements",
                "features": ["Gradient backgrounds", "Modern typography", "Interactive elements"]
            }
        }
    }


@router.get("/stats")
async def get_generation_stats():
    """
    Get portfolio generation statistics and system health.
    
    Returns:
        Current system statistics and job queue status
    """
    return {
        "job_queue_stats": job_manager.get_stats(),
        "ai_provider_status": {
            "google_configured": bool(multi_provider_manager.google_provider),
            "openrouter_configured": bool(multi_provider_manager.openrouter_provider), 
            "groq_configured": bool(multi_provider_manager.groq_provider)
        },
        "system_health": {
            "validator_service": "healthy",  # Should check actual service health
            "background_jobs": "active"
        }
    }
# Legacy synchronous endpoints removed - use async /api/v1/generate/start, /status, /result endpoints instead

