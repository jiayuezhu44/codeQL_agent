# 项目增量说明（2026-12-09）

对比基线：`f38097d`（`Add Java knowledge ingestion and portable knowledge snapshots`）。

本次版本把原先以 Python CodeQL 规则生成为主的工程，扩展为可统一运行和比较 Python AutoChecker、Java QLCoder 与 Ours 工作流的实验平台。核心增量如下。

## 1. Java 与 QLCoder 实验链路

- 新增 QLCoder 适配器、后端、提示词和 Java AutoChecker 评价入口。
- `QLAgentIterative` 同时支持 Python 与 Java task schema，并按语言执行对应的 CodeQL 评测。
- 新增 Java 数据准备、数据库构建、知识检查、批量运行、失败补跑和结果整理脚本。
- 新增 QLCoder、Java AutoChecker 和 Semgrep Java 所需的 Docker 配置与运行入口。

## 2. 统一的首次成功与 Token 统计协议

- 新增 `scripts/first_success/`，统一记录每次模型调用、候选 Checker、混淆矩阵、首次成功轮次、耗时和 Token。
- 统一保存规则级与样本级指标，失败任务仍计入总成本，避免只统计成功任务造成偏差。
- 支持实验清单冻结、代码指纹、全局 Token 上限和缺失 usage 检测。
- 提供三类可复现图表：首次成功覆盖曲线、累计 Token 效率曲线、边际 Token 成本曲线。

## 3. 可审计的断点续跑

- Ours 支持从既有 Phase 3 轨迹继续运行，不重复执行已经完成的规划和迭代。
- AutoChecker 支持从既有候选、稳定 Checker 和样本修复轮次继续运行。
- 对网络响应流中断、重复 continuation 目录、恢复样本已通过等情况增加恢复路径。
- 续跑会保留历史 Token、候选结果和评测记录，并继续执行全局 Token 硬上限。

## 4. 实验隔离与可复现性

- 每个实验仅能写入自己的结果目录，其他实验输出对当前 Agent 为只读或不可见。
- Chroma MCP 增加调用次数限制、集合白名单和 no-QL 模式控制。
- CodeQL MCP 接收当前实验输出目录，避免不同任务之间通过文件系统互相读取结果。
- 批量运行器支持并发任务，但单个任务内部迭代仍保持顺序执行。

## 5. 知识与数据流水线

- Java MetaOp 目录扩充，并提供审核、构建、发布和采用情况分析脚本。
- 新增 CWE/CVE 知识入口，且仅由明确配置的 QLCoder task 启用。
- 增加 Semgrep Java 规则抽样、验证、替换和数据集平衡工具。
- 数据库、克隆仓库、实验输出和本地编辑缓存不提交到 Git；仓库保留生成脚本、规则清单、轻量元数据和可移植知识产物。

## 主要入口

- 首次成功实验：`scripts/run_first_success.ps1`
- AutoChecker 失败规则续跑：`scripts/run_autochecker_failed4_extend_mixed.ps1`
- Java 对比实验：`scripts/run_java_comparison_serial.ps1`
- 实验审计：`scripts/audit_experiments.py`
- Token 图表：`scripts/generate_token_efficiency_schemes.py`
- 最新 Java 结果整理：`scripts/curate_java_latest_results.py`

## 兼容性说明

- 默认模型由 `gpt-6-luna` 调整为 `gpt-5.6-luna`。
- CodeQL compile MCP 默认启用。
- 历史输出目录不会被修改或提交；新统计脚本直接从结构化结果生成表格和图片。
