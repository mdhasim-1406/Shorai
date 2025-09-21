"""
Multi-provider AI service with intelligent provider selection and failover.
Implements NVIDIA NIM primary and Groq fallback with comprehensive error handling.
"""

import asyncio
import json
import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Tuple, Union
from enum import Enum
from dataclasses import dataclass, field
from collections import defaultdict, deque
import httpx
from fastapi import HTTPException

from ..config.providers import (
    PROVIDER_CONFIGS, 
    RATE_LIMIT_CONFIGS, 
    FEATURE_FLAGS,
    CIRCUIT_BREAKER_CONFIG,
    get_enabled_providers,
    get_primary_provider,
    get_fallback_providers,
    ProviderConfig
)
from ..prompts import get_portfolio_data_prompt, get_react_component_prompt, get_system_prompt

# Configure logging
logger = logging.getLogger(__name__)


class TaskType(Enum):
    """Types of AI tasks for optimal provider selection."""
    CODE_GENERATION = "code_generation"
    DATA_GENERATION = "data_generation"
    TEXT_PROCESSING = "text_processing"
    JSON_PARSING = "json_parsing"


class ProviderStatus(Enum):
    """Provider operational status."""
    HEALTHY = "healthy"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"
    CIRCUIT_OPEN = "circuit_open"
    DISABLED = "disabled"


@dataclass
class RateLimitTracker:
    """Track rate limiting for a provider."""
    requests: deque = field(default_factory=deque)
    tokens: deque = field(default_factory=deque)
    last_reset: float = field(default_factory=time.time)
    
    def add_request(self, tokens_used: int = 0):
        """Add a request to the tracker."""
        now = time.time()
        self.requests.append(now)
        if tokens_used > 0:
            self.tokens.append((now, tokens_used))
        self._cleanup_old_entries(now)
    
    def _cleanup_old_entries(self, now: float):
        """Remove entries older than 1 minute."""
        cutoff = now - 60  # 1 minute ago
        
        # Clean requests
        while self.requests and self.requests[0] < cutoff:
            self.requests.popleft()
        
        # Clean tokens
        while self.tokens and self.tokens[0][0] < cutoff:
            self.tokens.popleft()
    
    def get_current_rpm(self) -> int:
        """Get current requests per minute."""
        now = time.time()
        self._cleanup_old_entries(now)
        return len(self.requests)
    
    def get_current_tpm(self) -> int:
        """Get current tokens per minute."""
        now = time.time()
        self._cleanup_old_entries(now)
        return sum(tokens for _, tokens in self.tokens)
    
    def is_rate_limited(self, rpm_limit: int, tpm_limit: int, threshold: float = 0.9) -> bool:
        """Check if we're approaching rate limits."""
        current_rpm = self.get_current_rpm()
        current_tpm = self.get_current_tpm()
        
        return (current_rpm >= rpm_limit * threshold or 
                current_tpm >= tpm_limit * threshold)


@dataclass
class CircuitBreaker:
    """Circuit breaker for provider failure handling."""
    failure_count: int = 0
    last_failure_time: float = 0
    state: str = "closed"  # closed, open, half_open
    
    def record_success(self):
        """Record a successful operation."""
        self.failure_count = 0
        self.state = "closed"
    
    def record_failure(self):
        """Record a failed operation."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= CIRCUIT_BREAKER_CONFIG['failure_threshold']:
            self.state = "open"
    
    def can_execute(self) -> bool:
        """Check if requests can be executed."""
        if self.state == "closed":
            return True
        
        if self.state == "open":
            # Check if recovery timeout has passed
            if time.time() - self.last_failure_time >= CIRCUIT_BREAKER_CONFIG['recovery_timeout']:
                self.state = "half_open"
                return True
            return False
        
        # half_open state - allow one test request
        return True


class ProviderException(Exception):
    """Base exception for provider errors."""
    def __init__(self, provider: str, message: str, original_error: Exception = None):
        super().__init__(message)
        self.provider = provider
        self.original_error = original_error


class RateLimitException(ProviderException):
    """Exception for rate limit exceeded."""
    def __init__(self, provider: str, reset_time: int = None):
        message = f"Rate limit exceeded for provider {provider}"
        if reset_time:
            message += f", resets in {reset_time} seconds"
        super().__init__(provider, message)
        self.reset_time = reset_time


class AIProvider(ABC):
    """Abstract base class for AI providers."""
    
    def __init__(self, config: ProviderConfig):
        self.config = config
        self.rate_tracker = RateLimitTracker()
        self.circuit_breaker = CircuitBreaker()
        self.status = ProviderStatus.HEALTHY
        
        # HTTP client configuration
        self.headers = {
            'Authorization': f'Bearer {config.api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'Shorai-Portfolio-Generator/2.0'
        }
    
    @abstractmethod
    async def generate_content(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Generate content from messages."""
        pass
    
    @abstractmethod
    async def check_health(self) -> bool:
        """Check provider health."""
        pass
    
    def is_rate_limited(self) -> bool:
        """Check if provider is rate limited."""
        rate_config = RATE_LIMIT_CONFIGS.get(self.config.name, None)
        if not rate_config:
            return False
        
        return self.rate_tracker.is_rate_limited(
            rate_config.requests_per_minute,
            rate_config.tokens_per_minute,
            FEATURE_FLAGS['provider_switching_threshold']
        )
    
    def can_execute(self) -> bool:
        """Check if provider can execute requests."""
        return (self.status == ProviderStatus.HEALTHY and 
                self.circuit_breaker.can_execute() and 
                not self.is_rate_limited())


class NIMProvider(AIProvider):
    """NVIDIA NIM API provider implementation."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.name = "nvidia_nim"
    
    async def generate_content(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Generate content using NVIDIA NIM API."""
        if not self.can_execute():
            raise ProviderException(self.name, f"Provider cannot execute: {self.status}")
        
        url = f"{self.config.base_url}/chat/completions"
        
        payload = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": kwargs.get('max_tokens', self.config.max_tokens),
            "temperature": kwargs.get('temperature', self.config.temperature),
            "top_p": 1,
            "stream": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                logger.info(f"Making NIM API request with model: {self.config.model}")
                
                start_time = time.time()
                response = await client.post(url, headers=self.headers, json=payload)
                response_time = time.time() - start_time
                
                # Handle different response codes
                await self._handle_response_status(response)
                
                response_data = response.json()
                
                if 'choices' not in response_data or not response_data['choices']:
                    raise ProviderException(self.name, "Invalid response format from NIM API")
                
                content = response_data['choices'][0]['message']['content']
                
                # Track usage
                usage = response_data.get('usage', {})
                tokens_used = usage.get('total_tokens', 0)
                self.rate_tracker.add_request(tokens_used)
                
                # Record success
                self.circuit_breaker.record_success()
                self.status = ProviderStatus.HEALTHY
                
                logger.info(f"NIM API request successful in {response_time:.2f}s, tokens: {tokens_used}")
                return content.strip()
                
        except httpx.TimeoutException:
            error_msg = f"NIM API request timed out after {self.config.timeout}s"
            logger.error(error_msg)
            self.circuit_breaker.record_failure()
            raise ProviderException(self.name, error_msg)
            
        except httpx.RequestError as e:
            error_msg = f"NIM API request failed: {str(e)}"
            logger.error(error_msg)
            self.circuit_breaker.record_failure()
            raise ProviderException(self.name, error_msg, e)
    
    async def _handle_response_status(self, response: httpx.Response):
        """Handle HTTP response status codes."""
        if response.status_code == 200:
            return
        
        if response.status_code == 401:
            self.status = ProviderStatus.ERROR
            raise ProviderException(self.name, "Invalid NIM API key")
        
        if response.status_code == 429:
            self.status = ProviderStatus.RATE_LIMITED
            
            # Try to get reset time from headers
            reset_time = None
            if 'retry-after' in response.headers:
                try:
                    reset_time = int(response.headers['retry-after'])
                except ValueError:
                    pass
            
            raise RateLimitException(self.name, reset_time)
        
        if response.status_code == 400:
            error_detail = "Bad request"
            try:
                error_data = response.json()
                error_detail = error_data.get('error', {}).get('message', error_detail)
            except:
                pass
            
            raise ProviderException(self.name, f"NIM API error: {error_detail}")
        
        # Other errors
        self.circuit_breaker.record_failure()
        raise ProviderException(self.name, f"NIM API error: HTTP {response.status_code}")
    
    async def check_health(self) -> bool:
        """Check NIM provider health."""
        try:
            url = f"{self.config.base_url}/models"
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(url, headers=self.headers)
                
                if response.status_code == 200:
                    self.status = ProviderStatus.HEALTHY
                    return True
                else:
                    self.status = ProviderStatus.ERROR
                    return False
                    
        except Exception as e:
            logger.warning(f"NIM health check failed: {str(e)}")
            self.status = ProviderStatus.ERROR
            return False


class GroqProvider(AIProvider):
    """Groq API provider implementation."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.name = "groq"
    
    async def generate_content(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Generate content using Groq API."""
        if not self.can_execute():
            raise ProviderException(self.name, f"Provider cannot execute: {self.status}")
        
        url = f"{self.config.base_url}/chat/completions"
        
        payload = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": kwargs.get('max_tokens', self.config.max_tokens),
            "temperature": kwargs.get('temperature', self.config.temperature),
            "top_p": 1,
            "stream": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout) as client:
                logger.info(f"Making Groq API request with model: {self.config.model}")
                
                start_time = time.time()
                response = await client.post(url, headers=self.headers, json=payload)
                response_time = time.time() - start_time
                
                # Handle different response codes
                await self._handle_response_status(response)
                
                response_data = response.json()
                
                if 'choices' not in response_data or not response_data['choices']:
                    raise ProviderException(self.name, "Invalid response format from Groq API")
                
                content = response_data['choices'][0]['message']['content']
                
                # Track usage
                usage = response_data.get('usage', {})
                tokens_used = usage.get('total_tokens', 0)
                self.rate_tracker.add_request(tokens_used)
                
                # Record success
                self.circuit_breaker.record_success()
                self.status = ProviderStatus.HEALTHY
                
                logger.info(f"Groq API request successful in {response_time:.2f}s, tokens: {tokens_used}")
                return content.strip()
                
        except httpx.TimeoutException:
            error_msg = f"Groq API request timed out after {self.config.timeout}s"
            logger.error(error_msg)
            self.circuit_breaker.record_failure()
            raise ProviderException(self.name, error_msg)
            
        except httpx.RequestError as e:
            error_msg = f"Groq API request failed: {str(e)}"
            logger.error(error_msg)
            self.circuit_breaker.record_failure()
            raise ProviderException(self.name, error_msg, e)
    
    async def _handle_response_status(self, response: httpx.Response):
        """Handle HTTP response status codes."""
        if response.status_code == 200:
            return
        
        if response.status_code == 401:
            self.status = ProviderStatus.ERROR
            raise ProviderException(self.name, "Invalid Groq API key")
        
        if response.status_code == 429:
            self.status = ProviderStatus.RATE_LIMITED
            
            # Try to get reset time from headers
            reset_time = None
            if 'retry-after' in response.headers:
                try:
                    reset_time = int(response.headers['retry-after'])
                except ValueError:
                    pass
            
            raise RateLimitException(self.name, reset_time)
        
        if response.status_code == 400:
            error_detail = "Bad request"
            try:
                error_data = response.json()
                error_detail = error_data.get('error', {}).get('message', error_detail)
            except:
                pass
            
            raise ProviderException(self.name, f"Groq API error: {error_detail}")
        
        # Other errors
        self.circuit_breaker.record_failure()
        raise ProviderException(self.name, f"Groq API error: HTTP {response.status_code}")
    
    async def check_health(self) -> bool:
        """Check Groq provider health."""
        try:
            url = f"{self.config.base_url}/models"
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(url, headers=self.headers)
                
                if response.status_code == 200:
                    self.status = ProviderStatus.HEALTHY
                    return True
                else:
                    self.status = ProviderStatus.ERROR
                    return False
                    
        except Exception as e:
            logger.warning(f"Groq health check failed: {str(e)}")
            self.status = ProviderStatus.ERROR
            return False


class MultiProviderManager:
    """Intelligent multi-provider manager with automatic fallback."""
    
    def __init__(self):
        self.providers: Dict[str, AIProvider] = {}
        self.provider_stats = defaultdict(lambda: {
            'requests': 0,
            'successes': 0,
            'failures': 0,
            'avg_response_time': 0.0
        })
        
        # Initialize providers
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize all enabled providers."""
        enabled_configs = get_enabled_providers()
        
        for name, config in enabled_configs.items():
            try:
                if name == 'nim':
                    self.providers[name] = NIMProvider(config)
                elif name == 'groq':
                    self.providers[name] = GroqProvider(config)
                else:
                    logger.warning(f"Unknown provider type: {name}")
                    
                logger.info(f"Initialized provider: {name}")
                    
            except Exception as e:
                logger.error(f"Failed to initialize provider {name}: {str(e)}")
    
    async def select_optimal_provider(self, task_type: TaskType) -> Optional[AIProvider]:
        """
        Select the optimal provider based on task type and current status.
        
        Logic:
        1. Check if multi-provider is enabled
        2. Filter healthy providers
        3. Apply task-specific preferences
        4. Consider rate limits and circuit breaker status
        5. Return best available provider
        """
        if not FEATURE_FLAGS['multi_provider_enabled']:
            # Fallback to single provider mode
            return self._get_single_provider()
        
        # Get healthy providers
        healthy_providers = [
            provider for provider in self.providers.values()
            if provider.can_execute()
        ]
        
        if not healthy_providers:
            logger.error("No healthy providers available")
            return None
        
        # Task-specific provider selection
        preferred_provider = None
        
        if task_type == TaskType.CODE_GENERATION:
            # Prefer NIM for code generation (if available)
            nim_provider = next((p for p in healthy_providers if p.name == "nvidia_nim"), None)
            if nim_provider:
                preferred_provider = nim_provider
        
        # If no preferred provider or not available, use priority order
        if not preferred_provider:
            # Sort by priority (lower number = higher priority)
            healthy_providers.sort(key=lambda p: p.config.priority)
            preferred_provider = healthy_providers[0]
        
        logger.info(f"Selected provider: {preferred_provider.name} for task: {task_type.value}")
        return preferred_provider
    
    def _get_single_provider(self) -> Optional[AIProvider]:
        """Get single provider for non-multi-provider mode."""
        primary = get_primary_provider()
        if primary and primary.name in self.providers:
            return self.providers[primary.name]
        
        # Return any available provider
        return next(iter(self.providers.values())) if self.providers else None
    
    async def generate_content_with_fallback(
        self, 
        messages: List[Dict[str, str]], 
        task_type: TaskType = TaskType.TEXT_PROCESSING,
        **kwargs
    ) -> str:
        """
        Generate content with automatic provider fallback.
        """
        if not FEATURE_FLAGS['automatic_fallback']:
            # No fallback - use primary provider only
            provider = await self.select_optimal_provider(task_type)
            if not provider:
                raise ProviderException("none", "No providers available")
            
            return await provider.generate_content(messages, **kwargs)
        
        # Try providers in order with fallback
        last_error = None
        attempted_providers = []
        
        # Get ordered list of providers to try
        providers_to_try = [
            provider for provider in self.providers.values()
            if provider.can_execute()
        ]
        providers_to_try.sort(key=lambda p: p.config.priority)
        
        for provider in providers_to_try:
            try:
                attempted_providers.append(provider.name)
                logger.info(f"Attempting generation with provider: {provider.name}")
                
                result = await provider.generate_content(messages, **kwargs)
                
                # Update stats
                self.provider_stats[provider.name]['requests'] += 1
                self.provider_stats[provider.name]['successes'] += 1
                
                logger.info(f"Successfully generated content with provider: {provider.name}")
                return result
                
            except RateLimitException as e:
                logger.warning(f"Provider {provider.name} rate limited: {str(e)}")
                last_error = e
                continue
                
            except ProviderException as e:
                logger.warning(f"Provider {provider.name} failed: {str(e)}")
                self.provider_stats[provider.name]['failures'] += 1
                last_error = e
                continue
            
            except Exception as e:
                logger.error(f"Unexpected error with provider {provider.name}: {str(e)}")
                self.provider_stats[provider.name]['failures'] += 1
                last_error = e
                continue
        
        # All providers failed
        error_msg = f"All providers failed. Attempted: {', '.join(attempted_providers)}"
        if last_error:
            error_msg += f". Last error: {str(last_error)}"
        
        raise ProviderException("all", error_msg, last_error)
    
    def _extract_json_from_response(self, response_text: str) -> Dict[str, Any]:
        """
        Extract JSON from AI response, handling various formatting issues.
        Enhanced version with better error handling.
        """
        import re
        
        # Remove any leading/trailing whitespace
        text = response_text.strip()
        
        # Try to parse directly first
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Remove any <think> tags or similar reasoning blocks
        text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
        text = re.sub(r'<reasoning>.*?</reasoning>', '', text, flags=re.DOTALL)
        text = re.sub(r'<analysis>.*?</analysis>', '', text, flags=re.DOTALL)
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
            r'JSON_DATA:\s*(\{.*?\})',
            r'(\{.*\})',
            r'(\[.*\])'
        ]
        
        for pattern in json_patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                try:
                    json_text = match.group(1).strip()
                    return json.loads(json_text)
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
    
    async def generate_portfolio_data(
        self, 
        github_profile: Dict[str, Any], 
        repositories: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate structured portfolio data with multi-provider support."""
        data_prompt = get_portfolio_data_prompt(github_profile, repositories)
        
        messages = [
            {"role": "system", "content": get_system_prompt()},
            {"role": "user", "content": data_prompt}
        ]
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response_text = await self.generate_content_with_fallback(
                    messages, 
                    TaskType.DATA_GENERATION,
                    max_tokens=2000
                )
                
                # Parse JSON response with robust extraction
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
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
                continue
                
            except ProviderException as e:
                if attempt == max_retries - 1:
                    raise HTTPException(
                        status_code=502,
                        detail=f"All AI providers failed: {str(e)}"
                    )
                
                await asyncio.sleep(2 ** attempt)
                continue
    
    async def generate_react_component(self, portfolio_data: Dict[str, Any]) -> str:
        """Generate React component with multi-provider support."""
        component_prompt = get_react_component_prompt(portfolio_data)
        
        messages = [
            {"role": "system", "content": get_system_prompt()},
            {"role": "user", "content": component_prompt}
        ]
        
        try:
            response_text = await self.generate_content_with_fallback(
                messages,
                TaskType.CODE_GENERATION,
                max_tokens=3000
            )
            
            # Clean up the response (remove markdown formatting if present)
            import re
            
            # Remove markdown code blocks
            component_code = re.sub(r'```(?:javascript|jsx|js)?\s*', '', response_text)
            component_code = re.sub(r'\s*```', '', component_code)
            
            # Basic validation - ensure it looks like a React component
            if 'export default' not in component_code or 'React' not in component_code:
                logger.warning("Generated component might be malformed")
            
            logger.info("Successfully generated React component")
            return component_code.strip()
            
        except ProviderException as e:
            raise HTTPException(
                status_code=502,
                detail=f"Failed to generate React component: {str(e)}"
            )
    
    async def generate_complete_portfolio(
        self, 
        github_profile: Dict[str, Any], 
        repositories: List[Dict[str, Any]]
    ) -> Tuple[Dict[str, Any], str]:
        """Generate both portfolio data and React component."""
        try:
            # Generate portfolio data
            portfolio_data = await self.generate_portfolio_data(github_profile, repositories)
            
            # Generate React component
            component_code = await self.generate_react_component(portfolio_data)
            
            return portfolio_data, component_code
            
        except Exception as e:
            logger.error(f"Error in complete portfolio generation: {str(e)}")
            raise
    
    async def check_all_providers_health(self) -> Dict[str, bool]:
        """Check health of all providers."""
        health_status = {}
        
        for name, provider in self.providers.items():
            try:
                health_status[name] = await provider.check_health()
            except Exception as e:
                logger.error(f"Health check failed for {name}: {str(e)}")
                health_status[name] = False
        
        return health_status
    
    def get_provider_stats(self) -> Dict[str, Any]:
        """Get provider statistics."""
        stats = {}
        
        for name, provider in self.providers.items():
            provider_stats = dict(self.provider_stats[name])
            provider_stats.update({
                'status': provider.status.value,
                'rate_limited': provider.is_rate_limited(),
                'circuit_breaker_state': provider.circuit_breaker.state,
                'current_rpm': provider.rate_tracker.get_current_rpm(),
                'current_tpm': provider.rate_tracker.get_current_tpm(),
            })
            stats[name] = provider_stats
        
        return stats


# Global multi-provider manager instance
multi_provider_manager = MultiProviderManager()
