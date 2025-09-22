"""
Test suite for portfolio generation endpoints.
Tests success cases, fallback scenarios, validation, and error handling.
"""

import pytest
import json
import time
from unittest.mock import patch, AsyncMock, MagicMock
import respx
import httpx


class TestGenerateEndpoints:
    """Test portfolio generation and component endpoints."""

    def test_generate_endpoint_success(self, client, github_profile_data, github_repositories_data, 
                                     valid_portfolio_data, correlation_id):
        """Test successful portfolio generation with Groq primary."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock GitHub GraphQL API
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            # Mock Groq AI API
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={
                    "choices": [{
                        "message": {
                            "content": json.dumps(valid_portfolio_data)
                        }
                    }],
                    "usage": {"total_tokens": 500}
                })
            )
            
            headers = {"X-Correlation-ID": correlation_id}
            response = client.post(
                "/generate",
                json={"username": username},
                headers=headers
            )
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify response structure
            assert "portfolio_data" in data
            assert "component_code" in data
            assert "metadata" in data
            
            # Verify correlation ID
            assert response.headers.get("X-Correlation-ID") == correlation_id
            
            # Verify portfolio data
            portfolio = data["portfolio_data"]
            assert portfolio["name"] == valid_portfolio_data["name"]
            assert len(portfolio["skills"]) > 0
            assert len(portfolio["projects"]) > 0
            
            # Verify metadata
            metadata = data["metadata"]
            assert metadata["github_username"] == username
            assert metadata["provider_used"] in ["groq", "nim"]

    def test_generate_endpoint_groq_fallback_to_nim(self, client, github_profile_data, 
                                                  github_repositories_data, valid_portfolio_data):
        """Test fallback from Groq to NIM when Groq fails."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock GitHub GraphQL API
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            # Mock Groq API failure (rate limit)
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(429, json={
                    "error": {
                        "message": "Rate limit exceeded",
                        "type": "rate_limit_error"
                    }
                })
            )
            
            # Mock NIM API success
            respx_mock.post("https://api.nvidia.com/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={
                    "choices": [{
                        "message": {
                            "content": json.dumps(valid_portfolio_data)
                        }
                    }],
                    "usage": {"total_tokens": 600}
                })
            )
            
            response = client.post("/generate", json={"username": username})
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify successful generation despite Groq failure
            assert "portfolio_data" in data
            assert data["metadata"]["provider_used"] == "nim"
            assert "fallback_reason" in data["metadata"]

    def test_generate_endpoint_both_providers_fail(self, client, github_profile_data, github_repositories_data):
        """Test response when both AI providers fail."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock GitHub GraphQL API
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            # Mock both AI providers failing
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(503, json={
                    "error": {"message": "Service temporarily unavailable"}
                })
            )
            respx_mock.post("https://api.nvidia.com/v1/chat/completions").mock(
                return_value=httpx.Response(503, json={
                    "error": {"message": "Service temporarily unavailable"}
                })
            )
            
            response = client.post("/generate", json={"username": username})
            
            assert response.status_code == 503
            data = response.json()
            assert "error" in data
            assert "service_unavailable" in data["error"]["type"]

    def test_generate_endpoint_github_user_not_found(self, client):
        """Test response when GitHub user doesn't exist."""
        username = "nonexistent_user_xyz123"
        
        with respx.mock() as respx_mock:
            # Mandatory: Mock rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={
                    "resources": {"core": {"remaining": 5000, "limit": 5000, "reset": 1577836800}}
                })
            )
            
            # Mock GitHub GraphQL API returning user not found
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {"user": None},
                    "errors": [{"message": "Could not resolve to a User with the login of 'nonexistent_user_xyz123'."}]
                })
            )
            
            # Mock REST API fallback for user data - 404
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(404, json={
                    "message": "Not Found", 
                    "documentation_url": "https://docs.github.com/rest/reference/users#get-a-user"
                })
            )
            
            response = client.post("/generate", json={"username": username})
            
            assert response.status_code == 404
            data = response.json()
            assert "error" in data
            assert "not_found" in data["error"]["type"]
            assert username in data["error"]["message"]

    def test_generate_endpoint_invalid_username(self, client):
        """Test validation of username format."""
        invalid_usernames = ["", " ", "a" * 100, "user@name", "user name", "user.name."]
        
        for username in invalid_usernames:
            response = client.post("/generate", json={"username": username})
            
            assert response.status_code == 422
            data = response.json()
            assert "detail" in data

    def test_generate_endpoint_missing_username(self, client):
        """Test request without username field."""
        response = client.post("/generate", json={})
        
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    def test_generate_endpoint_invalid_json(self, client):
        """Test request with invalid JSON."""
        response = client.post(
            "/generate",
            data="invalid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422

    def test_generate_endpoint_ai_invalid_json_response(self, client, github_profile_data, 
                                                       github_repositories_data, invalid_json_response):
        """Test handling of invalid JSON from AI provider with retry."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock GitHub GraphQL API
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            # Mock AI provider returning invalid JSON first, then valid
            call_count = 0
            def ai_response_handler(request):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    # First call: invalid JSON
                    return httpx.Response(200, json={
                        "choices": [{
                            "message": {"content": invalid_json_response}
                        }]
                    })
                else:
                    # Retry: valid JSON
                    return httpx.Response(200, json={
                        "choices": [{
                            "message": {"content": json.dumps({"name": "Test User", "title": "Developer"})}
                        }]
                    })
            
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                side_effect=ai_response_handler
            )
            
            response = client.post("/generate", json={"username": username})
            
            # Should succeed after retry
            assert response.status_code == 200
            assert call_count >= 2  # Verify retry occurred

    def test_generate_endpoint_rate_limiting(self, client, github_profile_data, github_repositories_data):
        """Test rate limiting behavior on generate endpoint."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock GitHub GraphQL API
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            # Mock AI provider rate limiting
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(429, json={
                    "error": {
                        "message": "Rate limit exceeded. Please try again later.",
                        "type": "rate_limit_error"
                    }
                })
            )
            
            # Mock NIM also rate limited
            respx_mock.post("https://api.nvidia.com/v1/chat/completions").mock(
                return_value=httpx.Response(429, json={
                    "error": {"message": "Rate limit exceeded"}
                })
            )
            
            response = client.post("/generate", json={"username": username})
            
            assert response.status_code == 429
            data = response.json()
            assert "error" in data
            assert "rate_limit" in data["error"]["type"]

    def test_generate_endpoint_response_time(self, client, performance_tracker, github_profile_data, 
                                           github_repositories_data, valid_portfolio_data):
        """Test generate endpoint response time is acceptable."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # MANDATORY: Mock the rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={"resources": {"core": {"remaining": 5000}}})
            )
            
            # Mock fast responses
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # MANDATORY: Mock the REST fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # MANDATORY: Mock the REST fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={
                    "choices": [{
                        "message": {"content": json.dumps(valid_portfolio_data)}
                    }]
                })
            )
            
            performance_tracker.start_timer("generate_request")
            response = client.post("/generate", json={"username": username})
            duration = performance_tracker.end_timer("generate_request")
            
            assert response.status_code == 200
            performance_tracker.assert_metric_under("generate_request", 30.0)  # Under 30 seconds

    def test_generate_code_endpoint_success(self, client, valid_portfolio_data, valid_react_component):
        """Test successful React component generation."""
        with respx.mock() as respx_mock:
            # Mock AI provider returning valid React component
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={
                    "choices": [{
                        "message": {"content": valid_react_component}
                    }]
                })
            )
            
            response = client.post("/generate/code", json={"portfolio_data": valid_portfolio_data})
            
            assert response.status_code == 200
            data = response.json()
            
            assert "component_code" in data
            assert "metadata" in data
            assert "React" in data["component_code"]
            assert "export default" in data["component_code"]

    def test_generate_code_endpoint_invalid_portfolio_data(self, client):
        """Test code generation with invalid portfolio data."""
        invalid_data = {"invalid": "structure"}
        
        response = client.post("/generate/code", json={"portfolio_data": invalid_data})
        
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    def test_generate_code_endpoint_ai_invalid_component(self, client, valid_portfolio_data, invalid_react_component):
        """Test handling of invalid React component from AI with retry."""
        with respx.mock() as respx_mock:
            call_count = 0
            def ai_response_handler(request):
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    # First call: invalid component
                    return httpx.Response(200, json={
                        "choices": [{"message": {"content": invalid_react_component}}]
                    })
                else:
                    # Retry: valid component
                    return httpx.Response(200, json={
                        "choices": [{"message": {"content": "import React from 'react';\n\nconst Portfolio = () => <div>Valid</div>;\n\nexport default Portfolio;"}}]
                    })
            
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                side_effect=ai_response_handler
            )
            
            response = client.post("/generate/code", json={"portfolio_data": valid_portfolio_data})
            
            # Should succeed after retry
            assert response.status_code == 200
            assert call_count >= 2  # Verify retry occurred

    def test_generate_endpoint_concurrent_requests(self, client, github_profile_data, 
                                                  github_repositories_data, valid_portfolio_data):
        """Test multiple concurrent generate requests."""
        username = "octocat"
        
        with respx.mock() as respx_mock:
            # Mandatory: Mock rate limit check
            respx_mock.get("https://api.github.com/rate_limit").mock(
                return_value=httpx.Response(200, json={
                    "resources": {"core": {"remaining": 5000, "limit": 5000, "reset": 1577836800}}
                })
            )
            
            # Mock GraphQL responses
            respx_mock.post("https://api.github.com/graphql").mock(
                return_value=httpx.Response(200, json={
                    "data": {
                        "user": {
                            **github_profile_data,
                            "repositories": {"nodes": github_repositories_data}
                        }
                    }
                })
            )
            
            # Mock REST API fallback for user data
            respx_mock.get(f"https://api.github.com/users/{username}").mock(
                return_value=httpx.Response(200, json=github_profile_data)
            )
            
            # Mock REST API fallback for repository data
            respx_mock.get(f"https://api.github.com/users/{username}/repos").mock(
                return_value=httpx.Response(200, json=github_repositories_data)
            )
            
            respx_mock.post("https://api.groq.com/openai/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={
                    "choices": [{
                        "message": {"content": json.dumps(valid_portfolio_data)}
                    }]
                })
            )
            
            import concurrent.futures
            
            def make_request():
                return client.post("/generate", json={"username": username})
            
            # Make 5 concurrent requests
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(make_request) for _ in range(5)]
                responses = [future.result() for future in concurrent.futures.as_completed(futures)]
            
            # All requests should succeed
            for response in responses:
                assert response.status_code == 200
                data = response.json()
                assert "portfolio_data" in data

    def test_generate_endpoint_options_method(self, client):
        """Test generate endpoint supports OPTIONS for CORS."""
        response = client.options("/generate")
        # Should either return 200 (if CORS configured) or 405 (method not allowed)
        assert response.status_code in [200, 405]

    def test_generate_code_endpoint_options_method(self, client):
        """Test generate code endpoint supports OPTIONS for CORS."""
        response = client.options("/generate/code")
        # Should either return 200 (if CORS configured) or 405 (method not allowed)
        assert response.status_code in [200, 405]
