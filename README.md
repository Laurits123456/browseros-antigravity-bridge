# BrowserOS Antigravity Bridge v2.0

An OpenAI-compatible translation proxy that allows **BrowserOS** to use the **Antigravity Claude Proxy** for AI-powered browser automation.

## 🚀 Features

- **TRUE SSE Streaming** - Real-time response streaming, not buffered
- **Thinking/Reasoning Display** - Shows AI's thought process inline
- **Visible Action Names** - Human-readable labels for browser actions
- **Tool Calling Support** - Full OpenAI function calling compatibility
- **Image Support** - Handles base64 and URL images
- **Retry Logic** - 3 retries with exponential backoff
- **Multiple Model Support** - Claude, Gemini, GPT aliases

## 📋 Requirements

- Python 3.8+
- `antigravity-claude-proxy` running on port 8080
- BrowserOS installed

## 🛠 Installation

```bash
# Install dependencies
pip install flask httpx

# Make start script executable
chmod +x start.sh
```

## ⚡ Quick Start

```bash
# Start the proxy
./start.sh
```

Or manually:

```bash
# 1. Start antigravity-claude-proxy (in another terminal)
antigravity-claude-proxy start

# 2. Start this translation proxy
python3 proxy.py
```

## 🔧 BrowserOS Configuration

1. Open BrowserOS Settings: `chrome://browseros/settings`
2. Click **USE** on the **OpenAI Compatible** card
3. Configure:

| Field | Value |
|-------|-------|
| **Base URL** | `http://localhost:8081/v1/` |
| **Model ID** | `claude-opus-4-5-thinking` |
| **API Key** | `test` (or any value) |
| **Context Window** | `200000` |
| **Supports Images** | ✅ Checked |

4. Click **Save**

## 🎯 Supported Models

| Model ID | Maps To |
|----------|---------|
| `claude-opus-4-5-thinking` | Claude Opus 4.5 (thinking) |
| `claude-sonnet-4-5-thinking` | Claude Sonnet 4.5 (thinking) |
| `gemini-3-flash` | Gemini 3 Flash |
| `gemini-2.5-pro` | Gemini 2.5 Pro |
| `gpt-4`, `gpt-4o` | → Claude Opus |
| `gpt-4-turbo` | → Claude Sonnet |
| `o1`, `o1-mini` | → Claude Opus/Sonnet |

## 📡 API Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /v1/chat/completions` | Chat completions (streaming & non-streaming) |
| `GET /v1/models` | List available models |
| `GET /health` | Health check |

## 🎨 What You'll See in BrowserOS

With this proxy, BrowserOS will display:

- **💭 Thinking:** The AI's reasoning process (italic text)
- **🔧 Actions:** Human-readable action names before execution
- **Progress:** X/Y actions completed
- **Status:** Green checkmarks for completed actions

## 🔍 Troubleshooting

### "Failed to fetch" error
1. Check if antigravity-claude-proxy is running: `curl http://localhost:8080/health`
2. Check if this proxy is running: `curl http://localhost:8081/health`
3. Restart both if needed

### BrowserOS agent crashes
This is a known BrowserOS issue (not related to this proxy). Try:
- Restarting BrowserOS
- Starting a new task

### Actions show as "Execute action"
This is a BrowserOS UI limitation. The action names ARE being sent correctly - BrowserOS just displays them generically in the action list (but you'll see them in the chat).

## 📝 Changelog

### v2.0.0
- Complete rewrite with true SSE streaming
- Added thinking/reasoning display
- Added visible action names
- Added retry logic with exponential backoff
- Improved error handling
- Added Gemini thinking support

### v1.0.0
- Initial release
- Basic OpenAI to Anthropic translation
- Streaming support
- Tool calling support

## 📄 License

MIT
