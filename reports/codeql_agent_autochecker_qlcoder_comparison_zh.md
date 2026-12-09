# Ours CodeQL Agent、AutoChecker 与 QLCoder 的代码流程对比报告

> 分析日期：2026-12-04  
> 范围：当前工作区中的 ours、AutoChecker 原始“规范 + 正负样例”CodeQL 路线、QLCoder 原实现，以及本项目为统一实验编写的适配层。  
> 引用格式：`文件路径:L起始-L结束`，行号对应当前工作区版本。

## 1. 核心结论

三套系统都有“生成 -> 编译 -> 执行 -> 反馈 -> 再生成”的闭环，但解决的问题和闭环组织方式不同。

1. **Ours 是计划驱动、知识增强、全测试集度量反馈的统一查询综合系统。**先提取 AST，再生成检测计划，最后按计划生成查询；每轮在完整标注集或全部隔离 case 上计算 TP/FP/FN/TN、Precision、Recall、F1 和定位异常，只有零误报、零漏报、零异常才停止。主流程见 `codeQL_agent/src/ql_agent.py:L118-L190, L213-L385, L446-L535`。
2. **AutoChecker 规范路线是样例驱动、失败样例逐个修补的检查器合成系统。**它从一个违规样例得到初始 checker，再遍历失败样例，根据“应告警但未告警”或“不应告警但告警”选择不同增强 prompt。主流程见 `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L230-L466`。
3. **QLCoder 是补丁驱动、单 CVE、脆弱/修复双版本差分验证的查询综合系统。**同一 query 分别运行在 vulnerable/fixed 数据库上，成功条件是漏洞版本命中标注目标方法、修复版本不再命中。主流程见 `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L118-L300, L369-L710`。
4. **当前统一实验中的 AutoChecker/QLCoder 并未完整运行各自原始 orchestration。**Java AutoChecker 对比复用 ours 主循环，仅替换多 case AST 和聚合评估；QLCoder 对比继承 ours 主循环，仅替换 diff AST、双数据库评价和停止语义。见 `codeQL_agent/src/java_autochecker.py:L5-L71`、`codeQL_agent/src/ql_agent_QLCoder.py:L12-L121`。

## 2. 对比边界

### 2.1 Ours

本文所称 ours 是 `codeQL_agent/src/ql_agent.py` 及其 Codex backend、AST、评估、RAG/MetaOp 组件。它支持 Python 单文件标注任务和 Java 多 case 任务；主控制流相同，数据准备与评估根据 `task.cases` 分派。

### 2.2 AutoChecker

AutoChecker 有“规范与测试样例驱动”和“漏洞补丁驱动”两条路线。本报告主对比采用与当前 Java/PMD 实验最一致的前者：入口 `src/main_codeQL.py`，查询生成器 `src/code_ql_generator.py`，CodeQL 平台层 `src/plateform/code_ql.py`。README 也明确两条路线都执行真实编译、测试与反馈修复：`other_file/article/Autochecker/AutoChecker/README-cn.md:L49-L86`。

### 2.3 QLCoder

QLCoder 原实现位于 `other_file/article/QLCoder/qlcoder`。其任务单位是 CVE，输入是修复 diff、漏洞版数据库、修复版数据库和目标位置标签。

### 2.4 统一实验适配层

- `java_autochecker.py`：把 AutoChecker case 数据接入 ours。
- `adapter_QLCoder.py`：读取 QLCoder diff/数据库、提取双侧 AST、调用原评估器。
- `ql_agent_QLCoder.py`：继承 ours，替换 QLCoder 特有阶段、评价和反馈。
- `codex_backend_QLCoder.py`：增加 QLCoder AST collection 与双数据库提示语义。

因此实验更准确地回答“统一基础设施下，不同任务证据和反馈语义的影响”，不等价于三个原始系统的完整端到端复现。

## 3. 总览表

| 维度 | Ours CodeQL Agent | AutoChecker 规范路线 | QLCoder |
|---|---|---|---|
| 任务目标 | 从规则和标注样例生成通用 query | 从规范和正负样例生成 checker | 从 CVE 补丁生成漏洞 query |
| 任务单位 | 一条 rule | 一条 rule | 一个 CVE |
| 输入证据 | 规则、源码、AST、行区间标注/多 case 标签 | 规则、合规与违规代码 | CVE、diff、漏洞/修复版本、方法标签 |
| 初始过程 | AST -> 独立 plan -> query | 单个违规 case -> 初始 checker | 安全组件分析 -> diff AST -> query |
| 检索 | QL/QLL/文档/MetaOp；atomic/whole | 按逻辑或编译错误检索 API/文档/op | 文档/示例 RAG + LSP + diff AST |
| 生成粒度 | 每轮完整 query | 初始单例生成，再逐失败 case 修改 | 每轮完整 CVE query |
| 执行对象 | 单标注 DB 或全部隔离 case DB | 每个 case 的独立 DB | vulnerable/fixed 两个完整 DB |
| 反馈 | 混淆矩阵、P/R/F1、精确位置与异常 | 当前 case 是否告警，全套件回归 | 两侧文件/方法 recall、结果数、路径数 |
| 计划演化 | 每轮可 revised plan，并继承历史 | 无独立持久化全局 plan | 原实现无 ours 式逐轮 plan 继承 |
| 停止条件 | FP=FN=0 且无定位异常 | 所有未跳过 case 通过 | 漏洞侧目标方法命中、修复侧不命中 |

## 4. Ours 详细流程

### 4.1 工作区与阶段化工具

每个任务创建独立结果目录并生成本地 `qlpack.yml`，Java/Python 通过切换 qlpack 依赖共享主流程：`codeQL_agent/src/ql_agent.py:L121-L139`。

Backend 按阶段配置工具：Chroma MCP 用于只读知识检索，CodeQL LSP MCP 只在指定模式开启，compile MCP 只在 Phase 3 iteration 开启。不同 ablation mode 决定是否可见 Chroma、LSP、QL 示例和 MetaOp：`codeQL_agent/src/agent_backends/codex_backend.py:L490-L535`。

这意味着模型运行在有文件系统和工具的 coding-agent context 中，可以检索、写查询、查看诊断并在一次 iteration 内主动修正；AutoChecker 原始规范路线更多是普通 LLM 函数调用与外部 Python 循环。

### 4.2 Phase 1：AST 证据

主流程将 Phase 1 定义为 AST extraction；非消融模式下提取失败会直接终止 setup：`codeQL_agent/src/ql_agent.py:L213-L221`。

Python 路线验证完整数据库，生成 AST query，通过 BQRS/CSV 获取节点文本、QL 类型和位置，输出扁平 AST CSV：`codeQL_agent/src/ast_extraction.py:L128-L200`。

Java AutoChecker 路线对每个 case 的独立数据库执行相同 AST query，用 case ID 前缀区分同名文件，再合并节点：`codeQL_agent/src/java_autochecker.py:L16-L41`。

### 4.3 Phase 2：先计划，不写 QL

Ours 把规则、源码标注和 AST 组成 planning context，再让模型输出检测计划：`codeQL_agent/src/ql_agent.py:L232-L241`。Prompt 明确 Phase 2 不生成 QL，API 查找和实现放到 Phase 3：`codeQL_agent/src/agent_backends/codex_prompt_my6.py:L71-L75`。

计划还显式选择普通 problem query 或 path query。主流程解析这个决策，决定是否注入 data-flow skeleton：`codeQL_agent/src/ql_agent.py:L151-L159`。

### 4.4 Atomic RAG 与 Whole RAG

Backend 将知识模式分成 `no_rag`、`rag_atomic` 和 `rag_whole`：`codeQL_agent/src/agent_backends/codex_backend.py:L318-L322`。

**Atomic RAG** 先读取能力 catalog，将规则拆成原子能力，再匹配 QL/MetaOp；Phase 2 只选能力，Phase 3 才读取精确实现。入口见 `codex_backend.py:L395-L403, L437-L438, L480-L486`。它适合组合调用匹配、类型约束、source/sink、guard/barrier 等小型能力。

**Whole RAG** 以整条规则的自然语言语义检索完整查询或 MetaOp：`codeQL_agent/src/agent_backends/codex_prompt_my6.py:L293-L340`。它更容易复用完整结构，但对“相似而不等价”的检索结果更敏感。

### 4.5 Phase 3：严格产物契约

第一轮使用 Phase 2 plan、AST 和选定知识生成完整 query：`codeQL_agent/src/ql_agent.py:L273-L282`。模型必须写入 `<rule_id>-query-iter-<N>.ql`；主程序不从文本猜路径，也不接受目录中的任意旧 query：`codeQL_agent/src/ql_agent.py:L459-L466`。

### 4.6 编译、执行和评估

每轮依次编译、执行、生成 BQRS/CSV/SARIF、用标注评估，并保存全部 artifact：`codeQL_agent/src/ql_agent.py:L475-L521`；底层 runner 见 `codeQL_agent/src/query_subagents_evaluation.py:L58-L184, L340-L406`。

Java 多 case 路线将同一 query 运行在全部 case DB 上，以“是否出现至少一个告警”形成 case-level TP/FP/TN/FN：`codeQL_agent/src/java_autochecker.py:L43-L71`。

### 4.7 反馈与计划演化

反馈包含上一轮 plan/query、编译与执行结果、TP/FP/FN/TN、Precision/Recall/F1、命中/漏报/误报样例、未匹配/不可定位/重复结果及 next step：`codeQL_agent/src/ql_agent.py:L548-L843`。

模型每轮可输出 revised plan；有则替换，无则继承，并写入 `plan_iter_N.txt`：`codeQL_agent/src/ql_agent.py:L338-L343`。完整历史通过 `build_history` 进入下一轮：`codeQL_agent/src/ql_agent.py:L292-L304`。

### 4.8 停止条件

成功要求编译与执行成功、有正样例或 case、`FP=0`、`FN=0`，并且无 unmatched/unlocalizable result：`codeQL_agent/src/ql_agent.py:L523-L535`。因此 ours 优化的是整套规则测试的完全正确性。

## 5. AutoChecker 规范路线详细流程

### 5.1 输入与标签

AutoChecker 从规则 JSON 读取名称、描述和测试目录；源码存在 `CHECK-MESSAGES` 时内部记为 `case_flag=False`，表示违规、应产生 warning；否则为合规、不应告警：`other_file/article/Autochecker/AutoChecker/src/main_codeQL.py:L65-L117`。

注意术语：AutoChecker 注释中的“负例”通常是违规代码；ours evaluator 中 positive label 才表示“应检测”。报告中应统一称“应告警样例/不应告警样例”。

### 5.2 每个 case 一个数据库

平台层为每个测试文件创建独立 CodeQL DB，并维护 case path 与 DB path 的映射：`other_file/article/Autochecker/AutoChecker/src/plateform/code_ql.py:L93-L169`。

### 5.3 从一个违规样例造出初始 checker

`first_checker_generation`：统计应告警样例，选一个未跳过样例，提取检测逻辑，检索 API/文档/query op，生成 QL，编译并在当前 DB 执行；只要 warning 数量至少为 1，就接受为初始 checker：`other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L230-L352`。

因此 AutoChecker 第一版由一个实例锚定；ours 第一版来自完整任务证据和全局计划。

### 5.4 嵌套的编译修复循环

若编译失败，AutoChecker把 stdout/stderr 和当前 QL交给 LLM 分析，解析修复步骤和检索 hint，检索建议后重写并重新编译，直到成功或超过 `max_compiler_trys`：`code_ql_generator.py:L282-L323`。默认生成轮数和编译修复次数都是 2：`src/config.json:L56-L57`。

Ours 的权威编译位于完整 iteration 边界；AutoChecker 则在一个样例轮次内部嵌套 compiler-repair 子循环。

### 5.5 全测试集回归

初始 checker 通过当前违规样例后，`runAllTestCases` 运行全部未跳过 case：合规样例 warning=0 才通过，违规样例 warning>0 才通过：`code_ql_generator.py:L353-L383`。

原实现主要验证 warning 是否存在，不像 ours 的行区间 evaluator 那样检查告警是否落到正确位置。

### 5.6 按失败样例逐个增强

AutoChecker 对失败 case 分别使用 false-negative 和 false-positive prompt：应告警却无告警时补充/放宽逻辑；不应告警却告警时收紧逻辑。分支见 `code_ql_generator.py:L186-L227`，外层循环见 `L385-L466`。

每次修改先只验证当前失败 case；当前 case 通过后再处理下一个，之后再形成新的全局失败集合。这种局部修复可能较快，也可能出现“修好 A、破坏 B”的振荡。

### 5.7 终止与 skipped case

理想终止是 `failed_case_list` 为空：`code_ql_generator.py:L380-L396`。但某个 case 超过最大轮数后会从失败列表移除并加入 `skipped_Test_Cases`：`L402-L407`。因此评估必须同时报告 passed、failed、skipped，不能只看生成函数是否结束。

## 6. QLCoder 原始流程

### 6.1 输入是一对程序版本

QLCoder 输入 CVE 描述、fix diff、vulnerable DB、fixed DB 和 `fix_info.csv` 目标标签，目标是检测漏洞行为并排除修复后的行为。

### 6.2 Phase 1：安全组件识别

原实现先让模型识别 source、sink、guard/sanitizer 等安全组件，并把结果缓存到 Chroma：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L213-L225`。

阶段命名不能直接类比：原 QLCoder Phase 1 是安全语义分析，Phase 2 是 AST；ours Phase 1 是 AST，Phase 2 是 query planning。

### 6.3 Phase 2：diff 区域 AST

除消融模式外，QLCoder 调用 `run_phase2` 提取 diff 相关 AST并缓存：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L227-L234`。它聚焦补丁附近语义，但跨文件或远距离数据流可能不在初始 AST 中。

### 6.4 Phase 3 与 query 文件发现

QLCoder 第一轮使用 Phase 1/2 结果，后续使用上一轮反馈：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L238-L300`。原实现从模型输出的 `QUERY_FILE_PATH` 查找 query，失败后在多个目录回退搜索可能的 `.ql`：`L382-L464`。Ours 后来用严格文件名契约消除了 stale query 风险。

### 6.5 双数据库评价

编译成功后，同一 query 分别运行在 vulnerable/fixed DB，记录文件 recall、方法 recall、目标方法数、总结果数和 path 数：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L473-L508`。

### 6.6 成功条件

QLCoder 要求：编译成功、vulnerable 至少命中一个目标方法、fixed 的目标方法 recall 为 false：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L524-L553`。

它比 ours 的全标注集零 FP/零 FN 更贴合 CVE 差分，但也更宽松：不要求命中全部漏洞方法，其他非目标告警也不直接决定停止。

### 6.7 反馈

反馈包含上一轮 query、编译信息、两侧文件/方法覆盖、漏掉的方法、fixed 侧仍命中的目标方法和优先级：`other_file/article/QLCoder/qlcoder/src/ql_agent.py:L555-L710`。核心目标是“保留漏洞侧命中，同时排除修复侧命中”。

## 7. 当前项目的 QLCoder 适配

`make_task` 将 CVE 目录映射为 ours task，并注入 Java 文档、QL reference、catalog、QLL、MetaOp、CWE 与 NIST CVE collection：`codeQL_agent/src/adapter_QLCoder.py:L34-L67`。

适配器独立解析 diff 的旧行、新行和上下文行：`adapter_QLCoder.py:L70-L125`；随后在两套 DB 提取 AST，按 100 条分页写 Chroma，使用零向量和 exact filter，禁止语义 top-k 漏页：`L128-L186`。

`QLAgentQLCoder` 继承 ours，但 setup 改为双侧 AST + ours planning，并强调 deleted lines 属于漏洞版、added lines 属于修复版，禁止读取完整仓库和评价标签：`codeQL_agent/src/ql_agent_QLCoder.py:L20-L53`。

评价仍在两个完整 DB 上运行并复用 QLCoder `QueryEvaluator`：`adapter_QLCoder.py:L189-L212`；停止条件仍是漏洞方法命中、修复方法不命中：`ql_agent_QLCoder.py:L83-L88`。

所以当前 QLCoder 对比获得了 ours 的 plan-driven、RAG/MetaOp、history 和严格产物契约，但保留 QLCoder 的 diff 输入与双数据库语义。

## 8. 当前项目的 Java AutoChecker 适配

当前 Java 对比不调用原 AutoChecker `CodeQL_CheckerGenerator`，而是把 case 转成 ours task：合并全部 case AST；planning context 注入每个 case 源码和 label，并禁止硬编码 case ID/文件名；Phase 3 生成一个统一 query；每轮运行全部 case 并聚合 TP/FP/FN/TN。见 `codeQL_agent/src/java_autochecker.py:L5-L71` 和 `codeQL_agent/src/ql_agent.py:L490-L507`。

因此它测到的是 **ours agent architecture 在 AutoChecker-style 数据上的表现**，而不是 AutoChecker 原始逐 case augmentation 算法。

## 9. 最关键的设计差异

### 9.1 先计划还是先生成

- Ours：AST -> 全局 plan -> query。
- AutoChecker：单个违规样例 -> 逻辑 -> 初始 checker。
- QLCoder：安全组件 + diff AST -> CVE query。

Ours 更强调规则整体一致性；AutoChecker 更快得到能命中特例的初版；QLCoder 更适合补丁语义。

### 9.2 证据覆盖范围

- Ours：完整源码/AST/标注或全部 case。
- AutoChecker：初始阶段一个违规 case，增强阶段当前失败 case 与已通过样例。
- QLCoder：补丁、补丁区域 AST、CVE 信息和双版本执行结果。

### 9.3 知识检索时机

- Ours：Phase 2 选择能力，Phase 3 读取精确实现，失败时针对受影响能力补检索。
- AutoChecker：在逻辑分析、正负 case 增强或编译错误后按 hint 检索。
- QLCoder：agent 可使用文档 RAG 和 LSP，AST 也进入 Chroma。

Ours 的突出差异是将知识单元从文档/API 扩展到可组合 MetaOp，并把“选什么”和“如何实现”拆成两个阶段。

### 9.4 编译闭环

- Ours：每个外层 iteration 后权威编译；compile MCP 可让模型在本轮内主动检查。
- AutoChecker：样例轮次中嵌套 analyze-error -> retrieve -> repair -> compile。
- QLCoder：每轮权威编译，LSP 只提供辅助，最终仍以 CLI 为准。

### 9.5 反馈粒度

- Ours：全局混淆矩阵 + 精确位置 + 异常分类。
- AutoChecker：当前 case 是否出现 warning，周期性全套件回归。
- QLCoder：两版本目标文件/方法是否命中。

三者“FP”并不完全等价：ours 的 FP 来自负标注/不应告警 case；AutoChecker 的 FP 是合规 case 出现任意 warning；QLCoder 主要关注 fixed 目标方法仍被命中，其他告警通常只报告。

### 9.6 成功标准

| 系统 | 成功标准 | 优点 | 风险 |
|---|---|---|---|
| Ours | 全部样例零 FP、零 FN、零定位异常 | 规则级验证严格 | 测试不完备时可能过拟合现有标注 |
| AutoChecker | 全部未跳过 case 行为正确 | 直观对应测试 | skipped case 可能掩盖失败；只看 warning 存在性 |
| QLCoder | 漏洞侧目标方法命中、修复侧不命中 | 符合补丁差分目标 | 不要求完整 recall，也不严格惩罚所有额外告警 |

### 9.7 状态与历史

- Ours 保存 phase output、逐轮 plan/query/compile/execution/evaluation/feedback/cost，并把历史摘要送入下一轮。
- AutoChecker 用 `first_checker/negative_case_N/round_N`、compiler retry 和 augmentation 目录按 case 组织中间产物。
- QLCoder 保存每轮 query、编译、双 DB SARIF/evaluation 和反馈，原 prompt 主要消费上一轮反馈。

## 10. 流程图

### 10.1 Ours

```mermaid
flowchart TD
  A[Rule + source + labels + DB] --> B[Phase 1: complete AST]
  B --> C[Planning context]
  C --> D[Phase 2: analysis and query plan]
  D --> E{Atomic / Whole / No RAG}
  E --> F[Phase 3: retrieve and write full query]
  F --> G[Compile]
  G -->|fail| K[Compiler feedback]
  G -->|pass| H[Run on DB or all case DBs]
  H --> I[TP/FP/FN/TN and location evaluation]
  I --> J{Zero FP/FN and no anomalies?}
  J -->|yes| L[Final query]
  J -->|no| K[Feedback + history + revised plan]
  K --> F
```

### 10.2 AutoChecker

```mermaid
flowchart TD
  A[Rule + positive/negative cases] --> B[One DB per case]
  B --> C[Select violating case]
  C --> D[Infer logic + retrieve APIs]
  D --> E[Generate initial checker]
  E --> F{Compile?}
  F -->|no| G[Analyze error + retrieve + repair]
  G --> F
  F -->|yes| H{Current case alerts?}
  H -->|no| C
  H -->|yes| I[Run all cases]
  I --> J{Failed case?}
  J -->|no| N[Final checker]
  J -->|yes| K[Select failed case]
  K --> L[FN or FP augmentation prompt]
  L --> M[Generate, compile, test current case]
  M --> I
```

### 10.3 QLCoder

```mermaid
flowchart TD
  A[CVE + diff + vulnerable/fixed DBs] --> B[Security component analysis]
  B --> C[Diff-region AST]
  C --> D[Write full CVE query]
  D --> E[Compile]
  E -->|fail| H[Compiler feedback]
  E -->|pass| F[Run both DBs]
  F --> G{Vulnerable target hit and fixed target absent?}
  G -->|yes| I[Final query]
  G -->|no| H[Missed vuln / fixed-side hit feedback]
  H --> D
```

## 11. 代码演化关系

Ours 与 QLCoder 保留相似的 `QLAgentIterative` 三阶段骨架，但关键职责已经变化：

1. 将 QLCoder 的“安全分析 -> diff AST”重排为“完整 AST -> query planning”。
2. 将模糊 query path 搜索改为严格 iteration 文件契约。
3. 将 CVE 双数据库评价替换为通用 annotation evaluator，并扩展到 Java 多 case 聚合。
4. 增加 plan 继承、feedback history、atomic/whole RAG、MetaOp、compile MCP 和更多消融开关。

所以 ours 不是简单给 QLCoder 增加知识库，而是把“单 CVE 查询综合器”重构为“规则级、计划驱动、可组合知识增强的查询合成与验证框架”。

## 12. 实验解释建议

### 12.1 必须固定的变量

应固定基础模型与 reasoning effort、外层 iteration、CodeQL/qlpack、数据库、超时、LSP/compile MCP、可见源码/标签/diff/fix_info。否则工程配置差异会被误认为方法差异。

### 12.2 分开报告原生方法与统一适配

建议至少区分：Ours 原生、AutoChecker 原生规范流程、QLCoder 原生、当前统一 adapter。否则读者会误以为 Java 实验运行了 AutoChecker 的逐 case augmentation，或误以为 QLCoder 原论文自带 MetaOp/revised plan。

### 12.3 指标分层

- 语法有效性：compile success rate。
- 原生任务成功率：按各自 stopping criterion。
- 统一正确性：独立测试集 TP/FP/FN/TN、Precision/Recall/F1。
- 效率：LLM calls、tokens、编译次数、wall time。
- 稳定性：每轮 FP/FN 变化、是否发生修 A 破 B。
- 泛化：held-out case、跨项目、漏洞变体。

## 13. 可直接用于汇报的总结

### 一句话

- **Ours**：先规划检测语义和可复用能力，再用全局精确评估持续修正统一查询。
- **AutoChecker**：从一个违规样例得到初始 checker，再以失败样例为单位逐个补齐漏报和误报。
- **QLCoder**：从 CVE 补丁推断漏洞语义，用“漏洞版命中、修复版不命中”的差分信号迭代查询。

### Ours 相对 AutoChecker

1. Ours 有独立 AST 和全局 planning；AutoChecker 更偏 sample-first。
2. Ours 每轮评价完整标注集；AutoChecker 增强动作主要围绕当前失败 case。
3. Ours 使用混淆矩阵与位置反馈；AutoChecker 原 CodeQL 路线主要使用 warning count。
4. Ours 显式组合 QL/MetaOp；AutoChecker 按当前逻辑或错误动态检索。
5. Ours 不允许 skipped/unlocalizable/unmatched；AutoChecker 存在超限跳过 case 的路径。

### Ours 相对 QLCoder

1. 任务从单 CVE 双版本扩展为通用规则 + 标注样例。
2. 阶段从“安全组件 -> diff AST”改为“完整 AST -> query plan”。
3. 评价从目标方法差分改为完整 TP/FP/FN/TN。
4. 停止标准从“至少一个漏洞方法命中且修复侧不命中”收紧为“全测试集无误报漏报和定位异常”。
5. 增加 atomic/whole RAG、MetaOp、revised plan、history 与严格 artifact contract。

## 14. 代码出处索引

### Ours

| 主题 | 出处 |
|---|---|
| 主流程 | `codeQL_agent/src/ql_agent.py:L118-L190` |
| AST -> planning | `codeQL_agent/src/ql_agent.py:L213-L261` |
| Phase 3 | `codeQL_agent/src/ql_agent.py:L263-L385` |
| 严格 query 契约 | `codeQL_agent/src/ql_agent.py:L459-L466` |
| 编译/执行/评估 | `codeQL_agent/src/ql_agent.py:L475-L521` |
| 成功条件 | `codeQL_agent/src/ql_agent.py:L523-L535` |
| 详细反馈 | `codeQL_agent/src/ql_agent.py:L548-L843` |
| AST | `codeQL_agent/src/ast_extraction.py:L128-L200` |
| SARIF evaluator | `codeQL_agent/src/evaluation.py:L12-L213` |
| RAG 与工具 | `codeQL_agent/src/agent_backends/codex_backend.py:L318-L535` |

### AutoChecker

| 主题 | 出处 |
|---|---|
| 规则/case 解析 | `other_file/article/Autochecker/AutoChecker/src/main_codeQL.py:L65-L117` |
| CodeQL 入口 | `other_file/article/Autochecker/AutoChecker/src/main_codeQL.py:L126-L200` |
| 逻辑与生成 | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L46-L112` |
| 编译错误/RAG | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L113-L146` |
| 正负 case 增强 | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L148-L227` |
| 初始 checker | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L230-L352` |
| 全量回归 | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L353-L383` |
| 失败 case 增强 | `other_file/article/Autochecker/AutoChecker/src/code_ql_generator.py:L385-L466` |
| 编译/执行/建库 | `other_file/article/Autochecker/AutoChecker/src/plateform/code_ql.py:L10-L169` |

### QLCoder

| 主题 | 出处 |
|---|---|
| 主流程 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L118-L200` |
| Phase 1/2 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L213-L236` |
| Phase 3 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L238-L300` |
| query 发现 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L369-L471` |
| 双 DB 执行 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L473-L522` |
| 成功条件 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L524-L553` |
| 反馈 | `other_file/article/QLCoder/qlcoder/src/ql_agent.py:L555-L710` |

### 统一适配

| 主题 | 出处 |
|---|---|
| Java AutoChecker AST/评价 | `codeQL_agent/src/java_autochecker.py:L5-L71` |
| QLCoder task/diff AST | `codeQL_agent/src/adapter_QLCoder.py:L34-L186` |
| QLCoder 双 DB 评价 | `codeQL_agent/src/adapter_QLCoder.py:L189-L212` |
| QLCoder 继承式 agent | `codeQL_agent/src/ql_agent_QLCoder.py:L12-L121` |

## 15. 最终判断

三者最本质的差别不是模型，而是**如何定义问题、组织证据、把失败转换为下一轮动作**：AutoChecker 把失败分解到单个样例并局部修补；QLCoder 把失败定义为漏洞版与修复版的差分条件尚未建立；ours 把失败表示为全规则测试空间中的结构化误差，并由 plan、history、RAG/MetaOp 和精确评价共同驱动下一轮完整查询重写。

Ours 的方法特点可以概括为：**从 sample-local 或 patch-local 的修复，转向 plan-driven、capability-compositional、globally-evaluated 的 CodeQL query synthesis。**
