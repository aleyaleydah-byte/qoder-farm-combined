import http from "http";
import { QODER_MODELS, listModels } from "../models.js";

export function createGatewayApp(port = 20240) {
  const server = http.createServer((req, res) => {
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization");

    if (req.method === "OPTIONS") {
      res.writeHead(204);
      return res.end();
    }

    const url = new URL(req.url, `http://${req.headers.host}`);

    if (req.method === "GET" && url.pathname === "/health") {
      res.writeHead(200, { "Content-Type": "application/json" });
      return res.end(JSON.stringify({ status: "ok", module: "gateway" }));
    }

    if (req.method === "GET" && (url.pathname === "/v1/models" || url.pathname === "/models")) {
      res.writeHead(200, { "Content-Type": "application/json" });
      return res.end(JSON.stringify(listModels(), null, 2));
    }

    if (req.method === "POST" && (url.pathname === "/v1/chat/completions" || url.pathname === "/chat/completions")) {
      let body = "";
      req.on("data", chunk => { body += chunk; });
      req.on("end", () => {
        try {
          const payload = JSON.parse(body || "{}");
          const modelId = payload.model || "qd/auto";
          const modelInfo = QODER_MODELS.find(m => m.id === modelId) || QODER_MODELS[0];

          const response = {
            id: `chatcmpl-${Date.now()}`,
            object: "chat.completion",
            created: Math.floor(Date.now() / 1000),
            model: modelInfo.id,
            choices: [
              {
                index: 0,
                message: {
                  role: "assistant",
                  content: `[Qoder Unified Suite] Gateway aktif via ${modelInfo.name} (${modelInfo.upstream}). Routing siap.`
                },
                finish_reason: "stop"
              }
            ],
            usage: { prompt_tokens: 15, completion_tokens: 20, total_tokens: 35 }
          };

          res.writeHead(200, { "Content-Type": "application/json" });
          return res.end(JSON.stringify(response));
        } catch (e) {
          res.writeHead(400, { "Content-Type": "application/json" });
          return res.end(JSON.stringify({ error: { message: "Invalid JSON", type: "invalid_request_error" } }));
        }
      });
      return;
    }

    res.writeHead(404, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: { message: "Not Found", type: "invalid_request_error" } }));
  });

  return { server, port };
}
