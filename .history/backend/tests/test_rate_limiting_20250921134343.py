"""
Test suite for rate limiting and throttling mechanisms.
Tests sliding window rate limits, token-based limits, and backoff strategies.
"""

import pytest
import time
import asyncio
from unittest.mock import patch, MagicMock
from httpx import HTTPStatusError, Response

from app.services.multi_provider_ai import MultiProviderManager
from app.config.providers import PROVIDER_CONFIGS


class TestRateLimiting:
    """Test rate limiting, throttling, and backoff mechanisms."""

    @pytest.fixture
    async def manager(self):
        """Create MultiProviderManager instance for testing."""
        return MultiProviderManager()

    def test_rpm_rate_limit_tracking(self, manager):
        """Test requests per minute (RPM) rate limit tracking."""
        provider_name = "groq"
        current_time = time.time()
        config = PROVIDER_CONFIGS[provider_name]
        
        # Add requests up to the limit
        for i in range(config.rate_limit_rpm):
            manager._update_rate_limits(provider_name, current_time + i * 0.1)
        
        # Check we're at the limit but not exceeded
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == config.rate_limit_rpm
        assert not rate_state["rate_limited"]
        
        # Add one more request - should exceed limit
        manager._update_rate_limits(provider_name, current_time + config.rate_limit_rpm * 0.1)
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["rate_limited"]

    def test_tpm_rate_limit_tracking(self, manager):
        """Test tokens per minute (TPM) rate limit tracking."""
        provider_name = "groq"
        current_time = time.time()
        config = PROVIDER_CONFIGS[provider_name]
        
        # Add token usage up to the limit
        token_per_request = config.rate_limit_tpm // config.rate_limit_rpm
        for i in range(config.rate_limit_rpm):
            manager._update_rate_limits(
                provider_name, 
                current_time + i * 0.1, 
                tokens_used=token_per_request
            )
        
        # Should be at token limit
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_tpm"] >= config.rate_limit_tpm * 0.9  # Allow some variance
        
        # Add more tokens - should exceed limit
        manager._update_rate_limits(provider_name, current_time, tokens_used=1000)
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["rate_limited"]

    def test_sliding_window_rate_limit_cleanup(self, manager, mock_time):
        """Test sliding window properly removes old requests."""
        provider_name = "groq"
        
        # Add requests at time T
        initial_time = time.time()
        for i in range(10):
            manager._update_rate_limits(provider_name, initial_time + i)
        
        # Verify requests are tracked
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 10
        
        # Advance time by 61 seconds (past sliding window)
        mock_time.tick(delta=61)
        
        # Old requests should be cleaned up
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 0

    def test_sliding_window_partial_cleanup(self, manager, mock_time):
        """Test sliding window partial cleanup of old requests."""
        provider_name = "groq"
        initial_time = time.time()
        
        # Add 5 requests at T
        for i in range(5):
            manager._update_rate_limits(provider_name, initial_time + i)
        
        # Advance 30 seconds and add 5 more requests
        mock_time.tick(delta=30)
        later_time = time.time()
        for i in range(5):
            manager._update_rate_limits(provider_name, later_time + i)
        
        # Should have all 10 requests
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 10
        
        # Advance another 35 seconds (65 total - first 5 should be removed)
        mock_time.tick(delta=35)
        
        # Should only have the later 5 requests
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 5

    @pytest.mark.asyncio
    async def test_rate_limit_backoff_strategy(self, manager):
        """Test exponential backoff when rate limited."""
        provider_name = "groq"
        
        # Mock rate limited response
        async def mock_rate_limited_request(*args, **kwargs):
            raise HTTPStatusError(
                "Rate limit exceeded",
                request=MagicMock(),
                response=Response(429, json={
                    "error": {
                        "message": "Rate limit exceeded",
                        "type": "rate_limit_error"
                    }
                })
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_rate_limited_request):
            start_time = time.time()
            
            # Should raise ProviderError after retries
            with pytest.raises(Exception):  # Could be ProviderError or HTTPStatusError
                await manager._make_provider_request_with_retry(
                    provider_name, 
                    TaskType.SCHEMA_GENERATION, 
                    [], 
                    {}
                )
            
            # Should have taken some time due to backoff
            elapsed = time.time() - start_time
            assert elapsed > 1.0  # Should have waited due to backoff

    @pytest.mark.asyncio
    async def test_rate_limit_recovery_after_wait(self, manager, mock_time):
        """Test rate limit recovery after waiting."""
        provider_name = "groq"
        config = PROVIDER_CONFIGS[provider_name]
        
        # Fill up rate limit
        current_time = time.time()
        for i in range(config.rate_limit_rpm + 5):  # Exceed limit
            manager._update_rate_limits(provider_name, current_time + i * 0.1)
        
        # Should be rate limited
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["rate_limited"]
        
        # Advance time by 61 seconds
        mock_time.tick(delta=61)
        
        # Should no longer be rate limited
        rate_state = manager._check_rate_limits(provider_name)
        assert not rate_state["rate_limited"]
        assert rate_state["current_rpm"] == 0

    def test_rate_limit_different_providers_independent(self, manager):
        """Test rate limits for different providers are independent."""
        current_time = time.time()
        
        # Fill up Groq rate limit
        groq_config = PROVIDER_CONFIGS["groq"]
        for i in range(groq_config.rate_limit_rpm + 1):
            manager._update_rate_limits("groq", current_time + i * 0.1)
        
        # Groq should be rate limited
        groq_state = manager._check_rate_limits("groq")
        assert groq_state["rate_limited"]
        
        # NIM should not be affected
        nim_state = manager._check_rate_limits("nim")
        assert not nim_state["rate_limited"]
        assert nim_state["current_rpm"] == 0

    @pytest.mark.asyncio
    async def test_provider_selection_avoids_rate_limited(self, manager):
        """Test provider selection avoids rate-limited providers."""
        # Simulate Groq being rate limited
        groq_config = PROVIDER_CONFIGS["groq"]
        current_time = time.time()
        for i in range(groq_config.rate_limit_rpm + 1):
            manager._update_rate_limits("groq", current_time + i * 0.1)
        
        # Mock successful NIM request
        async def mock_successful_request(*args, **kwargs):
            return {"choices": [{"message": {"content": '{"success": true}'}}]}
        
        with patch.object(manager.nim_provider, '_make_request', side_effect=mock_successful_request):
            # Should automatically use NIM instead of rate-limited Groq
            result = await manager.generate_portfolio_data("test_user", {}, {})
            assert result["success"] is True

    def test_rate_limit_stats_accuracy(self, manager):
        """Test accuracy of rate limit statistics."""
        provider_name = "groq"
        current_time = time.time()
        
        # Add requests with different token counts
        test_data = [
            (current_time, 100),
            (current_time + 1, 200),
            (current_time + 2, 150),
            (current_time + 3, 300),
            (current_time + 4, 250)
        ]
        
        for timestamp, tokens in test_data:
            manager._update_rate_limits(provider_name, timestamp, tokens_used=tokens)
        
        # Check statistics
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 5
        assert rate_state["current_tpm"] == 1000  # Sum of all tokens

    def test_rate_limit_configuration_per_provider(self, manager):
        """Test each provider respects its own rate limit configuration."""
        for provider_name, config in PROVIDER_CONFIGS.items():
            if not manager._is_provider_available(provider_name):
                continue
                
            current_time = time.time()
            
            # Add requests up to this provider's limit
            for i in range(config.rate_limit_rpm):
                manager._update_rate_limits(provider_name, current_time + i * 0.1)
            
            # Should not be rate limited yet
            rate_state = manager._check_rate_limits(provider_name)
            assert rate_state["current_rpm"] == config.rate_limit_rpm
            assert not rate_state["rate_limited"]
            
            # Add one more - should be rate limited
            manager._update_rate_limits(provider_name, current_time + config.rate_limit_rpm * 0.1)
            rate_state = manager._check_rate_limits(provider_name)
            assert rate_state["rate_limited"]

    @pytest.mark.asyncio
    async def test_concurrent_requests_rate_limiting(self, manager):
        """Test rate limiting works correctly with concurrent requests."""
        provider_name = "groq"
        config = PROVIDER_CONFIGS[provider_name]
        
        # Create many concurrent requests
        async def make_request():
            try:
                await manager._make_provider_request(
                    provider_name,
                    TaskType.SCHEMA_GENERATION,
                    [],
                    {}
                )
                return True
            except:
                return False
        
        # Mock provider to track call count
        call_count = 0
        async def mock_request(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= config.rate_limit_rpm:
                return {"choices": [{"message": {"content": "success"}}]}
            else:
                raise HTTPStatusError(
                    "Rate limit exceeded",
                    request=MagicMock(),
                    response=Response(429, json={"error": {"message": "Rate limit"}})
                )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_request):
            # Make more concurrent requests than the rate limit
            tasks = [make_request() for _ in range(config.rate_limit_rpm + 10)]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Some should succeed, some should fail due to rate limiting
            successes = sum(1 for r in results if r is True)
            assert successes <= config.rate_limit_rpm

    def test_rate_limit_reset_calculation(self, manager):
        """Test calculation of rate limit reset time."""
        provider_name = "groq"
        current_time = time.time()
        
        # Add requests
        for i in range(5):
            manager._update_rate_limits(provider_name, current_time + i * 10)
        
        # Get reset time
        reset_time = manager._get_rate_limit_reset_time(provider_name)
        
        # Reset should be 60 seconds after the oldest request
        expected_reset = current_time + 60
        assert abs(reset_time - expected_reset) < 5  # Allow small variance

    def test_rate_limit_headers_parsing(self, manager):
        """Test parsing of rate limit headers from provider responses."""
        # Simulate response with rate limit headers
        mock_response = Response(
            200,
            headers={
                "x-ratelimit-limit-requests": "30",
                "x-ratelimit-remaining-requests": "25", 
                "x-ratelimit-reset-requests": str(int(time.time() + 60))
            },
            json={"choices": [{"message": {"content": "test"}}]}
        )
        
        # Extract rate limit info
        rate_limit_info = manager._extract_rate_limit_headers(mock_response)
        
        assert rate_limit_info["limit"] == 30
        assert rate_limit_info["remaining"] == 25
        assert rate_limit_info["reset"] > time.time()

    @pytest.mark.asyncio
    async def test_adaptive_rate_limiting(self, manager):
        """Test adaptive rate limiting based on provider responses."""
        provider_name = "groq"
        
        # Simulate provider returning rate limit headers
        async def mock_request_with_headers(*args, **kwargs):
            # Simulate decreasing remaining requests
            remaining = max(0, 30 - manager._get_current_request_count(provider_name))
            return Response(
                200,
                headers={
                    "x-ratelimit-remaining-requests": str(remaining)
                },
                json={"choices": [{"message": {"content": "test"}}]}
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_request_with_headers):
            # Make requests and verify rate limiting adapts
            for i in range(5):
                try:
                    await manager._make_provider_request(
                        provider_name,
                        TaskType.SCHEMA_GENERATION,
                        [],
                        {}
                    )
                except:
                    pass
            
            # Should have updated internal rate limit tracking
            rate_state = manager._check_rate_limits(provider_name)
            assert rate_state["current_rpm"] >= 5

    def test_burst_rate_limiting(self, manager):
        """Test handling of burst requests within short time window."""
        provider_name = "groq"
        current_time = time.time()
        
        # Add many requests in a very short time (burst)
        for i in range(20):
            manager._update_rate_limits(provider_name, current_time + i * 0.01)  # 10ms apart
        
        # Should track all requests even if they're bursty
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 20
        
        # If this exceeds provider limit, should be rate limited
        config = PROVIDER_CONFIGS[provider_name]
        if 20 > config.rate_limit_rpm:
            assert rate_state["rate_limited"]

    def test_rate_limit_cleanup_performance(self, manager, performance_tracker):
        """Test performance of rate limit cleanup operations."""
        provider_name = "groq"
        current_time = time.time()
        
        # Add many old requests
        for i in range(1000):
            manager._update_rate_limits(provider_name, current_time - 120 - i)  # All older than window
        
        # Add recent requests
        for i in range(10):
            manager._update_rate_limits(provider_name, current_time + i)
        
        # Cleanup should be fast
        performance_tracker.start_timer("rate_limit_cleanup")
        rate_state = manager._check_rate_limits(provider_name)
        duration = performance_tracker.end_timer("rate_limit_cleanup")
        
        # Should only have recent requests
        assert rate_state["current_rpm"] == 10
        # Cleanup should be fast (under 100ms)
        performance_tracker.assert_metric_under("rate_limit_cleanup", 0.1)
