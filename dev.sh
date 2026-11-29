#!/bin/bash
# Development mode with auto-restart on file changes
# Usage: ./dev.sh

cd "$(dirname "$0")"

# Check if fswatch is installed (macOS)
if command -v fswatch &> /dev/null; then
    echo "🔄 Starting in dev mode with auto-restart..."
    echo "   Press Ctrl+C to stop"
    echo ""
    
    while true; do
        python3 -m src.main --all &
        PID=$!
        
        # Wait for any .py file change
        fswatch -1 -r --include '\.py$' --exclude '.*' src/
        
        echo ""
        echo "🔄 File changed, restarting..."
        kill $PID 2>/dev/null
        sleep 1
    done
else
    echo "fswatch not installed. Install with: brew install fswatch"
    echo "Running without auto-restart..."
    python3 -m src.main --all
fi
