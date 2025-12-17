#!/bin/bash

set -e

echo "╔══════════════════════════════════════════════════════════╗"
echo "║  Mobile QA Multi-Agent System - Setup                    ║"
echo "║  LangGraph + LangChain Framework                         ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check Python version
echo "🐍 Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
    PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)
    
    if [ "$PYTHON_MAJOR" -ge 3 ] && [ "$PYTHON_MINOR" -ge 10 ]; then
        echo -e "${GREEN}✓${NC} Python $PYTHON_VERSION detected"
        PYTHON_CMD=python3
    else
        echo -e "${RED}✗${NC} Python 3.10+ required (found $PYTHON_VERSION)"
        exit 1
    fi
else
    echo -e "${RED}✗${NC} Python 3 not found. Please install Python 3.10+"
    exit 1
fi

# Check ADB
echo ""
echo "📱 Checking ADB (Android Debug Bridge)..."
if command -v adb &> /dev/null; then
    ADB_VERSION=$(adb --version | head -n1)
    echo -e "${GREEN}✓${NC} ADB found: $ADB_VERSION"
else
    echo -e "${YELLOW}!${NC} ADB not found in PATH"
    echo "  Add Android SDK platform-tools to PATH:"
    echo "  ${BLUE}export PATH=\"\$PATH:\$HOME/Library/Android/sdk/platform-tools\"${NC}"
    echo ""
    read -p "  Continue anyway? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check for Android emulator
echo ""
echo "🤖 Checking Android emulator..."
EMULATOR_PATH="$HOME/Library/Android/sdk/emulator/emulator"
if [ -f "$EMULATOR_PATH" ]; then
    echo -e "${GREEN}✓${NC} Emulator found at $EMULATOR_PATH"
    
    # List available AVDs
    AVD_LIST=$("$EMULATOR_PATH" -list-avds 2>/dev/null)
    if [ -n "$AVD_LIST" ]; then
        echo "  Available AVDs:"
        echo "$AVD_LIST" | sed 's/^/    ${GREEN}→${NC} /'
    else
        echo -e "${YELLOW}!${NC} No AVDs found. Create one in Android Studio AVD Manager"
    fi
else
    echo -e "${YELLOW}!${NC} Emulator not found at default location"
    echo "  Make sure Android Studio is installed"
fi

# Create virtual environment
echo ""
echo "🔧 Setting up Python virtual environment..."
if [ -d "venv" ]; then
    echo -e "${YELLOW}!${NC} venv already exists, skipping creation"
else
    $PYTHON_CMD -m venv venv
    echo -e "${GREEN}✓${NC} Virtual environment created"
fi

# Activate venv and install dependencies
echo ""
echo "📦 Installing dependencies (this may take a minute)..."
source venv/bin/activate

pip install --upgrade pip -q
echo "   Installing LangGraph + LangChain..."
pip install -r requirements.txt -q

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓${NC} Dependencies installed successfully"
    echo "   - langgraph (agent orchestration)"
    echo "   - langchain + langchain-google-genai (LLM integration)"
    echo "   - supporting libraries"
else
    echo -e "${RED}✗${NC} Failed to install dependencies"
    exit 1
fi

# Check for API key
echo ""
echo "🔑 Checking for Google API key..."
if [ -n "$GOOGLE_API_KEY" ]; then
    echo -e "${GREEN}✓${NC} GOOGLE_API_KEY environment variable is set"
    echo "   Key: ${GOOGLE_API_KEY:0:20}..."
elif [ -f ".env" ]; then
    if grep -q "GOOGLE_API_KEY=" .env; then
        echo -e "${GREEN}✓${NC} API key found in .env file"
        source .env
        echo "   Key: ${GOOGLE_API_KEY:0:20}..."
    else
        echo -e "${YELLOW}!${NC} .env file exists but no GOOGLE_API_KEY found"
    fi
else
    echo -e "${YELLOW}!${NC} No API key found"
    echo ""
    echo "  ${BLUE}Get your free API key from:${NC}"
    echo "  ${BLUE}https://aistudio.google.com/app/apikey${NC}"
    echo ""
    read -p "  Enter your Gemini API key (or press Enter to skip): " API_KEY
    
    if [ -n "$API_KEY" ]; then
        echo "GOOGLE_API_KEY=$API_KEY" > .env
        echo -e "${GREEN}✓${NC} API key saved to .env file"
        export GOOGLE_API_KEY=$API_KEY
    else
        echo -e "${YELLOW}!${NC} Skipped API key setup. Set it later:"
        echo "  ${BLUE}export GOOGLE_API_KEY=\"your-key-here\"${NC}"
        echo "  Or create .env file with: ${BLUE}GOOGLE_API_KEY=your-key-here${NC}"
    fi
fi

# Create necessary directories
echo ""
echo "📁 Creating directories..."
mkdir -p screenshots
echo -e "${GREEN}✓${NC} screenshots/ directory created"

# Test imports
echo ""
echo "🧪 Testing Python imports..."
python3 << 'EOF'
try:
    import langgraph
    import langchain
    import langchain_google_genai
    print("\033[0;32m✓\033[0m All imports successful")
except ImportError as e:
    print(f"\033[0;31m✗\033[0m Import failed: {e}")
    exit(1)
EOF

if [ $? -ne 0 ]; then
    echo -e "${RED}✗${NC} Import test failed"
    exit 1
fi

# Generate graph visualization
echo ""
echo "🎨 Generating graph visualization..."
if python3 visualize_graph.py 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Graph structure saved"
else
    echo -e "${YELLOW}!${NC} Graph visualization skipped (optional)"
fi

# Final instructions
echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  Setup Complete! ✨                                       ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "${BLUE}Next steps:${NC}"
echo ""
echo "${GREEN}1.${NC} Start Android emulator:"
echo "   ${BLUE}~/Library/Android/sdk/emulator/emulator -avd YOUR_AVD_NAME -no-snapshot${NC}"
echo ""
echo "${GREEN}2.${NC} Verify ADB connection:"
echo "   ${BLUE}adb devices${NC}"
echo "   Should show: ${GREEN}emulator-5554   device${NC}"
echo ""
echo "${GREEN}3.${NC} Install Obsidian APK:"
echo "   ${BLUE}adb install path/to/obsidian.apk${NC}"
echo "   Download from: ${BLUE}https://obsidian.md/mobile${NC}"
echo ""
echo "${GREEN}4.${NC} Activate virtual environment:"
echo "   ${BLUE}source venv/bin/activate${NC}"
echo ""
echo "${GREEN}5.${NC} Run the test suite:"
echo "   ${BLUE}python main.py${NC}"
echo ""
echo "─────────────────────────────────────────────────────────"
echo "📚 Documentation: ${BLUE}README.md${NC}"
echo "📊 Graph structure: ${BLUE}graph_structure.md${NC}"
echo "📝 Framework decision: ${BLUE}report.md${NC}"
echo "─────────────────────────────────────────────────────────"
echo ""