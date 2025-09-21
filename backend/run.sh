#!/bin/bash
# Shorai Portfolio Generator - Server Startup Script

echo "🚀 Starting Shorai Portfolio Generator API..."

# Change to backend directory
cd "$(dirname "$0")"

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found!"
    echo "📋 Please copy .env.example to .env and fill in your API keys:"
    echo "   cp .env.example .env"
    echo ""
    echo "Required API keys:"
    echo "  - GITHUB_TOKEN: Get from https://github.com/settings/tokens"
    echo "  - GROQ_API_KEY: Get from https://console.groq.com/keys"
    exit 1
fi

# Check if virtual environment exists and activate it
if [ -d "venv" ]; then
    echo "📦 Activating virtual environment..."
    source venv/bin/activate
elif [ -d "../venv" ]; then
    echo "📦 Activating virtual environment..."
    source ../venv/bin/activate
fi

# Install dependencies if needed
if ! python -c "import fastapi" 2>/dev/null; then
    echo "📦 Installing dependencies..."
    pip install -r requirements.txt
fi

echo "📡 Server will be available at: http://localhost:8000"
echo "📚 API documentation at: http://localhost:8000/docs"
echo "🔄 Hot reload enabled"
echo ""
echo "Press Ctrl+C to stop the server"
echo "----------------------------------------"

# Start the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
