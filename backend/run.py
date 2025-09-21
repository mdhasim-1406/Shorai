#!/usr/bin/env python3
"""
Run script for Shorai Portfolio Generator API.
Starts the FastAPI server with hot reload for development.
"""

import os
import sys
import subprocess
from pathlib import Path

def main():
    """Start the FastAPI server."""
    
    # Ensure we're in the backend directory
    backend_dir = Path(__file__).parent
    os.chdir(backend_dir)
    
    # Check if .env file exists
    env_file = backend_dir / ".env"
    if not env_file.exists():
        env_example = backend_dir / ".env.example"
        if env_example.exists():
            print("⚠️  No .env file found!")
            print("📋 Please copy .env.example to .env and fill in your API keys:")
            print(f"   cp {env_example} {env_file}")
            print()
            print("Required API keys:")
            print("  - GITHUB_TOKEN: Get from https://github.com/settings/tokens")
            print("  - GROQ_API_KEY: Get from https://console.groq.com/keys")
            print()
            return 1
        else:
            print("❌ Neither .env nor .env.example found!")
            return 1
    
    # Check if virtual environment is activated
    if not os.getenv('VIRTUAL_ENV'):
        print("⚠️  No virtual environment detected!")
        print("💡 Consider creating and activating a virtual environment:")
        print("   python -m venv venv")
        print("   source venv/bin/activate  # Linux/Mac")
        print("   # or")
        print("   venv\\Scripts\\activate     # Windows")
        print()
    
    # Check if dependencies are installed
    try:
        import fastapi
        import uvicorn
        import httpx
        print("✅ Dependencies detected")
    except ImportError as e:
        print(f"❌ Missing dependencies: {e}")
        print("📦 Install dependencies with:")
        print("   pip install -r requirements.txt")
        print()
        return 1
    
    # Start the server
    print("🚀 Starting Shorai Portfolio Generator API...")
    print("📡 Server will be available at: http://localhost:8000")
    print("📚 API documentation at: http://localhost:8000/docs")
    print("🔄 Hot reload enabled - code changes will restart the server")
    print()
    print("Press Ctrl+C to stop the server")
    print("-" * 50)
    
    try:
        # Use uvicorn directly to start the server
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "app.main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--reload",
            "--log-level", "info"
        ], check=True)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
        return 0
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Server failed to start: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
