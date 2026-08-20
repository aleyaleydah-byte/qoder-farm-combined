export const QODER_MODELS = [
  { id: "qd/auto", name: "Auto", upstream: "Auto Engine", context: 128000, description: "Dynamic multi-tier routing" },
  { id: "qd/ultimate", name: "Opus 4.7", upstream: "Claude Opus 4.7", context: 200000, description: "Deep reasoning & architecture" },
  { id: "qd/performance", name: "Sonnet 4.6", upstream: "Claude Sonnet 4.6", context: 200000, description: "Fast coding & precision" },
  { id: "qd/efficient", name: "Haiku 4.5", upstream: "Claude Haiku 4.5", context: 128000, description: "High speed, lightweight tasks" },
  { id: "qd/lite", name: "Lite", upstream: "Lite Engine", context: 64000, description: "Basic throughput tasks" },
  { id: "qd/qmodel_38max", name: "Qwen3.8-Max", upstream: "Qwen 3.8 Max", context: 128000, description: "Math & advanced coding" },
  { id: "qd/qmodel_latest", name: "Qwen3.7-Max", upstream: "Qwen 3.7 Max", context: 128000, description: "Stable flagship coding" },
  { id: "qd/qmodel", name: "Qwen3.7-Plus", upstream: "Qwen 3.7 Plus", context: 128000, description: "General software development" },
  { id: "qd/kmodel_latest", name: "Kimi-K3", upstream: "Moonshot Kimi K3", context: 200000, description: "Long-context documents & reasoning" },
  { id: "qd/kmodel", name: "Kimi-K2.7-Code", upstream: "Moonshot Kimi K2.7 Code", context: 128000, description: "Specialized code generation" },
  { id: "qd/gm51model", name: "GLM-5.2", upstream: "Zhipu GLM-5.2", context: 128000, description: "Analytical logic & reasoning" },
  { id: "qd/dmodel", name: "DeepSeek-V4-Pro", upstream: "DeepSeek V4 Pro", context: 128000, description: "Complex problem solving & math" },
  { id: "qd/dfmodel", name: "DeepSeek-V4-Flash", upstream: "DeepSeek V4 Flash", context: 64000, description: "Ultra-fast generation" },
  { id: "qd/mmodel", name: "MiniMax-M3", upstream: "MiniMax M3", context: 128000, description: "Natural language & text dialogue" },
  { id: "qd/cmodel", name: "Fable 5", upstream: "Fable 5", context: 128000, description: "Technical writing & synthesis" }
];

export function listModels() {
  return {
    object: "list",
    data: QODER_MODELS.map(m => ({
      id: m.id,
      object: "model",
      created: 1787024000,
      owned_by: "qoder-gateway",
      permission: [],
      root: m.id,
      parent: null
    }))
  };
}
