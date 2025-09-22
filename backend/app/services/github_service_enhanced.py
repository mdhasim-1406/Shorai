"""
Enhanced GitHub service with GraphQL primary and REST API fallback.
Provides robust data fetching with rate limiting, error handling, and fallback mechanisms.
"""

import os
import asyncio
from typing import Dict, Any, List, Optional, Tuple
import httpx
from fastapi import HTTPException
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnhancedGitHubService:
    """Enhanced GitHub API service with GraphQL primary and REST fallback."""
    
    def __init__(self):
        self.token = os.getenv('GITHUB_TOKEN')
        self.timeout = int(os.getenv('REQUEST_TIMEOUT', '30'))
        
        if not self.token:
            logger.error("GITHUB_TOKEN not found in environment variables")
            raise ValueError("GITHUB_TOKEN is required")
        
        # API endpoints
        self.graphql_url = "https://api.github.com/graphql"
        self.rest_base_url = "https://api.github.com"
        
        # Headers for both GraphQL and REST
        self.headers = {
            'Authorization': f'Bearer {self.token}',
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'Shorai-Portfolio-Generator/1.0'
        }
        
        self.graphql_headers = {
            **self.headers,
            'Content-Type': 'application/json'
        }
        
        # Rate limiting
        self.rate_limit_remaining = 5000
        self.rate_limit_reset = 0
        
    async def _check_rate_limit(self) -> bool:
        """
        Check GitHub API rate limit status.
        
        Returns:
            True if API calls are available, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.rest_base_url}/rate_limit",
                    headers=self.headers
                )
                
                if response.status_code == 200:
                    data = response.json()
                    core_limit = data.get('resources', {}).get('core', {})
                    
                    self.rate_limit_remaining = core_limit.get('remaining', 0)
                    self.rate_limit_reset = core_limit.get('reset', 0)
                    
                    logger.info(f"Rate limit remaining: {self.rate_limit_remaining}")
                    return self.rate_limit_remaining > 10  # Keep some buffer
                    
        except Exception as e:
            logger.warning(f"Could not check rate limit: {str(e)}")
            return True  # Assume OK if we can't check
    
    async def _make_graphql_request(self, query: str, variables: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Make a GraphQL request to GitHub API.
        
        Args:
            query: GraphQL query string
            variables: Query variables
            
        Returns:
            GraphQL response data
            
        Raises:
            Exception: If request fails
        """
        payload = {
            "query": query,
            "variables": variables or {}
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                self.graphql_url,
                headers=self.graphql_headers,
                json=payload
            )
            
            if response.status_code == 401:
                raise HTTPException(status_code=401, detail="Invalid GitHub token")
            elif response.status_code == 403:
                raise HTTPException(status_code=403, detail="GitHub API rate limit exceeded")
            elif response.status_code != 200:
                raise Exception(f"GraphQL request failed: {response.status_code}")
            
            data = response.json()
            
            if 'errors' in data:
                error_messages = [error.get('message', 'Unknown error') for error in data['errors']]
                raise Exception(f"GraphQL errors: {', '.join(error_messages)}")
            
            return data.get('data', {})
    
    async def _make_rest_request(self, endpoint: str) -> Dict[str, Any]:
        """
        Make a REST API request to GitHub.
        
        Args:
            endpoint: API endpoint (without base URL)
            
        Returns:
            REST API response data
            
        Raises:
            Exception: If request fails
        """
        url = f"{self.rest_base_url}{endpoint}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, headers=self.headers)
            
            if response.status_code == 401:
                raise HTTPException(status_code=401, detail="Invalid GitHub token")
            elif response.status_code == 403:
                raise HTTPException(status_code=403, detail="GitHub API rate limit exceeded")
            elif response.status_code == 404:
                raise HTTPException(status_code=404, detail="GitHub user not found")
            elif response.status_code != 200:
                raise Exception(f"REST request failed: {response.status_code}")
            
            return response.json()
    
    async def get_user_profile_graphql(self, username: str) -> Dict[str, Any]:
        """
        Get user profile using GraphQL.
        
        Args:
            username: GitHub username
            
        Returns:
            User profile data
        """
        query = """
        query GetUserProfile($username: String!) {
            user(login: $username) {
                login
                name
                bio
                company
                location
                email
                websiteUrl
                twitterUsername
                avatarUrl
                repositories(first: 1) {
                    totalCount
                }
                followers {
                    totalCount
                }
                following {
                    totalCount
                }
                createdAt
                updatedAt
                url
                repositories(
                    first: 30,
                    orderBy: {field: UPDATED_AT, direction: DESC},
                    privacy: PUBLIC,
                    isFork: false
                ) {
                    nodes {
                        name
                        description
                        url
                        homepageUrl
                        primaryLanguage {
                            name
                            color
                        }
                        stargazerCount
                        forkCount
                        watchers {
                            totalCount
                        }
                        createdAt
                        updatedAt
                        repositoryTopics(first: 10) {
                            nodes {
                                topic {
                                    name
                                }
                            }
                        }
                        languages(first: 5, orderBy: {field: SIZE, direction: DESC}) {
                            nodes {
                                name
                                color
                            }
                            totalSize
                        }
                        hasIssuesEnabled
                        hasWikiEnabled
                        isArchived
                        isEmpty
                    }
                }
                pinnedItems(first: 6, types: REPOSITORY) {
                    nodes {
                        ... on Repository {
                            name
                            description
                            url
                            primaryLanguage {
                                name
                                color
                            }
                            stargazerCount
                        }
                    }
                }
                contributionsCollection {
                    totalCommitContributions
                    totalPullRequestContributions
                    totalIssueContributions
                    totalRepositoryContributions
                }
            }
        }
        """
        
        variables = {"username": username}
        data = await self._make_graphql_request(query, variables)
        return data.get('user', {})
    
    async def get_user_profile_rest(self, username: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Get user profile and repositories using REST API (fallback).
        
        Args:
            username: GitHub username
            
        Returns:
            Tuple of (profile_data, repositories_data)
        """
        # Get user profile
        profile = await self._make_rest_request(f"/users/{username}")
        
        # Get repositories
        repos = await self._make_rest_request(
            f"/users/{username}/repos?type=public&sort=updated&per_page=30&page=1"
        )
        
        return profile, repos
    
    def _normalize_graphql_data(self, graphql_data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Normalize GraphQL response to match REST API format.
        
        Args:
            graphql_data: Raw GraphQL response
            
        Returns:
            Tuple of (normalized_profile, normalized_repositories)
        """
        # Normalize profile data
        repositories_data = graphql_data.get('repositories')
        public_repos_count = repositories_data.get('totalCount', 0) if isinstance(repositories_data, dict) else 0
        
        followers_data = graphql_data.get('followers') 
        followers_count = followers_data.get('totalCount', 0) if isinstance(followers_data, dict) else 0
        
        following_data = graphql_data.get('following')
        following_count = following_data.get('totalCount', 0) if isinstance(following_data, dict) else 0
        
        profile = {
            'login': graphql_data.get('login'),
            'name': graphql_data.get('name'),
            'bio': graphql_data.get('bio'),
            'company': graphql_data.get('company'),
            'location': graphql_data.get('location'),
            'email': graphql_data.get('email'),
            'blog': graphql_data.get('websiteUrl'),
            'twitter_username': graphql_data.get('twitterUsername'),
            'avatar_url': graphql_data.get('avatarUrl'),
            'html_url': graphql_data.get('url'),
            'public_repos': public_repos_count,
            'followers': followers_count,
            'following': following_count,
            'created_at': graphql_data.get('createdAt'),
            'updated_at': graphql_data.get('updatedAt'),
        }
        
        # Normalize repositories data
        repositories = []
        repo_nodes = graphql_data.get('repositories', {}).get('nodes', [])
        
        for repo in repo_nodes:
            # Safely extract primary language
            primary_language = repo.get('primaryLanguage')
            language_name = primary_language.get('name') if isinstance(primary_language, dict) else None
            
            # Safely extract watchers count
            watchers = repo.get('watchers')
            watchers_count = watchers.get('totalCount', 0) if isinstance(watchers, dict) else 0
            
            # Safely extract languages data
            languages_data = repo.get('languages')
            if isinstance(languages_data, dict):
                languages_list = [lang['name'] for lang in languages_data.get('nodes', []) if isinstance(lang, dict)]
                total_size = languages_data.get('totalSize', 0)
            else:
                languages_list = []
                total_size = 0
            
            # Safely extract repository topics
            repo_topics = repo.get('repositoryTopics')
            if isinstance(repo_topics, dict):
                topics_list = [topic['topic']['name'] for topic in repo_topics.get('nodes', []) 
                              if isinstance(topic, dict) and isinstance(topic.get('topic'), dict)]
            else:
                topics_list = []
            
            normalized_repo = {
                'name': repo.get('name'),
                'description': repo.get('description'),
                'html_url': repo.get('url'),
                'homepage': repo.get('homepageUrl'),
                'language': language_name,
                'stargazers_count': repo.get('stargazerCount', 0),
                'forks_count': repo.get('forkCount', 0),
                'watchers_count': watchers_count,
                'created_at': repo.get('createdAt'),
                'updated_at': repo.get('updatedAt'),
                'topics': topics_list,
                'languages': languages_list,
                'has_issues': repo.get('hasIssuesEnabled', False),
                'has_wiki': repo.get('hasWikiEnabled', False),
                'archived': repo.get('isArchived', False),
                'size': total_size,
            }
            repositories.append(normalized_repo)
        
        return profile, repositories
    
    def _filter_quality_repositories(self, repositories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter repositories to show only quality ones.
        
        Args:
            repositories: List of repository data
            
        Returns:
            Filtered list of quality repositories
        """
        quality_repos = []
        
        for repo in repositories:
            # Skip if archived, empty, or fork
            if repo.get('archived') or repo.get('size', 0) == 0:
                continue
            
            # Skip if no description and no stars
            if not repo.get('description') and repo.get('stargazers_count', 0) == 0:
                continue
            
            # Skip if it's clearly a config or documentation repo
            name_lower = repo.get('name', '').lower()
            if any(skip_term in name_lower for skip_term in ['config', 'dotfiles', '.github']):
                continue
            
            quality_repos.append(repo)
        
        # Sort by stars, then by recent activity
        quality_repos.sort(
            key=lambda x: (x.get('stargazers_count', 0), x.get('updated_at', '')),
            reverse=True
        )
        
        return quality_repos[:15]  # Limit to top 15
    
    async def get_user_data(self, username: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Get comprehensive user data with GraphQL primary and REST fallback.
        
        Args:
            username: GitHub username
            
        Returns:
            Tuple of (user_profile, filtered_repositories)
            
        Raises:
            HTTPException: If user data cannot be retrieved
        """
        # Check rate limit first
        if not await self._check_rate_limit():
            raise HTTPException(
                status_code=429,
                detail="GitHub API rate limit exceeded. Please try again later."
            )
        
        try:
            logger.info(f"Attempting to fetch user data for {username} using GraphQL")
            
            # Try GraphQL first (more efficient, single request)
            graphql_data = await self.get_user_profile_graphql(username)
            
            if not graphql_data:
                raise Exception("No data returned from GraphQL")
            
            # Normalize GraphQL data to REST format
            profile, repositories = self._normalize_graphql_data(graphql_data)
            
            logger.info(f"Successfully fetched data using GraphQL for {username}")
            
        except Exception as e:
            logger.warning(f"GraphQL request failed for {username}: {str(e)}")
            logger.info(f"Falling back to REST API for {username}")
            
            try:
                # Fallback to REST API
                profile, repositories = await self.get_user_profile_rest(username)
                logger.info(f"Successfully fetched data using REST API for {username}")
                
            except Exception as rest_error:
                logger.error(f"Both GraphQL and REST failed for {username}: {str(rest_error)}")
                if isinstance(rest_error, HTTPException):
                    raise rest_error
                raise HTTPException(
                    status_code=502,
                    detail=f"Failed to fetch GitHub data: {str(rest_error)}"
                )
        
        # Filter repositories for quality
        filtered_repos = self._filter_quality_repositories(repositories)
        
        logger.info(f"Found {len(filtered_repos)} quality repositories for {username}")
        
        return profile, filtered_repos

    async def get_repository_readme(self, username: str, repo_name: str) -> Optional[str]:
        """
        Fetch README content for a specific repository.
        
        Args:
            username: GitHub username
            repo_name: Repository name
            
        Returns:
            README content as string, or None if not found
        """
        try:
            # Check rate limit first
            if not await self._check_rate_limit():
                logger.warning("Rate limit exceeded - cannot fetch README")
                await asyncio.sleep(60)  # Wait before retrying
                return None
            
            url = f"{self.base_url}/repos/{username}/{repo_name}/readme"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=self.headers)
                if response.status_code == 200:
                    data = response.json()
                    # README content is base64 encoded
                    content = data.get('content', '')
                    if content:
                        import base64
                        decoded_content = base64.b64decode(content).decode('utf-8')
                        logger.info(f"Successfully fetched README for {username}/{repo_name}")
                        return decoded_content
                elif response.status_code == 404:
                    logger.debug(f"No README found for {username}/{repo_name}")
                    return None
                else:
                    logger.warning(f"Failed to fetch README for {username}/{repo_name}: {response.status_code}")
                    return None
                        
        except Exception as e:
            logger.error(f"Error fetching README for {username}/{repo_name}: {str(e)}")
            return None


# Create a global instance
enhanced_github_service = EnhancedGitHubService()
