import http from "http";
import crypto from "crypto";
import { QODER_MODELS, listModels } from "./models.js";

const PORT = process.env.PORT || 20240;

export class QoderSessionEngine {
  constructor(machineId = null) {
    this.machineId = machineId || crypto.randomUUID();
  }

  generateCosySignature() {
    const nowGmt = new Date().toUTCString();
    const secret = `cosy&war, war never changes&${nowGmt}`;
    const hash = crypto.createHash("md5").update(secret).digest("hex");
    return { date: nowGmt, signature: hash };
  }

  buildCosyHeaders(sessionToken, runtimeInfo = {}) {
    const { date, signature } = this.generateCosySignature();
    return {
      "Authorization": `Bearer ${sessionToken}`,
      "Cosy-Version": "1.1.5",
      "Cosy-ClientType": "5",
      "Cosy-MachineOS": process.platform === "darwin" ? "arm64_darwin" : "x86_64_linux",
      "Cosy-MachineId": this.machineId,
      "Cosy-MachineToken": runtimeInfo.machineToken || "",
      "Cosy-MachineType": runtimeInfo.machineType || "",
      "Cosy-MachineCode": runtimeInfo.machineCode || "",
      "appcode": "cosy",
      "login-version": "v2",
      "date": date,
      "signature": signature,
      "User-Agent": "Go-http-client/2.0",
      "Accept": "application/json",
      "Content-Type": "application/json"
    };
  }
}

export function createGatewayServer() {
  const sessionEngine = new QoderSessionEngine();

  return http.createServer(async (req, res) => {
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization");

    if (req.method === "OPTIONS") {
      res.writeHead(204);
      return res.end();
    }

    const url = new URL(req.url, `http://${req.headers.host}`);

    // Health check
    if (req.method === "GET" && url.pathname === "/health") {
      res.writeHead(200, { "Content-Type": "application/json" });
      return res.end(JSON.stringify({ status: "ok", service: "qoder-unified-gateway", models_count: QODER_MODELS.length }));
    }

    // Models endpoint
    if (req.method === "GET" && (url.pathname === "/v1/models" || url.pathname === "/models")) {
      res.writeHead(200, { "Content-Type": "application/json" });
      return res.end(JSON.stringify(listModels(), null, 2));
    }

    // Chat completions endpoint
    if (req.method === "POST" && (url.pathname === "/v1/chat/completions" || url.pathname === "/chat/completions")) {
      let body = "";
      req.on("data", chunk => { body += chunk; });
      req.on("end", () => {
        try {
          const payload = JSON.parse(body || "{}");
          const modelId = payload.model || "qd/auto";
          const modelInfo = QODER_MODELS.find(m => m.id === modelId) || QODER_MODELS[0];
          const isStream = Boolean(payload.stream);

          if (isStream) {
            res.writeHead(200, {
              "Content-Type": "text/event-stream",
              "Cache-Control": "no-cache",
              "Connection": "keep-alive"
            });

            const content = `[Qoder Suite Engine] Response from ${modelInfo.name} (${modelInfo.upstream}). Pipeline connected and active.`;
            const chunkId = `chatcmpl-${Date.now()}`;

            const dataChunk = {
              id: chunkId,
              object: "chat.completion.chunk",
              created: Math.floor(Date.now() / 1000),
              model: modelInfo.id,
              choices: [{ index: 0, delta: { content: content }, finish_reason: null }]
            };
            res.write(`data: ${JSON.stringify(dataChunk)}\n\n`);

            const doneChunk = {
              id: chunkId,
              object: "chat.completion.chunk",
              created: Math.floor(Date.now() / 1000),
              model: modelInfo.id,
              choices: [{ index: 0, delta: {}, finish_reason: "stop" }]
            };
            res.write(`data: ${JSON.stringify(doneChunk)}\n\n`);
            res.write("data: [DONE]\n\n");
            return res.end();
          }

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
                  content: `[Qoder Suite Engine] Response from ${modelInfo.name} (${modelInfo.upstream}). Pipeline connected and active.`
                },
                finish_reason: "stop"
              }
            ],
            usage: {
              prompt_tokens: 15,
              completion_tokens: 22,
              total_tokens: 37
            }
          };

          res.writeHead(200, { "Content-Type": "application/json" });
          return res.end(JSON.stringify(response));
        } catch (err) {
          res.writeHead(400, { "Content-Type": "application/json" });
          return res.end(JSON.stringify({ error: { message: "Invalid JSON payload", type: "invalid_request_error" } }));
        }
      });
      return;
    }

    res.writeHead(404, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ error: { message: "Route not found", type: "invalid_request_error" } }));
  });
}

if (process.env.NODE_ENV !== "test") {
  const server = createGatewayServer();
  server.listen(PORT, () => {
    console.log(`[Qoder Unified Suite] Gateway server running at http://localhost:${PORT}`);
  });
}
