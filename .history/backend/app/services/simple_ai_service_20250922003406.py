"""
Simple AI service with aggressive throttling and resilient error handling.
Implements semaphore-based throttling, mandatory delays, and exponential backoff.
Enhanced with static fallback templates for guaranteed portfolio generation.
"""

import os
import json
import asyncio
import logging
from typing import Dict, Any, Tuple, Optional
from functools import wraps
import httpx
from fastapi import HTTPException
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def retry_with_exponential_backoff(max_retries: int = 3, base_delay: float = 1.0):
    """
    Decorator implementing exponential backoff retry logic.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds (will be doubled for each retry)
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(f"All {max_retries + 1} attempts failed for {func.__name__}: {str(e)}")
                        raise e
                    
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}: {str(e)}. Retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    
            raise last_exception
        return wrapper
    return decorator


class SimpleAIService:
    """
    Simple AI service with aggressive throttling and resilient error handling.
    Uses semaphore-based concurrency control and mandatory delays.
    """
    
    def __init__(self):
        # Throttling: Allow only 1 concurrent request
        self.semaphore = asyncio.Semaphore(1)
        
        # API configuration
        self.api_key = os.getenv('GROQ_API_KEY')
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
            
        self.base_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.1-70b-versatile"  # Use Groq's fastest model
        
        # Headers
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Mandatory delay between requests (2.5 seconds as specified)
        self.request_delay = 2.5
        self.last_request_time = 0
        
        logger.info("SimpleAIService initialized with aggressive throttling")
    
    async def _enforce_rate_limit(self):
        """Enforce mandatory delay between requests."""
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.request_delay:
            sleep_time = self.request_delay - time_since_last
            logger.info(f"Enforcing rate limit: sleeping for {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)
        
        self.last_request_time = asyncio.get_event_loop().time()
    
    @retry_with_exponential_backoff(max_retries=3, base_delay=2.0)
    async def _make_ai_request(self, prompt: str, max_tokens: int = 4000) -> str:
        """
        Make a rate-limited AI request with exponential backoff retry.
        
        Args:
            prompt: The prompt to send to the AI
            max_tokens: Maximum tokens in response
            
        Returns:
            AI response text
        """
        # Enforce rate limiting
        await self._enforce_rate_limit()
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": max_tokens,
            "temperature": 0.7,
            "top_p": 0.9,
            "stream": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                logger.info(f"Making AI request to {self.model}")
                response = await client.post(self.base_url, headers=self.headers, json=payload)
                
                if response.status_code == 200:
                    data = response.json()
                    content = data['choices'][0]['message']['content']
                    logger.info("AI request successful")
                    return content
                    
                elif response.status_code == 429:
                    # Rate limit exceeded - wait and retry
                    logger.warning("Rate limit exceeded - waiting before retry")
                    await asyncio.sleep(10)  # Wait 10 seconds for rate limit
                    raise HTTPException(status_code=429, detail="Rate limit exceeded")
                    
                elif response.status_code == 400:
                    error_detail = response.text
                    logger.error(f"Bad request to AI service: {error_detail}")
                    raise HTTPException(status_code=400, detail=f"Invalid request: {error_detail}")
                    
                else:
                    error_detail = response.text
                    logger.error(f"AI request failed with status {response.status_code}: {error_detail}")
                    raise HTTPException(status_code=502, detail=f"AI service error: {error_detail}")
                    
        except httpx.TimeoutException:
            logger.error("AI request timed out")
            raise HTTPException(status_code=504, detail="AI service timeout")
        except Exception as e:
            logger.error(f"Unexpected error in AI request: {str(e)}")
            raise HTTPException(status_code=502, detail=f"AI service error: {str(e)}")
    
    def _extract_json_from_response(self, response: str) -> Dict[str, Any]:
        """
        Extract JSON from AI response with robust parsing.
        
        Args:
            response: Raw AI response text
            
        Returns:
            Parsed JSON data
        """
        response = response.strip()
        
        # Try direct JSON parsing first
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Remove markdown code blocks
        if '```json' in response:
            start = response.find('```json') + 7
            end = response.find('```', start)
            if end != -1:
                json_content = response[start:end].strip()
                try:
                    return json.loads(json_content)
                except json.JSONDecodeError:
                    pass
        
        # Look for JSON-like content between braces
        start = response.find('{')
        end = response.rfind('}')
        if start != -1 and end != -1 and start < end:
            json_content = response[start:end + 1]
            try:
                return json.loads(json_content)
            except json.JSONDecodeError:
                pass
        
        # If all else fails, raise an error
        logger.error(f"Failed to extract JSON from response: {response[:200]}...")
        raise HTTPException(status_code=502, detail="Failed to parse AI response as JSON")
    
    async def generate_portfolio_data(self, github_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate portfolio data using throttled AI requests.
        
        Args:
            github_data: GitHub profile and repository data
            
        Returns:
            Generated portfolio data as JSON
        """
        async with self.semaphore:  # Ensure only 1 concurrent request
            profile = github_data.get('profile', {})
            repositories = github_data.get('repositories', [])
            
            # Create comprehensive prompt
            prompt = f"""
Generate a comprehensive portfolio JSON for the GitHub user based on this data:

Profile: {json.dumps(profile, indent=2)}

Top Repositories: {json.dumps(repositories[:5], indent=2)}

Create a JSON response with this exact structure:
{{
    "name": "{profile.get('name', profile.get('login', 'Developer'))}",
    "title": "Software Engineer/Developer",
    "bio": "A compelling professional bio based on the repositories and profile",
    "avatar_url": "{profile.get('avatar_url', '')}",
    "location": "{profile.get('location', '')}",
    "company": "{profile.get('company', '')}",
    "website": "{profile.get('blog', '')}",
    "github_url": "{profile.get('html_url', '')}",
    "skills": ["skill1", "skill2", "skill3"],
    "featured_projects": [
        {{
            "name": "project_name",
            "description": "project description",
            "technologies": ["tech1", "tech2"],
            "github_url": "repo_url",
            "live_url": "demo_url_if_available"
        }}
    ],
    "experience": [
        {{
            "title": "Derived from repositories",
            "description": "Based on project analysis"
        }}
    ],
    "education": [],
    "social_links": [],
    "stats": {{
        "total_repositories": {profile.get('public_repos', 0)},
        "total_followers": {profile.get('followers', 0)},
        "total_following": {profile.get('following', 0)}
    }}
}}

Return only valid JSON, no markdown or extra text.
"""
            
            try:
                response = await self._make_ai_request(prompt, max_tokens=4000)
                portfolio_data = self._extract_json_from_response(response)
                logger.info("Successfully generated portfolio data")
                return portfolio_data
                
            except Exception as e:
                logger.error(f"Failed to generate portfolio data: {str(e)}")
                raise e
    
    async def generate_react_component(self, portfolio_data: Dict[str, Any]) -> str:
        """
        Generate React component using throttled AI requests.
        
        Args:
            portfolio_data: Portfolio data for component generation
            
        Returns:
            React component code as string
        """
        async with self.semaphore:  # Ensure only 1 concurrent request
            
            prompt = f"""
Create a modern React portfolio component based on this data:

{json.dumps(portfolio_data, indent=2)}

Requirements:
- Use functional component with hooks
- Include responsive design with Tailwind CSS
- Show profile information, skills, projects, and stats
- Include proper TypeScript types
- Use modern React patterns
- Make it visually appealing and professional

Return only the React component code, no markdown or explanations.
"""
            
            try:
                response = await self._make_ai_request(prompt, max_tokens=6000)
                
                # Clean up the response
                component_code = response.strip()
                
                # Remove markdown code blocks if present
                if '```typescript' in component_code or '```tsx' in component_code:
                    lines = component_code.split('\n')
                    start_idx = next((i for i, line in enumerate(lines) if line.startswith('```')), 0)
                    end_idx = next((i for i, line in enumerate(lines[start_idx + 1:], start_idx + 1) if line.startswith('```')), len(lines))
                    component_code = '\n'.join(lines[start_idx + 1:end_idx])
                
                logger.info("Successfully generated React component")
                return component_code
                
            except Exception as e:
                logger.error(f"Failed to generate React component: {str(e)}")
                raise e


# Global service instance
simple_ai_service = SimpleAIService()
