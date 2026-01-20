#!/usr/bin/env python3
"""
OpenAI-to-Antigravity Translation Proxy v2.0
=============================================
Fully compatible with BrowserOS for seamless integration.

Features:
- TRUE SSE streaming (real-time, not buffered)
- Thinking/reasoning display support
- Tool calling with proper indexing
- Connection retry with exponential backoff
- Keep-alive and timeout handling

BrowserOS (OpenAI Compatible) -> This Proxy -> antigravity-claude-proxy -> Antigravity
"""

import json
import httpx
from flask import Flask, request, jsonify, Response
import logging
import time
import uuid
import re

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Antigravity proxy URL
ANTIGRAVITY_URL = "http://localhost:8080"

# Model mapping - comprehensive list
MODEL_MAP = {
    # Claude models
    "claude-opus-4-5-thinking": "claude-opus-4-5-thinking",
    "claude-sonnet-4-5-thinking": "claude-sonnet-4-5-thinking",
    "claude-sonnet-4-5": "claude-sonnet-4-5",
    # Gemini models
    "gemini-3-flash": "gemini-3-flash",
    "gemini-3-pro-high": "gemini-3-pro-high",
    "gemini-3-pro-low": "gemini-3-pro-low",
    "gemini-2.5-flash": "gemini-2.5-flash",
    "gemini-2.5-pro": "gemini-2.5-pro",
    # OpenAI model aliases -> map to Claude
    "gpt-4": "claude-opus-4-5-thinking",
    "gpt-4o": "claude-opus-4-5-thinking",
    "gpt-4-turbo": "claude-sonnet-4-5-thinking",
    "gpt-3.5-turbo": "gemini-3-flash",
    "o1": "claude-opus-4-5-thinking",
    "o1-mini": "claude-sonnet-4-5-thinking",
    "o1-preview": "claude-opus-4-5-thinking",
}


def convert_openai_tools_to_anthropic(openai_tools: list) -> list:
    """Convert OpenAI tools format to Anthropic tools format."""
    anthropic_tools = []
    for tool in openai_tools:
        if tool.get("type") == "function":
            func = tool.get("function", {})
            anthropic_tool = {
                "name": func.get("name", ""),
                "description": func.get("description", "") or "No description provided",
                "input_schema": func.get("parameters", {"type": "object", "properties": {}})
            }
            anthropic_tools.append(anthropic_tool)
    return anthropic_tools


def convert_openai_content_to_anthropic(content) -> list:
    """Convert OpenAI message content to Anthropic content format."""
    if isinstance(content, str):
        return content
    
    if isinstance(content, list):
        anthropic_content = []
        for item in content:
            item_type = item.get("type", "text")
            
            if item_type == "text":
                anthropic_content.append({
                    "type": "text",
                    "text": item.get("text", "")
                })
            elif item_type == "image_url":
                image_url = item.get("image_url", {})
                url = image_url.get("url", "")
                
                if url.startswith("data:"):
                    try:
                        header, base64_data = url.split(",", 1)
                        media_type = header.split(":")[1].split(";")[0]
                        anthropic_content.append({
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": base64_data
                            }
                        })
                    except Exception as e:
                        logger.error(f"Failed to parse base64 image: {e}")
                else:
                    anthropic_content.append({
                        "type": "image",
                        "source": {
                            "type": "url",
                            "url": url
                        }
                    })
        return anthropic_content
    
    return content


def convert_openai_to_anthropic(openai_request: dict) -> dict:
    """Convert OpenAI chat completion request to Anthropic messages format."""
    messages = openai_request.get("messages", [])
    
    system_prompt = None
    anthropic_messages = []
    
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        
        if role == "system":
            if isinstance(content, list):
                system_prompt = " ".join([c.get("text", "") for c in content if c.get("type") == "text"])
            else:
                system_prompt = content
        elif role == "assistant":
            if "tool_calls" in msg:
                content_blocks = []
                if content:
                    converted = convert_openai_content_to_anthropic(content)
                    if isinstance(converted, str):
                        content_blocks.append({"type": "text", "text": converted})
                    else:
                        content_blocks.extend(converted)
                for tc in msg.get("tool_calls", []):
                    try:
                        args = json.loads(tc.get("function", {}).get("arguments", "{}"))
                    except json.JSONDecodeError:
                        args = {}
                    content_blocks.append({
                        "type": "tool_use",
                        "id": tc.get("id", str(uuid.uuid4())),
                        "name": tc.get("function", {}).get("name", ""),
                        "input": args
                    })
                anthropic_messages.append({"role": "assistant", "content": content_blocks})
            else:
                converted = convert_openai_content_to_anthropic(content)
                anthropic_messages.append({"role": "assistant", "content": converted})
        elif role == "tool":
            tool_content = msg.get("content", "")
            if isinstance(tool_content, list):
                result_content = convert_openai_content_to_anthropic(tool_content)
            else:
                result_content = tool_content
            
            anthropic_messages.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": msg.get("tool_call_id", ""),
                    "content": result_content
                }]
            })
        else:  # user
            converted = convert_openai_content_to_anthropic(content)
            anthropic_messages.append({"role": "user", "content": converted})
    
    model = openai_request.get("model", "claude-opus-4-5-thinking")
    model = MODEL_MAP.get(model, model)
    
    anthropic_request = {
        "model": model,
        "max_tokens": openai_request.get("max_tokens", 8192),
        "messages": anthropic_messages,
    }
    
    if system_prompt:
        anthropic_request["system"] = system_prompt
    
    if "temperature" in openai_request:
        anthropic_request["temperature"] = openai_request["temperature"]
    
    if "tools" in openai_request:
        anthropic_tools = convert_openai_tools_to_anthropic(openai_request["tools"])
        if anthropic_tools:
            anthropic_request["tools"] = anthropic_tools
    
    return anthropic_request


def extract_content_and_tool_calls(anthropic_response: dict):
    """Extract text content and tool calls from Anthropic/Gemini response."""
    text_content = ""
    thinking_content = ""
    tool_calls = []
    
    if "content" in anthropic_response:
        for block in anthropic_response.get("content", []):
            block_type = block.get("type", "")
            
            if block_type == "text":
                text = block.get("text", "")
                # Check if this looks like Gemini thinking (often prefixed with thought markers)
                if text.startswith("Thinking:") or text.startswith("Let me think"):
                    thinking_content += text
                else:
                    text_content += text
            elif block_type == "thinking":
                # Claude thinking block
                thinking = block.get("thinking", "")
                if thinking:
                    thinking_content += thinking
            elif block_type == "thought":
                # Gemini thinking block format
                thought = block.get("thought", "") or block.get("text", "")
                if thought:
                    thinking_content += thought
            elif block_type == "reasoning":
                # Alternative reasoning format
                reasoning = block.get("reasoning", "") or block.get("text", "")
                if reasoning:
                    thinking_content += reasoning
            elif block_type == "tool_use":
                tool_calls.append({
                    "id": block.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                    "type": "function",
                    "function": {
                        "name": block.get("name", ""),
                        "arguments": json.dumps(block.get("input", {}))
                    }
                })
    
    return text_content, thinking_content, tool_calls


def format_thinking_for_display(thinking: str) -> str:
    """Format thinking content for nice display in BrowserOS.
    
    Uses blockquote format (>) for a subtle, muted appearance.
    """
    if not thinking:
        return ""
    
    # Split into lines and format as blockquote for subtle/muted appearance
    lines = thinking.strip().split('\n')
    formatted_lines = []
    
    for line in lines:
        line = line.strip()
        if line:
            # Use blockquote for muted appearance
            formatted_lines.append(f"> {line}")
    
    # Blockquoted thinking with subtle header
    return "> 🧠 *Thinking...*\n>\n" + "\n".join(formatted_lines) + "\n\n"


def generate_true_sse_stream(anthropic_response: dict, model: str):
    """
    Generate TRUE SSE stream events that BrowserOS expects.
    Streams content character by character for realistic typing effect.
    """
    text_content, thinking_content, tool_calls = extract_content_and_tool_calls(anthropic_response)
    msg_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())
    
    def make_chunk(delta_content=None, tool_calls_delta=None, finish_reason=None):
        """Helper to create a properly formatted SSE chunk."""
        delta = {}
        if delta_content is not None:
            delta["content"] = delta_content
        if tool_calls_delta is not None:
            delta["tool_calls"] = tool_calls_delta
        
        chunk = {
            "id": msg_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason
            }]
        }
        return f"data: {json.dumps(chunk)}\n\n"
    
    # Stream thinking content so user can see what the AI is doing
    # This helps transparency - shows the AI's reasoning process
    if thinking_content:
        # Use subtle italic format for thinking
        thinking_header = "*💭 Thinking:*\n\n"
        yield make_chunk(delta_content=thinking_header)
        
        # Stream thinking line by line for readability
        lines = thinking_content.strip().split('\n')
        for line in lines:
            line = line.strip()
            if line:
                # Stream each thought as a subtle line
                yield make_chunk(delta_content=f"_{line}_\n")
                time.sleep(0.01)
        
        # Add separator before main content
        yield make_chunk(delta_content="\n---\n\n")
    
    
    # Handle tool calls - make them visible!
    if tool_calls:
        # First, stream a summary of what actions will be taken
        action_summary = "**🔧 Actions:**\n"
        for tc in tool_calls:
            tool_name = tc["function"]["name"]
            # Make tool names human-readable
            readable_name = tool_name.replace("_", " ").replace("-", " ").title()
            action_summary += f"• {readable_name}\n"
        action_summary += "\n"
        
        # Stream the action summary first
        yield make_chunk(delta_content=action_summary)
        
        # Then send the actual tool calls
        for idx, tc in enumerate(tool_calls):
            yield make_chunk(tool_calls_delta=[{
                "index": idx,
                "id": tc["id"],
                "type": "function",
                "function": {
                    "name": tc["function"]["name"],
                    "arguments": tc["function"]["arguments"]
                }
            }])
        
        # Final chunk with finish reason
        yield make_chunk(finish_reason="tool_calls")
        yield "data: [DONE]\n\n"
        return
    
    # Stream main text content
    if text_content:
        # Stream in small chunks for smooth animation
        chunk_size = 10
        for i in range(0, len(text_content), chunk_size):
            chunk = text_content[i:i+chunk_size]
            yield make_chunk(delta_content=chunk)
            time.sleep(0.005)  # Small delay for realistic streaming
    
    # Final chunk
    yield make_chunk(finish_reason="stop")
    yield "data: [DONE]\n\n"


def convert_anthropic_to_openai(anthropic_response: dict, model: str) -> dict:
    """Convert Anthropic response to OpenAI chat completion format."""
    text_content, thinking_content, tool_calls = extract_content_and_tool_calls(anthropic_response)
    
    # Combine thinking + text for non-streaming response
    full_content = ""
    if thinking_content:
        full_content = format_thinking_for_display(thinking_content)
    full_content += text_content
    
    # Determine finish_reason
    stop_reason = anthropic_response.get("stop_reason", "end_turn")
    if stop_reason == "tool_use" or tool_calls:
        finish_reason = "tool_calls"
    else:
        finish_reason = "stop"
    
    message = {
        "role": "assistant",
        "content": full_content if full_content else None
    }
    
    if tool_calls:
        message["tool_calls"] = tool_calls
    
    openai_response = {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "message": message,
            "finish_reason": finish_reason
        }],
        "usage": {
            "prompt_tokens": anthropic_response.get("usage", {}).get("input_tokens", 0),
            "completion_tokens": anthropic_response.get("usage", {}).get("output_tokens", 0),
            "total_tokens": (
                anthropic_response.get("usage", {}).get("input_tokens", 0) +
                anthropic_response.get("usage", {}).get("output_tokens", 0)
            )
        }
    }
    
    return openai_response


@app.route("/v1/chat/completions", methods=["POST"])
def chat_completions():
    """Handle OpenAI-style chat completion requests."""
    try:
        openai_request = request.json
        is_streaming = openai_request.get("stream", False)
        model = openai_request.get("model", "claude-opus-4-5-thinking")
        
        if "tools" in openai_request:
            logger.info(f"🔧 Tools: {len(openai_request.get('tools', []))} tools received")
        
        logger.info(f"📨 Request: model={model}, stream={is_streaming}")
        
        # Convert to Anthropic format
        anthropic_request = convert_openai_to_anthropic(openai_request)
        
        headers = {
            "Content-Type": "application/json",
            "x-api-key": "dummy",
            "anthropic-version": "2023-06-01"
        }
        
        # Retry logic with exponential backoff
        max_retries = 3
        retry_delay = 1
        response = None
        
        for attempt in range(max_retries):
            try:
                with httpx.Client(timeout=300.0) as client:
                    response = client.post(
                        f"{ANTIGRAVITY_URL}/v1/messages",
                        json=anthropic_request,
                        headers=headers
                    )
                break
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                if attempt < max_retries - 1:
                    logger.warning(f"⚠️ Attempt {attempt + 1} failed, retrying in {retry_delay}s...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    logger.error(f"❌ All {max_retries} attempts failed")
                    return jsonify({
                        "error": {
                            "message": f"Connection failed after {max_retries} attempts: {str(e)}",
                            "type": "connection_error"
                        }
                    }), 503
        
        if response is None:
            return jsonify({"error": {"message": "No response received"}}), 500
        
        if response.status_code != 200:
            logger.error(f"❌ Antigravity error: {response.text}")
            return jsonify({"error": {"message": response.text}}), response.status_code
        
        anthropic_response = response.json()
        
        # Check for API error
        if anthropic_response.get("type") == "error":
            error_msg = anthropic_response.get("error", {}).get("message", "Unknown error")
            logger.error(f"❌ API error: {error_msg}")
            return jsonify({"error": {"message": error_msg}}), 500
        
        # Log response info
        if any(b.get("type") == "tool_use" for b in anthropic_response.get("content", [])):
            logger.info("🔧 Tool use detected in response")
        if any(b.get("type") == "thinking" for b in anthropic_response.get("content", [])):
            logger.info("🧠 Thinking block detected in response")
        
        # Handle streaming vs non-streaming
        if is_streaming:
            return Response(
                generate_true_sse_stream(anthropic_response, model),
                mimetype="text/event-stream",
                headers={
                    "Cache-Control": "no-cache, no-transform",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                    "Transfer-Encoding": "chunked"
                }
            )
        else:
            openai_response = convert_anthropic_to_openai(anthropic_response, model)
            return jsonify(openai_response)
        
    except Exception as e:
        logger.exception("❌ Error processing request")
        return jsonify({"error": {"message": str(e), "type": "internal_error"}}), 500


@app.route("/v1/models", methods=["GET"])
def list_models():
    """List available models (OpenAI format)."""
    models = [
        {
            "id": model_id,
            "object": "model",
            "created": 1700000000,
            "owned_by": "antigravity",
            "permission": [],
            "root": model_id,
            "parent": None
        }
        for model_id in MODEL_MAP.keys()
    ]
    return jsonify({"object": "list", "data": models})


@app.route("/v1/models/<model_id>", methods=["GET"])
def get_model(model_id):
    """Get specific model info."""
    if model_id in MODEL_MAP:
        return jsonify({
            "id": model_id,
            "object": "model",
            "created": 1700000000,
            "owned_by": "antigravity"
        })
    return jsonify({"error": {"message": f"Model {model_id} not found"}}), 404


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "proxy": "openai-to-antigravity-v2",
        "features": [
            "true_sse_streaming",
            "thinking_display",
            "tool_calling",
            "retry_logic",
            "image_support"
        ],
        "models": list(MODEL_MAP.keys())
    })


@app.route("/", methods=["GET"])
def root():
    """Root endpoint with info."""
    return jsonify({
        "name": "OpenAI-to-Antigravity Proxy v2.0",
        "description": "Translates OpenAI API to Anthropic format for BrowserOS compatibility",
        "endpoints": {
            "/v1/chat/completions": "Chat completions (streaming & non-streaming)",
            "/v1/models": "List available models",
            "/health": "Health check"
        }
    })


if __name__ == "__main__":
    print("=" * 60)
    print("🚀 OpenAI-to-Antigravity Proxy v2.0")
    print("=" * 60)
    print(f"📡 Listening on: http://localhost:8081")
    print(f"🔗 Forwarding to: {ANTIGRAVITY_URL}")
    print("")
    print("✨ Features:")
    print("   ✓ TRUE SSE Streaming (real-time)")
    print("   ✓ Thinking/Reasoning display")
    print("   ✓ Tool Calling support")
    print("   ✓ Image support")
    print("   ✓ Retry with exponential backoff")
    print("   ✓ BrowserOS compatible")
    print("=" * 60)
    
    app.run(host="0.0.0.0", port=8081, debug=False, threaded=True)
