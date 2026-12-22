# PI Files Layered 实验使用说明

本次更新覆盖 PI 上下文预算、Phase 2 策略、Catalog 检索、AutoChecker Feedback 和实验启动脚本。

## 修改内容

- Python Feedback 压缩触发线改为 220,000 估算 Token，目标为 195,840，仅按 Token 判断，保护最近三轮。PI 内层同步保护三轮。
- PI 补救压缩扣除系统消息与摘要预算。旧摘要中的 Catalog 页面允许再次归档。完整请求在调用模型前检查预算。
- Full 模式新增 Catalog 滑动窗口。最近两页与原文 20,000 Token、索引 8,000 Token 均为软预算。原文保存到任务目录。
- two-stage 模式两组均检索已有 QL，初次建议 Top 3。只有 MetaOp 组读取 MetaOp 目录，每页最多 80 条，候选详情每次最多 5 条，允许提前停止。
- Phase 3 分别处理 QL Document ID 和 MetaOp Catalog ID。
- AutoChecker 完整逐样本评测仍保存磁盘。Feedback 排除 cases 嵌套列表，保留总指标和 FN/FP 样本定位。
- AutoChecker 支持完整原 Phase 2 的分批分析及最终计划合并。
- 启动脚本支持历史失败筛选、逆序规则、新源码挂载和模型配置预检查。

## 本地准备

在仓库根目录打开 PowerShell。安装并启动 Docker Desktop，准备已有数据、CodeQL Linux 运行时及对应 Chroma 知识库。

将真实模型配置存放在 .runtime/pi-agent/models.json，或设置 PI_AGENT_DIR_HOST 为包含 models.json 的目录。API Key 单独在终端设置，不要提交密钥和真实服务配置。

```powershell
$env:PI_API_KEY="你的API_KEY"
# 可选覆盖模型配置目录
# $env:PI_AGENT_DIR_HOST="D:\private\pi-agent"
```

脚本使用现有 codeql_agent-pi:latest 镜像，并挂载当前 src、scripts 与修改的 PI TypeScript 文件。首次使用或依赖变化时需按项目 Dockerfile 构建镜像。启动前会复制所选规则的数据库以隔离缓存和锁，复制全部完成后才运行模型。复制时大部分输出被隐藏，耗时取决于数据库大小。

## 完整实验命令

以下组均使用 Atomic + MetaOp、Files、two-stage，候选迭代上限为 100。每个命令在独立终端执行并设置 API Key。

Ours 原29条规则，222个样本。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_pi_quality.ps1 -Group semgrep29-atomic-metaop -CatalogMode two-stage -Phase2Strategy inherit -MaxIterations 100
```

AutoChecker 22条规则，Phase 2 Native，Phase 3 Layered。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_pi_quality.ps1 -Group java20-metaop -CatalogMode two-stage -Phase2Strategy native -MaxIterations 100
```

AutoChecker 22条规则，Phase 2 自动分批加 Layered，Phase 3 Layered，规则倒序。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_pi_quality.ps1 -Group java20-metaop -CatalogMode two-stage -Phase2Strategy auto-batch -Phase2InputTokens 70000 -BatchCases 20 -BatchTokens 50000 -MaxIterations 100 -ReverseRows
```

这是 Phase 2 完整策略对照，包含自动分批的影响。QLCoder 专用入口目前仍固定 Codex 后端，这次没有接入 PI，不能用上述命令替代其双版本数据适配与评测。

## 参数

| 参数 | 默认值 | 含义 |
|---|---|---|
| Group | 必填 | java20-metaop、java20-no-metaop、python-quality、semgrep29-whole、semgrep29-atomic-metaop、semgrep29-atomic-no-metaop |
| CatalogMode | Java two-stage，其他 full | full、compact 或 two-stage。Ours 新方案需显式指定 two-stage |
| Phase2Strategy | inherit | inherit、native、batch、auto-batch、fallback-native、fallback-batch |
| Phase2InputTokens | 70000 | auto-batch 初始完整用户提示预算，包含规则、源码、AST |
| BatchCases | 20 | 每批最多 Case |
| BatchTokens | 50000 | 每批源码、AST 等证据估算预算，不含共享提示词 |
| MaxIterations | 0 | Phase 3 候选迭代上限，0为不限。Java 会将0或大于100的值设为100 |
| ReverseRows | 关闭 | 反转规则执行顺序，不反转规则内部样本 |
| Phase2FailuresOnly | 关闭 | 筛选历史 Phase 2 失败规则，只运行到 Phase 2，MetaOp 4条、No MetaOp 2条 |
| Phase3FailuresOnly | 关闭 | 筛选历史 Phase 3 失败规则，仍从头运行工作流 |
| Smoke | 关闭 | 当前顺序第一条规则，1轮候选迭代 |
| CheckOnly | 关闭 | 检查选择并打印参数，不启动 Docker。不会验证模型配置或API连通性 |

python-quality 是历史质量类别子集，不能用于原29条全量实验。原29条应选择 semgrep29-*。

策略 native 只改变 Phase 2 压缩。inherit 使用 Layered。batch 每批执行原 Phase 2 再合并。auto-batch 达到固定输入阈值后分批。fallback-* 先执行原 Phase 2，仅遇到 context_limit 时重新执行备用策略。

PI_MAX_TURNS 在启动脚本固定为120，限制每个会话的模型轮次，包含每批独立会话。它与 MaxIterations 不同，一轮可调用多个工具。单会话超时7200秒，工作流超时604800秒。

## 排查与结果

每次启动创建独立时间戳目录，结果位于 output/pi/<批次>/files/layered。根 summary.json 汇总规则状态，任务目录包含 analysis_plan.txt、评测 JSON、Feedback、PI事件和Token指标。

- phase2_strategy.json 记录是否分批。
- phase2_batch_*.json 记录各批次计划。
- feedback_selection_iter_*.json 记录外层 Feedback 筛选。
- *_pi_events.jsonl 记录模型轮次、工具调用、request_budget、catalog_window 和压缩事件。
- max_turns 表示单会话达到120轮。context_limit 表示当前请求未能满足上下文预算。

AST_SKIP 不等于规则成功。正式统计需分别报告原始任务数、跳过数和成功数。Phase2FailuresOnly 的 success 仅代表规划完成。

## 已知限制

Token 使用长度估算，实际服务计费可能不同。Full 模式仍可能出现模型额外写 Catalog 笔记。单Case超过批预算或合并计划超过60000估算Token仍会报错。无安全切点时可能停止。two-stage 实际检索质量尚需模型实验验证。不同数据集应保持各自评测协议，不能直接合并解释样本正确率。
