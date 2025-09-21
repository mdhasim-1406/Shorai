"""
FastAPI main application for Shorai - AI-powered student portfolio generator.
Provides REST API endpoints for generating portfolios from GitHub profiles.
"""

import os
import time
from datetime import datetime
from typing import Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
import logging

from .models import (
    GitHubUsernameRequest, 
    PortfolioResponse, 
    PortfolioData,
    ErrorResponse,
    HealthCheckResponse
)
from .services.github_service_enhanced import enhanced_github_service
from .services.ai_service import groq_service
from .services.multi_provider_ai import multi_provider_manager
from .config.providers import FEATURE_FLAGS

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
        content=error_response.dict()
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
        content=error_response.dict()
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
    
    # Check AI providers
    try:
        ai_health = await multi_provider_manager.check_all_providers_health()
        services_status["ai_providers"] = ai_health
        
        # Overall AI service status
        healthy_providers = sum(1 for status in ai_health.values() if status)
        if healthy_providers > 0:
            services_status["ai_service"] = "healthy"
        else:
            services_status["ai_service"] = "error"
            
    except Exception as e:
        logger.error(f"AI service health check failed: {str(e)}")
        services_status["ai_service"] = "error"
        services_status["ai_providers"] = {}
    
    # Add provider statistics
    try:
        provider_stats = multi_provider_manager.get_provider_stats()
        services_status["provider_stats"] = provider_stats
    except Exception:
        services_status["provider_stats"] = {}
    
    return HealthCheckResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        services=services_status
    )


@app.post("/generate", response_model=PortfolioResponse)
async def generate_portfolio(request: GitHubUsernameRequest):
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
        portfolio_data, component_code = await groq_service.generate_complete_portfolio(
            profile, repositories
        )
        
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
        generation_metadata = {
            "github_username": username,
            "repositories_count": len(repositories),
            "generated_at": datetime.utcnow().isoformat(),
            "github_profile_data": {
                "public_repos": profile.get('public_repos', 0),
                "followers": profile.get('followers', 0),
                "following": profile.get('following', 0)
            }
        }
        
        response = PortfolioResponse(
            portfolio_data=validated_portfolio_data,
            component_code=component_code,
            generation_metadata=generation_metadata
        )
        
        logger.info(f"Successfully generated portfolio for {username}")
        return response
        
    except HTTPException:
        # Re-raise HTTP exceptions (they're already properly formatted)
        raise
        
    except Exception as e:
        logger.error(f"Unexpected error generating portfolio for {username}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during portfolio generation"
        )


@app.get("/providers/stats")
async def get_provider_stats():
    """Get detailed AI provider statistics and status."""
    try:
        stats = multi_provider_manager.get_provider_stats()
        health = await multi_provider_manager.check_all_providers_health()
        
        return {
            "providers": stats,
            "health_status": health,
            "multi_provider_enabled": FEATURE_FLAGS.get('multi_provider_enabled', False),
            "automatic_fallback": FEATURE_FLAGS.get('automatic_fallback', False)
        }
    except Exception as e:
        logger.error(f"Error getting provider stats: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get provider statistics"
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
