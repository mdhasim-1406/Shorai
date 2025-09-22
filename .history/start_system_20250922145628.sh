#!/bin/bash

# Shorai "Trifecta Resilience" System Startup Script
# Starts both the JSX validator service and the main FastAPI application

echo "🚀 Starting Shorai Trifecta Resilience System..."

# Set script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Start JSX Validator Service
echo "📊 Starting JSX Validator Microservice..."
cd "$SCRIPT_DIR/validator"
npm start &
VALIDATOR_PID=$!

# Wait a moment for validator to start
sleep 3

# Check if validator started successfully
if curl -s http://localhost:3001/health > /dev/null; then
    echo "✅ JSX Validator Service running on port 3001"
else
    echo "❌ Failed to start JSX Validator Service"
    exit 1
fi

# Start FastAPI Backend
echo "🔧 Starting FastAPI Backend..."
cd "$SCRIPT_DIR/backend"
source venv/bin/activate
python -m app.main &
BACKEND_PID=$!

# Wait for backend to start
sleep 5

# Check if backend started successfully
if curl -s http://localhost:8000/health > /dev/null; then
    echo "✅ FastAPI Backend running on port 8000"
else
    echo "❌ Failed to start FastAPI Backend"
    exit 1
fi

echo ""
echo "🎉 Shorai Trifecta Resilience System is now running!"
echo ""
echo "📋 Service Status:"
echo "   🔍 JSX Validator:  http://localhost:3001/health"
echo "   🚀 Main API:       http://localhost:8000/docs"
echo "   📊 Job Manager:    http://localhost:8000/generate/stats"
echo ""
echo "🔧 New API Endpoints:"
echo "   POST /generate/start     - Start async portfolio generation"
echo "   GET  /generate/status/{job_id} - Check job progress"
echo "   GET  /generate/result/{job_id} - Get completed result"
echo ""
echo "Press Ctrl+C to stop all services..."

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    kill $VALIDATOR_PID 2>/dev/null
    kill $BACKEND_PID 2>/dev/null
    echo "✅ All services stopped"
    exit 0
}

# Set up signal handling
trap cleanup SIGINT SIGTERM

# Wait for services to run
wait
