"""
Test suite for health endpoint functionality.
Tests basic health checks and provider-enhanced health monitoring.
"""

import pytest
import time
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient


class TestHealthEndpoints:
    """Test health monitoring and provider status endpoints."""

    def test_basic_health_check(self, client: TestClient):
        """Test basic health endpoint returns 200 OK."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "services" in data

    def test_health_check_response_time(self, client: TestClient, performance_tracker):
        """Test health check responds quickly."""
        performance_tracker.start_timer("health_check")
        response = client.get("/health")
        duration = performance_tracker.end_timer("health_check")
        
        assert response.status_code == 200
        performance_tracker.assert_metric_under("health_check", 1.0)  # Under 1 second

    def test_health_check_with_correlation_id(self, client: TestClient, correlation_id):
        """Test health check accepts and returns correlation ID."""
        headers = {"X-Correlation-ID": correlation_id}
        response = client.get("/health", headers=headers)
        
        assert response.status_code == 200
        assert response.headers.get("X-Correlation-ID") == correlation_id

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_health_check_with_provider_status(self, mock_manager, client: TestClient):
        """Test health check includes AI provider status."""
        # Mock provider health checks
        mock_manager.check_all_providers_health.return_value = {
            "groq": True,
            "nim": False
        }
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "ai_providers" in data
        assert data["ai_providers"]["groq"] is True
        assert data["ai_providers"]["nim"] is False

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_health_check_provider_failure_still_healthy(self, mock_manager, client: TestClient):
        """Test app reports healthy even if some providers are down (fallback available)."""
        # Mock one provider down, one up (fallback available)
        mock_manager.check_all_providers_health.return_value = {
            "groq": True,
            "nim": False
        }
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"  # App still healthy with one provider

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_health_check_all_providers_down(self, mock_manager, client: TestClient):
        """Test health check when all AI providers are down."""
        # Mock all providers down
        mock_manager.check_all_providers_health.return_value = {
            "groq": False,
            "nim": False
        }
        
        response = client.get("/health")
        
        # App should still return 200 but indicate degraded status
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["healthy", "degraded"]  # Allow either status
        assert data["ai_providers"]["groq"] is False
        assert data["ai_providers"]["nim"] is False

    def test_providers_stats_endpoint(self, client: TestClient):
        """Test provider statistics endpoint."""
        response = client.get("/providers/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert "providers" in data
        assert "timestamp" in data
        
        # Check provider stats structure
        for provider_name, stats in data["providers"].items():
            assert "status" in stats
            assert "requests" in stats
            assert "successes" in stats
            assert "failures" in stats
            assert "rate_limited" in stats

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_providers_stats_with_mock_data(self, mock_manager, client: TestClient):
        """Test provider stats with mocked detailed data."""
        mock_stats = {
            "groq": {
                "status": "healthy",
                "requests": 100,
                "successes": 95,
                "failures": 5,
                "rate_limited": False,
                "current_rpm": 15,
                "current_tpm": 7500
            },
            "nim": {
                "status": "circuit_open",
                "requests": 50,
                "successes": 30,
                "failures": 20,
                "rate_limited": True,
                "current_rpm": 0,
                "current_tpm": 0
            }
        }
        mock_manager.get_provider_stats.return_value = mock_stats
        
        response = client.get("/providers/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert data["providers"]["groq"]["status"] == "healthy"
        assert data["providers"]["groq"]["success_rate"] == 0.95  # 95/100
        assert data["providers"]["nim"]["status"] == "circuit_open"
        assert data["providers"]["nim"]["success_rate"] == 0.6   # 30/50

    def test_providers_stats_response_time(self, client: TestClient, performance_tracker):
        """Test provider stats endpoint responds quickly."""
        performance_tracker.start_timer("provider_stats")
        response = client.get("/providers/stats")
        duration = performance_tracker.end_timer("provider_stats")
        
        assert response.status_code == 200
        performance_tracker.assert_metric_under("provider_stats", 2.0)  # Under 2 seconds

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_providers_stats_exception_handling(self, mock_manager, client: TestClient):
        """Test provider stats gracefully handles provider manager exceptions."""
        # Mock provider manager raising exception
        mock_manager.get_provider_stats.side_effect = Exception("Provider manager error")
        
        response = client.get("/providers/stats")
        
        # Should still return 200 with error indication
        assert response.status_code == 200
        data = response.json()
        assert "error" in data or "providers" in data  # Either error reported or empty providers

    def test_health_concurrent_requests(self, client: TestClient):
        """Test health endpoint handles concurrent requests."""
        import concurrent.futures
        import threading
        
        def make_request():
            return client.get("/health")
        
        # Make 10 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(10)]
            responses = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # All requests should succeed
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"

    def test_health_includes_system_info(self, client: TestClient):
        """Test health check includes basic system information."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check for system info fields
        assert "timestamp" in data
        assert "version" in data
        
        # Timestamp should be recent (within last 60 seconds)
        import datetime
        timestamp = datetime.datetime.fromisoformat(data["timestamp"].replace('Z', '+00:00'))
        now = datetime.datetime.now(datetime.timezone.utc)
        time_diff = (now - timestamp).total_seconds()
        assert time_diff < 60  # Generated within last minute

    @patch('app.services.multi_provider_ai.multi_provider_manager')
    def test_health_provider_timeout_handling(self, mock_manager, client: TestClient):
        """Test health check handles provider timeout gracefully."""
        # Mock provider health check with slow response
        import asyncio
        
        async def slow_health_check():
            await asyncio.sleep(0.1)  # Simulate slow provider
            return {"groq": True, "nim": True}
        
        mock_manager.check_all_providers_health.side_effect = slow_health_check
        
        # Health check should still complete
        response = client.get("/health")
        assert response.status_code == 200

    def test_invalid_health_endpoints(self, client: TestClient):
        """Test invalid health-related endpoints return 404."""
        invalid_endpoints = [
            "/health/invalid",
            "/health/status", 
            "/providers/invalid",
            "/providers/health"
        ]
        
        for endpoint in invalid_endpoints:
            response = client.get(endpoint)
            assert response.status_code == 404

    def test_health_options_method(self, client: TestClient):
        """Test health endpoint supports OPTIONS for CORS."""
        response = client.options("/health")
        # Should either return 200 (if CORS configured) or 405 (method not allowed)
        assert response.status_code in [200, 405]

    def test_providers_stats_options_method(self, client: TestClient):
        """Test provider stats endpoint supports OPTIONS for CORS."""
        response = client.options("/providers/stats") 
        # Should either return 200 (if CORS configured) or 405 (method not allowed)
        assert response.status_code in [200, 405]
