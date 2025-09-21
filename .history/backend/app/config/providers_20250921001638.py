"""
Provider configuration management for multi-provider AI system.
Centralized configuration for NVIDIA NIM and Groq providers.
"""

import os
import logging
from dataclasses import dataclass
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class ProviderConfig:
    """Configuration for AI provider."""
    name: str
    base_url: str
    api_key: str
    model: str
    max_tokens: int
    temperature: float
    rate_limit_rpm: int
    rate_limit_tpm: int
    priority: int
    timeout: int
    enabled: bool = True
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if self.enabled and not self.api_key:
            logger.warning(f"API key not found for provider {self.name}, disabling provider")
            self.enabled = False


@dataclass
class RateLimitConfig:
    """Rate limiting configuration."""
    requests_per_minute: int
    tokens_per_minute: int
    max_concurrent: int
    backoff_factor: float = 2.0
    max_retries: int = 3


# Provider Configurations
PROVIDER_CONFIGS: Dict[str, ProviderConfig] = {
    'nim': ProviderConfig(
        name="nvidia_nim",
        base_url=os.getenv('NIM_API_BASE_URL', 'https://integrate.api.nvidia.com/v1'),
        api_key=os.getenv('NIM_API_KEY', ''),
        model=os.getenv('NIM_MODEL', 'qwen/qwen3-coder-480b-a35b-instruct'),
        max_tokens=int(os.getenv('NIM_MAX_TOKENS', '4000')),
        temperature=float(os.getenv('NIM_TEMPERATURE', '0.7')),
        rate_limit_rpm=int(os.getenv('NIM_RATE_LIMIT_RPM', '39')),
        rate_limit_tpm=int(os.getenv('NIM_RATE_LIMIT_TPM', '150000')),
        priority=1,  # Primary provider
        timeout=int(os.getenv('NIM_TIMEOUT', '60')),
        enabled=os.getenv('NIM_ENABLED', 'true').lower() == 'true'
    ),
    'groq': ProviderConfig(
        name="groq",
        base_url=os.getenv('GROQ_API_BASE_URL', 'https://api.groq.com/openai/v1'),
        api_key=os.getenv('GROQ_API_KEY', ''),
        model=os.getenv('GROQ_MODEL', 'qwen/qwen2.5-coder-32b-instruct'),
        max_tokens=int(os.getenv('GROQ_MAX_TOKENS', '4000')),
        temperature=float(os.getenv('GROQ_TEMPERATURE', '0.7')),
        rate_limit_rpm=int(os.getenv('GROQ_RATE_LIMIT_RPM', '30')),
        rate_limit_tpm=int(os.getenv('GROQ_RATE_LIMIT_TPM', '100000')),
        priority=2,  # Fallback provider
        timeout=int(os.getenv('GROQ_TIMEOUT', '30')),
        enabled=os.getenv('GROQ_ENABLED', 'true').lower() == 'true'
    )
}


# Rate Limiting Configurations
RATE_LIMIT_CONFIGS: Dict[str, RateLimitConfig] = {
    'nim': RateLimitConfig(
        requests_per_minute=PROVIDER_CONFIGS['nim'].rate_limit_rpm,
        tokens_per_minute=PROVIDER_CONFIGS['nim'].rate_limit_tpm,
        max_concurrent=5,
        backoff_factor=2.0,
        max_retries=3
    ),
    'groq': RateLimitConfig(
        requests_per_minute=PROVIDER_CONFIGS['groq'].rate_limit_rpm,
        tokens_per_minute=PROVIDER_CONFIGS['groq'].rate_limit_tpm,
        max_concurrent=3,
        backoff_factor=1.5,
        max_retries=2
    )
}


# Feature Flags
FEATURE_FLAGS = {
    'multi_provider_enabled': os.getenv('MULTI_PROVIDER_ENABLED', 'true').lower() == 'true',
    'circuit_breaker_enabled': os.getenv('CIRCUIT_BREAKER_ENABLED', 'true').lower() == 'true',
    'automatic_fallback': os.getenv('AUTOMATIC_FALLBACK', 'true').lower() == 'true',
    'provider_health_checks': os.getenv('PROVIDER_HEALTH_CHECKS', 'true').lower() == 'true',
    'provider_switching_threshold': float(os.getenv('PROVIDER_SWITCHING_THRESHOLD', '0.9')),  # Switch at 90% rate limit
}


# Circuit Breaker Configuration
CIRCUIT_BREAKER_CONFIG = {
    'failure_threshold': int(os.getenv('CIRCUIT_BREAKER_FAILURE_THRESHOLD', '5')),
    'recovery_timeout': int(os.getenv('CIRCUIT_BREAKER_RECOVERY_TIMEOUT', '60')),
    'expected_failure_rate': float(os.getenv('CIRCUIT_BREAKER_EXPECTED_FAILURE_RATE', '0.1')),
}


def get_enabled_providers() -> Dict[str, ProviderConfig]:
    """Get all enabled providers sorted by priority."""
    enabled = {name: config for name, config in PROVIDER_CONFIGS.items() if config.enabled}
    return dict(sorted(enabled.items(), key=lambda x: x[1].priority))


def get_primary_provider() -> Optional[ProviderConfig]:
    """Get the primary (highest priority) enabled provider."""
    enabled = get_enabled_providers()
    return next(iter(enabled.values())) if enabled else None


def get_fallback_providers() -> Dict[str, ProviderConfig]:
    """Get fallback providers (all except primary)."""
    enabled = get_enabled_providers()
    if not enabled:
        return {}
    
    primary_name = next(iter(enabled.keys()))
    return {name: config for name, config in enabled.items() if name != primary_name}


def validate_provider_configs():
    """Validate all provider configurations."""
    errors = []
    
    for name, config in PROVIDER_CONFIGS.items():
        try:
            if config.enabled and not config.api_key:
                errors.append(f"API key missing for enabled provider: {name}")
            
            if config.rate_limit_rpm <= 0:
                errors.append(f"Invalid rate limit RPM for provider {name}: {config.rate_limit_rpm}")
                
            if config.timeout <= 0:
                errors.append(f"Invalid timeout for provider {name}: {config.timeout}")
                
        except Exception as e:
            errors.append(f"Configuration error for provider {name}: {str(e)}")
    
    if errors:
        raise ValueError(f"Provider configuration errors: {'; '.join(errors)}")
    
    return True


def get_provider_config(provider_name: str) -> Optional[ProviderConfig]:
    """Get configuration for a specific provider."""
    return PROVIDER_CONFIGS.get(provider_name)


def is_provider_enabled(provider_name: str) -> bool:
    """Check if a provider is enabled."""
    config = get_provider_config(provider_name)
    return config.enabled if config else False


# Validate configurations on import
try:
    validate_provider_configs()
except ValueError as e:
    import logging
    logging.warning(f"Provider configuration validation failed: {e}")
