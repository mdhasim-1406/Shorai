#!/bin/bash

#############################################
# PHOENIX PROTOCOL SYSTEM STARTUP SCRIPT
# Complete bulletproof system initialization
#############################################

set -e  # Exit on any error

echo "🔥 PHOENIX PROTOCOL SYSTEM STARTUP 🔥"
echo "======================================"

# Check for required commands
command -v node >/dev/null 2>&1 || { echo "❌ Node.js is required but not installed. Aborting." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "❌ npm is required but not installed. Aborting." >&2; exit 1; }

# Navigate to project root
cd "$(dirname "$0")"
PROJECT_ROOT=$(pwd)

echo "📍 Project root: $PROJECT_ROOT"

# Step 1: Install/Update Validator Dependencies
echo ""
echo "🔧 Step 1: Installing JSX Validator Dependencies..."
echo "================================================="
cd "$PROJECT_ROOT/validator"

if [ ! -f "package.json" ]; then
    echo "❌ package.json not found in validator directory"
    exit 1
fi

# Install dependencies
npm install
echo "✅ Validator dependencies installed"

# Step 2: Start JSX Validator Service
echo ""
echo "🛡️ Step 2: Starting JSX Validator Service..."
echo "============================================"

# Check if port 3001 is available
if lsof -Pi :3001 -sTCP:LISTEN -t >/dev/null ; then
    echo "⚠️ Port 3001 is already in use. Attempting to kill existing process..."
    lsof -ti:3001 | xargs kill -9 || true
    sleep 2
fi

# Start validator service in background
nohup node validator.js > validator.log 2>&1 &
VALIDATOR_PID=$!
echo "🚀 JSX Validator Service started (PID: $VALIDATOR_PID)"

# Wait for validator service to be ready
echo "⏳ Waiting for validator service to be ready..."
for i in {1..10}; do
    if curl -s http://localhost:3001/health >/dev/null 2>&1; then
        echo "✅ JSX Validator Service is healthy"
        break
    fi
    if [ $i -eq 10 ]; then
        echo "❌ JSX Validator Service failed to start"
        exit 1
    fi
    sleep 1
done

# Step 3: Check Python Environment
echo ""
echo "🐍 Step 3: Verifying Python Backend Environment..."
echo "================================================="
cd "$PROJECT_ROOT/backend"

# Check for virtual environment
if [ ! -d "venv" ]; then
    echo "⚠️ Virtual environment not found. Creating one..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate
echo "✅ Virtual environment activated"

# Install/upgrade dependencies
if [ -f "requirements.txt" ]; then
    echo "📦 Installing Python dependencies..."
    pip install -r requirements.txt
    echo "✅ Python dependencies installed"
else
    echo "⚠️ requirements.txt not found. Installing essential packages..."
    pip install fastapi uvicorn httpx python-dotenv
fi

# Step 4: Validate Environment Configuration
echo ""
echo "🔍 Step 4: Validating Environment Configuration..."
echo "================================================"

if [ ! -f ".env" ]; then
    echo "❌ .env file not found. Please create backend/.env with required API keys."
    echo "Required keys: GROQ_API_KEY, GOOGLE_API_KEY, OPENROUTER_API_KEY"
    exit 1
fi

# Check for required environment variables
source .env
MISSING_VARS=""

if [ -z "$GROQ_API_KEY" ]; then
    MISSING_VARS="$MISSING_VARS GROQ_API_KEY"
fi

if [ -z "$GOOGLE_API_KEY" ] && [ -z "$OPENROUTER_API_KEY" ]; then
    echo "⚠️ Warning: Neither GOOGLE_API_KEY nor OPENROUTER_API_KEY is set."
    echo "At least one should be configured for optimal performance."
fi

if [ -n "$MISSING_VARS" ]; then
    echo "❌ Missing required environment variables:$MISSING_VARS"
    echo "Please add them to backend/.env file."
    exit 1
fi

echo "✅ Environment configuration validated"

# Step 5: Start FastAPI Backend
echo ""
echo "🚀 Step 5: Starting FastAPI Backend..."
echo "======================================"

# Check if port 8000 is available
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null ; then
    echo "⚠️ Port 8000 is already in use. Attempting to kill existing process..."
    lsof -ti:8000 | xargs kill -9 || true
    sleep 2
fi

echo "🎯 Starting FastAPI with proper ASGI server..."
echo "Command: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

# Start FastAPI backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Wait for backend to be ready
echo "⏳ Waiting for FastAPI backend to be ready..."
for i in {1..15}; do
    if curl -s http://localhost:8000/docs >/dev/null 2>&1; then
        echo "✅ FastAPI Backend is healthy"
        break
    fi
    if [ $i -eq 15 ]; then
        echo "❌ FastAPI Backend failed to start"
        # Show recent logs
        echo "Recent backend logs:"
        tail -n 20 nohup.out 2>/dev/null || echo "No logs available"
        exit 1
    fi
    sleep 2
done

# Final System Status
echo ""
echo "🎉 PHOENIX PROTOCOL ACTIVATION COMPLETE! 🎉"
echo "=========================================="
echo ""
echo "🌟 System Status:"
echo "  ✅ JSX Validator Service: http://localhost:3001 (PID: $VALIDATOR_PID)"
echo "  ✅ FastAPI Backend: http://localhost:8000 (PID: $BACKEND_PID)"
echo "  ✅ API Documentation: http://localhost:8000/docs"
echo "  ✅ Health Check: http://localhost:8000/api/v1/health"
echo ""
echo "🛡️ Phoenix Protocol Features Active:"
echo "  🔥 Asynchronous Core (ASGI lifecycle management)"
echo "  ⚡ Tiered Generation Engine (Multi-provider AI)"
echo "  🛡️ Zero-Trust Validation (External JSX validation)"
echo ""
echo "🚀 The system is now bulletproof and ready for production!"
echo ""
echo "To test the system:"
echo "  curl -X POST http://localhost:8000/api/v1/generate/start \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"username\": \"octocat\"}'"
echo ""
echo "Press Ctrl+C to shutdown all services"

# Keep script running and handle shutdown
trap 'echo ""; echo "🔥 Shutting down Phoenix Protocol..."; kill $VALIDATOR_PID $BACKEND_PID 2>/dev/null; exit 0' INT

# Wait for user to stop
wait
