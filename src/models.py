"""
Unified Qoder Engine & Model Router
Author: D4NNBOZ
License: MIT
"""

QODER_MODELS = [
    {"id": "qd/auto", "name": "Auto", "upstream": "Auto Dynamic Engine", "context": 128000, "desc": "Dynamic multi-tier routing"},
    {"id": "qd/ultimate", "name": "Opus 4.7", "upstream": "Claude Opus 4.7", "context": 200000, "desc": "Deep reasoning & complex architecture"},
    {"id": "qd/performance", "name": "Sonnet 4.6", "upstream": "Claude Sonnet 4.6", "context": 200000, "desc": "High-speed coding & precision"},
    {"id": "qd/efficient", "name": "Haiku 4.5", "upstream": "Claude Haiku 4.5", "context": 128000, "desc": "Token efficiency & lightweight tasks"},
    {"id": "qd/lite", "name": "Lite", "upstream": "Lite Engine", "context": 64000, "desc": "High throughput basic parsing"},
    {"id": "qd/qmodel_38max", "name": "Qwen3.8-Max", "upstream": "Qwen 3.8 Max", "context": 128000, "desc": "Advanced coding & mathematics"},
    {"id": "qd/qmodel_latest", "name": "Qwen3.7-Max", "upstream": "Qwen 3.7 Max", "context": 128000, "desc": "Flagship coding model"},
    {"id": "qd/qmodel", "name": "Qwen3.7-Plus", "upstream": "Qwen 3.7 Plus", "context": 128000, "desc": "General software engineering"},
    {"id": "qd/kmodel_latest", "name": "Kimi-K3", "upstream": "Moonshot Kimi K3", "context": 200000, "desc": "Long-context & document analysis"},
    {"id": "qd/kmodel", "name": "Kimi-K2.7-Code", "upstream": "Moonshot Kimi K2.7 Code", "context": 128000, "desc": "Syntax & code refactoring"},
    {"id": "qd/gm51model", "name": "GLM-5.2", "upstream": "Zhipu GLM-5.2", "context": 128000, "desc": "Analytical reasoning & logic"},
    {"id": "qd/dmodel", "name": "DeepSeek-V4-Pro", "upstream": "DeepSeek V4 Pro", "context": 128000, "desc": "Complex algorithms & deep logic"},
    {"id": "qd/dfmodel", "name": "DeepSeek-V4-Flash", "upstream": "DeepSeek V4 Flash", "context": 64000, "desc": "Low-latency response generation"},
    {"id": "qd/mmodel", "name": "MiniMax-M3", "upstream": "MiniMax M3", "context": 128000, "desc": "Natural language dialogue & writing"},
    {"id": "qd/cmodel", "name": "Fable 5", "upstream": "Fable 5", "context": 128000, "desc": "Technical writing & synthesis"}
]

def get_model_list():
    return {
        "object": "list",
        "data": [
            {
                "id": m["id"],
                "object": "model",
                "created": 1787024000,
                "owned_by": "qoder-suite",
                "permission": [],
                "root": m["id"],
                "parent": None
            }
            for m in QODER_MODELS
        ]
    }
