"""
Test suite for multi-provider AI switching logic.
Tests provider selection, fallback scenarios, and intelligent switching.
"""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import HTTPStatusError, Response
import pytest_asyncio

from app.services.multi_provider_ai import MultiProviderManager, TaskType, ProviderException
from app.config.providers import PROVIDER_CONFIGS


class TestProviderSwitching:
    """Test multi-provider AI switching and fallback logic."""

    @pytest_asyncio.fixture
    async def manager(self):
        """Create MultiProviderManager instance for testing."""
        return MultiProviderManager()

    @pytest.mark.asyncio
    async def test_provider_selection_by_task_type(self, manager):
        """Test provider selection based on task type preferences."""
        # Test schema generation (NIM preferred)
        provider = manager._select_provider(TaskType.SCHEMA_GENERATION)
        assert provider in ["nim", "groq"]  # Should return available provider
        
        # Test code generation (Groq preferred)
        provider = manager._select_provider(TaskType.CODE_GENERATION)
        assert provider in ["groq", "nim"]  # Should return available provider

    def test_provider_selection_with_disabled_providers(self, manager):
        """Test provider selection when some providers are disabled."""
        with patch.object(manager, 'available_providers', {"groq"}):
            # Only Groq available
            provider = manager._select_provider(TaskType.SCHEMA_GENERATION)
            assert provider == "groq"
            
            provider = manager._select_provider(TaskType.CODE_GENERATION) 
            assert provider == "groq"

    def test_provider_selection_no_providers_available(self, manager):
        """Test provider selection when no providers are available."""
        with patch.object(manager, 'available_providers', set()):
            with pytest.raises(ProviderException, match="No AI providers available"):
                manager._select_provider(TaskType.SCHEMA_GENERATION)

    @pytest.mark.asyncio
    async def test_automatic_fallback_on_rate_limit(self, manager):
        """Test automatic fallback when primary provider is rate limited."""
        # Mock primary provider rate limited
        async def mock_rate_limited_request(*args, **kwargs):
            raise HTTPStatusError(
                "Rate limit exceeded",
                request=MagicMock(),
                response=Response(429, json={"error": {"message": "Rate limit exceeded"}})
            )
        
        # Mock secondary provider success
        async def mock_successful_request(*args, **kwargs):
            return {
                "choices": [{
                    "message": {"content": '{"name": "Test", "title": "Developer"}'}
                }]
            }
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_rate_limited_request):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_successful_request):
                result = await manager.generate_portfolio_data("test_user", {}, {})
                
                assert result["name"] == "Test"
                assert result["title"] == "Developer"

    @pytest.mark.asyncio
    async def test_automatic_fallback_on_service_error(self, manager):
        """Test automatic fallback when primary provider has service error."""
        # Mock primary provider service error
        async def mock_service_error(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service temporarily unavailable"}})
            )
        
        # Mock secondary provider success
        async def mock_successful_request(*args, **kwargs):
            return {
                "choices": [{
                    "message": {"content": '{"name": "Fallback", "title": "Success"}'}
                }]
            }
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_service_error):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_successful_request):
                result = await manager.generate_portfolio_data("test_user", {}, {})
                
                assert result["name"] == "Fallback"
                assert result["title"] == "Success"

    @pytest.mark.asyncio
    async def test_fallback_exhaustion_all_providers_fail(self, manager):
        """Test behavior when all providers fail."""
        # Mock all providers failing
        async def mock_failed_request(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service unavailable"}})
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_failed_request):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_failed_request):
                with pytest.raises(ProviderException, match="All AI providers failed"):
                    await manager.generate_portfolio_data("test_user", {}, {})

    @pytest.mark.asyncio
    async def test_circuit_breaker_prevents_calls(self, manager):
        """Test circuit breaker prevents calls to failing provider."""
        # Simulate multiple failures to trigger circuit breaker
        async def mock_failing_request(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service error"}})
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_failing_request):
            # Make multiple requests to trigger circuit breaker
            for _ in range(6):  # Exceed failure threshold
                try:
                    await manager._make_provider_request("groq", TaskType.SCHEMA_GENERATION, [], {})
                except:
                    pass
            
            # Circuit should be open now
            circuit_state = manager.circuit_breakers["groq"].current_state
            assert circuit_state == "open"

    @pytest.mark.asyncio
    async def test_circuit_breaker_recovery(self, manager, mock_time):
        """Test circuit breaker recovery after timeout."""
        # Trigger circuit breaker
        with patch.object(manager.groq_provider, '_make_request', side_effect=Exception("Error")):
            for _ in range(6):  # Exceed failure threshold
                try:
                    await manager._make_provider_request("groq", TaskType.SCHEMA_GENERATION, [], {})
                except:
                    pass
        
        # Circuit should be open
        assert manager.circuit_breakers["groq"].current_state == "open"
        
        # Advance time beyond recovery timeout
        mock_time.tick(delta=61)  # Advance 61 seconds
        
        # Mock successful request for recovery
        async def mock_successful_request(*args, **kwargs):
            return {"choices": [{"message": {"content": '{"success": true}'}}]}
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_successful_request):
            # Should recover on successful request
            result = await manager._make_provider_request("groq", TaskType.SCHEMA_GENERATION, [], {})
            assert result["choices"][0]["message"]["content"] == '{"success": true}'

    def test_rate_limit_tracking(self, manager):
        """Test rate limit tracking for providers."""
        provider_name = "groq"
        current_time = time.time()
        
        # Add requests to rate limit tracker
        for _ in range(5):
            manager._update_rate_limits(provider_name, current_time)
        
        # Check rate limit state
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 5
        assert not rate_state["rate_limited"]  # Should be under limit

    def test_rate_limit_exceeded(self, manager):
        """Test rate limit exceeded detection."""
        provider_name = "groq"
        current_time = time.time()
        config = PROVIDER_CONFIGS[provider_name]
        
        # Add more requests than allowed
        for _ in range(config.rate_limit_rpm + 1):
            manager._update_rate_limits(provider_name, current_time)
        
        # Should detect rate limit exceeded
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["rate_limited"]

    def test_rate_limit_window_sliding(self, manager, mock_time):
        """Test sliding window rate limit tracking."""
        provider_name = "groq"
        
        # Add requests at start of window
        for _ in range(10):
            manager._update_rate_limits(provider_name, time.time())
        
        # Advance time by 30 seconds
        mock_time.tick(delta=30)
        
        # Add more requests 
        for _ in range(10):
            manager._update_rate_limits(provider_name, time.time())
        
        # Advance time by another 31 seconds (past first window)
        mock_time.tick(delta=31)
        
        # First 10 requests should be removed from window
        rate_state = manager._check_rate_limits(provider_name)
        assert rate_state["current_rpm"] == 10  # Only recent requests

    @pytest.mark.asyncio
    async def test_provider_health_checks(self, manager):
        """Test provider health check functionality."""
        # Mock healthy responses
        async def mock_healthy_request(*args, **kwargs):
            return {"choices": [{"message": {"content": "healthy"}}]}
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_healthy_request):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_healthy_request):
                health_status = await manager.check_all_providers_health()
                
                assert health_status["groq"] is True
                assert health_status["nim"] is True

    @pytest.mark.asyncio
    async def test_provider_health_checks_with_failures(self, manager):
        """Test provider health checks with some providers failing."""
        # Mock Groq healthy, NIM failing
        async def mock_healthy_request(*args, **kwargs):
            return {"choices": [{"message": {"content": "healthy"}}]}
        
        async def mock_failed_request(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service error"}})
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_healthy_request):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_failed_request):
                health_status = await manager.check_all_providers_health()
                
                assert health_status["groq"] is True
                assert health_status["nim"] is False

    def test_provider_stats_collection(self, manager):
        """Test collection of provider statistics."""
        # Simulate some provider activity
        provider_name = "groq"
        
        # Add successful request
        manager._update_provider_stats(provider_name, True, time.time())
        manager._update_provider_stats(provider_name, True, time.time())
        manager._update_provider_stats(provider_name, False, time.time())
        
        stats = manager.get_provider_stats()
        
        assert provider_name in stats
        provider_stats = stats[provider_name]
        assert provider_stats["requests"] == 3
        assert provider_stats["successes"] == 2
        assert provider_stats["failures"] == 1

    def test_provider_selection_with_performance_tracking(self, manager):
        """Test provider selection considers performance metrics."""
        # Simulate Groq having better performance
        manager.provider_stats["groq"] = {
            "requests": 100,
            "successes": 95,
            "failures": 5,
            "avg_response_time": 2.0
        }
        
        manager.provider_stats["nim"] = {
            "requests": 100,
            "successes": 80,
            "failures": 20,
            "avg_response_time": 5.0
        }
        
        # Should prefer Groq due to better stats
        selected = manager._select_provider_by_performance(TaskType.SCHEMA_GENERATION)
        assert selected == "groq"

    def test_provider_selection_fallback_ordering(self, manager):
        """Test provider fallback ordering respects configuration."""
        with patch.object(manager, 'available_providers', {"groq", "nim"}):
            # Get fallback order for schema generation (NIM preferred)
            fallback_order = manager._get_provider_fallback_order(TaskType.SCHEMA_GENERATION)
            
            # Should have both providers in preference order
            assert len(fallback_order) == 2
            assert "nim" in fallback_order
            assert "groq" in fallback_order

    @pytest.mark.asyncio
    async def test_concurrent_provider_requests(self, manager):
        """Test concurrent requests to different providers."""
        async def mock_request_with_delay(*args, **kwargs):
            await asyncio.sleep(0.1)  # Simulate processing time
            return {"choices": [{"message": {"content": '{"concurrent": true}'}}]}
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_request_with_delay):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_request_with_delay):
                
                # Make concurrent requests
                tasks = [
                    manager.generate_portfolio_data(f"user{i}", {}, {})
                    for i in range(3)
                ]
                
                results = await asyncio.gather(*tasks)
                
                # All should succeed
                for result in results:
                    assert result["concurrent"] is True

    @pytest.mark.asyncio
    async def test_provider_timeout_handling(self, manager):
        """Test provider timeout handling and fallback."""
        async def mock_timeout_request(*args, **kwargs):
            await asyncio.sleep(15)  # Longer than request timeout
            return {"choices": [{"message": {"content": "too slow"}}]}
        
        async def mock_fast_request(*args, **kwargs):
            return {"choices": [{"message": {"content": '{"fast": true}'}}]}
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_timeout_request):
            with patch.object(manager.nim_provider, '_make_request', side_effect=mock_fast_request):
                
                # Should fallback to NIM due to Groq timeout
                result = await manager.generate_portfolio_data("test_user", {}, {})
                assert result["fast"] is True
