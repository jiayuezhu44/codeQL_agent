# 项目脚本

从项目根目录执行以下命令，使用已安装项目依赖的 Python 3.11 环境。

| 脚本 | 用途 |
|---|---|
| `prepare_dataset.py` | 从原始规则和 Python fixture 生成 task、去除答案注释的源码和区间标注 |
| `build_codeql_dbs.py` | 按 task.json 的语言构建 Python／Java 数据库，支持正负案例子任务 |
| `codeql_docs_fetcher.py` | 抓取官网、扫描 QL/QLL、保存原文并入库 |
| `build_knowledge_catalog.py` | 转换原始 MetaOp，或将已审核 manifest 入库并构建目录 |
| `chroma_readonly_mcp.py` | backend 自动启动的只读 Chroma 服务，只提供 query/get |
| `run_pilot_experiments.py` | 顺序运行指定数据行和实验模式 |

## 数据准备

```powershell
python scripts/prepare_dataset.py --all
python scripts/build_codeql_dbs.py --dry-run
python scripts/build_codeql_dbs.py
```

默认输入为 `datasets/ha_pilot_5.csv`，任务目录为 `datasets/ha_pilot_5/prepared`。
准备任务不会自动构建数据库。修改源文件后，按构建脚本提示使用 `--overwrite`。

下载并准备完整的 30 条规则数据集：

```powershell
python scripts/prepare_dataset.py --manifest datasets/ha_selected_30.csv --all --download
```

这会将固定提交版本的 YAML 和 Python fixture 下载到
`datasets/ha_selected_30/raw`，生成 `download_manifest.json`，并将任务写入
`datasets/ha_selected_30/prepared`。只下载、不生成任务时使用 `--download-only`。
准备完成后，为这 30 条任务构建 CodeQL 数据库：

```powershell
python scripts/build_codeql_dbs.py --prepared-dir datasets/ha_selected_30/prepared
```

## MetaOp 和目录

### Python Security 补录与 Java 全量抓取

`codeql_docs_fetcher.py` 默认包含所有 `Security` 目录。`--security-only`
只读取查询包中此前被排除的同名目录（含嵌套目录），不抓网页、不重读独立库目录。
正文解析、源码包装、文档 ID、embedding 和 upsert 流程沿用原实现。
抓取脚本使用 `--data-dir` 指定的本地 PersistentClient，不使用 HTTP Chroma。
Java 保留 Python 的集合名称，原文及报告分别保存到 `raw_documents_java`、
`reports_java`；不导入 Python MetaOp。

在项目根目录的 PowerShell 中依次执行；每一步确认 `$LASTEXITCODE` 为 0 后继续。
下面使用项目已有的 Python 环境，不需要激活 conda。

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$env:CHROMA_HOST = ''
$env:CHROMA_DB_PATH = Join-Path $PWD 'knowledge_base/chroma_db'

# 1. 补录 Python Security，显式使用原 Python 查询包。
.\.runtime\pilot\Scripts\python.exe scripts/codeql_docs_fetcher.py --language python --security-only --data-dir knowledge_base/chroma_db --local-codeql-query-pack-path codeql_runtime/codeql/qlpacks/codeql/python-queries/1.8.12

# 2. 更新 Python 目录，保留已有 MetaOp。
.\.runtime\pilot\Scripts\python.exe scripts/build_knowledge_catalog.py --include-metaops --output-dir knowledge_base/catalog

# 3. Java 全量抓取，包括 Security；使用独立数据库。
.\.runtime\pilot\Scripts\python.exe scripts/codeql_docs_fetcher.py --language java --data-dir knowledge_base/chroma_db_java --local-codeql-library-path codeql_runtime/codeql/qlpacks/codeql/java-all/9.3.2/semmle --local-codeql-query-pack-path codeql_runtime/codeql/qlpacks/codeql/java-queries/1.11.12

# 4. 构建 Java 查询目录，不添加 --include-metaops。
$env:CHROMA_DB_PATH = Join-Path $PWD 'knowledge_base/chroma_db_java'
.\.runtime\pilot\Scripts\python.exe scripts/build_knowledge_catalog.py --output-dir knowledge_base/catalog_java

# 完成后将当前终端默认库恢复为 Python。
$env:CHROMA_DB_PATH = Join-Path $PWD 'knowledge_base/chroma_db'
```

检查抓取打印的报告目录中的 `summary.json` 和 `failures.jsonl`。
`failed_events` 应为 0；`needs_review_events` 表示需要人工检查的提取结果。
网页暂时失败时可以重跑相同命令，继续使用原有 upsert 行为。

只转换原始 JSONL，不访问 Chroma：

```powershell
python scripts/build_knowledge_catalog.py --prepare-only --input meta_api_db.jsonl --report report.json --metaop-output-dir knowledge_base/metaops_new
```

转换目录必须为空，避免覆盖人工修订的源码和 manifest。默认转换目录为
`knowledge_base/metaops`；已有内容时请指定新目录。转换后先人工检查，再入库：

```powershell
python scripts/build_knowledge_catalog.py --metaop-manifest knowledge_base/metaops_new/manifest.json --dry-run
python scripts/build_knowledge_catalog.py --metaop-manifest knowledge_base/metaops_new/manifest.json
```

已有审核后的 manifest 可以直接使用原来的路径，不需要重新转换。
`--output-dir` 仍表示目录构建输出位置，默认 `knowledge_base/catalog`；
它与转换的 `--metaop-output-dir` 分开。仅重建目录并包含已入库 MetaOp：

```powershell
python scripts/build_knowledge_catalog.py --include-metaops
```

## 实验

十种模式：`no_rag`、`no_rag_no_feedback`、`rag_atomic`、`rag_whole`、
`rag_atomic_no_metaop`、`rag_whole_no_metaop`、`rag_atomic_mcp`、`rag_whole_mcp`、
`rag_atomic_no_metaop_mcp`、`rag_whole_no_metaop_mcp`。

```powershell
# 默认第一条、全部十组，只预览，不调用模型、不写输出
python scripts/run_pilot_experiments.py --dry-run
# 第一条、指定两组
python scripts/run_pilot_experiments.py --row 1 --modes rag_atomic_mcp rag_whole_mcp
# 指定多条，建议先加 --dry-run 核对
python scripts/run_pilot_experiments.py --rows 2 3 4 5 --dry-run
# CSV 全部条目、指定模式
python scripts/run_pilot_experiments.py --all --modes no_rag --dry-run
```

`--row`、`--rows`、`--all` 互斥。默认模型 `gpt-5.6-luna`，最大迭代 5 轮，
可用 `--model` 和 `--max-iteration` 覆盖。不指定 `--modes` 会运行全部十组。
单条输出为 `<输出目录>/<mode>/`；多条输出为 `<输出目录>/<rule_id>/<mode>/`。
每条有汇总，批次根目录的 `summary.json` 汇总全部所选任务。
退出非零表示至少一组运行失败或未达到验收条件，查看对应日志和 feedback。
runner 保持禁用阶段 Chroma 缓存写入的设置。

### Docker 单模式实验

构建镜像后，可以在一个全新容器中运行某一种实验模式的 20 个 example。
容器内的 `/app/output` 初始为空；结束后脚本将其复制到宿主机 `output/`，
随后删除实验容器：

```powershell
docker compose build app
.\scripts\run_docker_experiment.ps1 -Mode no_rag
```

更换 `-Mode` 即可运行下一种实验。可用 `-FirstRow`、`-LastRow`、`-Model`
和 `-MaxIteration` 覆盖默认的第 1～20 条、模型和五轮设置。不要给 `app`
重新添加 `.:/app` 或宿主机 `output` 挂载，否则容器会再次看到历史实验。

## 环境与权限

```powershell
python -m pip install -r scripts/requirements-pilot.txt
# 抓取官网另需
python -m pip install requests beautifulsoup4
```

还需可用的 Codex CLI、自定义 provider 配置及相应密钥、CodeQL CLI 和 Python pack。
Chroma 默认使用 `src/config.py` 中的本地目录；本地模式无需启动 HTTP 服务。
可用 `CHROMA_DB_PATH` 指定数据库，并清除 `CHROMA_HOST` 以使用本地模式。
CodeQL MCP 两组还需 Node.js 和构建好的 `tools/codeql-lsp-mcp/dist/index.js`：

```powershell
cd tools/codeql-lsp-mcp
npm ci
npm run build
cd ../..
python tools/codeql-lsp-mcp/check_startup.py
```

当前十组实验统一使用 `experiment` 权限配置：工作区可写，但 Codex 不能直接读取
`codeql_runtime`。外层 Workflow 仍可调用 CodeQL CLI；CodeQL MCP 组仍可通过 MCP
获得诊断信息。每次配置实验进程时都会运行一个不消耗模型 token 的沙箱预检，
确认 Codex 无法直接读取 CodeQL 可执行文件。Chroma 的只读和集合白名单继续约束该 MCP。
MCP 新两组同时提供 Chroma 和 CodeQL 工具；其他 RAG 组仅提供 Chroma。
`no_rag_no_feedback` 跳过 AST 且不向 retry 注入评估反馈，但不是文件权限隔离。
每轮 CLI 使用进程级配置并保留 provider 路由，不重写用户配置。

## 验证

```powershell
python -m unittest discover -s tests -p "test_*.py"
```

整理前脚本的备份位于本次操作机器的 `/tmp/scripts-before-cleanup`（临时备份）。
历史实验结果和分析报告仍保留在 `output`，脚本整理没有删除这些数据。

## 脚本入口整合（2026-11-20）

- 建库统一使用 build_codeql_dbs.py；语言从 task.json 读取。Java 数据集请显式传 --prepared-dir。
- Java AutoChecker 运行使用 run_pilot_experiments.py --preset java；仍可覆盖数据目录、CSV 和模式。默认选择原来的两个 no-metaop 模式。
- workflow_metaop_java.py 保留 prepare/build/run，build 已转到统一建库入口。
- token 统计和 MCP 错误审计统一使用 audit_experiments.py，必须明确指定批次和报告目录，不再绑定旧日期。

示例：

    python scripts/build_codeql_dbs.py --prepared-dir datasets/autochecker_pmd_java/prepared --dry-run
    python scripts/run_pilot_experiments.py --preset java --dry-run
    python scripts/audit_experiments.py --batches metaop_java_smoke_retry3 --output-dir outputs/metaop_audit

已删除的旧入口与替代方式：

| 旧入口 | 替代 |
|---|---|
| build_java_autochecker_dbs.py | build_codeql_dbs.py --prepared-dir datasets/autochecker_pmd_java/prepared |
| run_java_autochecker_experiments.py | run_pilot_experiments.py --preset java |
| summarize_rag_tokens.py | audit_experiments.py --kind tokens |
| audit_rag_infra.py | audit_experiments.py --kind infra |

独立保留：知识抓取与目录构建、两个 MCP 服务、Docker 运行入口、数据准备、CodeQL/LSP 诊断、MCP 材料报告。它们没有被上述入口替代。

analyze_latest_batch.py 与 organize_experiment_output.py 是旧 20 样例报告/归档流程；后者读取前者生成的 analysis_data.json，还依赖历史快照，因此暂不作为通用入口，也不直接删除。
