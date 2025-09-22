"""
Multi-provider AI service implementing the "Context Chunking" workflow.
Solves token limit fragility through compositional generation approach.
"""

import os
import json
import asyncio
import logging
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import httpx
from fastapi import HTTPException

# Configure logging
logger = logging.getLogger(__name__)


class AIProvider(Enum):
    """Supported AI providers for different generation tasks."""
    GOOGLE_GEMINI = "google_gemini"
    OPENROUTER_DEEPSEEK = "openrouter_deepseek"
    GROQ_FALLBACK = "groq_fallback"


class InvalidJSXError(Exception):
    """Raised when generated JSX code fails validation."""
    pass


@dataclass
class AIResponse:
    """Standardized AI response wrapper."""
    content: str
    provider: AIProvider
    token_usage: Optional[Dict[str, int]] = None
    generation_time: Optional[float] = None


class MultiProviderManager:
    """
    Multi-provider AI manager implementing compositional generation workflow.
    Uses different providers optimized for specific tasks to avoid token limits.
    """
    
    def __init__(self):
        """Initialize multi-provider manager with API configurations."""
        # Google Gemini for large context data analysis
        self.gemini_api_key = os.getenv('GOOGLE_API_KEY')
        self.gemini_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-pro:generateContent"
        
        # OpenRouter DeepSeek for code generation
        self.openrouter_api_key = os.getenv('OPENROUTER_API_KEY')
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        
        # Groq for emergency fallback
        self.groq_api_key = os.getenv('GROQ_API_KEY')
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        
        # Validate required API keys
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY is required for fallback functionality")
        
        # Log provider configurations for clarity
        logger.info("MultiProviderManager initialized with Context Chunking workflow")
        logger.info(f"✓ Google Gemini (large-context analysis): {'CONFIGURED' if self.gemini_api_key else 'DISABLED'}")
        logger.info(f"✓ OpenRouter DeepSeek (code generation): {'CONFIGURED' if self.openrouter_api_key else 'DISABLED'}")
        logger.info(f"✓ Groq Emergency Fallback: {'CONFIGURED' if self.groq_api_key else 'DISABLED'}")
    
    async def generate_full_portfolio(self, github_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Primary orchestration method implementing the tiered generation workflow.
        
        Workflow:
        1. Stage 1 (Data Analysis): Google Gemini processes GitHub data → structured JSON
        2. Stage 2 (Code Generation): OpenRouter DeepSeek generates React component
        3. Fallback 1 (Code Generation): Google Gemini attempts code generation
        4. Fallback 2 (System-Level): Groq provides simplified portfolio
        
        Args:
            github_data: Complete GitHub profile and repository data
            
        Returns:
            Complete portfolio data with validated React component
            
        Raises:
            HTTPException: If all generation attempts fail
        """
        logger.info("🚀 Starting tiered portfolio generation workflow")
        
        # Stage 1: Data Analysis with large-context model
        try:
            logger.info("📊 Stage 1: Data Analysis (Google Gemini)")
            structured_data = await self.generate_structured_data(github_data)
            logger.info("✓ Stage 1 completed successfully")
        except Exception as e:
            logger.error(f"✗ Stage 1 failed: {e}")
            # If data analysis fails, activate system-level fallback
            logger.info("🔄 Activating system-level fallback (Groq)")
            return await self.run_system_fallback(github_data)
        
        # Stage 2: Code Generation with specialized model
        try:
            logger.info("⚡ Stage 2: Code Generation (OpenRouter DeepSeek)")
            component_code = await self.generate_react_component(structured_data)
            
            # Combine structured data with generated component
            result = {
                **structured_data,
                "component_code": component_code
            }
            logger.info("✓ Stage 2 completed successfully")
            return result
            
        except Exception as e:
            logger.warning(f"⚠️ Stage 2 failed: {e}")
            
            # Fallback 1: Code Generation with Google Gemini
            try:
                logger.info("🔄 Fallback 1: Code Generation (Google Gemini)")
                component_code = await self._generate_component_fallback(structured_data)
                
                result = {
                    **structured_data,
                    "component_code": component_code
                }
                logger.info("✓ Fallback 1 completed successfully")
                return result
                
            except Exception as fallback_e:
                logger.warning(f"⚠️ Fallback 1 failed: {fallback_e}")
                
                # Fallback 2: System-level fallback
                logger.info("🔄 Fallback 2: System-level fallback (Groq)")
                return await self.run_system_fallback(github_data)
    
    async def generate_structured_data(self, github_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate structured portfolio data using large-context AI provider.
        
        Args:
            github_data: Complete GitHub profile and repository data
            
        Returns:
            Validated JSON object with portfolio content structure
            
        Raises:
            HTTPException: If data generation fails
        """
        try:
            logger.info("Starting structured data generation with large-context model")
            
            # Build comprehensive data analysis prompt
            prompt = self._build_data_analysis_prompt(github_data)
            
            # Use Google Gemini for large context processing
            if self.gemini_api_key:
                try:
                    response = await self._call_gemini(prompt)
                    structured_data = self._parse_structured_response(response.content)
                    logger.info("Successfully generated structured data with Gemini")
                    return structured_data
                except Exception as e:
                    logger.warning(f"Gemini failed: {e}. Trying OpenRouter fallback...")
            
            # Fallback to OpenRouter if Gemini unavailable
            if self.openrouter_api_key:
                try:
                    response = await self._call_openrouter(prompt, "deepseek/deepseek-chat")
                    structured_data = self._parse_structured_response(response.content)
                    logger.info("Successfully generated structured data with OpenRouter")
                    return structured_data
                except Exception as e:
                    logger.warning(f"OpenRouter failed: {e}. Using Groq emergency fallback...")
            
            # Emergency fallback with reduced scope
            return await self._generate_minimal_structured_data(github_data)
            
        except Exception as e:
            logger.error(f"All providers failed for structured data generation: {e}")
            raise HTTPException(
                status_code=502,
                detail=f"Failed to generate structured portfolio data: {str(e)}"
            )
    
    async def generate_react_component(self, structured_data: Dict[str, Any]) -> str:
        """
        Generate React component code using code-optimized AI provider.
        
        Args:
            structured_data: Clean JSON portfolio data from generate_structured_data
            
        Returns:
            Validated React component code string
            
        Raises:
            InvalidJSXError: If generated code fails validation
            HTTPException: If generation fails completely
        """
        try:
            logger.info("Starting React component generation with code-optimized model")
            
            # Build focused code generation prompt
            prompt = self._build_component_generation_prompt(structured_data)
            
            # Use OpenRouter DeepSeek for code generation
            if self.openrouter_api_key:
                try:
                    response = await self._call_openrouter(prompt, "deepseek/deepseek-v2.5")
                    component_code = self._extract_component_code(response.content)
                    
                    # Critical validation gate - no code passes without validation
                    await self._validate_jsx_code(component_code)
                    logger.info("Successfully generated and validated React component with OpenRouter")
                    return component_code
                    
                except InvalidJSXError:
                    logger.warning("OpenRouter generated invalid JSX. Trying Gemini fallback...")
                except Exception as e:
                    logger.warning(f"OpenRouter failed: {e}. Trying Gemini fallback...")
            
            # Fallback to Gemini for code generation
            if self.gemini_api_key:
                try:
                    response = await self._call_gemini(prompt)
                    component_code = self._extract_component_code(response.content)
                    
                    # Validate fallback code
                    await self._validate_jsx_code(component_code)
                    logger.info("Successfully generated and validated React component with Gemini")
                    return component_code
                    
                except InvalidJSXError:
                    logger.error("Gemini also generated invalid JSX. Raising validation error.")
                    raise
                except Exception as e:
                    logger.warning(f"Gemini fallback failed: {e}")
            
            # If all providers fail validation, raise error
            raise InvalidJSXError("All providers failed to generate valid JSX code")
            
        except InvalidJSXError:
            raise
        except Exception as e:
            logger.error(f"React component generation failed: {e}")
            raise HTTPException(
                status_code=502,
                detail=f"Failed to generate React component: {str(e)}"
            )
    
    async def _generate_component_fallback(self, structured_data: Dict[str, Any]) -> str:
        """
        Generate React component using Google Gemini as fallback.
        
        Args:
            structured_data: Portfolio data structure from data analysis stage
            
        Returns:
            Validated React component code string
            
        Raises:
            InvalidJSXError: If generated code fails validation
        """
        try:
            # Build component generation prompt for Gemini
            prompt = self._build_component_generation_prompt(structured_data)
            
            # Use Gemini for fallback component generation
            if self.gemini_api_key:
                response = await self._call_gemini(prompt)
                component_code = self._extract_component_code(response.content)
                
                # Validate the generated code
                await self._validate_jsx_code(component_code)
                return component_code
            else:
                raise Exception("Google Gemini API key not available for fallback")
                
        except InvalidJSXError:
            raise
        except Exception as e:
            logger.error(f"Component fallback generation failed: {e}")
            raise
    
    async def run_system_fallback(self, github_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Emergency fallback using Groq with reduced scope to stay within token limits.
        
        Args:
            github_data: GitHub profile and repository data
            
        Returns:
            Dictionary containing both structured data and component code
            
        Raises:
            HTTPException: If even emergency fallback fails
        """
        try:
            logger.info("Running emergency system fallback with Groq")
            
            # Build simplified prompt for single-shot generation
            simplified_prompt = self._build_emergency_prompt(github_data)
            
            response = await self._call_groq(simplified_prompt)
            
            # Parse combined response
            fallback_data = self._parse_emergency_response(response.content)
            
            # Validate any generated component code
            if 'component_code' in fallback_data:
                await self._validate_jsx_code(fallback_data['component_code'])
            
            logger.info("Emergency fallback completed successfully")
            return fallback_data
            
        except Exception as e:
            logger.error(f"Emergency fallback failed: {e}")
            raise HTTPException(
                status_code=502,
                detail=f"All generation methods failed including emergency fallback: {str(e)}"
            )
    
    async def _call_gemini(self, prompt: str) -> AIResponse:
        """Call Google Gemini API."""
        headers = {"Content-Type": "application/json"}
        
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "maxOutputTokens": 8192,
                "temperature": 0.7
            }
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.gemini_url}?key={self.gemini_api_key}",
                headers=headers,
                json=payload
            )
            
            if response.status_code == 200:
                data = response.json()
                content = data['candidates'][0]['content']['parts'][0]['text']
                return AIResponse(content=content, provider=AIProvider.GOOGLE_GEMINI)
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Gemini API error: {response.text}"
                )
    
    async def _call_openrouter(self, prompt: str, model: str) -> AIResponse:
        """Call OpenRouter API."""
        headers = {
            "Authorization": f"Bearer {self.openrouter_api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 8192,
            "temperature": 0.7
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                self.openrouter_url,
                headers=headers,
                json=payload
            )
            
            if response.status_code == 200:
                data = response.json()
                content = data['choices'][0]['message']['content']
                return AIResponse(content=content, provider=AIProvider.OPENROUTER_DEEPSEEK)
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"OpenRouter API error: {response.text}"
                )
    
    async def _call_groq(self, prompt: str) -> AIResponse:
        """Call Groq API for emergency fallback."""
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "llama-3.1-8b-instant",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 4096,
            "temperature": 0.7
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                self.groq_url,
                headers=headers,
                json=payload
            )
            
            if response.status_code == 200:
                data = response.json()
                content = data['choices'][0]['message']['content']
                return AIResponse(content=content, provider=AIProvider.GROQ_FALLBACK)
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Groq API error: {response.text}"
                )
    
    def _build_data_analysis_prompt(self, github_data: Dict[str, Any]) -> str:
        """Build comprehensive data analysis prompt for large-context models."""
        profile = github_data.get('profile', {})
        repositories = github_data.get('repositories', [])
        
        prompt = f"""Analyze this GitHub profile and generate structured portfolio data.

PROFILE DATA:
{json.dumps(profile, indent=2)}

REPOSITORIES ({len(repositories)} total):
{json.dumps(repositories[:10], indent=2)}

Generate a JSON response with this exact structure:
{{
    "personal_info": {{
        "name": "Full name",
        "title": "Professional title",
        "bio": "Compelling 2-3 sentence bio",
        "location": "Location",
        "email": "Contact email if available",
        "website": "Personal website if available"
    }},
    "skills": {{
        "primary": ["Primary technical skills"],
        "secondary": ["Secondary skills"],
        "tools": ["Development tools and frameworks"]
    }},
    "projects": [
        {{
            "name": "Project name",
            "description": "Compelling project description",
            "technologies": ["Tech stack"],
            "highlights": ["Key achievements"],
            "github_url": "Repository URL",
            "demo_url": "Live demo if available"
        }}
    ],
    "achievements": [
        "Notable achievements derived from repository analysis"
    ],
    "experience_summary": "Professional experience summary based on project history"
}}

Return only valid JSON, no markdown or extra text."""
        
        return prompt
    
    def _build_component_generation_prompt(self, structured_data: Dict[str, Any]) -> str:
        """Build focused React component generation prompt."""
        return f"""Generate a modern React portfolio component using this data:

{json.dumps(structured_data, indent=2)}

Requirements:
- Use React functional component with hooks
- Style with Tailwind CSS only
- Responsive design (mobile-first)
- Professional and modern design
- Include all sections: header, about, skills, projects, contact
- Smooth animations and transitions
- Export as default component named 'Portfolio'

Return ONLY the complete React component code, no explanations or markdown blocks."""
    
    def _build_emergency_prompt(self, github_data: Dict[str, Any]) -> str:
        """Build simplified prompt for emergency fallback."""
        profile = github_data.get('profile', {})
        top_repos = github_data.get('repositories', [])[:3]  # Limit to top 3 repos
        
        return f"""Create a simple portfolio JSON and React component from this data:

Profile: {json.dumps(profile)}
Top Repositories: {json.dumps(top_repos)}

Generate a JSON response with:
1. "structured_data": Portfolio content object
2. "component_code": Simple React component string

Keep it minimal to avoid token limits. Return only JSON."""
    
    def _parse_structured_response(self, response: str) -> Dict[str, Any]:
        """Parse and validate structured data response."""
        try:
            # Clean response
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.endswith('```'):
                response = response[:-3]
            
            data = json.loads(response)
            
            # Validate required structure
            required_keys = ['personal_info', 'skills', 'projects']
            if not all(key in data for key in required_keys):
                raise ValueError("Missing required data structure keys")
            
            return data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse structured response: {e}")
            raise ValueError(f"Invalid JSON response: {e}")
    
    def _extract_component_code(self, response: str) -> str:
        """Extract clean React component code from AI response."""
        response = response.strip()
        
        # Remove markdown code blocks
        if '```' in response:
            lines = response.split('\n')
            start_idx = None
            end_idx = None
            
            for i, line in enumerate(lines):
                if line.strip().startswith('```') and start_idx is None:
                    start_idx = i
                elif line.strip().startswith('```') and start_idx is not None:
                    end_idx = i
                    break
            
            if start_idx is not None and end_idx is not None:
                response = '\n'.join(lines[start_idx + 1:end_idx])
        
        return response.strip()
    
    def _parse_emergency_response(self, response: str) -> Dict[str, Any]:
        """Parse emergency fallback response."""
        try:
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.endswith('```'):
                response = response[:-3]
            
            return json.loads(response)
            
        except json.JSONDecodeError:
            # If JSON parsing fails, create minimal structure
            return {
                "structured_data": {
                    "personal_info": {"name": "Developer", "title": "Software Engineer"},
                    "skills": {"primary": ["JavaScript", "React"]},
                    "projects": []
                },
                "component_code": self._generate_minimal_component()
            }
    
    async def _generate_minimal_structured_data(self, github_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate minimal structured data when all providers fail."""
        profile = github_data.get('profile', {})
        repos = github_data.get('repositories', [])
        
        return {
            "personal_info": {
                "name": profile.get('name') or profile.get('login', 'Developer'),
                "title": "Software Developer",
                "bio": profile.get('bio') or "Passionate software developer",
                "location": profile.get('location', ''),
                "website": profile.get('blog', '')
            },
            "skills": {
                "primary": list(set([repo.get('language') for repo in repos[:10] if repo.get('language')]))[:8],
                "secondary": [],
                "tools": ["Git", "GitHub"]
            },
            "projects": [
                {
                    "name": repo.get('name', 'Project'),
                    "description": repo.get('description') or 'No description available',
                    "technologies": [repo.get('language')] if repo.get('language') else [],
                    "highlights": [],
                    "github_url": repo.get('html_url', ''),
                    "demo_url": ""
                }
                for repo in repos[:6]
            ],
            "achievements": [],
            "experience_summary": "Experienced developer with multiple projects on GitHub"
        }
    
    def _generate_minimal_component(self) -> str:
        """Generate minimal React component for emergency fallback."""
        return '''import React from 'react';

const Portfolio = () => {
    return (
        <div className="min-h-screen bg-gray-50">
            <header className="py-16 text-center">
                <h1 className="text-4xl font-bold text-gray-900">Developer Portfolio</h1>
                <p className="text-gray-600 mt-4">Software Engineer & Developer</p>
            </header>
            <main className="max-w-4xl mx-auto px-4 py-8">
                <section className="bg-white rounded-lg shadow p-6">
                    <h2 className="text-2xl font-bold mb-4">About</h2>
                    <p className="text-gray-700">Passionate software developer with experience in modern web technologies.</p>
                </section>
            </main>
        </div>
    );
};

export default Portfolio;'''
    
    async def _validate_jsx_code(self, code: str) -> None:
        """
        Validate JSX code using the external Node.js validator service.
        
        Args:
            code: React component code to validate
            
        Raises:
            InvalidJSXError: If code fails validation
        """
        from ..utils.code_validator import is_valid_jsx
        
        is_valid = await is_valid_jsx(code)
        if not is_valid:
            raise InvalidJSXError("Generated JSX code failed syntax validation")


# Global instance
multi_provider_manager = MultiProviderManager()
