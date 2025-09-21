# Contributing to Shorai

Thank you for your interest in contributing to Shorai! This guide will help you get started with contributing to this AI-powered student portfolio generator.

## 🎯 Ways to Contribute

- **🐛 Bug Reports** - Found a bug? Let us know!
- **💡 Feature Requests** - Have ideas? We'd love to hear them!
- **📝 Documentation** - Help improve our docs
- **🔧 Code Contributions** - Submit bug fixes or new features
- **🎨 Design Improvements** - Enhance UI/UX
- **🧪 Testing** - Write tests or report test results

## 🚀 Getting Started

### 1. Fork and Clone

```bash
# Fork the repository on GitHub
git clone https://github.com/YOUR_USERNAME/Shorai.git
cd Shorai
```

### 2. Set Up Development Environment

```bash
# Run the setup script
./setup.sh

# Or set up manually:
# Backend
cd backend
pip install -r requirements.txt
cp .env.example .env
# Add your GROQ_API_KEY to .env

# Frontend
cd frontend
npm install
cp .env.example .env
```

### 3. Create a Branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/your-bug-fix
```

## 📋 Development Guidelines

### Code Style

#### Python (Backend)
- **Formatting**: Use Black with line length 88
- **Linting**: Use flake8 for linting
- **Type Hints**: Include type hints for all functions
- **Docstrings**: Use Google-style docstrings

```python
def generate_portfolio(username: str) -> PortfolioResponse:
    """Generate a portfolio for the given GitHub username.
    
    Args:
        username: The GitHub username to generate portfolio for.
        
    Returns:
        PortfolioResponse containing portfolio data and component code.
        
    Raises:
        UserNotFoundError: If the GitHub user doesn't exist.
    """
```

#### JavaScript/React (Frontend)
- **Formatting**: Use Prettier
- **Linting**: Use ESLint with React hooks rules
- **Components**: Use functional components with hooks
- **Props**: Use PropTypes or TypeScript for validation

```jsx
const PortfolioComponent = ({ username, onGenerate }) => {
  const [loading, setLoading] = useState(false);
  
  const handleGenerate = async () => {
    setLoading(true);
    try {
      await onGenerate(username);
    } finally {
      setLoading(false);
    }
  };
  
  return (
    <div className="portfolio-component">
      {/* Component JSX */}
    </div>
  );
};
```

### Commit Messages

Use [Conventional Commits](https://www.conventionalcommits.org/):

```bash
feat: add portfolio sharing functionality
fix: resolve GitHub API rate limiting issues
docs: update API documentation
style: improve mobile responsive design
test: add unit tests for AI service
refactor: simplify portfolio generation logic
```

### Branch Naming

- **Features**: `feature/description`
- **Bug fixes**: `fix/description`
- **Documentation**: `docs/description`
- **Refactoring**: `refactor/description`

## 🧪 Testing

### Running Tests

```bash
# Backend tests
cd backend
python -m pytest

# Frontend tests
cd frontend
npm test

# E2E tests
npm run test:e2e
```

### Writing Tests

#### Backend Tests
```python
def test_generate_portfolio_success():
    """Test successful portfolio generation."""
    username = "octocat"
    response = client.post("/generate", json={"github_username": username})
    assert response.status_code == 200
    assert "portfolioData" in response.json()
```

#### Frontend Tests
```jsx
test('renders portfolio input form', () => {
  render(<InputForm onSubmit={mockSubmit} />);
  expect(screen.getByPlaceholderText(/github username/i)).toBeInTheDocument();
});
```

## 📁 Project Structure

### Backend Architecture
```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── models.py            # Pydantic models
│   ├── services/
│   │   ├── __init__.py
│   │   ├── github_service.py    # GitHub API integration
│   │   └── ai_service.py        # AI/ML service
│   └── utils/
│       ├── __init__.py
│       └── helpers.py       # Utility functions
├── tests/
│   ├── __init__.py
│   ├── test_main.py
│   └── test_services.py
└── requirements.txt
```

### Frontend Architecture
```
frontend/
├── src/
│   ├── App.jsx              # Main application
│   ├── main.jsx             # Entry point
│   ├── components/          # React components
│   │   ├── InputForm.jsx
│   │   ├── LoadingSpinner.jsx
│   │   └── LivePreview.jsx
│   ├── api/                 # API integration
│   │   └── shoraiClient.js
│   ├── utils/               # Utility functions
│   │   └── errorUtils.js
│   └── styles/              # Styling
│       └── globals.css
├── public/                  # Static assets
├── tests/                   # Test files
└── package.json
```

## 🐛 Bug Reports

### Before Reporting
1. Check existing issues
2. Update to latest version
3. Reproduce the bug
4. Gather environment details

### Bug Report Template
```markdown
**Describe the bug**
A clear description of what the bug is.

**To Reproduce**
1. Go to '...'
2. Click on '...'
3. See error

**Expected behavior**
What you expected to happen.

**Screenshots**
If applicable, add screenshots.

**Environment:**
- OS: [e.g. macOS, Windows, Linux]
- Browser: [e.g. Chrome, Firefox]
- Node.js version: [e.g. 18.0.0]
- Python version: [e.g. 3.9.0]

**Additional context**
Any other context about the problem.
```

## 💡 Feature Requests

### Feature Request Template
```markdown
**Is your feature request related to a problem?**
A clear description of what the problem is.

**Describe the solution you'd like**
A clear description of what you want to happen.

**Describe alternatives you've considered**
Other solutions you've considered.

**Additional context**
Any other context or screenshots.
```

## 🔄 Pull Request Process

### 1. Preparation
- [ ] Fork the repository
- [ ] Create a feature branch
- [ ] Write code following guidelines
- [ ] Add tests for new functionality
- [ ] Update documentation if needed

### 2. Before Submitting
- [ ] Run all tests locally
- [ ] Format code (Black, Prettier)
- [ ] Update CHANGELOG.md if applicable
- [ ] Write clear commit messages

### 3. Pull Request Template
```markdown
## Description
Brief description of changes.

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation update
- [ ] Refactoring
- [ ] Other: ___

## Testing
- [ ] Added new tests
- [ ] All tests pass
- [ ] Manual testing completed

## Screenshots
If applicable, add screenshots.

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] Tests added/updated
```

### 4. Review Process
1. **Automated Checks** - CI/CD pipeline runs
2. **Code Review** - Maintainers review code
3. **Testing** - Manual testing if needed
4. **Approval** - At least one approval required
5. **Merge** - Squash and merge to main

## 🏷️ Release Process

### Versioning
We follow [Semantic Versioning](https://semver.org/):
- **MAJOR**: Breaking changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes (backward compatible)

### Release Steps
1. Update version numbers
2. Update CHANGELOG.md
3. Create release branch
4. Test thoroughly
5. Create GitHub release
6. Deploy to production

## 🤝 Code of Conduct

### Our Pledge
We pledge to make participation in our project a harassment-free experience for everyone.

### Standards
- **Be respectful** and inclusive
- **Be collaborative** and constructive
- **Be patient** with newcomers
- **Give constructive feedback**
- **Accept feedback gracefully**

### Enforcement
Report unacceptable behavior to the project maintainers.

## 📞 Getting Help

- **Documentation**: Check README files
- **Issues**: Search existing GitHub issues
- **Discussions**: Use GitHub Discussions
- **Discord**: Join our Discord server
- **Email**: Contact maintainers directly

## 🙏 Recognition

Contributors will be:
- Added to AUTHORS.md
- Mentioned in release notes
- Recognized in project documentation

## 📄 License

By contributing, you agree that your contributions will be licensed under the same license as the project (MIT License).

---

Thank you for contributing to Shorai! 🎓
