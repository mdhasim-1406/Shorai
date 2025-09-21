"""
GitHub service for fetching user profiles and repositories.
Handles GitHub API authentication, rate limiting, and error handling.
"""

import os
import asyncio
from typing import List, Dict, Any, Optional
import httpx
from fastapi import HTTPException
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GitHubService:
    """Service for interacting with GitHub API."""
    
    def __init__(self):
        self.github_token = os.getenv('GITHUB_TOKEN')
        self.base_url = os.getenv('GITHUB_API_BASE_URL', 'https://api.github.com')
        self.timeout = int(os.getenv('REQUEST_TIMEOUT', '30'))
        self.max_repos = int(os.getenv('MAX_REPOSITORIES', '5'))
        
        if not self.github_token:
            logger.warning("GITHUB_TOKEN not found in environment variables")
            
        self.headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'Shorai-Portfolio-Generator/1.0'
        }
        
        if self.github_token:
            self.headers['Authorization'] = f'token {self.github_token}'
    
    async def get_user_profile(self, username: str) -> Dict[str, Any]:
        """
        Fetch GitHub user profile information.
        
        Args:
            username: GitHub username
            
        Returns:
            User profile data dictionary
            
        Raises:
            HTTPException: If user not found or API error occurs
        """
        url = f"{self.base_url}/users/{username}"
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info(f"Fetching GitHub profile for user: {username}")
                response = await client.get(url, headers=self.headers)
                
                if response.status_code == 404:
                    raise HTTPException(
                        status_code=404,
                        detail=f"GitHub user '{username}' not found"
                    )
                elif response.status_code == 403:
                    raise HTTPException(
                        status_code=429,
                        detail="GitHub API rate limit exceeded. Please try again later."
                    )
                elif response.status_code != 200:
                    raise HTTPException(
                        status_code=502,
                        detail=f"GitHub API error: {response.status_code}"
                    )
                
                profile_data = response.json()
                logger.info(f"Successfully fetched profile for {username}")
                return profile_data
                
        except httpx.TimeoutException:
            logger.error(f"Timeout while fetching profile for {username}")
            raise HTTPException(
                status_code=504,
                detail="GitHub API request timed out"
            )
        except httpx.RequestError as e:
            logger.error(f"Request error while fetching profile for {username}: {str(e)}")
            raise HTTPException(
                status_code=502,
                detail="Failed to connect to GitHub API"
            )
    
    async def get_user_repositories(self, username: str) -> List[Dict[str, Any]]:
        """
        Fetch user's public repositories, sorted by stars and activity.
        
        Args:
            username: GitHub username
            
        Returns:
            List of repository data dictionaries
            
        Raises:
            HTTPException: If API error occurs
        """
        url = f"{self.base_url}/users/{username}/repos"
        params = {
            'type': 'public',
            'sort': 'updated',
            'per_page': 30,  # Fetch more to filter better repositories
            'page': 1
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info(f"Fetching repositories for user: {username}")
                response = await client.get(url, headers=self.headers, params=params)
                
                if response.status_code == 404:
                    # User exists but might have no public repos
                    return []
                elif response.status_code == 403:
                    raise HTTPException(
                        status_code=429,
                        detail="GitHub API rate limit exceeded. Please try again later."
                    )
                elif response.status_code != 200:
                    raise HTTPException(
                        status_code=502,
                        detail=f"GitHub API error: {response.status_code}"
                    )
                
                repositories = response.json()
                
                # Filter and sort repositories
                filtered_repos = self._filter_repositories(repositories)
                logger.info(f"Found {len(filtered_repos)} quality repositories for {username}")
                
                return filtered_repos[:self.max_repos]
                
        except httpx.TimeoutException:
            logger.error(f"Timeout while fetching repositories for {username}")
            raise HTTPException(
                status_code=504,
                detail="GitHub API request timed out"
            )
        except httpx.RequestError as e:
            logger.error(f"Request error while fetching repositories for {username}: {str(e)}")
            raise HTTPException(
                status_code=502,
                detail="Failed to connect to GitHub API"
            )
    
    def _filter_repositories(self, repositories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter and sort repositories to show the most relevant ones.
        
        Args:
            repositories: Raw repository data from GitHub API
            
        Returns:
            Filtered and sorted list of repositories
        """
        # Filter out forks and repositories without meaningful content
        filtered = []
        
        for repo in repositories:
            # Skip forks unless they have significant modifications
            if repo.get('fork', False):
                continue
                
            # Skip repositories without description or language
            if not repo.get('description') and not repo.get('language'):
                continue
            
            # Skip repositories with very low activity
            if repo.get('stargazers_count', 0) == 0 and repo.get('forks_count', 0) == 0:
                # Only include if recently updated (within last year)
                from datetime import datetime, timezone
                try:
                    updated_at = datetime.fromisoformat(repo['updated_at'].replace('Z', '+00:00'))
                    now = datetime.now(timezone.utc)
                    days_old = (now - updated_at).days
                    if days_old > 365:
                        continue
                except:
                    continue
            
            filtered.append(repo)
        
        # Sort by a combination of stars, forks, and recent activity
        def repo_score(repo):
            stars = repo.get('stargazers_count', 0)
            forks = repo.get('forks_count', 0)
            has_description = 1 if repo.get('description') else 0
            has_language = 1 if repo.get('language') else 0
            
            # Calculate recency score (more recent = higher score)
            try:
                from datetime import datetime, timezone
                updated_at = datetime.fromisoformat(repo['updated_at'].replace('Z', '+00:00'))
                now = datetime.now(timezone.utc)
                days_old = (now - updated_at).days
                recency_score = max(0, 1 - (days_old / 365))  # 1 for recent, 0 for 1+ year old
            except:
                recency_score = 0
            
            # Weighted score
            return (stars * 2) + (forks * 1) + (has_description * 5) + (has_language * 3) + (recency_score * 10)
        
        filtered.sort(key=repo_score, reverse=True)
        return filtered
    
    async def get_github_data(self, username: str) -> Dict[str, Any]:
        """
        Fetch complete GitHub data for a user (profile + repositories).
        
        Args:
            username: GitHub username
            
        Returns:
            Dictionary containing profile and repositories data
            
        Raises:
            HTTPException: If any API error occurs
        """
        try:
            # Fetch profile and repositories concurrently
            profile_task = self.get_user_profile(username)
            repos_task = self.get_user_repositories(username)
            
            profile, repositories = await asyncio.gather(profile_task, repos_task)
            
            return {
                'profile': profile,
                'repositories': repositories
            }
            
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            else:
                logger.error(f"Unexpected error fetching GitHub data for {username}: {str(e)}")
                raise HTTPException(
                    status_code=500,
                    detail="An unexpected error occurred while fetching GitHub data"
                )
    
    async def check_rate_limit(self) -> Dict[str, Any]:
        """
        Check GitHub API rate limit status.
        
        Returns:
            Rate limit information
        """
        url = f"{self.base_url}/rate_limit"
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=self.headers)
                
                if response.status_code == 200:
                    return response.json()
                else:
                    return {"error": f"Failed to check rate limit: {response.status_code}"}
                    
        except Exception as e:
            return {"error": f"Rate limit check failed: {str(e)}"}


# Global service instance
github_service = GitHubService()
