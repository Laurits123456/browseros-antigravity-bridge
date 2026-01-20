#!/usr/bin/env python3
"""
OpenAI-to-Antigravity Translation Proxy with Tool Calling Support
------------------------------------------------------------------
This proxy translates OpenAI API format to Anthropic format
and forwards requests to the antigravity-claude-proxy.
Supports streaming, tool calling, and proper format translation.

BrowserOS (OpenAI Compatible) -> This Proxy -> antigravity-claude-proxy -> Antigravity
"""

import json
import httpx
from flask import Flask, request, jsonify, Response
import logging
import time
import uuid

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Antigravity proxy URL
ANTIGRAVITY_URL = "http://localhost:8080"

# Model mapping
MODEL_MAP = {
    "claude-opus-4-5-thinking": "claude-opus-4-5-thinking",
    "claude-sonnet-4-5-thinking": "claude-sonnet-4-5-thinking",
    "claude-sonnet-4-5": "claude-sonnet-4-5",
    "gemini-3-flash": "gemini-3-flash",
    "gemini-3-pro-high": "gemini-3-pro-high",
    "gemini-3-pro-low": "gemini-3-pro-low",
    "gemini-2.5-flash": "gemini-2.5-flash",
    "gemini-2.5-pro": "gemini-2.5-pro",
    "gpt-4": "claude-opus-4-5-thinking",
    "gpt-4-turbo": "claude-sonnet-4-5-thinking",
    "gpt-3.5-turbo": "gemini-3-flash",
}


def convert_openai_tools_to_anthropic(openai_tools: list) -> list:
    """Convert OpenAI tools format to Anthropic tools format."""
    anthropic_tools = []
    for tool in openai_tools:
        if tool.get("type") == "function":
            func = tool.get("function", {})
            anthropic_tool = {
                "name": func.get("name", ""),
                "description": func.get("description", ""),
                "input_schema": func.get("parameters", {"type": "object", "properties": {}})
            }
            anthropic_tools.append(anthropic_tool)
    return anthropic_tools


def convert_openai_content_to_anthropic(content) -> list:
    """Convert OpenAI message content to Anthropic content format.
    
    Handles:
    - Simple string content
    - Array content with text and images
    """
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
                # Convert OpenAI image_url to Anthropic image format
                image_url = item.get("image_url", {})
                url = image_url.get("url", "")
                
                if url.startswith("data:"):
                    # Base64 encoded image: data:image/jpeg;base64,/9j/4AAQ...
                    # Extract media type and data
                    try:
                        header, base64_data = url.split(",", 1)
                        # header is like "data:image/jpeg;base64"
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
                    # URL image - Anthropic also supports URL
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
            # System can also have content array
            if isinstance(content, list):
                system_prompt = " ".join([c.get("text", "") for c in content if c.get("type") == "text"])
            else:
                system_prompt = content
        elif role == "assistant":
            # Handle assistant messages with tool_calls
            if "tool_calls" in msg:
                # Convert tool calls to Anthropic format
                content_blocks = []
                if content:
                    converted = convert_openai_content_to_anthropic(content)
                    if isinstance(converted, str):
                        content_blocks.append({"type": "text", "text": converted})
                    else:
                        content_blocks.extend(converted)
                for tc in msg.get("tool_calls", []):
                    content_blocks.append({
                        "type": "tool_use",
                        "id": tc.get("id", str(uuid.uuid4())),
                        "name": tc.get("function", {}).get("name", ""),
                        "input": json.loads(tc.get("function", {}).get("arguments", "{}"))
                    })
                anthropic_messages.append({"role": "assistant", "content": content_blocks})
            else:
                converted = convert_openai_content_to_anthropic(content)
                anthropic_messages.append({"role": "assistant", "content": converted})
        elif role == "tool":
            # Convert tool result to Anthropic format
            # Tool results can also contain images
            tool_content = msg.get("content", "")
            if isinstance(tool_content, list):
                # Complex tool result with images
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
        "max_tokens": openai_request.get("max_tokens", 4096),
        "messages": anthropic_messages,
    }
    
    if system_prompt:
        anthropic_request["system"] = system_prompt
    
    if "temperature" in openai_request:
        anthropic_request["temperature"] = openai_request["temperature"]
    
    # Convert and add tools if present
    if "tools" in openai_request:
        anthropic_tools = convert_openai_tools_to_anthropic(openai_request["tools"])
        if anthropic_tools:
            anthropic_request["tools"] = anthropic_tools
    
    return anthropic_request


def extract_content_and_tool_calls(anthropic_response: dict):
    """Extract text content and tool calls from Anthropic response."""
    text_content = ""
    tool_calls = []
    
    if "content" in anthropic_response:
        for block in anthropic_response.get("content", []):
            if block.get("type") == "text":
                text_content += block.get("text", "")
            elif block.get("type") == "thinking":
                thinking = block.get("thinking", "")
                if thinking:
                    text_content += thinking + "\n\n"
            elif block.get("type") == "tool_use":
                # Convert to OpenAI tool_calls format
                tool_calls.append({
                    "id": block.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                    "type": "function",
                    "function": {
                        "name": block.get("name", ""),
                        "arguments": json.dumps(block.get("input", {}))
                    }
                })
    
    return text_content, tool_calls


def convert_anthropic_to_openai(anthropic_response: dict, model: str) -> dict:
    """Convert Anthropic response to OpenAI chat completion format."""
    text_content, tool_calls = extract_content_and_tool_calls(anthropic_response)
    
    # Determine finish_reason
    stop_reason = anthropic_response.get("stop_reason", "end_turn")
    if stop_reason == "tool_use" or tool_calls:
        finish_reason = "tool_calls"
    else:
        finish_reason = "stop"
    
    # Build message
    message = {
        "role": "assistant",
        "content": text_content if text_content else None
    }
    
    if tool_calls:
        message["tool_calls"] = tool_calls
    
    openai_response = {
        "id": anthropic_response.get("id", f"chatcmpl-{int(time.time())}"),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": finish_reason
            }
        ],
        "usage": {
            "prompt_tokens": anthropic_response.get("usage", {}).get("input_tokens", 0),
            "completion_tokens": anthropic_response.get("usage", {}).get("output_tokens", 0),
            "total_tokens": 0
        }
    }
    
    return openai_response


def generate_sse_stream(anthropic_response: dict, model: str):
    """Generate SSE stream events from Anthropic response."""
    text_content, tool_calls = extract_content_and_tool_calls(anthropic_response)
    msg_id = anthropic_response.get("id", f"chatcmpl-{int(time.time())}")
    created = int(time.time())
    
    # If there are tool calls, stream them properly
    if tool_calls:
        # For streaming, tool_calls need to be sent with index
        for idx, tc in enumerate(tool_calls):
            # First chunk: send tool call with index
            delta = {
                "id": msg_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [{
                                "index": idx,
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["function"]["name"],
                                    "arguments": tc["function"]["arguments"]
                                }
                            }]
                        },
                        "finish_reason": None
                    }
                ]
            }
            yield f"data: {json.dumps(delta)}\n\n"
        
        # Send final chunk
        final = {
            "id": msg_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": {},
                    "finish_reason": "tool_calls"
                }
            ]
        }
        yield f"data: {json.dumps(final)}\n\n"
        yield "data: [DONE]\n\n"
        return
    
    # Stream text content in chunks
    chunk_size = 20
    
    for i in range(0, len(text_content), chunk_size):
        chunk = text_content[i:i+chunk_size]
        
        delta = {
            "id": msg_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "delta": {"content": chunk},
                    "finish_reason": None
                }
            ]
        }
        yield f"data: {json.dumps(delta)}\n\n"
    
    # Final chunk
    final = {
        "id": msg_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": {},
                "finish_reason": "stop"
            }
        ]
    }
    yield f"data: {json.dumps(final)}\n\n"
    yield "data: [DONE]\n\n"


@app.route("/v1/chat/completions", methods=["POST"])
def chat_completions():
    """Handle OpenAI-style chat completion requests."""
    try:
        openai_request = request.json
        is_streaming = openai_request.get("stream", False)
        
        # Log tools if present
        if "tools" in openai_request:
            logger.info(f"Tools received: {len(openai_request.get('tools', []))} tools")
        
        logger.info(f"Received request for model: {openai_request.get('model')}, stream: {is_streaming}")
        
        # Convert to Anthropic format (including tools)
        anthropic_request = convert_openai_to_anthropic(openai_request)
        
        if "tools" in anthropic_request:
            logger.info(f"Passing {len(anthropic_request['tools'])} tools to Anthropic")
        
        # Forward to antigravity proxy
        headers = {
            "Content-Type": "application/json",
            "x-api-key": "dummy",
            "anthropic-version": "2023-06-01"
        }
        
        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                f"{ANTIGRAVITY_URL}/v1/messages",
                json=anthropic_request,
                headers=headers
            )
        
        if response.status_code != 200:
            logger.error(f"Antigravity error: {response.text}")
            return jsonify({"error": response.text}), response.status_code
        
        anthropic_response = response.json()
        
        # Check for error
        if anthropic_response.get("type") == "error":
            error_msg = anthropic_response.get("error", {}).get("message", "Unknown error")
            logger.error(f"Antigravity API error: {error_msg}")
            return jsonify({"error": {"message": error_msg}}), 500
        
        # Log if tool_use was returned
        if any(b.get("type") == "tool_use" for b in anthropic_response.get("content", [])):
            logger.info("Tool use detected in response")
        
        # Handle streaming vs non-streaming
        if is_streaming:
            return Response(
                generate_sse_stream(anthropic_response, openai_request.get("model", "claude-opus-4-5-thinking")),
                mimetype="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
            )
        else:
            openai_response = convert_anthropic_to_openai(
                anthropic_response, 
                openai_request.get("model", "claude-opus-4-5-thinking")
            )
            return jsonify(openai_response)
        
    except Exception as e:
        logger.exception("Error processing request")
        return jsonify({"error": {"message": str(e)}}), 500


@app.route("/v1/models", methods=["GET"])
def list_models():
    """List available models."""
    models = [
        {"id": model_id, "object": "model", "owned_by": "antigravity"}
        for model_id in MODEL_MAP.keys()
    ]
    return jsonify({"object": "list", "data": models})


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "proxy": "openai-to-antigravity-with-tools"})


if __name__ == "__main__":
    print("=" * 60)
    print("OpenAI-to-Antigravity Proxy (with Tool Calling Support)")
    print("=" * 60)
    print(f"Listening on: http://localhost:8081")
    print(f"Forwarding to: {ANTIGRAVITY_URL}")
    print("")
    print("Features:")
    print("  ✓ SSE Streaming")
    print("  ✓ Tool Calling (OpenAI <-> Anthropic translation)")
    print("  ✓ Thinking blocks support")
    print("=" * 60)
    
    app.run(host="0.0.0.0", port=8081, debug=False, threaded=True)
