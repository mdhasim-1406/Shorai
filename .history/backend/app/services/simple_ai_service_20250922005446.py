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
    
    async def generate_portfolio_with_fallback(
        self, 
        github_data: Optional[Dict[str, Any]] = None, 
        linkedin_data: Optional[Dict[str, Any]] = None,
        style: str = "professional"
    ) -> str:
        """
        Generate portfolio component with validation-aware retry logic and guaranteed fallback.
        Implements the critical "Code Sanity" protocol.
        
        Args:
            github_data: GitHub profile and repository data
            linkedin_data: Parsed LinkedIn resume data
            style: Portfolio style preference
            
        Returns:
            React component code (AI-generated or static fallback)
        """
        async with self.semaphore:
            try:
                return await self._generate_and_validate_component(github_data, linkedin_data, style)
            except Exception as e:
                logger.warning(f"All AI generation attempts failed: {str(e)}. Using static fallback.")
                return self._generate_static_fallback(github_data, linkedin_data, style)
    
    async def _generate_and_validate_component(
        self,
        github_data: Optional[Dict[str, Any]] = None,
        linkedin_data: Optional[Dict[str, Any]] = None,
        style: str = "professional"
    ) -> str:
        """
        Generate React component with validation and retry logic.
        
        Args:
            github_data: GitHub profile data
            linkedin_data: LinkedIn resume data
            style: Portfolio style
            
        Returns:
            Validated React component code
            
        Raises:
            HTTPException: If all validation attempts fail
        """
        from ..utils.prompt_factory import build_generation_prompt
        from ..utils.code_validator import is_valid_jsx, extract_component_from_response, get_validation_errors
        
        base_prompt = build_generation_prompt(
            github_data=github_data,
            linkedin_data=linkedin_data,
            style=style
        )
        
        corrective_prompt_addition = """

CRITICAL: The previous attempt failed due to a syntax error. Please regenerate the React component, paying strict attention to:
1. Closing all JSX tags properly
2. Ensuring correct JavaScript syntax
3. Proper React import statements
4. Valid export default statement
5. Correct JSX attribute syntax (className, not class)
6. Proper function/component declaration syntax

Return ONLY the complete, valid React component code with no explanations or markdown."""

        max_attempts = 3
        
        for attempt in range(max_attempts):
            try:
                # Build prompt for this attempt
                if attempt == 0:
                    prompt = base_prompt
                else:
                    prompt = base_prompt + corrective_prompt_addition
                    logger.info(f"Retry attempt {attempt + 1} with corrective prompt")
                
                # Generate code with AI
                response = await self._make_ai_request(prompt, max_tokens=8000)
                
                # Extract and clean component code
                component_code = extract_component_from_response(response)
                
                # Validate JSX syntax
                if is_valid_jsx(component_code):
                    logger.info(f"Successfully generated valid JSX on attempt {attempt + 1}")
                    return component_code
                else:
                    validation_error = get_validation_errors(component_code)
                    logger.warning(f"Attempt {attempt + 1} failed JSX validation: {validation_error}")
                    
                    # If this is the last attempt, log the invalid code for debugging
                    if attempt == max_attempts - 1:
                        logger.error(f"Final attempt failed. Invalid code sample: {component_code[:200]}...")
                        
            except Exception as e:
                logger.error(f"Attempt {attempt + 1} failed with exception: {str(e)}")
                if attempt == max_attempts - 1:
                    raise e
        
        # If we get here, all attempts failed validation
        raise HTTPException(
            status_code=502,
            detail="Failed to generate valid component code after multiple attempts with syntax validation."
        )
    
    def _clean_react_response(self, response: str) -> str:
        """Clean AI response to extract pure React component code."""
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
    
    def _generate_static_fallback(
        self, 
        github_data: Optional[Dict[str, Any]] = None,
        linkedin_data: Optional[Dict[str, Any]] = None,
        style: str = "professional"
    ) -> str:
        """
        Generate static fallback portfolio when AI is unavailable.
        
        Args:
            github_data: GitHub profile data
            linkedin_data: LinkedIn resume data 
            style: Portfolio style
            
        Returns:
            Static React component code
        """
        from ..utils.prompt_factory import get_style_specific_classes
        
        # Get style-specific CSS classes
        style_classes = get_style_specific_classes(style)
        
        # Extract data with safe defaults
        name = "Professional Developer"
        bio = "Experienced software developer with a passion for creating innovative solutions."
        location = "Location not specified"
        avatar_url = ""
        skills = ["JavaScript", "React", "Node.js", "Python", "Git"]
        projects = []
        experience = []
        
        if github_data and 'profile' in github_data:
            profile = github_data['profile']
            name = profile.get('name') or profile.get('login', name)
            bio = profile.get('bio') or bio
            location = profile.get('location') or location
            avatar_url = profile.get('avatar_url', "")
            
            # Extract skills from repositories
            if 'repositories' in github_data:
                repo_languages = []
                for repo in github_data['repositories'][:10]:
                    if repo.get('language'):
                        repo_languages.append(repo['language'])
                if repo_languages:
                    skills = list(set(repo_languages))[:8]  # Unique languages
                
                # Create projects from repos
                for repo in github_data['repositories'][:6]:
                    projects.append({
                        'name': repo.get('name', 'Unknown Project'),
                        'description': repo.get('description') or 'No description available',
                        'language': repo.get('language', 'N/A'),
                        'stars': repo.get('stargazers_count', 0),
                        'url': repo.get('html_url', '#')
                    })
        
        if linkedin_data:
            if 'experience' in linkedin_data:
                experience = linkedin_data['experience'][:5]
            if 'skills' in linkedin_data:
                # Merge GitHub and LinkedIn skills
                linkedin_skills = linkedin_data['skills'][:10]
                skills = list(set(skills + linkedin_skills))[:12]
        
        # Generate static React component
        component = f'''import React from 'react';

const Portfolio = () => {{
  const personalInfo = {{
    name: "{name}",
    bio: "{bio}",
    location: "{location}",
    avatar: "{avatar_url}"
  }};

  const skills = {json.dumps(skills)};
  
  const projects = {json.dumps(projects, indent=4)};
  
  const experience = {json.dumps(experience, indent=4)};

  return (
    <div className="{style_classes['background']} min-h-screen">
      {{/* Header Section */}}
      <header className="py-16 px-4 text-center">
        <div className="max-w-4xl mx-auto">
          {{personalInfo.avatar && (
            <img 
              src={{personalInfo.avatar}} 
              alt={{personalInfo.name}}
              className="w-32 h-32 rounded-full mx-auto mb-6 shadow-lg"
            />
          )}}
          <h1 className="{style_classes['text_primary']} text-5xl font-bold mb-4">
            {{personalInfo.name}}
          </h1>
          <p className="{style_classes['text_secondary']} text-xl mb-4 max-w-2xl mx-auto">
            {{personalInfo.bio}}
          </p>
          <p className="{style_classes['accent']} text-lg flex items-center justify-center">
            <svg className="w-5 h-5 mr-2" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M5.05 4.05a7 7 0 119.9 9.9L10 18.9l-4.95-4.95a7 7 0 010-9.9zM10 11a2 2 0 100-4 2 2 0 000 4z" clipRule="evenodd" />
            </svg>
            {{personalInfo.location}}
          </p>
        </div>
      </header>

      {{/* Skills Section */}}
      <section className="py-16 px-4">
        <div className="max-w-6xl mx-auto">
          <h2 className="{style_classes['text_primary']} text-3xl font-bold text-center mb-12">
            Technical Skills
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {{skills.map((skill, index) => (
              <div key={{index}} className="{style_classes['card']} p-4 rounded-lg text-center hover:shadow-lg transition-all duration-300">
                <span className="{style_classes['text_primary']} font-medium">{{skill}}</span>
              </div>
            ))}}
          </div>
        </div>
      </section>

      {{/* Projects Section */}}
      {{projects.length > 0 && (
        <section className="py-16 px-4 bg-gray-50">
          <div className="max-w-6xl mx-auto">
            <h2 className="{style_classes['text_primary']} text-3xl font-bold text-center mb-12">
              Featured Projects
            </h2>
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
              {{projects.map((project, index) => (
                <div key={{index}} className="{style_classes['card']} p-6 rounded-lg hover:shadow-xl transition-all duration-300">
                  <h3 className="{style_classes['text_primary']} text-xl font-bold mb-3">{{project.name}}</h3>
                  <p className="{style_classes['text_secondary']} mb-4">{{project.description}}</p>
                  <div className="flex items-center justify-between">
                    <span className="{style_classes['accent']} text-sm font-medium">{{project.language}}</span>
                    <div className="flex items-center space-x-4">
                      {{project.stars > 0 && (
                        <span className="{style_classes['text_secondary']} text-sm flex items-center">
                          <svg className="w-4 h-4 mr-1" fill="currentColor" viewBox="0 0 20 20">
                            <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                          </svg>
                          {{project.stars}}
                        </span>
                      )}}
                      <a 
                        href={{project.url}} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        className="{style_classes['accent']} hover:underline text-sm font-medium"
                      >
                        View Code →
                      </a>
                    </div>
                  </div>
                </div>
              ))}}
            </div>
          </div>
        </section>
      )}}

      {{/* Experience Section */}}
      {{experience.length > 0 && (
        <section className="py-16 px-4">
          <div className="max-w-4xl mx-auto">
            <h2 className="{style_classes['text_primary']} text-3xl font-bold text-center mb-12">
              Experience
            </h2>
            <div className="space-y-8">
              {{experience.map((exp, index) => (
                <div key={{index}} className="{style_classes['card']} p-6 rounded-lg">
                  <p className="{style_classes['text_primary']} text-lg">{{exp}}</p>
                </div>
              ))}}
            </div>
          </div>
        </section>
      )}}

      {{/* Contact Section */}}
      <footer className="py-16 px-4 {style_classes['background']}">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="{style_classes['text_primary']} text-3xl font-bold mb-8">
            Get In Touch
          </h2>
          <p className="{style_classes['text_secondary']} text-lg mb-8">
            I'm always interested in hearing about new opportunities and projects.
          </p>
          <div className="flex justify-center space-x-6">
            <a 
              href="mailto:contact@example.com" 
              className="{style_classes['button']} px-6 py-3 rounded-lg font-medium transition-all duration-300"
            >
              Email Me
            </a>
            <a 
              href="https://github.com" 
              target="_blank" 
              rel="noopener noreferrer"
              className="{style_classes['button']} px-6 py-3 rounded-lg font-medium transition-all duration-300"
            >
              GitHub
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}};

export default Portfolio;'''
        
        logger.info(f"Generated static {style} portfolio fallback")
        return component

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
