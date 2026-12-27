/** One workflow phase per process. JSONL on stdout, diagnostics on stderr. */
import { join } from "node:path";
import { randomUUID } from "node:crypto";
import { createTaskPathPolicy } from "./path-policy.js";
import { toolMode } from "./tool-mode.js";
import { Compactor, installCompaction, PARAMETERS, type Mode } from "./compaction.js";
import { catalogInstructions } from "./catalog-window.js";
import {
  createAgentSession, createMcpExtension, DefaultResourceLoader, ModelRuntime,
  SessionManager, SettingsManager, type ResourceLoader, type McpServerConfig,
} from "@earendil-works/pi-coding-agent";

const emit = (event: unknown) => process.stdout.write(JSON.stringify(event) + "\n");

async function main() {
  let input = "";
  process.stdin.setEncoding("utf8");
  for await (const chunk of process.stdin) input += chunk;
  const request = JSON.parse(input);
  if (!request.prompt || !request.cwd || !request.model || !request.provider) {
    throw new Error("prompt, cwd, model and PI_PROVIDER are required");
  }
  const thinkingLevel = request.thinkingLevel ?? "medium";
  const toolConfig = toolMode(request.toolMode, process.platform === "linux" && process.env.PI_SANDBOX_ACTIVE === "1");
  const maxTurns = request.maxTurns ?? 50;
  const timeoutSeconds = request.timeoutSeconds ?? 900;
  if (!Number.isSafeInteger(maxTurns) || maxTurns < 1 ||
      !Number.isFinite(timeoutSeconds) || timeoutSeconds <= 0) throw new Error("Invalid Pi budget");
  const sessionId = request.sessionId ?? randomUUID();
  const compactionMode: Mode = request.compactionMode ?? "off";
  // Phase 2 batches also get a Catalog window; merge and Phase 3 do not.
  const windowed = compactionMode === "layered" && /^phase2(?:_batch_\d+)?$/.test(request.phase);
  if (!["off", "native", "priority", "layered"].includes(compactionMode)) throw new Error("Invalid PI_COMPACTION_MODE");
  let turns = 0;
  let stopReason: string | undefined;
  let abortSession: (() => void) | undefined;
  const stop = (reason: string) => {
    if (!stopReason) {
      stopReason = reason;
      emit({ type: "budget_stop", sessionId, reason, turns });
    }
    abortSession?.();
  };
  const timer = setTimeout(() => stop("timeout"), timeoutSeconds * 1000);
  timer.unref();
  const onSignal = () => stop("cancelled");
  process.on("SIGTERM", onSignal);
  process.on("SIGINT", onSignal);
  if (!["off", "minimal", "low", "medium", "high", "xhigh"].includes(thinkingLevel)) {
    throw new Error("Invalid PI_THINKING_LEVEL");
  }
  // Explicit config directory: no implicit discovery of personal model/auth files.
  const agentDir = process.env.PI_AGENT_DIR ?? join(request.cwd, ".pi-runner");
  const modelRuntime = await ModelRuntime.create({
    authPath: join(agentDir, "auth.json"), modelsPath: join(agentDir, "models.json"),
  });
  if (process.env.PI_API_KEY) {
    await modelRuntime.setRuntimeApiKey(request.provider, process.env.PI_API_KEY);
  }
  const configuredModel = modelRuntime.getModel(request.provider, request.model);
  if (!configuredModel) throw new Error(`Unknown Pi model: ${request.provider}/${request.model}`);
  const model = compactionMode === "off" ? configuredModel : { ...configuredModel, contextWindow: PARAMETERS.contextWindow };
  const servers = request.mcpServers ?? {};
  if (!request.experimentOutputRoot) throw new Error("experimentOutputRoot is required");
  const pathPolicy = createTaskPathPolicy(request.cwd, request.experimentOutputRoot);
  const fileTools = new Set(["read", "write", "edit"]);
  const allowed = (name: string) => toolConfig.tools.includes(name) ||
    Object.keys(servers).some(server => name.startsWith(`mcp__${server}__`));
  const settingsManager = SettingsManager.inMemory({
    defaultTools: toolConfig.tools,
    compaction: { enabled: compactionMode !== "off", reserveTokens: PARAMETERS.reserveTokens,
      keepRecentTokens: PARAMETERS.keepRecentTokens },
    retry: { enabled: false, provider: { maxRetries: 0 } },
    cacheWarming: "off",
  });
  // Only these inline factories load. Never discover user/project MCP configuration.
  const extensionsLoader = new DefaultResourceLoader({
    cwd: request.cwd, agentDir, settingsManager,
    noExtensions: true, noSkills: true, noPromptTemplates: true, noThemes: true,
    noContextFiles: true,
    extensionFactories: [
      createMcpExtension({
        loadConfig: () => ({ servers: Object.entries(servers).map(([name, config]) => ({
          name, config: { ...(config as McpServerConfig), exposure: "direct" as const },
          source: "ours-workflow", scope: "extension" as const,
        })), errors: [], autoEnableCodemode: false }),
        logPath: join(request.cwd, "pi_mcp.log"), startupWaitMs: 60000,
      }),
      pi => {
        installCompaction(pi, compactionMode, new Compactor(request.cwd, request.experimentOutputRoot,
          sessionId, request.feedbackBlocks ?? [], emit), stop, windowed);
        pi.on("turn_start", (_event, ctx) => {
          if (turns >= maxTurns || stopReason) {
            stop(stopReason ?? "max_turns");
            ctx.abort();
            return;
          }
          turns++;
          emit({ type: "model_turn", sessionId, turn: turns, maxTurns });
        });
        pi.on("tool_call", event => {
          if (stopReason) return { block: true, reason: stopReason };
          if (!allowed(event.toolName)) {
            emit({ type: "tool_policy_denied", toolName: event.toolName });
            return { block: true, reason: "Tool disabled by workflow policy" };
          }
          if (fileTools.has(event.toolName)) {
            const input = event.input as { path?: unknown } | undefined;
            const decision = pathPolicy.check(input?.path);
            if (!decision.allowed) {
              emit({ type: "path_policy_denied", toolName: event.toolName,
                path: decision.path, reason: decision.reason });
              return { block: true, reason: decision.reason };
            }
          }
        });
      },
    ],
  });
  await extensionsLoader.reload();
  const loaded = extensionsLoader.getExtensions();
  if (loaded.errors.length) throw new Error(JSON.stringify(loaded.errors));
  const resourceLoader: ResourceLoader = {
    getExtensions: () => loaded,
    getSkills: () => ({ skills: [], diagnostics: [] }),
    getPrompts: () => ({ prompts: [], diagnostics: [] }),
    getThemes: () => ({ themes: [], diagnostics: [] }),
    getAgentsFiles: () => ({ agentsFiles: [] }),
    getSystemPrompt: () => `You implement CodeQL queries for the ours workflow. Follow the supplied phase instructions. ${toolConfig.instruction} Use only the declared MCP services; do not bypass disabled services through other tools. Include CodeQL query metadata (@name, @description, @kind problem, @id, @problem.severity) when producing an alert query for SARIF. Never claim compilation or evaluation without tool evidence.`,
    getSystemPromptSource: () => undefined,
    getAppendSystemPrompt: () => [],
    getAppendSystemPromptSources: () => [],
    extendResources: () => {},
    reload: async () => {},
  };
  const { session } = await createAgentSession({
    cwd: request.cwd, agentDir, model, modelRuntime, thinkingLevel,
    excludeTools: ["read", "write", "edit", "bash", "powershell", "grep", "find", "ls"]
      .filter(name => !toolConfig.tools.includes(name)),
    resourceLoader,
    sessionManager: SessionManager.inMemory(request.cwd),
    settingsManager,
  });
  let failed = false;
  abortSession = () => { void session.abort().catch(() => {}); };
  emit({ type: "session_start", sessionId, phase: request.phase,
    persistence: "memory", initialMessageCount: session.messages.length,
    provider: request.provider, model: model.id, thinkingLevel,
    catalogMode: request.catalogMode ?? "compact",
    toolMode: toolConfig.mode,
    contextWindow: model.contextWindow, maxTokens: model.maxTokens,
    compaction: compactionMode !== "off", compactionMode, compactionParameters: PARAMETERS,
    configuredContextWindow: configuredModel.contextWindow,
    retry: false, providerRetries: 0, cacheWarming: "off", maxTurns, timeoutSeconds });
  try {
    await session.bindExtensions({});
    // bindExtensions starts connections in the background. Fail before the model call
    // if any required server never publishes tools, instead of silently losing RAG.
    const deadline = Date.now() + 60000;
    while (!Object.keys(servers).every(name =>
      session.getAllTools().some(tool => tool.name.startsWith(`mcp__${name}__`)))) {
      if (stopReason) throw new Error(stopReason);
      if (Date.now() >= deadline) throw new Error("MCP startup timed out; see pi_mcp.log");
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    session.setActiveToolsByName(session.getAllTools().map(tool => tool.name).filter(allowed));
    emit({ type: "tool_inventory", servers: Object.keys(servers), tools: session.getActiveToolNames(),
      taskWorkspace: pathPolicy.workspace, experimentOutputRoot: pathPolicy.root });
    if (request.inspectOnly) {
      const ctx = session.extensionRunner.createToolContext("acceptance-probe", undefined);
      for (const call of request.probeCalls ?? []) {
        if (!allowed(call.name)) throw new Error(`Probe tool is not allowed: ${call.name}`);
        const tool = session.getToolDefinition(call.name);
        if (!tool) throw new Error(`MCP probe tool not registered: ${call.name}`);
        const result = await tool.execute("acceptance-probe", call.args, undefined, undefined, ctx);
        emit({ type: "service_probe", toolName: call.name, result, isError: result.isError ?? false });
        if (result.isError) throw new Error(`MCP probe failed: ${call.name}`);
      }
      for (const name of request.deniedTools ?? []) {
        if (allowed(name)) throw new Error(`Invalid denial probe: ${name} is allowed`);
        const unavailable = !session.getToolDefinition(name) && !session.getCallableToolNames().includes(name);
        // Exercise the same policy hook used by model-issued calls. No synthetic
        // assistant message or paid model request is needed for this probe.
        const outcome = await session.extensionRunner.emitToolCall({
          type: "tool_call", toolCallId: "acceptance-denied-probe", toolName: name, input: {},
        });
        emit({ type: "disabled_tool_probe", toolName: name, unavailable,
          blocked: outcome?.block === true, reason: outcome?.reason });
        if (!unavailable) throw new Error(`Disabled tool was registered or callable: ${name}`);
        if (!outcome?.block) throw new Error(`Disabled tool policy did not block: ${name}`);
      }
      for (const path of request.deniedPaths ?? []) {
        const outcome = await session.extensionRunner.emitToolCall({
          type: "tool_call", toolCallId: "acceptance-path-probe", toolName: "read", input: { path },
        });
        emit({ type: "path_policy_probe", path, blocked: outcome?.block === true,
          reason: outcome?.reason });
        if (!outcome?.block) throw new Error(`Out-of-task path was not blocked: ${path}`);
      }
      emit({ type: "result", success: true, text: "Tool inventory verified" });
      return;
    }
    session.subscribe(event => {
      // Preserve completed messages/tool activity, not private thinking deltas.
      if (event.type === "message_end") {
        const message = event.message;
        if (message.role === "assistant") {
          if (["error", "aborted", "length"].includes(message.stopReason)) failed = true;
          if (message.stopReason === "length") stopReason ??= "output_limit";
          if (message.stopReason === "error") {
            const error = message.errorMessage ?? "";
            stopReason ??= /context.{0,40}(limit|length|window|exceed)|too many tokens/i.test(error)
              ? "context_limit" : "model_error";
            emit({ type: "model_error", sessionId, reason: stopReason, error });
          }
          emit({ type: event.type, message: {
            role: message.role, usage: message.usage, stopReason: message.stopReason,
            content: message.content.filter(block => block.type !== "thinking"),
          } });
        }
      } else if (event.type === "tool_execution_start" || event.type === "tool_execution_end") {
        emit(event);
      }
    });
    if (stopReason) throw new Error(stopReason);
    // Ask for short notes about observed IDs before older Catalog pages leave context.
    await session.prompt(windowed ? catalogInstructions + "\n\n" + request.prompt : request.prompt);
    const text = session.getLastAssistantText() ?? "";
    const success = !failed && !stopReason && text.trim().length > 0;
    emit({ type: "result", success, text, stopReason, sessionId, turns });
    if (!success) process.exitCode = 1;
  } catch (error) {
    emit({ type: "result", success: false, text: "", sessionId, turns,
      stopReason: stopReason ?? "runner_error" });
    console.error(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  } finally {
    clearTimeout(timer);
    process.off("SIGTERM", onSignal);
    process.off("SIGINT", onSignal);
    const bounded = async (operation: Promise<unknown>) => {
      let timer: ReturnType<typeof setTimeout> | undefined;
      try {
        await Promise.race([operation, new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error("Pi cleanup timed out")), 3000);
        })]);
      } finally { if (timer) clearTimeout(timer); }
    };
    try {
      try { await bounded(session.abort()); }
      finally { await bounded(session.extensionRunner.emit({ type: "session_shutdown", reason: "quit" })); }
    } finally {
      session.dispose();
      emit({ type: "session_end", sessionId, turns, stopReason });
    }
  }
}

main().catch(error => {
  console.error(error instanceof Error ? error.message : String(error));
  emit({ type: "result", success: false, text: "" });
  process.exitCode = 1;
});
