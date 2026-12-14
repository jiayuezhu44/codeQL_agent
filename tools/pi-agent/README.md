# Pi 接入 ours workflow：第 2–4 天

结构：`src/ql_agent.py` → `PiBackend` → `runner.ts` → Pi SDK。
Python 继续控制阶段、评估和修复轮次；每次 SDK 调用使用全新的内存会话。

## 安装

需要 Linux 或 Windows 上可用的 Node.js 22.19+，以及原 workflow 的 Python/CodeQL 环境。
不要在 WSL 内混用 Windows Node 和 Linux 路径。

```bash
cd tools/pi-agent
npm ci
npm run check
cd ../..
```

SDK 固定为 `@earendil-works/pi-coding-agent@1.10.0`，依赖树见 package-lock.json。

## 配置

- `PI_PROVIDER`：必填，Pi 中的 provider 标识。
- `--model`：该 provider 的模型 ID，不自动改写或选择其他模型。
- `PI_API_KEY`：可选，显式设置该 provider 的运行时密钥。
- `PI_AGENT_DIR`：可选，已有 Pi `auth.json` 和 `models.json` 所在目录；支持配置自定义服务。
  未设置时使用当前任务输出目录下的 `.pi-runner`，不会隐式加载个人配置。
- `PI_NODE_PATH`：可选，Node 可执行文件路径；默认 `node`。
- `PI_THINKING_LEVEL`：默认 `medium`，按模型支持情况配置。
- `PI_TIMEOUT_SECONDS`：每个阶段超时，默认 900 秒；另有最多 10 秒的清理宽限。

凭证由 Pi SDK 解析；Runner 不读取或转换 Codex 配置。不要将密钥提交到仓库。
Pi 1.10.0 的默认 agent directory 是 `~/.pi/agent`；Windows 上通常是
`$env:USERPROFILE\.pi\agent`。本项目的 SDK runner 不会自动读取该目录，需要显式设置
`PI_AGENT_DIR`。

### OpenAI 兼容中转站

复制 `models.openai-relay.example.json` 到 `$env:USERPROFILE\.pi\agent\models.json`，
然后替换 `baseUrl` 和 `YOUR_MODEL_ID`。大多数中转站提供
`/v1/chat/completions`，应使用 `"api": "openai-completions"`。只有中转站明确
实现 `/v1/responses` 时才改成 `"openai-responses"`。
`models.json` 中的 `"apiKey": "$PI_API_KEY"` 是环境变量引用，不是真实密钥。

不要把 API Key 写进仓库。Runner 会将 `PI_API_KEY` 作为该 provider 的运行时密钥：

```powershell
$env:PI_AGENT_DIR = "$env:USERPROFILE\.pi\agent"
$env:PI_PROVIDER = "openai-relay"
$env:PI_API_KEY = "sk-你的中转站密钥"
$env:PI_NODE_PATH = (Get-Command node.exe).Source
$env:PI_THINKING_LEVEL = "off"
```

如果模型确实支持 `reasoning_effort`，可将模型的 `reasoning` 改为 `true`，
再把 `PI_THINKING_LEVEL` 设为 `medium`。不确定时先使用 `off`，避免中转站
因不支持 `reasoning_effort` 拒绝请求。

## 单条开发样例

在已配置凭证和模型的 shell 中设置 `PI_PROVIDER`，然后执行：

```bash
python -m src.ql_agent \
  --agent pi \
  --model YOUR_MODEL_ID \
  --task datasets/ha_pilot_5/prepared/eval-detected/task.json \
  --output-dir output/pi-day2 \
  --ablation-mode no_rag \
  --no-codeql-compile-mcp \
  --no-cache-phase-output \
  --max-iteration 1
```

该样例需要已有 CodeQL 数据库，`no_rag` 仍会执行原有 AST 阶段。
`no_tools` 可用于跳过 AST 的开发检查；这个名称沿用原 workflow 的消融定义，
Pi 仍保留生成查询所需的 read/write/edit 文件工具。

## 第 3 天：MCP 接入

Python 的 `PiBackend._mcp_servers` 按模式和阶段生成配置，通过 stdin 传给 SDK；不写入个人 `mcp.json`。
Runner 显式加载 `createMcpExtension`，调用 `bindExtensions` 后等待工具注册。
配置使用 `exposure: "direct"`，不加载 codemode/tool_search；因此模型可直接调用与提示词同名的工具。
文件工具由 `defaultTools` 指定，避免 SDK 的 `tools` 白名单意外隐藏 MCP。
MCP 子进程工作目录固定为本次 results 目录；结束时先发 `session_shutdown` 关闭 MCP，再 dispose 会话。

| 模式 | Chroma | CodeQL LSP | Phase 3 编译 MCP |
|---|---|---|---|
| `no_tools` | 关闭 | 关闭 | 关闭 |
| `no_rag`、`no_rag_no_feedback` | 关闭 | 关闭 | 由编译开关控制 |
| `no_docs` | 关闭 | 开启 | 由编译开关控制 |
| `no_lsp`、不带 `_mcp` 的 `rag_*` | 开启 | 关闭 | 由编译开关控制 |
| `full`、`no_ast`、带 `_mcp` 的 `rag_*` | 开启 | 开启 | 由编译开关控制 |

Phase 2 总是关闭编译 MCP。`--no-codeql-compile-mcp` 关闭模型内部编译工具，外层 Python 编译和评估仍执行。
`_no_metaop` 排除 MetaOp 实现集合；`_noql` 复用 Chroma 服务端 library-only 过滤。
每阶段 Chroma 最多 50 次调用，每个生成迭代最多 5 次内部编译，每次编译超时 90 秒。

工具名称示例：

- `mcp__chroma__chroma_query_documents`
- `mcp__codeql__codeql_hover`
- `mcp__codeql_compile__codeql_compile`

禁用服务不注册工具，且 `tool_call` hook 拒绝超出当前允许集合的调用。不会发现用户扩展、Skills 或 AGENTS.md。
Pi 不提供内置操作系统沙箱；本项目在 Docker 中用 bubblewrap 建立文件系统隔离，并保留工具路径策略。

## Docker 与任务目录隔离

Pi 使用 `docker-compose.pi.yml` 运行在与 Codex 相同的 Linux、非 root 用户、
CodeQL 和 Chroma 环境中。模型控制的 `read`、`write`、`edit` 会在每次工具调用前
解析真实路径；仅当前任务结果目录可访问。同一 `EXPERIMENT_OUTPUT_ROOT` 下的其他任务、
CodeQL runtime、项目源码和凭证目录均会被拒绝，符号链接也不能越界。MCP 服务属于可信
进程，仍可按各自白名单访问 Chroma 和 CodeQL runtime。

第 4 天新增 `PI_SANDBOX=bwrap`（Compose 强制开启）：Python 外层评估器在沙箱外，
Pi runner 和 MCP 子进程进入同一个独立文件系统/PID namespace。只挂载当前 results
目录可写，以及 Node/Python/CodeQL/受信任 MCP 代码等只读运行依赖；不挂载其他实验、
数据集、源代码样例、整个 `/app/output` 或个人会话。临时目录为独立 tmpfs。
因此即使绕过文件工具 hook，其他样例目录也不存在于子进程视图中。
网络仍开放，以访问模型服务和 Chroma。这是针对实验数据的隔离配置，不声称与 Codex
内部沙箱逐项完全相同。bubblewrap 启动失败会直接失败，不退回无沙箱执行。

本机直接启动默认 `PI_SANDBOX=off`，只适合开发测试，不算通过操作系统隔离验收。
Docker 中模型凭证使用终端的 `PI_API_KEY`；沙箱只挂载 `models.json`，不挂载个人 `auth.json`。
Compose 如同 Codex 使用 `seccomp=unconfined` 允许嵌套 namespace，实际路径限制由 bubblewrap 执行。

构建并运行无模型请求的隔离/MCP 验收：

```powershell
docker compose -p codeql_pi -f docker-compose.pi.yml build app
docker compose -p codeql_pi -f docker-compose.pi.yml up -d chroma
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app `
  python scripts/verify_pi_mcp.py --services-only --output-dir /app/output/day3-services
```

真实 workflow（宿主终端需设置 `PI_API_KEY`，且 `PI_AGENT_DIR_HOST/models.json` 存在）：

```powershell
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app `
  python -m src.ql_agent --agent pi --model "gpt-5.6-luna" `
  --task datasets/ha_pilot_5/prepared/eval-detected/task.json `
  --output-dir /app/output/eval-detected/rag_whole_mcp `
  --ablation-mode rag_whole_mcp --no-cache-phase-output --max-iteration 3
```

输出路径必须是 `/app/output` 的真子目录，不能直接使用 `/app/output`。

### 验收命令（PowerShell）

先确保 `tools/codeql-lsp-mcp` 已执行 `npm ci` 和 `npm run build`，Python 已安装
`scripts/requirements-pilot.txt`。使用原来的模型配置和密钥环境变量：

```powershell
$env:PI_NODE_PATH = (Get-Command node.exe).Source
$env:PI_AGENT_DIR = "$env:USERPROFILE\.pi\agent"
$env:PI_PROVIDER = "openai-relay"
# PI_API_KEY 应已在当前窗口设置；也可存于被 Git 忽略的项目 .env。
python scripts/verify_pi_mcp.py --model "gpt-5.6-luna"
```

脚本依次完成真实 Chroma 检索、LSP hover、编译，检查全部 17 种消融模式，
以及关闭编译开关和 Phase 2 的工具清单，共 19 组；同时将生成/修复提示词里的工具名称
与实际工具清单比对。禁用工具必须未注册、不可调用，且实际执行 `tool_call` 策略 hook 时
返回 `block: true`。这项确定性探针不伪造模型调用。
最后通过 workflow 同一个 `PiBackend.execute_prompt()` 要求真实模型分别调用三个服务。
`--services-only` 跳过付费模型请求；该模式通过不能替代模型调用验收。
产物保存于 `output/pi-day3-acceptance`：

- `service_calls.json`：直接 MCP 调用结果。
- `inventory_*_pi_events.jsonl`：工具清单及 `disabled_tool_probe` 的 `unavailable: true`、`blocked: true` 证据。
- `phase3_iter_1_model_*_pi_events.jsonl`：真实模型触发的 `tool_execution_start/end`。
- `model_*_stderr.log`：模型阶段错误。
- `acceptance.json`：记录运行中、服务通过、失败或全部通过；仅 `status: passed` 且 `model_calls: passed` 为完整验收。

在已经通过 `$env:PI_API_KEY` 设置密钥的原 PowerShell 终端运行即可，无需写入 `.env`。
只验证服务和消融规则时运行 `python scripts/verify_pi_mcp.py --services-only`。

完整 workflow 示例：

```powershell
python -m src.ql_agent --agent pi --model "gpt-5.6-luna" --task "datasets/ha_pilot_5/prepared/eval-detected/task.json" --output-dir "output/pi-day3" --ablation-mode rag_whole_mcp --no-cache-phase-output --max-iteration 3
```

### 对照学习

- [06-extensions.ts](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/sdk/06-extensions.ts)：对应 Runner 的显式扩展工厂及事件拦截。
- [14-codemode-mcp.ts](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/sdk/14-codemode-mcp.ts)：对应 MCP 初始化和工具暴露；本项目选择 direct，不启用 codemode。
- [Extensions](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/extensions.md)：重点看 Custom Tools、MCP Servers、Error Handling。

## 第 4 天：会话、反馈修复与恢复

一个 run 对应样例 × 消融模式 × 重复实验。每次新 run 创建带随机后缀的目录；
Phase 2 和每个 Phase 3 迭代都创建独立内存 session，绝不调用 `continueRecent`。
Python 仍按原来的方式组装计划、查询和完整反馈，不额外总结、不偷偷截断。
`compaction.enabled=false`、`retry.enabled=false`、provider 重试次数 0，cache warming 关闭。
模型上下文容量取实际选中的 model 元数据，在 `session_start` 中记录；未硬编码成 128K。

持久化的是 Python 的 `workflow_checkpoint.json` 和阶段产物，不是 Pi 原生 session。
检查点使用临时文件 + fsync + 原子替换，记录配置、run ID、已完成迭代、累计时间及恢复文件哈希。
规划完成和每轮评估反馈完成时保存检查点。恢复后重新创建 session，并通过原 prompt 载入上下文。
模型工具调用中途的对话不会原样恢复；未完成迭代重新执行，部分 `.ql` 和旧 Pi 日志移入
`.interrupted`，避免误用旧查询。规划尚未完成的 run 需要重新启动。
恢复时拒绝规则/模式/模型/配置不一致或产物被修改；不要并发恢复同一个 results 目录。
正常退出累计实际运行时间；强制终止后保守计入距上次检查点的时间（包括停机时间），不重置预算。

| 设置 | 默认值 | 范围 |
|---|---|---|
| `--max-iteration` | 5 | 外层生成/评估迭代 |
| `PI_MAX_TURNS` | 50 | 单 session 的模型轮数，不是工具个数 |
| `PI_TIMEOUT_SECONDS` | 900 | 单阶段秒数，含启动；清理有最多 10 秒宽限 |
| `PI_RUN_TIMEOUT_SECONDS` | 7200 | 整个 run，含 AST、模型、编译和外部评估 |

Chroma 仍限制每阶段 50 次，编译 MCP 每个迭代 5 次、每次 90 秒。
达到 `max_turns`、`timeout`、`context_limit`、`output_limit` 会停止当前 workflow，
不会通过压缩或额外模型调用继续。外层迭代次数耗尽也停止。
退出时执行有界 abort、MCP shutdown、dispose；Python 兜底终止本次子进程树。
AST/外层 CodeQL 评估在被取消时也清理自身进程组。

启动 Docker Desktop 后，在项目根目录运行（无 API key 的 OS 验收）：

```powershell
docker compose -p codeql_pi -f docker-compose.pi.yml build app
docker compose -p codeql_pi -f docker-compose.pi.yml up -d chroma
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app python scripts/verify_pi_sandbox.py
```

脚本直接使用操作系统读写，检查当前目录可写、其他样例不可读、符号链接不能逃逸、runtime 不可写。
通过后写入宿主 `output/pi/pi_sandbox_acceptance.json`；该脚本不依赖模型和工具 hook。

使用当前终端已配置的 `PI_API_KEY` 做真实 workflow 验收：

```powershell
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app `
  python -m src.ql_agent --agent pi --model gpt-5.6-luna `
  --task datasets/ha_pilot_5/prepared/eval-detected/task.json `
  --output-dir /app/output/day4/eval-detected/rag_whole_mcp `
  --ablation-mode rag_whole_mcp --no-cache-phase-output --max-iteration 5
```

如需恢复，使用日志里的 **容器 results 路径**，其余参数/环境保持一致：

```powershell
$results = '/app/output/day4/eval-detected/rag_whole_mcp/替换为本次运行目录/results'
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app `
  python -m src.ql_agent --agent pi --model gpt-5.6-luna `
  --task datasets/ha_pilot_5/prepared/eval-detected/task.json `
  --ablation-mode rag_whole_mcp --no-cache-phase-output --max-iteration 5 `
  --resume-results-dir $results
```

不增加原实验的迭代/时间预算。`--resume-after-iteration N` 可选，仅用于核对检查点的轮数。
真实修复证据是 `feedback_iter_1.txt` 的错误进入 `phase3_iter_2_prompt.txt`，
并且两个阶段日志的 `sessionId` 不同、`initialMessageCount` 均为 0。
第一次就成功的样例不算证明真实模型修复；确定性测试会强制第一轮编译失败来覆盖此分支。

本地无付费请求的测试：

```powershell
.runtime/pilot/Scripts/python.exe -m unittest discover -s tests -p "test_pi*.py" -v
node tools/pi-agent/node_modules/typescript/bin/tsc --noEmit -p tools/pi-agent/tsconfig.json
node tools/pi-agent/node_modules/tsx/dist/cli.mjs --test tools/pi-agent/path-policy.test.ts
```

`test_pi_sessions.py` 使用真实 Pi SDK 和本地 HTTP 模型替身，验证会话隔离、轮数上限、
上下文超限不压缩和 429 不重试；不连接真实 provider。
`test_pi_day4.py` 验证失败→修复、检查点恢复与配置校验、预算停止、取消后的真实子进程回收。

## 输出与调试

- `<phase>_output.txt`：最终回答，供现有计划/查询处理逻辑使用。
- `<phase>_pi_events.jsonl`：已完成的 assistant 消息及工具事件；不保存 thinking 内容。
- `<phase>_pi_stderr.log`：实时保存的子进程 stderr；被终止时仍保留已有内容。
- `workflow_checkpoint.json`：阶段恢复状态与实验配置；不保存密钥。
- `<phase>_stderr.txt`：Runner 错误（有内容时由 workflow 保存）。
- `<phase>_metrics.json`：Token/缓存/费用等；reasoning tokens 未单独提供时为 0。

退出码为 0 且收到成功 `result` 才算成功。超时返回 124；取消会结束本次子进程。
API 费用使用 SDK 的估计值；自定义 provider 的价格配置决定其是否可用。

```bash
python -m unittest discover -s tests -p test_pi_backend.py -v
```

该测试使用假 Runner 验证子进程通信、产物、错误与超时，不需要 API key。
真实模型生成和 CodeQL 评估必须另跑上面的单条样例，不能用契约测试替代。

## 三种压缩实验（PPT 方案一、二、四）

### Thinking 与工具配置

本地和 Docker 默认 `PI_THINKING_LEVEL=medium`；终端或 `.env` 中显式设为 off 的值仍会覆盖默认值。
`PI_TOOL_MODE=files`（默认）只提供 read/write/edit + 当前消融模式允许的 MCP；
`PI_TOOL_MODE=bash` 只提供 bash + 同一组 MCP，不同时提供 read/write/edit。
bash 模式必须在 Docker/bwrap 中运行，不能退回无沙箱的本地执行。
两组实验请使用不同输出目录，其他模型、预算和压缩设置保持相同。

```powershell
$env:PI_THINKING_LEVEL = 'medium'
$env:PI_TOOL_MODE = 'files'  # 第二组改为 bash
```

无模型调用的两组工具验收（需启动 Docker 并重新 build）：

```powershell
docker compose -p codeql_pi -f docker-compose.pi.yml build app
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app python scripts/verify_pi_sandbox.py
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app python scripts/verify_pi_tool_modes.py --model gpt-5.6-luna
```

第二个脚本真实调用 SDK 的 read 和 bash，核对工具互斥、禁用工具拒绝，以及 bash 无法读取其他任务目录。
结果保存为 `output/pi/pi_tool_modes_acceptance.json`。

bash 的能力比 MCP 白名单更大：它可运行命令及网络客户端，因此“某 MCP 未注册”
不保证“同等功能无法通过 bash 完成”。当前隔离保证是 OS 文件系统命名空间；
系统/runtime 依赖可读，只有当前任务输出挂载可写（另有私有 /tmp），其他样例输出不挂载。
不能用 read/write/edit 的路径 hook 声称限制了 bash 内部读写。

通过 `PI_COMPACTION_MODE` 选择；默认 `off` 保留第四天行为。只改变 Pi，Codex 不变。

| 值 | 对应方案 | 行为 |
| --- | --- | --- |
| `native` | 一 | Pi 1.10.0 原生阈值摘要；摘要模型调用计入费用 |
| `priority` | 二 | 相同 Pi 阈值入口，确定性保留历史；已知反馈按 FN > FP > TP/TN 保留，不另调模型 |
| `layered` | 四 | 大结果落盘 → 优先级历史裁剪 → micro → 最大结果预览裁剪 |
| `off` | 控制组 | 不压缩，使用原模型配置窗口 |

开启任一方案时，实验显式覆盖当前模型的 `contextWindow=272000`，
`reserveTokens=27200`，触发线 `244800`，`keepRecentTokens=16000`。
`maxContextWindow=872000` 和 `effectivePercent=95`（258400）仅记录为 PPT 元数据，
不将 872000 用作实际窗口，也不再次乘 95% 改变已确定的触发线。
这是实验声明，不是对中转服务真实容量的探测。

自定义方案要求压缩后完整请求少于 **587520 个字符**，且 Pi 估算 token 少于 **195840**。
字符按 JSON 序列化后的 Unicode 码点计数；token 检查使用 Pi 的估算，不能视作 provider tokenizer 的精确计数。
原生方案保留原生摘要算法，不强制采用自定义字符目标。三种方案都会记录前后指标。

`compaction.ts` 负责会话内消息/工具结果压缩；`pi_compaction.py` 负责跨迭代反馈选择。
反馈的原子单位是**完整一轮 feedback**，绝不只删除某轮中的 TP/FP/FN 样例段落。
Python 在构造下一轮完整任务 prompt 后，按 Pi 文本长度/4 估算其 token；达到 244800 才裁剪，
目标仍为少于 587520 字符且少于 195840 估算 tokens，不是每轮固定删掉20%。
这里计数的是用户 prompt 正文；系统和工具声明在 runner 中另行参与完整请求检查。
`feedback_selection_iter_N.json` 记录触发状态、保留/移除轮次及前后大小。
最新一轮反馈固定保留。较早轮次按 TP/TN → FP → FN → 错误或未知分类顺序移除，同级先移除较早轮次。
一轮兼有多个类别时按最高优先级归类；优先读取已有评估反馈中的覆盖统计，缺少统计时使用生成的样例标题。
普通 MCP 返回不按 FN/FP 关键词分类，也不读当前候选尚未评估的答案。
runner 只收到当前 prompt 中仍存在的完整旧轮次作为可裁剪单元，最新反馈不在可裁剪列表。
原始 `feedback_iter_N.txt` 不删除。跨迭代不恢复完整 messages；仍保留审计日志和查询/计划产物。
会话内旧的未分类 assistant/tool 历史先移至归档，再按上述顺序移除完整旧反馈。
裁剪内容放在摘要中作为历史资料，不伪造成新的 toolResult 消息；最近工具调用/结果沿用 SDK 安全切点。

四层的精确口径：

1. 最新 assistant 之后的一批 toolResult 超过 150000 字符时，从最大结果开始，将超过 20000 字符的结果落盘，保留路径和 1000 字符预览。
2. 达到 Pi token 阈值后进行上述优先级历史裁剪，保留 SDK 最近 16000-token 连续尾部（按消息边界，可能超过预算）。
3. 第二层仍无法满足目标时，扫描最近 30 **个 toolResult**，保护最近 6 个 toolResult；穿插的 user/assistant 消息不计数。已被 assistant 消费、超过 500 字符的工具结果只留路径。
4. 仍超预算则从最大工具结果开始保留路径及 1000 字符预览。此兜底层可以处理最新结果。

每层达到目标即可停止。路径在当前任务目录内，`pi-context-<uuid>.json` 以独占创建、flush/fsync 保存；
files 模式通过 read 恢复，bash 模式通过 shell 读取恢复。不要在运行期间删除归档。
摘要归档不含 private thinking。被压缩的工具结果在后续请求持续使用同一替换结果。
若固定指令/最近历史本身太大、没有安全切点或落盘失败，则以 `context_limit` 停止，
不暗中删除任务要求，不进行 overflow 重试或手动压缩。
`session_before_compact` 只接受 threshold；原生内置摘要输入截断仍属于 native 基线自身行为。

阶段、规则、迭代之间仍然创建新 session；Python 显式重传的反馈才可进入下一阶段。
检查点记录 mode、实现版本和代码哈希，切换方案必须新开实验，不能恢复旧方案检查点。

PowerShell 选择方案后使用原来的 workflow 命令，例如：

```powershell
$env:PI_COMPACTION_MODE = 'priority'  # native / priority / layered / off
docker compose -p codeql_pi -f docker-compose.pi.yml build app
docker compose -p codeql_pi -f docker-compose.pi.yml run --rm app `
  python -m src.ql_agent --agent pi --model gpt-5.6-luna `
  --task datasets/ha_pilot_5/prepared/eval-detected/task.json `
  --output-dir /app/output/compaction/priority/eval-detected `
  --ablation-mode rag_whole_mcp --no-cache-phase-output --max-iteration 5
```

切换模式时同步改输出目录。密钥仍由你在终端配置。
`<phase>_pi_events.jsonl` 中：`session_start` 记录配置，`compaction_completed` 记录
SDK 历史压缩前后指标，`context_compaction` 记录实际请求投影/各裁剪层，
`compaction_usage` 计入汇总费用，`compaction_error` 给出不能安全缩减的原因。
未达到阈值的真实样例不会产生摘要事件，这不是接入失败。

本地测试不调用付费 provider：

```powershell
node tools/pi-agent/node_modules/typescript/bin/tsc --noEmit -p tools/pi-agent/tsconfig.json
node tools/pi-agent/node_modules/tsx/dist/cli.mjs --test tools/pi-agent/path-policy.test.ts tools/pi-agent/compaction.test.ts
.runtime/pilot/Scripts/python.exe -m unittest discover -s tests -p 'test_pi*.py' -v
```

四层设计参考用户提供的学习项目 `s08_context_compact/code.py`，不是对 Claude Code 官方内部实现的声明。

## SDK 学习链接

- [03-custom-prompt](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/sdk/03-custom-prompt.ts)：任务提示和系统提示。
- [05-tools](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/sdk/05-tools.ts)：文件工具和工作目录。
- [12-full-control](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/examples/sdk/12-full-control.ts)：显式资源和会话配置。
