"""
FastAPI main application for Shorai - AI-powered student portfolio generator.
Provides REST API endpoints for generating portfolios from GitHub profiles.
"""

import os
import time
import json
from datetime import datetime
from typing import Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from dotenv import load_dotenv
import logging

from .models import (
    GitHubUsernameRequest, 
    PortfolioResponse, 
    PortfolioData,
    ErrorResponse,
    HealthCheckResponse,
    CodeGenerationRequest,
    CodeGenerationResponse
)
from .services.github_service_enhanced import enhanced_github_service
from .services.simple_ai_service import simple_ai_service
from .services.multi_provider_ai import multi_provider_manager
from .utils.job_manager import job_manager

# Import route modules
from .routes import portfolio, ingest

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management."""
    # Startup
    logger.info("Starting Shorai Portfolio Generator API")
    
    # Initialize job manager
    await job_manager.startup()
    
    # Validate required environment variables
    required_vars = ['GROQ_API_KEY']
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")
    
    if not os.getenv('GITHUB_TOKEN'):
        logger.warning("GITHUB_TOKEN not set - API will have limited rate limits")
    
    logger.info("API startup completed successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Shorai Portfolio Generator API")
    await job_manager.shutdown()


# Create FastAPI application
app = FastAPI(
    title="Shorai - AI Portfolio Generator",
    description="Generate stunning student portfolios from GitHub profiles using AI",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # React development server
        "http://localhost:3001",  # Vite development server (alternative port)
        "http://localhost:5173",  # Vite development server
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Include route modules
app.include_router(ingest.router, prefix="/api/v1", tags=["LinkedIn Ingestion"])
app.include_router(portfolio.router, prefix="/api/v1", tags=["Portfolio Generation"])


# Custom exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Custom HTTP exception handler."""
    logger.error(f"HTTP Exception: {exc.status_code} - {exc.detail}")
    
    error_response = ErrorResponse(
        error=f"HTTP_{exc.status_code}",
        message=exc.detail,
        details={
            "status_code": exc.status_code,
            "path": str(request.url),
            "timestamp": datetime.utcnow().isoformat()
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump()
    )


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    
    error_response = ErrorResponse(
        error="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred",
        details={
            "path": str(request.url),
            "timestamp": datetime.utcnow().isoformat()
        }
    )
    
    return JSONResponse(
        status_code=500,
        content=error_response.model_dump()
    )


# Middleware for request logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests with timing information."""
    start_time = time.time()
    
    logger.info(f"Request: {request.method} {request.url}")
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    logger.info(f"Response: {response.status_code} - {process_time:.3f}s")
    
    return response


@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Welcome to Shorai - AI-Powered Student Portfolio Generator",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Health check endpoint."""
    # Check external service availability
    services_status = {}
    
    # Check GitHub API
    try:
        rate_limit_info = await enhanced_github_service._check_rate_limit()
        if rate_limit_info:
            services_status["github"] = "healthy"
        else:
            services_status["github"] = "rate_limited"
    except Exception:
        services_status["github"] = "error"
    
    # Check AI service
    try:
        # Simple health check - verify API key is present
        if simple_ai_service.api_key:
            services_status["ai_service"] = "healthy"
        else:
            services_status["ai_service"] = "error"
    except Exception as e:
        logger.error(f"AI service health check failed: {str(e)}")
        services_status["ai_service"] = "error"
    
    return HealthCheckResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        services=services_status
    )


@app.post("/generate")
async def generate_portfolio(request: GitHubUsernameRequest, http_request: Request):
    """
    Generate a complete student portfolio from a GitHub username.
    
    This endpoint:
    1. Fetches the user's GitHub profile and repositories
    2. Uses AI to generate structured portfolio data
    3. Creates a beautiful React component for the portfolio
    4. Returns both the data and component code
    
    Args:
        request: GitHub username request
        
    Returns:
        Portfolio data and React component code
        
    Raises:
        HTTPException: Various HTTP errors for different failure scenarios
    """
    username = request.username
    logger.info(f"Starting portfolio generation for GitHub user: {username}")
    
    try:
        # Step 1: Fetch GitHub data
        logger.info(f"Fetching GitHub data for {username}")
        profile, repositories = await enhanced_github_service.get_user_data(username)
        
        logger.info(f"Found {len(repositories)} repositories for {username}")
        
        # Step 2: Generate portfolio using AI
        logger.info(f"Generating AI-powered portfolio for {username}")
        
        # Prepare GitHub data for AI processing
        github_data = {
            'profile': profile,
            'repositories': repositories
        }
        
        # Generate portfolio data and component separately with throttling
        portfolio_data = await simple_ai_service.generate_portfolio_data(github_data)
        component_code = await simple_ai_service.generate_react_component(portfolio_data)
        
        # Step 3: Validate generated data
        try:
            # Validate portfolio data structure
            validated_portfolio_data = PortfolioData(**portfolio_data)
        except Exception as e:
            logger.error(f"Portfolio data validation failed: {str(e)}")
            raise HTTPException(
                status_code=422,
                detail=f"Generated portfolio data is invalid: {str(e)}"
            )
        
        # Step 4: Prepare response
        metadata = {
            "github_username": username,
            "repositories_count": len(repositories),
            "generated_at": datetime.utcnow().isoformat(),
            "provider_used": "groq",  # Since we only use Groq now
            "github_profile_data": {
                "public_repos": profile.get('public_repos', 0),
                "followers": profile.get('followers', 0),
                "following": profile.get('following', 0)
            }
        }
        
        # Create response dict manually to match test expectations
        response_data = {
            "portfolio_data": validated_portfolio_data.model_dump(),
            "component_code": component_code,
            "metadata": metadata
        }
        
        logger.info(f"Successfully generated portfolio for {username}")
        
        # Handle correlation ID header
        correlation_id = http_request.headers.get("X-Correlation-ID")
        if correlation_id:
            response = Response(
                content=json.dumps(response_data),
                media_type="application/json",
                headers={"X-Correlation-ID": correlation_id}
            )
            return response
        
        return response_data
        
    except HTTPException:
        # Re-raise HTTP exceptions (they're already properly formatted)
        raise
        
    except Exception as e:
        logger.error(f"Unexpected error generating portfolio for {username}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during portfolio generation"
        )


@app.get("/ai/status")
async def get_ai_status():
    """Get AI service status and throttling info."""
    try:
        return {
            "service": "simple_ai_service",
            "model": simple_ai_service.model,
            "throttling": {
                "semaphore_limit": simple_ai_service.semaphore._value,
                "request_delay": simple_ai_service.request_delay,
                "last_request_time": simple_ai_service.last_request_time
            },
            "api_key_configured": bool(simple_ai_service.api_key)
        }
    except Exception as e:
        logger.error(f"Error getting AI status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get AI service status"
        )


@app.get("/github/rate-limit")
async def get_github_rate_limit():
    """Get current GitHub API rate limit status."""
    try:
        rate_limit_info = await enhanced_github_service._check_rate_limit()
        return {"rate_limit_ok": rate_limit_info}
    except Exception as e:
        logger.error(f"Error checking GitHub rate limit: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to check GitHub rate limit"
        )


@app.post("/generate/code", response_model=CodeGenerationResponse)
async def generate_code(request: CodeGenerationRequest):
    """
    Generate React component code from portfolio data.
    
    Takes structured portfolio data and generates a fully styled React component
    with Tailwind CSS using AI.
    """
    start_time = time.time()
    
    try:
        logger.info("Starting code generation from portfolio data")
        
        # Generate React component using AI
        component_code = await simple_ai_service.generate_react_component(request.portfolio_data.model_dump())
        
        generation_time = time.time() - start_time
        
        # Prepare response metadata
        metadata = {
            "generation_time": round(generation_time, 2),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "ai_model": simple_ai_service.model,
            "component_type": "React with Tailwind CSS"
        }
        
        logger.info(f"Code generation completed in {generation_time:.2f}s")
        
        return CodeGenerationResponse(
            component_code=component_code,
            metadata=metadata
        )
        
    except Exception as e:
        logger.error(f"Code generation failed: {str(e)}")
        
        # Return specific error for different failure types
        if "rate limit" in str(e).lower():
            raise HTTPException(
                status_code=429, 
                detail="AI service rate limit exceeded. Please try again later."
            )
        elif "invalid" in str(e).lower():
            raise HTTPException(
                status_code=422,
                detail="Invalid portfolio data provided"
            )
        else:
            raise HTTPException(
                status_code=500,
                detail="An unexpected error occurred during code generation"
            )


if __name__ == "__main__":
    import uvicorn
    
    # Run the application
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
