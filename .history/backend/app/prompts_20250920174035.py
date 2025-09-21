"""
Reusable prompt templates for AI-powered portfolio generation.
Contains structured prompts for content synthesis and React component generation.
"""

def get_portfolio_data_prompt(github_profile: dict, repositories: list) -> str:
    """
    Generate a prompt for synthesizing portfolio data from GitHub information.
    
    Args:
        github_profile: GitHub user profile data
        repositories: List of top repositories
        
    Returns:
        Formatted prompt string for AI model
    """
    
    repos_info = "\n".join([
        f"- {repo['name']}: {repo.get('description', 'No description')} "
        f"(Language: {repo.get('language', 'Unknown')}, Stars: {repo['stargazers_count']})"
        for repo in repositories[:5]  # Limit to top 5 repos
    ])
    
    prompt = f"""
You are an expert portfolio designer. Based on the following GitHub data, create a comprehensive JSON portfolio specification for this developer.

GITHUB PROFILE:
- Username: {github_profile['login']}
- Name: {github_profile.get('name', 'Not provided')}
- Bio: {github_profile.get('bio', 'Not provided')}
- Company: {github_profile.get('company', 'Not provided')}
- Location: {github_profile.get('location', 'Not provided')}
- Email: {github_profile.get('email', 'Not provided')}
- Blog: {github_profile.get('blog', 'Not provided')}
- Public Repos: {github_profile['public_repos']}
- Followers: {github_profile['followers']}
- Following: {github_profile['following']}
- GitHub URL: {github_profile['html_url']}

TOP REPOSITORIES:
{repos_info}

Generate a JSON object with the following structure:
{{
  "name": "Full name (use GitHub name or username if name not available)",
  "title": "Professional title based on their repositories and profile",
  "bio": "Professional bio (2-3 sentences) highlighting their skills and interests",
  "skills": ["List of 8-12 technical skills derived from repository languages and topics"],
  "contact": {{
    "email": "email if available, or null",
    "location": "location if available, or null",
    "website": "blog URL if available, or null"
  }},
  "projects": [
    {{
      "name": "Repository name",
      "description": "Enhanced description based on repo info",
      "technologies": ["Primary language and inferred tech stack"],
      "github_url": "Repository URL",
      "stars": "Star count",
      "highlights": ["2-3 key features or achievements"]
    }}
  ],
  "social_links": {{
    "github": "GitHub profile URL",
    "twitter": "Twitter URL if available, or null",
    "linkedin": "Inferred LinkedIn URL or null"
  }},
  "achievements": ["2-4 achievements based on repository stats and activity"],
  "experience": [
    {{
      "type": "education/work/project",
      "title": "Inferred from company or major projects",
      "description": "Brief description",
      "period": "Estimated timeframe"
    }}
  ]
}}

Important: 
1. Return ONLY valid JSON - no explanations, no markdown formatting, no code blocks
2. The response must start with opening brace and end with closing brace
3. All strings must be properly escaped
4. Do not include any text before or after the JSON object
"""
    
    return prompt.strip()


def get_react_component_prompt(portfolio_data: dict) -> str:
    """
    Generate a prompt for creating a React component from portfolio data.
    
    Args:
        portfolio_data: Structured portfolio data
        
    Returns:
        Formatted prompt string for AI model
    """
    
    prompt = f"""
You are an expert React developer and UI/UX designer. Create a stunning, modern portfolio website component using the following data.

PORTFOLIO DATA:
{portfolio_data}

Generate a complete React functional component with the following requirements:

1. **Component Structure**: 
   - Export default function named `StudentPortfolio`
   - Use modern React patterns (hooks, functional components)
   - No external dependencies except React

2. **Styling Requirements**:
   - Use only Tailwind CSS classes (assume Tailwind is available)
   - Create a modern, professional design
   - Responsive design (mobile-first approach)
   - Use a cohesive color scheme (e.g., blue/indigo theme)
   - Include smooth animations and hover effects
   - Use appropriate typography hierarchy

3. **Layout Sections** (in order):
   - **Hero Section**: Name, title, bio, profile image placeholder, contact links
   - **Skills Section**: Display skills as badges/pills
   - **Projects Section**: Project cards with descriptions, tech stack, GitHub links, stars
   - **Experience Section**: Timeline or card layout for experience/education
   - **Contact Section**: Contact information and social links

4. **Interactive Elements**:
   - Hover effects on project cards and buttons
   - Smooth scrolling between sections
   - Responsive navigation (if applicable)
   - External links should open in new tabs

5. **Code Quality**:
   - Clean, well-formatted code
   - Semantic HTML elements
   - Accessible design (proper alt texts, ARIA labels)
   - Consistent spacing and alignment

6. **Icons**: Use simple Tailwind classes or Unicode symbols for icons (GitHub, LinkedIn, etc.)

Return ONLY the React component code. No explanations, no markdown formatting, just the complete JavaScript code starting with the import and ending with the export.

Example structure:
```javascript
import React from 'react';

const StudentPortfolio = () => {{
  return (
    <div className="min-h-screen bg-gray-50">
      {{/* Your beautiful portfolio design here */}}
    </div>
  );
}};

export default StudentPortfolio;
```

Make it visually stunning and professional!
"""
    
    return prompt.strip()


def get_system_prompt() -> str:
    """
    Get the system prompt for the AI model.
    
    Returns:
        System prompt string
    """
    return """
You are an expert full-stack developer and portfolio designer with extensive experience in:
- Analyzing GitHub profiles and repositories
- Creating compelling professional portfolios
- Modern React development with Tailwind CSS
- JSON data structures and API design

Your task is to help generate student portfolios by:
1. Analyzing GitHub data to extract meaningful insights
2. Creating structured portfolio data in JSON format
3. Generating beautiful, responsive React components

Always provide accurate, well-structured, and professional output. Focus on highlighting the developer's strengths and potential based on their GitHub activity.
"""
