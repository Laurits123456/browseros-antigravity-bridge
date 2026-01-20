# 🚀 BrowserOS + Antigravity Bridge

Use your **Antigravity subscription** to power BrowserOS with Claude Opus 4.5! 

This bridge lets BrowserOS (an AI browser that can automate web tasks) use Antigravity's models instead of requiring your own API keys.

## ✨ What You Get

- 🧠 **Claude Opus 4.5 Thinking** - Most powerful reasoning
- ⚡ **Gemini 3 Flash** - Fastest responses
- 🤖 **41+ Browser Tools** - Click, type, screenshot, fill forms
- 🔌 **MCP Support** - Gmail, Google Sheets, LinkedIn, etc.

## 📦 Prerequisites

Before you start, you need:

1. **BrowserOS** - [Download here](https://browseros.com)
2. **Antigravity Account** - You need an active Antigravity subscription
3. **antigravity-claude-proxy** - The official Antigravity proxy
4. **Python 3** - For the translation layer

### Install Dependencies

```bash
# Install antigravity-claude-proxy (requires npm)
npm install -g antigravity-claude-proxy

# Login to Antigravity (first time only)
antigravity-claude-proxy start
# Follow the login prompts, then Ctrl+C

# Install Python packages
pip3 install flask httpx
```

## 🚀 Quick Start

### 1. Clone this repo

```bash
git clone https://github.com/YOUR_USERNAME/browseros-antigravity-bridge.git
cd browseros-antigravity-bridge
```

### 2. Start the bridge

```bash
./start.sh
```

This will:
- ✅ Start the Antigravity proxy on port 8080
- ✅ Start the translation proxy on port 8081
- ✅ Display your configuration settings

### 3. Configure BrowserOS

Open BrowserOS → **Settings** → **BrowserOS AI** → **+ Add custom provider**

| Setting | Value |
|---------|-------|
| Provider Type | OpenAI Compatible |
| Provider Name | Antigravity |
| Base URL | `http://localhost:8081/v1` |
| API Key | `test` |
| Model | `claude-opus-4-5-thinking` |

Click **Update** and set as **Default**.

### 4. Use it!

Click the **Agent** tab in BrowserOS and give commands like:
- "Fill out this form"
- "Extract prices from this page"
- "Search for flights from X to Y"
- "Check my Google Sheets data"

## 🎛️ Available Models

| Model | Speed | Description |
|-------|-------|-------------|
| `claude-opus-4-5-thinking` | Slow | Best for complex tasks |
| `claude-sonnet-4-5-thinking` | Medium | Good balance |
| `claude-sonnet-4-5` | Medium | Without thinking |
| `gemini-3-flash` | Fast | Quick tasks |
| `gemini-3-pro-high` | Medium | High quality Gemini |

Want to switch models? Just add another provider in BrowserOS with a different model name!

## 📊 Check Your Quota

Visit http://localhost:8080 to see:
- Linked accounts
- Remaining quota
- Model availability

Or run:
```bash
curl "http://localhost:8080/account-limits?format=table"
```

## 🔧 Manual Start

If you prefer to run things separately:

```bash
# Terminal 1
antigravity-claude-proxy start

# Terminal 2
python3 proxy.py
```

## ❓ Troubleshooting

### "Invalid API key" in BrowserOS
- Make sure both proxies are running
- Check Base URL is `http://localhost:8081/v1` (port **8081**)

### Browser actions failing
- This is usually BrowserOS trying to control the browser
- Try refreshing BrowserOS or restarting it
- The AI model is working - it's the browser automation that failed

### "Max retries exceeded"
- Restart the antigravity-claude-proxy
- Check quota at http://localhost:8080

### MCPs not working
- Make sure you've connected the MCPs in BrowserOS Settings → Connect to MCPs
- MCPs are handled by BrowserOS, our bridge just passes the tools

## 📁 Files

| File | Description |
|------|-------------|
| `start.sh` | One-click startup script |
| `proxy.py` | Translation proxy (OpenAI ↔ Anthropic) |
| `README.md` | This file |

## 🛑 Stopping

Press `Ctrl+C` in the terminal to stop all services.

## 📜 License

MIT - Use freely!
