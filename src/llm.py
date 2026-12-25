import json
import os
import urllib.request

BASE_URL=os.getenv("LLM_BASE_URL", "http://localhost:11434")
MODEL=os.getenv("LLM_MODEL", "qwen2.5:3b")

def chat(messages, tools=None):
    body={"model": MODEL, "messages": messages, "stream": False, "options": { "temperature": 0 }}

    if tools:
        body["tools"] = tools

    request=urllib.request.Request(
        f"{BASE_URL}/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"})

    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)