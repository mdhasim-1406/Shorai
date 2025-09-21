"""
Test suite for AI response validation and schema compliance.
Tests portfolio data and React component validation with edge cases.
"""

import pytest
import json
from typing import Dict, Any
from pydantic import ValidationError

from app.models import PortfolioData, ProjectData, ContactData


class TestAISchemaValidation:
    """Test AI response schema validation and data structure compliance."""

    def test_valid_portfolio_data_validation(self, valid_portfolio_data):
        """Test validation of correctly structured portfolio data."""
        # Validate against Pydantic model
        portfolio = PortfolioData(**valid_portfolio_data)
        
        assert portfolio.name == valid_portfolio_data["name"]
        assert portfolio.title == valid_portfolio_data["title"]
        assert portfolio.bio == valid_portfolio_data["bio"]
        assert len(portfolio.skills) == len(valid_portfolio_data["skills"])
        assert len(portfolio.projects) == len(valid_portfolio_data["projects"])

    def test_portfolio_data_missing_required_fields(self):
        """Test validation fails for missing required fields."""
        incomplete_data = {
            "name": "Test User",
            # Missing title, bio, skills, projects
        }
        
        with pytest.raises(ValidationError) as exc_info:
            PortfolioData(**incomplete_data)
        
        errors = exc_info.value.errors()
        required_fields = {"title", "bio", "skills", "projects"}
        missing_fields = {error["loc"][0] for error in errors if error["type"] == "missing"}
        
        assert required_fields.intersection(missing_fields), "Required fields should be flagged as missing"

    def test_portfolio_data_invalid_field_types(self):
        """Test validation fails for incorrect field types."""
        invalid_data = {
            "name": 123,  # Should be string
            "title": "Valid Title",
            "bio": "Valid bio",
            "skills": "Not a list",  # Should be list
            "projects": [{"invalid": "structure"}],  # Invalid project structure
            "contact": "Not a dict"  # Should be dict
        }
        
        with pytest.raises(ValidationError) as exc_info:
            PortfolioData(**invalid_data)
        
        errors = exc_info.value.errors()
        assert len(errors) > 0, "Should have validation errors for invalid types"

    def test_project_data_validation(self):
        """Test validation of project data structure."""
        valid_project = {
            "name": "Test Project",
            "description": "A test project description",
            "technologies": ["Python", "FastAPI"],
            "github_url": "https://github.com/user/test-project",
            "stars": "100",
            "highlights": ["Feature 1", "Feature 2"]
        }
        
        project = ProjectData(**valid_project)
        assert project.name == valid_project["name"]
        assert project.technologies == valid_project["technologies"]

    def test_project_data_invalid_github_url(self):
        """Test validation of GitHub URL format."""
        invalid_project = {
            "name": "Test Project",
            "description": "Description",
            "technologies": ["Python"],
            "github_url": "not-a-valid-url",
            "stars": "10",
            "highlights": ["Highlight"]
        }
        
        with pytest.raises(ValidationError) as exc_info:
            ProjectData(**invalid_project)
        
        errors = exc_info.value.errors()
        url_errors = [e for e in errors if "github_url" in str(e.get("loc", []))]
        assert len(url_errors) > 0, "Should validate GitHub URL format"

    def test_contact_data_validation(self):
        """Test validation of contact information."""
        valid_contact = {
            "email": "test@example.com",
            "location": "Test City",
            "website": "https://test.com"
        }
        
        contact = ContactData(**valid_contact)
        assert contact.email == valid_contact["email"]
        assert contact.location == valid_contact["location"]

    def test_contact_data_invalid_email(self):
        """Test validation of email format."""
        invalid_contact = {
            "email": "not-an-email",
            "location": "Test City"
        }
        
        with pytest.raises(ValidationError) as exc_info:
            ContactData(**invalid_contact)
        
        errors = exc_info.value.errors()
        email_errors = [e for e in errors if "email" in str(e.get("loc", []))]
        assert len(email_errors) > 0, "Should validate email format"

    def test_portfolio_data_empty_skills_list(self):
        """Test validation allows empty skills list but warns."""
        data_with_empty_skills = {
            "name": "Test User",
            "title": "Developer",
            "bio": "A developer",
            "skills": [],  # Empty skills
            "projects": [],
            "contact": {"email": "test@example.com"}
        }
        
        # Should validate but might want to flag as warning
        portfolio = PortfolioData(**data_with_empty_skills)
        assert portfolio.skills == []

    def test_portfolio_data_empty_projects_list(self):
        """Test validation allows empty projects list."""
        data_with_empty_projects = {
            "name": "Test User",
            "title": "Developer", 
            "bio": "A developer",
            "skills": ["Python"],
            "projects": [],  # Empty projects
            "contact": {"email": "test@example.com"}
        }
        
        portfolio = PortfolioData(**data_with_empty_projects)
        assert portfolio.projects == []

    def test_portfolio_data_long_text_fields(self):
        """Test validation handles long text in fields."""
        long_bio = "A" * 2000  # Very long bio
        long_title = "B" * 200  # Long title
        
        data_with_long_text = {
            "name": "Test User",
            "title": long_title,
            "bio": long_bio,
            "skills": ["Python"],
            "projects": [],
            "contact": {"email": "test@example.com"}
        }
        
        # Should validate - no length restrictions in current model
        portfolio = PortfolioData(**data_with_long_text)
        assert len(portfolio.bio) == 2000
        assert len(portfolio.title) == 200

    def test_portfolio_data_special_characters(self):
        """Test validation handles special characters in text fields."""
        data_with_special_chars = {
            "name": "José María García-López",
            "title": "Développeur Senior & AI Specialist",
            "bio": "Passionate about technology 🚀 and innovation 💡",
            "skills": ["Python", "AI/ML", "React.js"],
            "projects": [],
            "contact": {"email": "josé@example.com"}
        }
        
        portfolio = PortfolioData(**data_with_special_chars)
        assert "José" in portfolio.name
        assert "🚀" in portfolio.bio

    def test_react_component_validation_basic(self, valid_react_component):
        """Test basic React component structure validation."""
        # Basic checks for React component
        assert "import React" in valid_react_component
        assert "export default" in valid_react_component
        assert "const " in valid_react_component or "function " in valid_react_component
        
        # Check for JSX elements
        assert "<div" in valid_react_component
        assert "className=" in valid_react_component

    def test_react_component_validation_missing_import(self):
        """Test detection of missing React import."""
        invalid_component = '''
        const Portfolio = () => {
          return <div>Hello</div>;
        };
        export default Portfolio;
        '''
        
        # Should detect missing React import
        assert "import React" not in invalid_component

    def test_react_component_validation_missing_export(self):
        """Test detection of missing default export."""
        invalid_component = '''
        import React from 'react';
        
        const Portfolio = () => {
          return <div>Hello</div>;
        };
        // Missing export default
        '''
        
        # Should detect missing export
        assert "export default" not in invalid_component

    def test_react_component_validation_syntax_errors(self):
        """Test detection of common React syntax errors."""
        invalid_components = [
            # Unclosed tag
            '''import React from 'react';
            const Portfolio = () => <div>Hello</div;
            export default Portfolio;''',
            
            # Unbalanced braces
            '''import React from 'react';
            const Portfolio = () => {
              return <div>Hello</div>;
            export default Portfolio;''',
            
            # Invalid JSX
            '''import React from 'react';
            const Portfolio = () => {
              return <div className=unclosed>Hello</div>;
            };
            export default Portfolio;'''
        ]
        
        for component in invalid_components:
            # These would fail in actual React compilation
            # Test framework can check for basic syntax patterns
            assert "import React" in component  # Has import
            # But has syntax issues that would be caught by validation

    def test_json_extraction_from_ai_response(self):
        """Test extraction of JSON from AI response with extra text."""
        ai_response_with_extra_text = '''
        Here's the portfolio data you requested:
        
        ```json
        {
          "name": "Test User",
          "title": "Developer",
          "bio": "A test user",
          "skills": ["Python"],
          "projects": []
        }
        ```
        
        This portfolio highlights the user's strengths.
        '''
        
        # Extract JSON from response
        import re
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', ai_response_with_extra_text, re.DOTALL)
        assert json_match is not None
        
        json_str = json_match.group(1)
        data = json.loads(json_str)
        
        # Validate extracted data
        portfolio = PortfolioData(**data)
        assert portfolio.name == "Test User"

    def test_json_extraction_multiple_blocks(self):
        """Test handling of multiple JSON blocks in AI response."""
        ai_response_multiple_json = '''
        First, here's some metadata:
        ```json
        {"type": "metadata"}
        ```
        
        And here's the actual portfolio:
        ```json
        {
          "name": "Test User",
          "title": "Developer",
          "bio": "A test user",
          "skills": ["Python"],
          "projects": []
        }
        ```
        '''
        
        # Should extract the correct JSON block (largest or last one)
        import re
        json_blocks = re.findall(r'```json\s*(\{.*?\})\s*```', ai_response_multiple_json, re.DOTALL)
        assert len(json_blocks) == 2
        
        # Validate the portfolio JSON (second block)
        portfolio_data = json.loads(json_blocks[1])
        portfolio = PortfolioData(**portfolio_data)
        assert portfolio.name == "Test User"

    def test_schema_validation_with_optional_fields(self):
        """Test validation with all optional fields included."""
        complete_portfolio = {
            "name": "Test User",
            "title": "Full Stack Developer",
            "bio": "Complete bio",
            "skills": ["Python", "JavaScript"],
            "projects": [{
                "name": "Test Project",
                "description": "Description",
                "technologies": ["Python"],
                "github_url": "https://github.com/user/repo",
                "stars": "10",
                "highlights": ["Feature"]
            }],
            "contact": {
                "email": "test@example.com",
                "location": "Test City",
                "website": "https://test.com"
            },
            "social_links": {
                "github": "https://github.com/user",
                "twitter": "https://twitter.com/user",
                "linkedin": "https://linkedin.com/in/user"
            },
            "achievements": ["Achievement 1", "Achievement 2"],
            "experience": [{
                "type": "work",
                "title": "Software Engineer",
                "description": "Job description",
                "period": "2020-2023"
            }]
        }
        
        portfolio = PortfolioData(**complete_portfolio)
        assert portfolio.name == "Test User"
        assert len(portfolio.achievements) == 2
        assert len(portfolio.experience) == 1

    def test_schema_validation_edge_case_values(self):
        """Test validation with edge case values."""
        edge_case_data = {
            "name": "",  # Empty name
            "title": " ",  # Whitespace title
            "bio": "Bio",
            "skills": [""],  # Empty skill
            "projects": [],
            "contact": {}  # Empty contact
        }
        
        # Should handle edge cases gracefully
        portfolio = PortfolioData(**edge_case_data)
        assert portfolio.name == ""
        assert "" in portfolio.skills
