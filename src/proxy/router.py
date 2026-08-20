"""
Module: Proxy (Drop-in OpenAI & Anthropic Compatible Proxy Engine)
Origin: Enhanced proxy with dynamic model mapping, streaming SSE, and fallback routing.
"""

import json
import time
from typing import Dict, Any, List

class ModelRouter:
    def __init__(self, models_catalog: List[Dict[str, Any]]):
        self.catalog = {m["id"]: m for m in models_catalog}

    def resolve_model(self, model_id: str) -> Dict[str, Any]:
        if model_id in self.catalog:
            return self.catalog[model_id]
        # Default fallback to auto
        return self.catalog.get("qd/auto", {
            "id": "qd/auto",
            "name": "Auto",
            "upstream": "Auto Dynamic Engine",
            "context": 128000
        })

    def format_chat_response(self, model_id: str, content: str, prompt_tokens: int = 15, completion_tokens: int = 25) -> Dict[str, Any]:
        resolved = self.resolve_model(model_id)
        return {
            "id": f"chatcmpl-{int(time.time() * 1000)}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": resolved["id"],
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": content
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens
            }
        }
