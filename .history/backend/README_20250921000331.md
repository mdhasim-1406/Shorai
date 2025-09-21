# Shorai Backend - AI-Powered Student Portfolio Generator

A production-ready FastAPI backend that generates stunning student portfolios from GitHub profiles using AI.

## 🎯 Features

- **GitHub Integration**: Fetches public GitHub profiles and repositories
- **AI-Powered Generation**: Uses Groq's Qwen-32B model for intelligent portfolio synthesis
- **React Component Generation**: Creates complete, styled React components
- **Robust Error Handling**: Comprehensive error handling for API failures
- **Rate Limiting**: GitHub API rate limit handling and monitoring
- **CORS Support**: Ready for React frontend integration
- **Environment-Based Configuration**: Secure API key management

## 🛠️ Tech Stack

- **FastAPI**: Modern, fast web framework for building APIs
- **Uvicorn**: ASGI server implementation
- **httpx**: Async HTTP client for external API calls
- **Pydantic**: Data validation and settings management
- **python-dotenv**: Environment variable management

## 📂 Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── models.py            # Pydantic data models
│   ├── prompts.py           # AI prompt templates
│   └── services/
│       ├── __init__.py
│       ├── github_service.py # GitHub API integration
│       └── ai_service.py     # Groq AI service
├── .env.example             # Environment variables template
├── requirements.txt         # Python dependencies
├── run.py                   # Python startup script
├── run.sh                   # Shell startup script
└── README.md               # This file
```

## 🚀 Quick Start

### 1. Clone and Setup

```bash
cd backend
cp .env.example .env
```

### 2. Configure Environment Variables

Edit `.env` with your API keys:

```env
# GitHub Personal Access Token (required for higher rate limits)
GITHUB_TOKEN=ghp_your_github_personal_access_token_here

# Groq API Key (required)
GROQ_API_KEY=gsk_your_groq_api_key_here
```

**Getting API Keys:**
- **GitHub Token**: Visit [GitHub Settings > Developer settings > Personal access tokens](https://github.com/settings/tokens)
  - Select "Public repositories" scope
- **Groq API Key**: Visit [Groq Console](https://console.groq.com/keys)

### 3. Install Dependencies

```bash
# Using pip
pip install -r requirements.txt

# Or using a virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 4. Start the Server

Choose one of these methods:

```bash
# Method 1: Using the shell script (recommended)
./run.sh

# Method 2: Using the Python script
python run.py

# Method 3: Direct uvicorn command
uvicorn app.main:app --reload
```

The API will be available at:
- **API**: http://localhost:8000
- **Documentation**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc

## 📡 API Endpoints

### `POST /generate`

Generate a complete student portfolio from a GitHub username.

**Request:**
```json
{
  "username": "student_github_username"
}
```

**Response:**
```json
{
  "portfolio_data": {
    "name": "John Doe",
    "title": "Full Stack Developer",
    "bio": "Passionate developer with expertise in...",
    "skills": ["JavaScript", "Python", "React"],
    "contact": {
      "email": "john@example.com",
      "location": "San Francisco, CA"
    },
    "projects": [...],
    "social_links": {...}
  },
  "component_code": "import React from 'react';\n\nconst StudentPortfolio = () => { ... }",
  "generation_metadata": {
    "github_username": "johndoe",
    "repositories_count": 15,
    "generated_at": "2024-01-15T10:30:00Z"
  }
}
```

### `GET /health`

Check API health and external service status.

### `GET /github/rate-limit`

Check current GitHub API rate limit status.

## 🔧 Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `GITHUB_TOKEN` | GitHub Personal Access Token | Recommended | None |
| `GROQ_API_KEY` | Groq API Key | **Yes** | None |
| `GITHUB_API_BASE_URL` | GitHub API base URL | No | `https://api.github.com` |
| `GROQ_API_BASE_URL` | Groq API base URL | No | `https://api.groq.com` |
| `MAX_REPOSITORIES` | Max repos to analyze | No | `5` |
| `REQUEST_TIMEOUT` | API request timeout (seconds) | No | `30` |

### CORS Configuration

The API is configured to accept requests from common development servers:
- `http://localhost:3000` (React/Next.js)
- `http://localhost:5173` (Vite)
- `http://127.0.0.1:3000`
- `http://127.0.0.1:5173`

## 🧪 Testing

### Test the API manually:

```bash
# Health check
curl http://localhost:8000/health

# Generate portfolio
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"username": "your-github-username"}'
```

### Using the interactive docs:

1. Visit http://localhost:8000/docs
2. Click "Try it out" on the `/generate` endpoint
3. Enter a GitHub username
4. Click "Execute"

## 🛡️ Error Handling

The API includes comprehensive error handling for:

- **404**: GitHub user not found
- **429**: Rate limit exceeded (GitHub or Groq)
- **422**: Invalid AI response format
- **502**: External API errors
- **504**: Request timeouts
- **500**: Internal server errors

All errors return structured JSON responses with detailed messages.

## 🎯 Rate Limits

- **Without GitHub Token**: 60 requests/hour per IP
- **With GitHub Token**: 5,000 requests/hour per token
- **Groq API**: Varies by plan (check [Groq pricing](https://groq.com/pricing/))

## 🚀 Deployment

### Production Setup

1. **Environment Variables**: Set in production environment
2. **HTTPS**: Use reverse proxy (nginx/Apache) with SSL
3. **Process Management**: Use systemd, PM2, or Docker
4. **Monitoring**: Add logging and monitoring solutions

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ ./app/
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## 🔍 Monitoring & Logging

- All requests are logged with timing information
- GitHub API rate limit status is available via `/github/rate-limit`
- Health check endpoint monitors external service availability
- Structured error responses for debugging

## 🤝 Frontend Integration

The API is designed to work seamlessly with React frontends:

```javascript
// Example frontend integration
const generatePortfolio = async (username) => {
  const response = await fetch('http://localhost:8000/generate', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ username }),
  });
  
  const data = await response.json();
  return data;
};
```

## 📝 License

This project is part of the Shorai student portfolio generator system.

## 🆘 Troubleshooting

### Common Issues

1. **"GROQ_API_KEY is required"**
   - Make sure `.env` file exists and contains valid `GROQ_API_KEY`

2. **"GitHub API rate limit exceeded"**
   - Add `GITHUB_TOKEN` to `.env` for higher rate limits

3. **"Import errors" when starting**
   - Run `pip install -r requirements.txt`
   - Ensure you're in the correct directory

4. **CORS errors from frontend**
   - Check that your frontend URL is included in the CORS configuration
   - Default ports 3000 and 5173 are already configured

5. **Timeout errors**
   - Increase `REQUEST_TIMEOUT` in `.env`
   - Check your internet connection

### Getting Help

1. Check the API documentation at `/docs`
2. Verify your API keys are valid
3. Check the logs for detailed error messages
4. Use the health check endpoint to verify service status
