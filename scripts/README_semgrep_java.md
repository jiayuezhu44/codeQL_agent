# Semgrep Java 对照实验

新增独立入口，不修改原 Python、AutoChecker 或 QLCoder 文件。继续使用原 RuleQueryEvaluator、成功判据及 Feedback/Retry；仅接入 Java 语法标注、Java AST/多文件上下文、隔离启动和汇总。

## 数据政策

- 固定 selection.json，校验 SHA256，不重新抽样。描述沿用 Python 基线，只使用 YAML message。
- Java 语法树确定包含首尾行的语句/声明范围；清理注释时保持行号和非注释 token。
- .fixed.java 修复结果保留在原始归档，不作为普通测试输入。
- 未标注代码不是负例；没有显式负例的规则保留并显示 negatives=0。
- 默认拦截 TODO、解析错误、范围重叠及无法定位的标注。
- rules.csv 仅包含成功预处理的规则。启动默认拒绝含 blocked 的报告，审阅后显式 -AllowPartial 才允许运行子集。
- 和原流程一致，开发集标签提供给模型；实验结果不是独立泛化测试结果。

## PowerShell 操作顺序

~~~powershell
Set-Location D:\other\inclassProject\codeQL_agent
docker build -f Dockerfile.semgrep-java -t codeql-agent-semgrep-java .
.\scripts\semgrep_java.ps1 -Action Prepare
Get-Content datasets/semgrep_java_random30/prepared_java_v1/preparation_report.json -Raw
~~~

输出目录已存在会停止，可用 -Prepared 指定新目录。存在 blocked 时 Prepare 返回非零并保留报告，不自动替换或修改规则。

审阅报告后，构建可用规则的数据库并做预检查：

~~~powershell
.\scripts\semgrep_java.ps1 -Action Build
.\scripts\semgrep_java.ps1 -Action Check -AllowPartial
~~~

仅确认接受可用子集时使用 -AllowPartial。Check 检查数据库完成状态、源码哈希、非空知识集合和 Java 文档来源。
Java 库沿用实际历史集合名（包括 codeql_python_stdlib），MetaOp 明确指定 codeql_java_metaops。

运行前在当前终端配置 provider 对应的 MY_API_KEY 或 OPENAI_API_KEY，以及必要的 CODEX_MODEL_PROVIDER。不把密钥写入命令行。
provider 配置来自 CODEX_CONFIG_HOME/config.toml，否则使用用户 .codex/config.toml。启动器仅导出当前已定义 provider 的 name、base_url、wire_api，统一命名为 experiment_key；密钥通过环境变量提供，不复制内嵌凭据或用户 MCP 配置。宿主机遗留的 CODEX_MODEL_PROVIDER 不会覆盖此设置。
每批运行前先执行不调用模型的 provider 与沙箱预检，再复制知识库；知识库复制期间应停止写入。此预检不验证 API key 有效性、额度或远端模型是否可用。

先试跑一条，再批量；默认依次运行无 MetaOp 和有 MetaOp：

~~~powershell
.\scripts\semgrep_java.ps1 -Action Run -Rows 2 -AllowPartial
.\scripts\semgrep_java.ps1 -Action Run -All -AllowPartial
~~~

行号对应 prepared 的 rules.csv。每个规则/模式使用新容器，只挂载当前任务和独立输出；两组使用同一知识库快照，每个任务在容器内再复制成临时库，不写回原库。
任务目录挂载为只读输入，运行入口先复制到容器临时目录，再将 --task 指向副本。CodeQL 的日志、diagnostic 和缓存锁写入该副本；不能直接在只读数据库上执行查询。源数据库不需要重建。
默认 gpt-5.6-luna、5轮、两组均启用 Compile MCP。可用 -Model、-Iterations 指定，但同一批次保持一致。
原后端工具白名单及沙箱继续生效；正式实验仍需抽查访问日志，不能仅凭不同输出目录证明完全隔离。

汇总结果（替换实际批次名）：

~~~powershell
docker run --rm -v ($PWD.Path+'/scripts:/app/scripts:ro') -v ($PWD.Path+'/output:/results:ro') codeql-agent-semgrep-java python scripts/summarize_semgrep_java.py --batch /results/实际批次目录名
~~~

缺失最终评估时样本正确率为 null，并显示已评估覆盖数；不使用上一轮代替最后一轮。

## 离线验证

~~~powershell
docker run --rm -e PYTHONDONTWRITEBYTECODE=1 -v ($PWD.Path+'/scripts:/app/scripts:ro') -v ($PWD.Path+'/src:/app/src:ro') -v ($PWD.Path+'/tests:/app/tests:ro') codeql-agent-semgrep-java python tests/test_semgrep_java_adapter.py
~~~

已完成语法检查、入口加载和真实30条规则的离线预处理；未运行模型实验，也未执行完整建库和端到端验证。
真实输入27条通过预处理，3条待审阅：tainted-html-string（链式调用中间标注）、no-static-initialization-vector（类与字段范围重叠）、tainted-system-command（TODO）。
这不是27条建库成功的承诺；还需 Build 和 Check 确认。
