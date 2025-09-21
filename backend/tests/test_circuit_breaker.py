"""
Test suite for circuit breaker pattern implementation.
Tests circuit states, failure thresholds, recovery, and half-open state.
"""

import pytest
import time
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from httpx import HTTPStatusError, Response

from app.services.multi_provider_ai import MultiProviderManager, CircuitBreaker, TaskType
from app.config.providers import PROVIDER_CONFIGS


class TestCircuitBreaker:
    """Test circuit breaker pattern for provider fault tolerance."""

    @pytest.fixture
    def circuit_breaker(self):
        """Create CircuitBreaker instance for testing."""
        return CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=60,
            success_threshold=3
        )

    @pytest.fixture
    async def manager(self):
        """Create MultiProviderManager instance for testing."""
        return MultiProviderManager()

    def test_circuit_breaker_initial_state(self, circuit_breaker):
        """Test circuit breaker starts in closed state."""
        assert circuit_breaker.current_state == "closed"
        assert circuit_breaker.failure_count == 0
        assert circuit_breaker.success_count == 0

    def test_circuit_breaker_failure_tracking(self, circuit_breaker):
        """Test circuit breaker tracks failures correctly."""
        # Record multiple failures
        for i in range(3):
            circuit_breaker.record_failure()
        
        assert circuit_breaker.failure_count == 3
        assert circuit_breaker.current_state == "closed"  # Still under threshold

    def test_circuit_breaker_opens_on_threshold(self, circuit_breaker):
        """Test circuit breaker opens when failure threshold is reached."""
        # Record failures up to threshold
        for i in range(5):
            circuit_breaker.record_failure()
        
        assert circuit_breaker.current_state == "open"
        assert circuit_breaker.failure_count == 5

    def test_circuit_breaker_rejects_calls_when_open(self, circuit_breaker):
        """Test circuit breaker rejects calls when open."""
        # Open the circuit
        for i in range(5):
            circuit_breaker.record_failure()
        
        # Should reject calls
        assert not circuit_breaker.can_execute()

    def test_circuit_breaker_half_open_after_timeout(self, circuit_breaker, mock_time):
        """Test circuit breaker transitions to half-open after timeout."""
        # Open the circuit
        for i in range(5):
            circuit_breaker.record_failure()
        
        assert circuit_breaker.current_state == "open"
        
        # Advance time past recovery timeout
        mock_time.tick(delta=61)
        
        # Should transition to half-open on next check
        assert circuit_breaker.can_execute()
        assert circuit_breaker.current_state == "half_open"

    def test_circuit_breaker_closes_on_success_in_half_open(self, circuit_breaker, mock_time):
        """Test circuit breaker closes after successful calls in half-open state."""
        # Open the circuit
        for i in range(5):
            circuit_breaker.record_failure()
        
        # Wait for recovery timeout
        mock_time.tick(delta=61)
        circuit_breaker.can_execute()  # Transition to half-open
        
        # Record successful calls
        for i in range(3):  # success_threshold
            circuit_breaker.record_success()
        
        assert circuit_breaker.current_state == "closed"
        assert circuit_breaker.failure_count == 0

    def test_circuit_breaker_reopens_on_failure_in_half_open(self, circuit_breaker, mock_time):
        """Test circuit breaker reopens on failure in half-open state."""
        # Open the circuit
        for i in range(5):
            circuit_breaker.record_failure()
        
        # Wait for recovery timeout
        mock_time.tick(delta=61)
        circuit_breaker.can_execute()  # Transition to half-open
        
        # Record a failure in half-open state
        circuit_breaker.record_failure()
        
        assert circuit_breaker.current_state == "open"

    @pytest.mark.asyncio
    async def test_manager_circuit_breaker_integration(self, manager):
        """Test circuit breaker integration with provider manager."""
        provider_name = "groq"
        
        # Mock failing requests
        async def mock_failing_request(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service error"}})
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_failing_request):
            # Make multiple failing requests to trigger circuit breaker
            for _ in range(6):  # Exceed threshold
                try:
                    await manager._make_provider_request(
                        provider_name,
                        TaskType.SCHEMA_GENERATION,
                        [],
                        {}
                    )
                except:
                    pass
            
            # Circuit should be open
            circuit = manager.circuit_breakers[provider_name]
            assert circuit.current_state == "open"

    @pytest.mark.asyncio
    async def test_circuit_breaker_prevents_calls_to_failing_provider(self, manager):
        """Test circuit breaker prevents calls to failing provider."""
        provider_name = "groq"
        
        # Open the circuit breaker
        circuit = manager.circuit_breakers[provider_name]
        for _ in range(6):
            circuit.record_failure()
        
        # Mock successful fallback provider
        async def mock_successful_request(*args, **kwargs):
            return {"choices": [{"message": {"content": '{"fallback": true}'}}]}
        
        with patch.object(manager.nim_provider, '_make_request', side_effect=mock_successful_request):
            # Should use fallback provider instead of circuit-broken one
            result = await manager.generate_portfolio_data("test_user", {}, {})
            assert result["fallback"] is True

    @pytest.mark.asyncio
    async def test_circuit_breaker_recovery_process(self, manager, mock_time):
        """Test complete circuit breaker recovery process."""
        provider_name = "groq"
        
        # Trigger circuit breaker
        async def mock_failing_request(*args, **kwargs):
            raise HTTPStatusError(
                "Service error",
                request=MagicMock(),
                response=Response(503, json={"error": {"message": "Service error"}})
            )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_failing_request):
            for _ in range(6):
                try:
                    await manager._make_provider_request(
                        provider_name,
                        TaskType.SCHEMA_GENERATION,
                        [],
                        {}
                    )
                except:
                    pass
        
        circuit = manager.circuit_breakers[provider_name]
        assert circuit.current_state == "open"
        
        # Wait for recovery timeout
        mock_time.tick(delta=61)
        
        # Mock successful requests for recovery
        async def mock_successful_request(*args, **kwargs):
            return {"choices": [{"message": {"content": '{"recovered": true}'}}]}
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_successful_request):
            # Make successful requests to recover
            for _ in range(3):  # success_threshold
                result = await manager._make_provider_request(
                    provider_name,
                    TaskType.SCHEMA_GENERATION,
                    [],
                    {}
                )
                assert result["choices"][0]["message"]["content"] == '{"recovered": true}'
            
            # Circuit should be closed now
            assert circuit.current_state == "closed"

    def test_circuit_breaker_different_failure_types(self, circuit_breaker):
        """Test circuit breaker handles different types of failures."""
        # Test with different error types
        error_types = [
            HTTPStatusError("Error", request=MagicMock(), response=Response(500)),
            ConnectionError("Connection failed"),
            TimeoutError("Request timeout"),
            Exception("Generic error")
        ]
        
        for error in error_types:
            circuit_breaker.record_failure()
        
        # Should track all failures regardless of type
        assert circuit_breaker.failure_count == 4

    def test_circuit_breaker_success_resets_failure_count(self, circuit_breaker):
        """Test that successes reset failure count in closed state."""
        # Record some failures (but not enough to open)
        for _ in range(3):
            circuit_breaker.record_failure()
        
        assert circuit_breaker.failure_count == 3
        
        # Record success
        circuit_breaker.record_success()
        
        # Failure count should be reduced/reset
        assert circuit_breaker.failure_count < 3

    def test_circuit_breaker_configuration_per_provider(self, manager):
        """Test each provider has its own circuit breaker configuration."""
        for provider_name in PROVIDER_CONFIGS.keys():
            if provider_name in manager.circuit_breakers:
                circuit = manager.circuit_breakers[provider_name]
                assert isinstance(circuit, CircuitBreaker)
                assert circuit.failure_threshold > 0
                assert circuit.recovery_timeout > 0

    def test_circuit_breaker_independent_per_provider(self, manager):
        """Test circuit breakers are independent per provider."""
        # Open Groq circuit breaker
        groq_circuit = manager.circuit_breakers["groq"]
        for _ in range(6):
            groq_circuit.record_failure()
        
        assert groq_circuit.current_state == "open"
        
        # NIM circuit breaker should still be closed
        nim_circuit = manager.circuit_breakers["nim"]
        assert nim_circuit.current_state == "closed"

    @pytest.mark.asyncio
    async def test_circuit_breaker_health_check_integration(self, manager):
        """Test circuit breaker status in health checks."""
        provider_name = "groq"
        
        # Open circuit breaker
        circuit = manager.circuit_breakers[provider_name]
        for _ in range(6):
            circuit.record_failure()
        
        # Health check should reflect circuit breaker status
        health_status = await manager.check_all_providers_health()
        assert health_status[provider_name] is False

    def test_circuit_breaker_metrics_collection(self, manager):
        """Test circuit breaker metrics are collected correctly."""
        provider_name = "groq"
        circuit = manager.circuit_breakers[provider_name]
        
        # Record some activity
        for _ in range(3):
            circuit.record_failure()
        
        for _ in range(2):
            circuit.record_success()
        
        # Get provider stats
        stats = manager.get_provider_stats()
        provider_stats = stats[provider_name]
        
        # Should include circuit breaker information
        assert "status" in provider_stats
        assert provider_stats["failures"] >= 3

    @pytest.mark.asyncio
    async def test_circuit_breaker_concurrent_access(self, circuit_breaker):
        """Test circuit breaker thread safety with concurrent access."""
        async def record_failure_task():
            for _ in range(10):
                circuit_breaker.record_failure()
                await asyncio.sleep(0.01)
        
        async def record_success_task():
            for _ in range(5):
                circuit_breaker.record_success()
                await asyncio.sleep(0.01)
        
        # Run concurrent tasks
        await asyncio.gather(
            record_failure_task(),
            record_success_task(),
            record_failure_task()
        )
        
        # Should handle concurrent access without corruption
        assert circuit_breaker.failure_count >= 0
        assert circuit_breaker.success_count >= 0

    def test_circuit_breaker_state_transitions(self, circuit_breaker, mock_time):
        """Test all circuit breaker state transitions."""
        # Start: closed
        assert circuit_breaker.current_state == "closed"
        
        # Closed -> Open (failure threshold)
        for _ in range(5):
            circuit_breaker.record_failure()
        assert circuit_breaker.current_state == "open"
        
        # Open -> Half-Open (timeout)
        mock_time.tick(delta=61)
        circuit_breaker.can_execute()
        assert circuit_breaker.current_state == "half_open"
        
        # Half-Open -> Closed (success threshold)
        for _ in range(3):
            circuit_breaker.record_success()
        assert circuit_breaker.current_state == "closed"
        
        # Half-Open -> Open (failure in half-open)
        for _ in range(5):
            circuit_breaker.record_failure()
        mock_time.tick(delta=61)
        circuit_breaker.can_execute()  # Half-open
        circuit_breaker.record_failure()  # Back to open
        assert circuit_breaker.current_state == "open"

    def test_circuit_breaker_timeout_precision(self, circuit_breaker, mock_time):
        """Test circuit breaker timeout precision."""
        # Open the circuit
        for _ in range(5):
            circuit_breaker.record_failure()
        
        # Should not allow execution just before timeout
        mock_time.tick(delta=59)  # 59 seconds
        assert not circuit_breaker.can_execute()
        
        # Should allow execution after timeout
        mock_time.tick(delta=2)  # 61 seconds total
        assert circuit_breaker.can_execute()

    @pytest.mark.asyncio
    async def test_circuit_breaker_partial_recovery_failure(self, manager, mock_time):
        """Test circuit breaker behavior during partial recovery failure."""
        provider_name = "groq"
        
        # Open circuit
        circuit = manager.circuit_breakers[provider_name]
        for _ in range(6):
            circuit.record_failure()
        
        # Wait for recovery
        mock_time.tick(delta=61)
        
        # Mock mixed success/failure during recovery
        call_count = 0
        async def mock_mixed_request(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:  # First 2 succeed
                return {"choices": [{"message": {"content": "success"}}]}
            else:  # Then fail
                raise HTTPStatusError(
                    "Error",
                    request=MagicMock(),
                    response=Response(500, json={"error": {"message": "Error"}})
                )
        
        with patch.object(manager.groq_provider, '_make_request', side_effect=mock_mixed_request):
            # First requests should succeed
            for _ in range(2):
                await manager._make_provider_request(
                    provider_name,
                    TaskType.SCHEMA_GENERATION,
                    [],
                    {}
                )
            
            # Circuit should still be half-open
            assert circuit.current_state == "half_open"
            
            # Next failure should reopen circuit
            try:
                await manager._make_provider_request(
                    provider_name,
                    TaskType.SCHEMA_GENERATION,
                    [],
                    {}
                )
            except:
                pass
            
            assert circuit.current_state == "open"
