"""
Prompt factory for generating AI prompts based on unified data and style preferences.
Isolates prompt engineering logic from API endpoints.
"""

from typing import Dict, Any, Optional
import json


def build_generation_prompt(
    github_data: Optional[Dict[str, Any]] = None,
    linkedin_data: Optional[Dict[str, Any]] = None,
    style: str = "professional",
    template_preferences: Optional[Dict[str, Any]] = None
) -> str:
    """
    Build a comprehensive AI prompt for portfolio generation.
    
    Args:
        github_data: GitHub profile and repository data
        linkedin_data: Parsed LinkedIn resume data
        style: Portfolio style (professional, creative, minimal, modern)
        template_preferences: Additional customization preferences
        
    Returns:
        Formatted prompt string for AI generation
    """
    
    # Style-specific instructions
    style_instructions = {
        "professional": {
            "tone": "formal, corporate-friendly",
            "colors": "neutral colors (blues, grays, whites)",
            "typography": "clean, readable fonts like Inter or Roboto",
            "layout": "structured grid layout with clear sections",
            "elements": "focus on experience timeline, skills matrix, achievements"
        },
        "creative": {
            "tone": "bold, artistic, expressive",
            "colors": "vibrant colors with creative gradients",
            "typography": "unique, artistic fonts with personality",
            "layout": "asymmetrical, dynamic layouts with visual interest",
            "elements": "creative animations, custom graphics, portfolio showcases"
        },
        "minimal": {
            "tone": "clean, simple, sophisticated",
            "colors": "monochrome with subtle accents",
            "typography": "minimal, elegant fonts with lots of whitespace",
            "layout": "spacious, breathing room between elements",
            "elements": "essential information only, clean lines, subtle shadows"
        },
        "modern": {
            "tone": "contemporary, tech-forward",
            "colors": "modern gradients and tech-inspired colors",
            "typography": "modern sans-serif fonts",
            "layout": "card-based layouts with subtle animations",
            "elements": "interactive elements, hover effects, modern UI patterns"
        }
    }
    
    current_style = style_instructions.get(style, style_instructions["professional"])
    
    # Build the prompt
    prompt = f"""Generate a complete, fully functional React portfolio component with the following specifications:

STYLE: {style.upper()}
- Tone: {current_style['tone']}
- Colors: {current_style['colors']}
- Typography: {current_style['typography']}
- Layout: {current_style['layout']}
- Key Elements: {current_style['elements']}

TECHNICAL REQUIREMENTS:
- Use React functional components with hooks
- Style with Tailwind CSS classes only
- Make it fully responsive (mobile-first design)
- Include smooth animations and transitions
- Export as default component named 'Portfolio'
- No external dependencies except React and Tailwind

DATA TO INCLUDE:
"""
    
    # Add GitHub data section
    if github_data:
        prompt += "\nGITHUB DATA:\n"
        
        if 'profile' in github_data:
            profile = github_data['profile']
            prompt += f"Name: {profile.get('name', 'N/A')}\n"
            prompt += f"Bio: {profile.get('bio', 'N/A')}\n"
            prompt += f"Location: {profile.get('location', 'N/A')}\n"
            prompt += f"Company: {profile.get('company', 'N/A')}\n"
            prompt += f"Blog: {profile.get('blog', 'N/A')}\n"
            prompt += f"Public Repositories: {profile.get('public_repos', 0)}\n"
            prompt += f"Followers: {profile.get('followers', 0)}\n"
            prompt += f"Following: {profile.get('following', 0)}\n"
        
        if 'repositories' in github_data and github_data['repositories']:
            prompt += "\nTOP REPOSITORIES:\n"
            for repo in github_data['repositories'][:6]:  # Top 6 repos
                prompt += f"- {repo.get('name', 'Unknown')}: {repo.get('description', 'No description')}\n"
                prompt += f"  Language: {repo.get('language', 'N/A')}, Stars: {repo.get('stargazers_count', 0)}\n"
                if repo.get('topics'):
                    prompt += f"  Topics: {', '.join(repo['topics'])}\n"
    
    # Add LinkedIn data section
    if linkedin_data:
        prompt += "\nLINKEDIN DATA:\n"
        
        if 'experience' in linkedin_data and linkedin_data['experience']:
            prompt += "EXPERIENCE:\n"
            for exp in linkedin_data['experience'][:5]:  # Top 5 experiences
                prompt += f"- {exp}\n"
        
        if 'education' in linkedin_data and linkedin_data['education']:
            prompt += "EDUCATION:\n"
            for edu in linkedin_data['education']:
                prompt += f"- {edu}\n"
        
        if 'skills' in linkedin_data and linkedin_data['skills']:
            prompt += "SKILLS:\n"
            for skill in linkedin_data['skills'][:10]:  # Top 10 skills
                prompt += f"- {skill}\n"
        
        if 'contact' in linkedin_data and linkedin_data['contact']:
            contact = linkedin_data['contact']
            if contact.get('email'):
                prompt += f"Email: {contact['email']}\n"
            if contact.get('phone'):
                prompt += f"Phone: {contact['phone']}\n"
    
    # Add template preferences
    if template_preferences:
        prompt += f"\nADDITIONAL PREFERENCES:\n{json.dumps(template_preferences, indent=2)}\n"
    
    # Add generation instructions
    prompt += f"""

GENERATION INSTRUCTIONS:
1. Create a visually stunning {style} portfolio that showcases the person's skills and experience
2. Structure the component with clear sections: Header, About, Experience, Projects, Skills, Contact
3. Use the GitHub repositories as project showcases with proper descriptions
4. Integrate LinkedIn experience data into the experience section
5. Make the design mobile-responsive with Tailwind CSS
6. Add subtle animations and hover effects appropriate for the {style} style
7. Include social links and contact information prominently
8. Use semantic HTML structure for accessibility
9. Return ONLY the React component code, no explanations or markdown

EXAMPLE STRUCTURE:
```jsx
import React from 'react';

const Portfolio = () => {{
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      {{/* Header Section */}}
      <header className="...">
        {{/* Name, title, social links */}}
      </header>
      
      {{/* About Section */}}
      <section className="...">
        {{/* Bio, summary */}}
      </section>
      
      {{/* Experience Section */}}
      <section className="...">
        {{/* Work experience from LinkedIn */}}
      </section>
      
      {{/* Projects Section */}}
      <section className="...">
        {{/* GitHub repositories as projects */}}
      </section>
      
      {{/* Skills Section */}}
      <section className="...">
        {{/* Technical skills */}}
      </section>
      
      {{/* Contact Section */}}
      <footer className="...">
        {{/* Contact information */}}
      </footer>
    </div>
  );
}};

export default Portfolio;
```

Generate the complete, functional React component now:"""
    
    return prompt


def build_fallback_prompt(style: str, basic_info: Optional[Dict[str, Any]] = None) -> str:
    """
    Build a simplified prompt for fallback generation when AI is unavailable.
    
    Args:
        style: Portfolio style
        basic_info: Basic information if available
        
    Returns:
        Simplified prompt for emergency generation
    """
    return f"""Generate a simple {style} portfolio template with placeholder content.
Style: {style}
Include basic sections: Header, About, Skills, Projects, Contact.
Use Tailwind CSS for styling.
Make it responsive and professional."""


def get_style_specific_classes(style: str) -> Dict[str, str]:
    """
    Get Tailwind CSS classes specific to each style.
    
    Args:
        style: Portfolio style
        
    Returns:
        Dictionary of CSS classes for different elements
    """
    style_classes = {
        "professional": {
            "background": "bg-gradient-to-br from-slate-50 to-slate-100",
            "text_primary": "text-slate-800",
            "text_secondary": "text-slate-600",
            "accent": "text-blue-600",
            "card": "bg-white shadow-sm border border-slate-200",
            "button": "bg-blue-600 hover:bg-blue-700 text-white"
        },
        "creative": {
            "background": "bg-gradient-to-br from-purple-50 via-pink-50 to-yellow-50",
            "text_primary": "text-gray-800",
            "text_secondary": "text-gray-600",
            "accent": "text-purple-600",
            "card": "bg-white shadow-lg border-l-4 border-purple-500",
            "button": "bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700 text-white"
        },
        "minimal": {
            "background": "bg-white",
            "text_primary": "text-gray-900",
            "text_secondary": "text-gray-600",
            "accent": "text-gray-800",
            "card": "bg-gray-50 border border-gray-200",
            "button": "bg-gray-900 hover:bg-gray-800 text-white"
        },
        "modern": {
            "background": "bg-gradient-to-br from-indigo-50 via-slate-50 to-cyan-50",
            "text_primary": "text-slate-900",
            "text_secondary": "text-slate-600",
            "accent": "text-indigo-600",
            "card": "bg-white/70 backdrop-blur-sm shadow-xl border border-white/20",
            "button": "bg-gradient-to-r from-indigo-600 to-cyan-600 hover:from-indigo-700 hover:to-cyan-700 text-white"
        }
    }
    
    return style_classes.get(style, style_classes["professional"])
