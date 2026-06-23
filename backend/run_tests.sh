#!/bin/bash

# Script to run Forage tests with proper virtual environment activation

# Navigate to project root
cd "$(dirname "$0")/.."

# Activate virtual environment
source venv/bin/activate

# Navigate to backend directory
cd backend

echo "🚀 Running Forage Integration Tests..."
echo "======================================"
python3 tests/test_forage_integration.py

echo ""
echo "🚀 Running Forage API Tests..."
echo "=============================="
python3 tests/test_forage_api.py

echo ""
echo "✅ All tests completed!"
