"""
Pytest configuration and shared fixtures for Shorai backend testing.
Provides TestClient, mocks, fake data, and time control for comprehensive testing.
"""

import asyncio
import json
import os
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Generator, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
import respx
from freezegun import freeze_time

# Import the FastAPI app and dependencies
from app.main import app
from app.config.providers import PROVIDER_CONFIGS, FEATURE_FLAGS
from app.services.github_service_enhanced import enhanced_github_service
from app.services.multi_provider_ai import multi_provider_manager
from app.models import GitHubUsernameRequest, PortfolioResponse


# Test configuration overrides
TEST_CONFIG = {
    "GITHUB_TOKEN": "test_github_token_12345",
    "GROQ_API_KEY": "test_groq_key_67890",
    "NIM_API_KEY": "test_nim_key_54321",
    "MULTI_PROVIDER_ENABLED": "true",
    "AUTOMATIC_FALLBACK": "true",
    "CIRCUIT_BREAKER_ENABLED": "true",
    "PROVIDER_SWITCHING_THRESHOLD": "0.9",
    "REQUEST_TIMEOUT": "10",
    "GROQ_RATE_LIMIT_RPM": "30",
    "NIM_RATE_LIMIT_RPM": "60",
}


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_config():
    """Override environment variables for testing."""
    with patch.dict(os.environ, TEST_CONFIG):
        yield TEST_CONFIG


@pytest.fixture
def client(test_config) -> Generator[TestClient, None, None]:
    """Create TestClient with test configuration."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
async def async_client(test_config) -> AsyncGenerator[AsyncClient, None]:
    """Create AsyncClient for async testing."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def mock_time():
    """Provide controllable time for testing timeouts and backoff."""
    with freeze_time("2025-09-21T10:00:00Z") as frozen_time:
        yield frozen_time


@pytest.fixture
def correlation_id():
    """Generate unique correlation ID for request tracing."""
    return f"test_req_{int(time.time() * 1000000)}"


# GitHub API Mock Data
@pytest.fixture
def github_profile_data():
    """Sample GitHub user profile data."""
    return {
        "login": "octocat",
        "name": "The Octocat",
        "bio": "GitHub's mascot and all-around coolest kitty.",
        "company": "GitHub",
        "location": "San Francisco",
        "email": "octocat@github.com",
        "blog": "https://github.blog",
        "twitter_username": "github",
        "avatar_url": "https://avatars.githubusercontent.com/u/583231?v=4",
        "html_url": "https://github.com/octocat",
        "public_repos": 8,
        "followers": 9234,
        "following": 9,
        "created_at": "2011-01-25T18:44:36Z",
        "updated_at": "2023-05-15T10:30:00Z"
    }


@pytest.fixture
def github_repositories_data():
    """Sample GitHub repositories data."""
    return [
        {
            "name": "Hello-World",
            "description": "My first repository on GitHub!",
            "html_url": "https://github.com/octocat/Hello-World",
            "homepage": "",
            "language": "C",
            "stargazers_count": 2100,
            "forks_count": 1500,
            "watchers_count": 2100,
            "created_at": "2011-01-26T19:01:12Z",
            "updated_at": "2023-05-14T15:30:00Z",
            "topics": ["github", "first-repository"],
            "languages": ["C", "Makefile"],
            "has_issues": True,
            "has_wiki": True,
            "archived": False,
            "size": 108
        },
        {
            "name": "Spoon-Knife",
            "description": "This repo is for demonstration purposes only.",
            "html_url": "https://github.com/octocat/Spoon-Knife",
            "homepage": "",
            "language": "HTML",
            "stargazers_count": 13000,
            "forks_count": 10000,
            "watchers_count": 13000,
            "created_at": "2011-01-27T19:06:43Z",
            "updated_at": "2023-05-15T08:15:00Z",
            "topics": ["forking", "practice"],
            "languages": ["HTML", "CSS"],
            "has_issues": True,
            "has_wiki": False,
            "archived": False,
            "size": 20
        },
        {
            "name": "linguist",
            "description": "Language Savant. If your repository's language is being reported incorrectly, send us a pull request!",
            "html_url": "https://github.com/octocat/linguist",
            "homepage": "https://github.com/github/linguist",
            "language": "Ruby",
            "stargazers_count": 850,
            "forks_count": 200,
            "watchers_count": 850,
            "created_at": "2013-04-10T12:20:30Z",
            "updated_at": "2023-05-10T14:22:00Z",
            "topics": ["programming-languages", "ruby", "linguist"],
            "languages": ["Ruby", "Shell"],
            "has_issues": True,
            "has_wiki": True,
            "archived": False,
            "size": 256
        }
    ]


@pytest.fixture
def github_graphql_response(github_profile_data, github_repositories_data):
    """Sample GraphQL response from GitHub API."""
    return {
        "data": {
            "user": {
                **github_profile_data,
                "publicRepositories": {"totalCount": github_profile_data["public_repos"]},
                "followers": {"totalCount": github_profile_data["followers"]},
                "following": {"totalCount": github_profile_data["following"]},
                "repositories": {
                    "nodes": [
                        {
                            "name": repo["name"],
                            "description": repo["description"],
                            "url": repo["html_url"],
                            "homepageUrl": repo["homepage"],
                            "primaryLanguage": {"name": repo["language"], "color": "#555555"} if repo["language"] else None,
                            "stargazerCount": repo["stargazers_count"],
                            "forkCount": repo["forks_count"],
                            "watchers": {"totalCount": repo["watchers_count"]},
                            "createdAt": repo["created_at"],
                            "updatedAt": repo["updated_at"],
                            "repositoryTopics": {
                                "nodes": [{"topic": {"name": topic}} for topic in repo.get("topics", [])]
                            },
                            "languages": {
                                "nodes": [{"name": lang, "color": "#555555"} for lang in repo.get("languages", [])],
                                "totalSize": repo["size"] * 1024
                            },
                            "hasIssuesEnabled": repo["has_issues"],
                            "hasWikiEnabled": repo["has_wiki"],
                            "isArchived": repo["archived"]
                        }
                        for repo in github_repositories_data
                    ]
                },
                "pinnedItems": {"nodes": []},
                "contributionsCollection": {
                    "totalCommitContributions": 1250,
                    "totalPullRequestContributions": 45,
                    "totalIssueContributions": 15,
                    "totalRepositoryContributions": 8
                }
            }
        }
    }


# AI Provider Mock Data
@pytest.fixture
def valid_portfolio_data():
    """Valid portfolio data structure for AI response testing."""
    return {
        "name": "The Octocat",
        "title": "Software Developer & GitHub Mascot",
        "bio": "Passionate developer working on innovative projects at GitHub. Expert in C, HTML, and Ruby with a focus on open source collaboration.",
        "skills": [
            "C Programming", "HTML/CSS", "Ruby", "Git", "GitHub Actions",
            "Open Source", "Version Control", "Software Development", 
            "Technical Writing", "Community Building", "DevOps", "Shell Scripting"
        ],
        "contact": {
            "email": "octocat@github.com",
            "location": "San Francisco",
            "website": "https://github.blog"
        },
        "projects": [
            {
                "name": "Hello-World",
                "description": "My foundational repository demonstrating C programming fundamentals and GitHub workflow basics.",
                "technologies": ["C", "Makefile", "Git"],
                "github_url": "https://github.com/octocat/Hello-World",
                "stars": "2100",
                "highlights": [
                    "Demonstrates clean C programming practices",
                    "Excellent introduction to version control",
                    "Over 2000 stars from the community"
                ]
            },
            {
                "name": "Spoon-Knife",
                "description": "A demonstration repository showcasing HTML/CSS skills and GitHub forking workflow.",
                "technologies": ["HTML", "CSS", "Git"],
                "github_url": "https://github.com/octocat/Spoon-Knife",
                "stars": "13000",
                "highlights": [
                    "Most forked repository for learning Git",
                    "Clean and responsive HTML/CSS design",
                    "Educational resource for thousands of developers"
                ]
            }
        ],
        "social_links": {
            "github": "https://github.com/octocat",
            "twitter": "https://twitter.com/github",
            "linkedin": None
        },
        "achievements": [
            "13,000+ stars on Spoon-Knife repository",
            "9,000+ followers on GitHub",
            "Core contributor to multiple open source projects",
            "Recognized as GitHub mascot and community leader"
        ],
        "experience": [
            {
                "type": "work",
                "title": "Software Developer at GitHub",
                "description": "Contributing to GitHub's core platform and community initiatives",
                "period": "2011 - Present"
            },
            {
                "type": "project",
                "title": "Open Source Contributor",
                "description": "Active maintainer of multiple repositories with strong community engagement",
                "period": "2011 - Present"
            }
        ]
    }


@pytest.fixture
def valid_react_component():
    """Valid React component for AI code generation testing."""
    return '''import React from 'react';

const StudentPortfolio = () => {
  return (
    <div className="min-h-screen bg-gray-900 text-white">
      {/* Hero Section */}
      <section className="py-20 px-6 text-center">
        <div className="max-w-4xl mx-auto">
          <h1 className="text-5xl font-bold mb-4">The Octocat</h1>
          <h2 className="text-2xl text-blue-400 mb-6">Software Developer & GitHub Mascot</h2>
          <p className="text-lg text-gray-300 max-w-2xl mx-auto">
            Passionate developer working on innovative projects at GitHub. Expert in C, HTML, and Ruby with a focus on open source collaboration.
          </p>
        </div>
      </section>

      {/* Skills Section */}
      <section className="py-16 px-6">
        <div className="max-w-6xl mx-auto">
          <h3 className="text-3xl font-bold text-center mb-12">Technical Skills</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {["C Programming", "HTML/CSS", "Ruby", "Git", "GitHub Actions", "Open Source", "Version Control", "Software Development"].map((skill) => (
              <div key={skill} className="bg-gray-800 px-4 py-2 rounded-lg text-center hover:bg-blue-600 transition-colors">
                {skill}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Projects Section */}
      <section className="py-16 px-6 bg-gray-800">
        <div className="max-w-6xl mx-auto">
          <h3 className="text-3xl font-bold text-center mb-12">Featured Projects</h3>
          <div className="grid md:grid-cols-2 gap-8">
            <div className="bg-gray-900 p-6 rounded-lg hover:transform hover:scale-105 transition-all">
              <h4 className="text-xl font-bold mb-2">Hello-World</h4>
              <p className="text-gray-300 mb-4">My foundational repository demonstrating C programming fundamentals and GitHub workflow basics.</p>
              <div className="flex flex-wrap gap-2 mb-4">
                {["C", "Makefile", "Git"].map((tech) => (
                  <span key={tech} className="bg-blue-600 px-2 py-1 rounded text-sm">{tech}</span>
                ))}
              </div>
              <a href="https://github.com/octocat/Hello-World" target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:underline">
                View Project ⭐ 2100
              </a>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default StudentPortfolio;'''


@pytest.fixture
def invalid_json_response():
    """Invalid JSON response for retry testing."""
    return '''<think>
Let me generate a portfolio for this user. First I need to analyze their data...
</think>

Here's the portfolio data:
{
  "name": "The Octocat",
  "title": "Software Developer",
  // This is an invalid comment in JSON
  "bio": "Passionate developer...",
  "skills": ["C Programming", "HTML/CSS"],
  "contact": {
    "email": "octocat@github.com",
    "location": "San Francisco"
  }
}'''


@pytest.fixture
def invalid_react_component():
    """Invalid React component for retry testing."""
    return '''// This is not a valid React component
function BrokenComponent() {
  return (
    <div>
      <h1>Missing closing tag
      <p>Unbalanced brackets{</p>
    </div>
  // Missing closing bracket and export
'''


# HTTP Mock Fixtures
@pytest.fixture
def respx_mock():
    """Provide respx mock for HTTP requests."""
    with respx.mock(base_url="https://api.github.com") as mock:
        yield mock


@pytest.fixture
def github_rate_limit_response():
    """GitHub rate limit API response."""
    return {
        "resources": {
            "core": {
                "limit": 5000,
                "remaining": 4999,
                "reset": int(time.time()) + 3600,
                "used": 1
            },
            "graphql": {
                "limit": 5000,
                "remaining": 4999,
                "reset": int(time.time()) + 3600,
                "used": 1
            }
        }
    }


@pytest.fixture
def groq_chat_completion_response(valid_portfolio_data):
    """Groq API chat completion response."""
    return {
        "id": "chatcmpl-test-123",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": "qwen/qwen2.5-coder-32b-instruct",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": json.dumps(valid_portfolio_data)
                },
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": 150,
            "completion_tokens": 500,
            "total_tokens": 650
        }
    }


@pytest.fixture
def nim_chat_completion_response(valid_portfolio_data):
    """NVIDIA NIM API chat completion response."""
    return {
        "id": "cmpl-nim-test-456",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": "nvidia/qwen2.5-coder-32b-instruct",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": json.dumps(valid_portfolio_data)
                },
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": 150,
            "completion_tokens": 500,
            "total_tokens": 650
        }
    }


# Provider Mock Fixtures
@pytest.fixture
def mock_provider_manager():
    """Mock multi-provider manager for isolated testing."""
    manager = AsyncMock()
    manager.generate_portfolio_data.return_value = valid_portfolio_data()
    manager.generate_react_component.return_value = valid_react_component()
    manager.generate_complete_portfolio.return_value = (
        valid_portfolio_data(), 
        valid_react_component()
    )
    manager.check_all_providers_health.return_value = {
        "groq": True,
        "nim": True
    }
    manager.get_provider_stats.return_value = {
        "groq": {
            "status": "healthy",
            "requests": 10,
            "successes": 9,
            "failures": 1,
            "rate_limited": False,
            "current_rpm": 5,
            "current_tpm": 2500
        },
        "nim": {
            "status": "healthy", 
            "requests": 5,
            "successes": 5,
            "failures": 0,
            "rate_limited": False,
            "current_rpm": 2,
            "current_tpm": 1200
        }
    }
    return manager


@pytest.fixture
def mock_github_service():
    """Mock GitHub service for isolated testing."""
    service = AsyncMock()
    service.get_user_data.return_value = (
        github_profile_data(),
        github_repositories_data()
    )
    service._check_rate_limit.return_value = True
    return service


# Test Data Factories
class TestDataFactory:
    """Factory for generating test data with variations."""
    
    @staticmethod
    def github_user(username: str = "testuser", **overrides) -> Dict[str, Any]:
        """Generate GitHub user data with optional overrides."""
        base_data = {
            "login": username,
            "name": f"Test User {username}",
            "bio": f"Test bio for {username}",
            "company": "Test Company",
            "location": "Test City",
            "email": f"{username}@test.com",
            "blog": f"https://{username}.dev",
            "public_repos": 5,
            "followers": 100,
            "following": 50,
            "created_at": "2020-01-01T00:00:00Z",
            "updated_at": "2023-01-01T00:00:00Z"
        }
        base_data.update(overrides)
        return base_data
    
    @staticmethod
    def github_repo(name: str = "test-repo", **overrides) -> Dict[str, Any]:
        """Generate GitHub repository data with optional overrides."""
        base_data = {
            "name": name,
            "description": f"Test repository {name}",
            "html_url": f"https://github.com/testuser/{name}",
            "language": "Python",
            "stargazers_count": 10,
            "forks_count": 5,
            "watchers_count": 10,
            "created_at": "2023-01-01T00:00:00Z",
            "updated_at": "2023-06-01T00:00:00Z",
            "topics": ["testing", "python"],
            "archived": False,
            "size": 100
        }
        base_data.update(overrides)
        return base_data


@pytest.fixture
def test_data_factory():
    """Provide test data factory."""
    return TestDataFactory


# Assertion Helpers
class AssertionHelpers:
    """Helper methods for common test assertions."""
    
    @staticmethod
    def assert_valid_portfolio_response(response_data: Dict[str, Any]):
        """Assert response matches PortfolioResponse schema."""
        assert "portfolio_data" in response_data
        assert "component_code" in response_data
        assert "metadata" in response_data
        
        portfolio = response_data["portfolio_data"]
        assert "name" in portfolio
        assert "title" in portfolio
        assert "bio" in portfolio
        assert "skills" in portfolio
        assert isinstance(portfolio["skills"], list)
        assert "projects" in portfolio
        assert isinstance(portfolio["projects"], list)
        
        component = response_data["component_code"]
        assert "React" in component
        assert "export default" in component
        
        metadata = response_data["metadata"]
        assert "github_username" in metadata
        assert "generated_at" in metadata
    
    @staticmethod
    def assert_logs_contain(caplog, level: str, message_fragment: str):
        """Assert logs contain specific message at given level."""
        records = [r for r in caplog.records if r.levelname == level.upper()]
        matching_records = [r for r in records if message_fragment in r.message]
        assert len(matching_records) > 0, f"No {level} logs found containing '{message_fragment}'"
    
    @staticmethod
    def assert_response_time_acceptable(response_time: float, max_seconds: float = 5.0):
        """Assert API response time is within acceptable limits."""
        assert response_time < max_seconds, f"Response time {response_time}s exceeds limit {max_seconds}s"


@pytest.fixture
def assertion_helpers():
    """Provide assertion helpers."""
    return AssertionHelpers


# Async Test Utilities
@pytest.fixture
async def wait_for_condition():
    """Utility to wait for async conditions with timeout."""
    async def _wait(condition_func, timeout_seconds: float = 5.0, poll_interval: float = 0.1):
        """Wait for condition to become True within timeout."""
        start_time = time.time()
        while time.time() - start_time < timeout_seconds:
            if await condition_func() if asyncio.iscoroutinefunction(condition_func) else condition_func():
                return True
            await asyncio.sleep(poll_interval)
        return False
    return _wait


# Performance Testing Fixtures
@pytest.fixture
def performance_tracker():
    """Track performance metrics during tests."""
    class PerformanceTracker:
        def __init__(self):
            self.metrics = {}
            self.start_times = {}
        
        def start_timer(self, name: str):
            self.start_times[name] = time.time()
        
        def end_timer(self, name: str):
            if name in self.start_times:
                duration = time.time() - self.start_times[name]
                self.metrics[name] = duration
                del self.start_times[name]
                return duration
            return None
        
        def get_metric(self, name: str) -> float:
            return self.metrics.get(name, 0.0)
        
        def assert_metric_under(self, name: str, max_duration: float):
            actual = self.get_metric(name)
            assert actual < max_duration, f"Metric {name} ({actual}s) exceeds limit ({max_duration}s)"
    
    return PerformanceTracker()
