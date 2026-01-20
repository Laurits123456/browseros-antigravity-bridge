#!/bin/bash
# ================================================
# BrowserOS + Antigravity Startup Script
# ================================================
# This script starts everything needed to use BrowserOS
# with your Antigravity subscription (Claude Opus 4.5)
# ================================================

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo ""
echo "================================================"
echo "🚀 BrowserOS + Antigravity Launcher"
echo "================================================"
echo ""

# Check if antigravity-claude-proxy is installed
if ! command -v antigravity-claude-proxy &> /dev/null; then
    echo -e "${RED}❌ antigravity-claude-proxy not found!${NC}"
    echo ""
    echo "Please install it first:"
    echo "  npm install -g antigravity-claude-proxy"
    echo ""
    exit 1
fi

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 not found!${NC}"
    echo ""
    echo "Please install Python 3 first."
    exit 1
fi

# Install required Python packages
echo -e "${YELLOW}📦 Checking Python dependencies...${NC}"
pip3 install flask httpx --quiet 2>/dev/null || true
echo -e "${GREEN}✅ Dependencies ready${NC}"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Shutting down...${NC}"
    pkill -f "antigravity-claude-proxy" 2>/dev/null || true
    pkill -f "openai_to_antigravity_proxy.py" 2>/dev/null || true
    echo -e "${GREEN}✅ All processes stopped${NC}"
    exit 0
}

trap cleanup SIGINT SIGTERM

# Kill any existing processes
echo -e "${YELLOW}🧹 Cleaning up old processes...${NC}"
pkill -f "antigravity-claude-proxy" 2>/dev/null || true
pkill -f "openai_to_antigravity_proxy.py" 2>/dev/null || true
sleep 2

# Start antigravity-claude-proxy in background
echo -e "${YELLOW}🔌 Starting Antigravity Proxy (port 8080)...${NC}"
antigravity-claude-proxy start &
ANTIGRAVITY_PID=$!
sleep 5

# Check if it started successfully
if ! curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo -e "${RED}❌ Antigravity proxy failed to start!${NC}"
    echo "Please check if you're logged in to Antigravity."
    exit 1
fi
echo -e "${GREEN}✅ Antigravity Proxy running${NC}"

# Start the translation proxy
echo -e "${YELLOW}🌉 Starting Translation Proxy (port 8081)...${NC}"
python3 "$SCRIPT_DIR/proxy.py" &
TRANSLATION_PID=$!
sleep 3

# Check if it started
if ! curl -s http://localhost:8081/health > /dev/null 2>&1; then
    echo -e "${RED}❌ Translation proxy failed to start!${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Translation Proxy running${NC}"

echo ""
echo "================================================"
echo -e "${GREEN}🎉 ALL SYSTEMS GO!${NC}"
echo "================================================"
echo ""
echo "📱 Open BrowserOS and configure:"
echo ""
echo "   Provider Type:  OpenAI Compatible"
echo "   Base URL:       http://localhost:8081/v1"
echo "   API Key:        test"
echo "   Model:          claude-opus-4-5-thinking"
echo ""
echo "💡 You can also use these models:"
echo "   - claude-sonnet-4-5-thinking (faster)"
echo "   - gemini-3-flash (fastest)"
echo ""
echo "🔍 Check your quota at: http://localhost:8080"
echo ""
echo "================================================"
echo "Press Ctrl+C to stop all services"
echo "================================================"
echo ""

# Wait for processes
wait
