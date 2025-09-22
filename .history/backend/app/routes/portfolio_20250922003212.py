"""
Portfolio generation routes for handling GitHub and LinkedIn data integration.
Supports multiple portfolio styles with AI generation and static fallbacks.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import logging
import json

from ..services.simple_ai_service import simple_ai_service
from ..services.github_service_enhanced import enhanced_github_service
from ..utils.prompt_factory import build_generation_prompt

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/generate", tags=["portfolio"])


class PortfolioGenerationRequest(BaseModel):
    """Request model for portfolio generation."""
    github_username: Optional[str] = Field(None, description="GitHub username to fetch data from")
    github_data: Optional[Dict[str, Any]] = Field(None, description="Pre-fetched GitHub data")
    linkedin_data: Optional[Dict[str, Any]] = Field(None, description="Parsed LinkedIn data from PDF")
    style: str = Field("professional", description="Portfolio style: professional, creative, minimal, modern")
    template_preferences: Optional[Dict[str, Any]] = Field(None, description="Additional template customization")


class PortfolioGenerationResponse(BaseModel):
    """Response model for portfolio generation."""
    generated_code: str = Field(..., description="Generated React/HTML portfolio code")
    style: str = Field(..., description="Applied portfolio style")
    metadata: Dict[str, Any] = Field(..., description="Generation metadata")
    is_fallback: bool = Field(False, description="Whether static fallback was used")


@router.post("/portfolio", response_model=PortfolioGenerationResponse)
async def generate_portfolio(request: PortfolioGenerationRequest):
    """
    Generate a portfolio based on GitHub and LinkedIn data with specified style.
    
    Args:
        request: Portfolio generation request with data and style preferences
        
    Returns:
        Generated portfolio code with metadata
        
    Raises:
        HTTPException: If generation fails or required data is missing
    """
    try:
        logger.info(f"Starting portfolio generation with style: {request.style}")
        
        # Fetch GitHub data if username provided and no data given
        github_data = request.github_data
        if request.github_username and not github_data:
            try:
                logger.info(f"Fetching GitHub data for user: {request.github_username}")
                profile, repositories = await enhanced_github_service.get_user_data(request.github_username)
                github_data = {
                    "profile": profile,
                    "repositories": repositories,
                    "username": request.github_username
                }
                logger.info(f"Successfully fetched GitHub data: {len(repositories)} repositories")
            except Exception as e:
                logger.warning(f"Failed to fetch GitHub data: {str(e)}")
                github_data = {"username": request.github_username, "error": str(e)}
        
        # Validate we have some data to work with
        if not github_data and not request.linkedin_data:
            raise HTTPException(
                status_code=400,
                detail="Either GitHub username/data or LinkedIn data must be provided"
            )
        
        # Build the AI prompt using the prompt factory
        prompt = build_generation_prompt(
            github_data=github_data,
            linkedin_data=request.linkedin_data,
            style=request.style,
            template_preferences=request.template_preferences
        )
        
        # Generate portfolio using AI service with fallback
        generated_code = await simple_ai_service.generate_portfolio_with_fallback(
            prompt=prompt,
            style=request.style,
            context={
                "github_data": github_data,
                "linkedin_data": request.linkedin_data
            }
        )
        
        # Prepare response metadata
        metadata = {
            "style": request.style,
            "has_github_data": bool(github_data),
            "has_linkedin_data": bool(request.linkedin_data),
            "github_repos_count": len(github_data.get("repositories", [])) if github_data else 0,
            "generation_timestamp": "",
            "prompt_length": len(prompt)
        }
        
        # Check if this was a fallback response
        is_fallback = getattr(generated_code, 'is_fallback', False)
        if isinstance(generated_code, dict) and generated_code.get('is_fallback'):
            is_fallback = True
            generated_code = generated_code.get('code', generated_code)
        
        logger.info(f"Portfolio generation completed. Fallback used: {is_fallback}")
        
        return PortfolioGenerationResponse(
            generated_code=str(generated_code),
            style=request.style,
            metadata=metadata,
            is_fallback=is_fallback
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Portfolio generation failed: {str(e)}")
        
        # Emergency fallback - return a basic template
        try:
            fallback_code = await simple_ai_service.get_static_fallback(request.style)
            return PortfolioGenerationResponse(
                generated_code=fallback_code,
                style=request.style,
                metadata={"error": str(e), "emergency_fallback": True},
                is_fallback=True
            )
        except Exception as fallback_error:
            logger.error(f"Even fallback failed: {str(fallback_error)}")
            raise HTTPException(
                status_code=500,
                detail=f"Portfolio generation failed: {str(e)}"
            )


@router.get("/styles")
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
