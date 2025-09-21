"""
AI service for generating portfolio content using multi-provider system.
Legacy wrapper maintaining backward compatibility while using new multi-provider backend.
"""

import os
import json
import asyncio
from typing import Dict, Any, Tuple
import httpx
from fastapi import HTTPException
import logging
from dotenv import load_dotenv

from .multi_provider_ai import multi_provider_manager, TaskType
from ..prompts import get_portfolio_data_prompt, get_react_component_prompt, get_system_prompt

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GroqService:
    """
    Legacy GroqService class for backward compatibility.
    Now internally uses the multi-provider system.
    """
    
    def __init__(self):
        """Initialize with legacy configuration for backward compatibility."""
        # Legacy properties for compatibility
        self.api_key = os.getenv('GROQ_API_KEY')
        self.base_url = os.getenv('GROQ_API_BASE_URL', 'https://api.groq.com')
        self.timeout = int(os.getenv('REQUEST_TIMEOUT', '30'))
        
        # Model configuration (kept for compatibility)
        self.model = 'qwen/qwen2.5-coder-32b-instruct'
        self.max_tokens = 4000
        self.temperature = 0.7
        
        # Headers for compatibility
        self.headers = {
            'Authorization': f'Bearer {self.api_key}' if self.api_key else '',
            'Content-Type': 'application/json'
        }
        
        logger.info("GroqService initialized with multi-provider backend")
    
    async def _make_groq_request(self, messages: list, max_tokens: int = None) -> str:
        """
        Legacy method for backward compatibility.
        Now routes through multi-provider system.
        """
        try:
            response = await multi_provider_manager.generate_content_with_fallback(
                messages,
                TaskType.TEXT_PROCESSING,
                max_tokens=max_tokens or self.max_tokens,
                temperature=self.temperature
            )
            return response
            
        except Exception as e:
            # Convert multi-provider exceptions to legacy format
            if "rate limit" in str(e).lower():
                raise HTTPException(
                    status_code=429,
                    detail="AI API rate limit exceeded. Please try again later."
                )
            elif "invalid" in str(e).lower() and "key" in str(e).lower():
                raise HTTPException(
                    status_code=401,
                    detail="Invalid AI API key"
                )
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"AI API error: {str(e)}"
                )
    
    def _extract_json_from_response(self, response_text: str) -> Dict[str, Any]:
        """
        Legacy method for backward compatibility.
        Routes to multi-provider implementation.
        """
        return multi_provider_manager._extract_json_from_response(response_text)
    
    async def generate_portfolio_data(self, github_profile: Dict[str, Any], repositories: list) -> Dict[str, Any]:
        """
        Legacy method for backward compatibility.
        Routes to multi-provider implementation.
        """
        try:
            return await multi_provider_manager.generate_portfolio_data(github_profile, repositories)
        except Exception as e:
            logger.error(f"Error in legacy generate_portfolio_data: {str(e)}")
            raise
    
    async def generate_react_component(self, portfolio_data: Dict[str, Any]) -> str:
        """
        Legacy method for backward compatibility.
        Routes to multi-provider implementation.
        """
        try:
            return await multi_provider_manager.generate_react_component(portfolio_data)
        except Exception as e:
            logger.error(f"Error in legacy generate_react_component: {str(e)}")
            raise
    
    async def generate_complete_portfolio(
        self, 
        github_profile: Dict[str, Any], 
        repositories: list
    ) -> Tuple[Dict[str, Any], str]:
        """
        Legacy method for backward compatibility.
        Routes to multi-provider implementation.
        """
        try:
            return await multi_provider_manager.generate_complete_portfolio(github_profile, repositories)
        except Exception as e:
            logger.error(f"Error in legacy generate_complete_portfolio: {str(e)}")
            raise
    
    async def _generate_separately(
        self, 
        github_profile: Dict[str, Any], 
        repositories: list
    ) -> Tuple[Dict[str, Any], str]:
        """
        Legacy fallback method for backward compatibility.
        Routes to multi-provider implementation.
        """
        logger.info("Using legacy separate generation method")
        
        # Generate both using multi-provider system
        portfolio_data = await self.generate_portfolio_data(github_profile, repositories)
        component_code = await self.generate_react_component(portfolio_data)
        
        return portfolio_data, component_code


# Global service instance for backward compatibility
groq_service = GroqService()

import os
import json
import asyncio
from typing import Dict, Any, Tuple
import httpx
from fastapi import HTTPException
import logging
from dotenv import load_dotenv

from ..prompts import get_portfolio_data_prompt, get_react_component_prompt, get_system_prompt

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GroqService:
    """Service for interacting with Groq API for AI-powered portfolio generation."""
    
    def __init__(self):
        self.api_key = os.getenv('GROQ_API_KEY')
        self.base_url = os.getenv('GROQ_API_BASE_URL', 'https://api.groq.com')
        self.timeout = int(os.getenv('REQUEST_TIMEOUT', '30'))
        
        if not self.api_key:
            logger.error("GROQ_API_KEY not found in environment variables")
            raise ValueError("GROQ_API_KEY is required")
        
        self.headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        # Model configuration
        self.model = 'openai/gpt-oss-20b'  # OpenAI GPT-OSS-20B model for portfolio generation
        self.max_tokens = 4000
        self.temperature = 0.7  # Balance between creativity and consistency
    
    async def _make_groq_request(self, messages: list, max_tokens: int = None) -> str:
        """
        Make a request to the Groq API.
        
        Args:
            messages: List of message objects for the chat
            max_tokens: Maximum tokens for response
            
        Returns:
            Generated text response
            
        Raises:
            HTTPException: If API request fails
        """
        url = f"{self.base_url}/openai/v1/chat/completions"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": self.temperature,
            "top_p": 1,
            "stream": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info(f"Making Groq API request with model: {self.model}")
                response = await client.post(url, headers=self.headers, json=payload)
                
                if response.status_code == 401:
                    raise HTTPException(
                        status_code=401,
                        detail="Invalid Groq API key"
                    )
                elif response.status_code == 429:
                    raise HTTPException(
                        status_code=429,
                        detail="Groq API rate limit exceeded. Please try again later."
                    )
                elif response.status_code == 400:
                    error_detail = response.json().get('error', {}).get('message', 'Bad request')
                    raise HTTPException(
                        status_code=400,
                        detail=f"Groq API error: {error_detail}"
                    )
                elif response.status_code != 200:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Groq API error: {response.status_code}"
                    )
                
                response_data = response.json()
                
                if 'choices' not in response_data or not response_data['choices']:
                    raise HTTPException(
                        status_code=502,
                        detail="Invalid response from Groq API"
                    )
                
                generated_text = response_data['choices'][0]['message']['content']
                logger.info("Successfully received response from Groq API")
                
                return generated_text.strip()
                
        except httpx.TimeoutException:
            logger.error("Timeout while calling Groq API")
            raise HTTPException(
                status_code=504,
                detail="Groq API request timed out"
            )
        except httpx.RequestError as e:
            logger.error(f"Request error while calling Groq API: {str(e)}")
            raise HTTPException(
                status_code=502,
                detail="Failed to connect to Groq API"
            )
    
    def _extract_json_from_response(self, response_text: str) -> Dict[str, Any]:
        """
        Extract JSON from AI response, handling various formatting issues.
        
        Args:
            response_text: Raw response from AI model
            
        Returns:
            Parsed JSON dictionary
            
        Raises:
            json.JSONDecodeError: If JSON cannot be extracted
        """
        import re
        
        # Remove any leading/trailing whitespace
        text = response_text.strip()
        
        # Try to parse directly first
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Remove any <think> tags or similar
        text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
        text = re.sub(r'<reasoning>.*?</reasoning>', '', text, flags=re.DOTALL)
        text = text.strip()
        
        # Try again after removing think tags
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Try to extract JSON from markdown code blocks
        json_patterns = [
            r'```(?:json)?\s*(\{.*?\})\s*```',
            r'```(?:json)?\s*(\[.*?\])\s*```',
            r'`(\{.*?\})`',
            r'(\{.*\})',
            r'(\[.*\])'
        ]
        
        for pattern in json_patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    continue
        
        # If all else fails, try to find JSON-like content
        # Look for content between first { and last }
        first_brace = text.find('{')
        last_brace = text.rfind('}')
        
        if first_brace != -1 and last_brace != -1 and first_brace < last_brace:
            try:
                potential_json = text[first_brace:last_brace + 1]
                return json.loads(potential_json)
            except json.JSONDecodeError:
                pass
        
        # Final attempt: try to clean up common issues
        cleaned_text = text.replace('\n', ' ').replace('\t', ' ')
        cleaned_text = re.sub(r'\s+', ' ', cleaned_text)
        
        try:
            return json.loads(cleaned_text)
        except json.JSONDecodeError:
            raise json.JSONDecodeError(f"Could not extract valid JSON from response", text, 0)

    async def generate_portfolio_data(self, github_profile: Dict[str, Any], repositories: list) -> Dict[str, Any]:
        """
        Generate structured portfolio data from GitHub information with retry logic.
        
        Args:
            github_profile: GitHub user profile data
            repositories: List of user repositories
            
        Returns:
            Structured portfolio data dictionary
            
        Raises:
            HTTPException: If generation fails or response is invalid
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                # Create the prompt for portfolio data generation
                data_prompt = get_portfolio_data_prompt(github_profile, repositories)
                
                messages = [
                    {"role": "system", "content": get_system_prompt()},
                    {"role": "user", "content": data_prompt}
                ]
                
                # Generate portfolio data
                response_text = await self._make_groq_request(messages, max_tokens=2000)
                
                # Parse JSON response with robust extraction
                try:
                    portfolio_data = self._extract_json_from_response(response_text)
                    logger.info("Successfully generated and parsed portfolio data")
                    return portfolio_data
                    
                except json.JSONDecodeError as e:
                    logger.error(f"Attempt {attempt + 1}: Failed to parse portfolio data JSON: {str(e)}")
                    logger.error(f"Raw response: {response_text[:500]}...")
                    
                    if attempt == max_retries - 1:
                        raise HTTPException(
                            status_code=422,
                            detail=f"Failed to parse AI response as valid JSON after {max_retries} attempts"
                        )
                    
                    # Wait before retrying
                    await asyncio.sleep(1)
                    continue
                    
            except Exception as e:
                if isinstance(e, HTTPException):
                    if attempt == max_retries - 1:
                        raise e
                    continue
                else:
                    logger.error(f"Unexpected error generating portfolio data: {str(e)}")
                    raise HTTPException(
                        status_code=500,
                        detail="An unexpected error occurred during portfolio data generation"
                    )
    
    async def generate_react_component(self, portfolio_data: Dict[str, Any]) -> str:
        """
        Generate a React component from portfolio data.
        
        Args:
            portfolio_data: Structured portfolio data
            
        Returns:
            React component code string
            
        Raises:
            HTTPException: If generation fails
        """
        try:
            # Create the prompt for React component generation
            component_prompt = get_react_component_prompt(portfolio_data)
            
            messages = [
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": component_prompt}
            ]
            
            # Generate React component
            component_code = await self._make_groq_request(messages, max_tokens=3000)
            
            # Clean up the response (remove markdown formatting if present)
            import re
            
            # Remove markdown code blocks
            component_code = re.sub(r'```(?:javascript|jsx|js)?\s*', '', component_code)
            component_code = re.sub(r'\s*```', '', component_code)
            
            # Basic validation - ensure it looks like a React component
            if 'export default' not in component_code or 'React' not in component_code:
                logger.warning("Generated component might be malformed")
            
            logger.info("Successfully generated React component")
            return component_code.strip()
            
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            else:
                logger.error(f"Unexpected error generating React component: {str(e)}")
                raise HTTPException(
                    status_code=500,
                    detail="An unexpected error occurred during component generation"
                )
    
    async def generate_complete_portfolio(
        self, 
        github_profile: Dict[str, Any], 
        repositories: list
    ) -> Tuple[Dict[str, Any], str]:
        """
        Generate both portfolio data and React component in a single optimized call.
        
        Args:
            github_profile: GitHub user profile data
            repositories: List of user repositories
            
        Returns:
            Tuple of (portfolio_data, component_code)
            
        Raises:
            HTTPException: If generation fails
        """
        try:
            # Create a combined prompt for both data and component generation
            data_prompt = get_portfolio_data_prompt(github_profile, repositories)
            
            combined_prompt = f"""
{data_prompt}

After generating the JSON portfolio data, also create a complete React component that renders this portfolio beautifully.

Please provide your response in the following format:

JSON_DATA:
[Your JSON portfolio data here]

REACT_COMPONENT:
[Your React component code here]

Make sure the React component uses the exact data structure from the JSON you generated.
"""
            
            messages = [
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": combined_prompt}
            ]
            
            # Generate combined response
            response_text = await self._make_groq_request(messages, max_tokens=4000)
            
            # Parse the combined response
            try:
                # Split response into JSON and React parts
                parts = response_text.split('REACT_COMPONENT:')
                if len(parts) != 2:
                    # Fallback to separate calls
                    logger.warning("Combined response format not as expected, falling back to separate calls")
                    return await self._generate_separately(github_profile, repositories)
                
                json_part = parts[0].replace('JSON_DATA:', '').strip()
                component_part = parts[1].strip()
                
                # Parse JSON
                import re
                json_match = re.search(r'\{.*\}', json_part, re.DOTALL)
                if not json_match:
                    logger.warning("Could not extract JSON from combined response, falling back")
                    return await self._generate_separately(github_profile, repositories)
                
                portfolio_data = json.loads(json_match.group(0))
                
                # Clean component code
                component_code = re.sub(r'```(?:javascript|jsx|js)?\s*', '', component_part)
                component_code = re.sub(r'\s*```', '', component_code)
                component_code = component_code.strip()
                
                logger.info("Successfully generated complete portfolio in single call")
                return portfolio_data, component_code
                
            except (json.JSONDecodeError, IndexError) as e:
                logger.warning(f"Failed to parse combined response: {str(e)}, falling back to separate calls")
                return await self._generate_separately(github_profile, repositories)
                
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            else:
                logger.error(f"Error in combined generation: {str(e)}, falling back to separate calls")
                return await self._generate_separately(github_profile, repositories)
    
    async def _generate_separately(
        self, 
        github_profile: Dict[str, Any], 
        repositories: list
    ) -> Tuple[Dict[str, Any], str]:
        """
        Fallback method to generate portfolio data and component separately.
        
        Args:
            github_profile: GitHub user profile data
            repositories: List of user repositories
            
        Returns:
            Tuple of (portfolio_data, component_code)
        """
        logger.info("Generating portfolio data and component separately")
        
        # Generate both concurrently
        data_task = self.generate_portfolio_data(github_profile, repositories)
        
        # Generate portfolio data first, then use it for component
        portfolio_data = await data_task
        component_code = await self.generate_react_component(portfolio_data)
        
        return portfolio_data, component_code


# Global service instance
groq_service = GroqService()
