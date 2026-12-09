# PPT 首次成功 token 实验

沿用两组 PPT 设置，模型 gpt-5.6-luna，不新增 token 上限或隐藏测试集。

| 组 | Workflow | Dataset | Key 环境变量 |
|---|---|---|---|
| Python AutoChecker | AutoChecker + Ours Python MetaOp | Ours Python，29 规则、222 样本 | FS_AUTOCHECKER_KEY |
| Python Ours | Ours Atomic + RAG + MetaOp + MCP | 同一 Ours Python 数据集 | FS_OURS_PYTHON_KEY |
| Java QLCoder | 原 QLCoder full | QLCoder Java，20 CVE、40 双库样本 | FS_QLCODER_KEY |
| Java Ours No-MetaOp | Ours Atomic + RAG + MCP，无 MetaOp | 同一 QLCoder Java 数据集 | FS_OURS_JAVA_NO_METAOP_KEY |
| Java Ours | Ours Atomic + RAG + MetaOp + MCP | 同一 QLCoder Java 数据集 | FS_OURS_JAVA_KEY |

共五组、118 个方法/任务组合，包含 Java No-MetaOp 消融。Python 两组均排除 filter-with-is-safe。
启动脚本放在 codeQL_agent 是为了统一调度和汇总，不代表 baseline 使用 Ours workflow。
AutoChecker 从 ../other_file/article/Autochecker/AutoChecker 加载原生成器及适配器；
QLCoder 从 ../other_file/article/QLCoder/qlcoder 加载原 ql_agent；Ours 使用当前项目的 src。

Java 清单从原 full20 启动命令固定在 ppt_protocol.json，拒绝缺数据库时静默缩成 13 个 CVE。
Python 同时校验两个项目的 task.json、annotations.json 和源文件一致。
AutoChecker 保留已有适配器的 --with-metaops 和 --validate-result-format，内部编译修复上限使用其原配置。

## 运行

在任意目录的 PowerShell 中执行。五组共用一个 key：

    $env:MY_API_KEY = '在这里填写API key'
    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" 'D:\other\inclassProject\codeQL_agent\scripts\first_success\run.py' --suite all --parallel-groups 5 --max-rounds 15

也可以五组分别填写 key：

    $env:FS_AUTOCHECKER_KEY = 'AutoChecker组的key'
    $env:FS_OURS_PYTHON_KEY = 'Ours Python组的key'
    $env:FS_QLCODER_KEY = 'QLCoder组的key'
    $env:FS_OURS_JAVA_NO_METAOP_KEY = 'Ours Java No-MetaOp组的key'
    $env:FS_OURS_JAVA_KEY = 'Ours Java组的key'
    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" 'D:\other\inclassProject\codeQL_agent\scripts\first_success\run.py' --suite all --parallel-groups 5 --max-rounds 15

以上直接调用 Python，不需要 cd，也不受 PowerShell 的 .ps1 执行策略影响。
下文 .ps1 是等价的可选入口；若终端禁止执行脚本，继续使用上述 Python 入口。

只跑原来的四组，暂不运行 Java No-MetaOp：

    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" 'D:\other\inclassProject\codeQL_agent\scripts\first_success\run.py' --suite all --methods autochecker_metaop ours_metaop qlcoder --parallel-groups 4 --max-rounds 15

--max-rounds 支持 1 到 15，默认 15。要先检查运行情况，可将上面的 15 改成 1，
并添加 --limit-tasks 1，使四组各跑一个任务。轮数和任务数是两个独立参数。
只设置 --parallel-groups 4 仍会排队执行所有五组；必须同时使用 --methods 才能排除 No-MetaOp。
若四组同时运行仍占用过高，改为 --parallel-groups 2，四组都会运行，但最多两组同时执行。

正式运行默认五组并行，每组内部串行。成功立即停止该任务，然后处理该组下一条。
每组结果写入同一批次下的独立子目录，汇总文件的写入串行处理。
三个 Java 组共享原数据库时，同一个 CVE 不同时运行，避免写入同一个 CodeQL 缓存；
调度器会选择本组另一个尚未占用的 CVE，因此三组可以并行，不改变各自的数据集成员。
环境/计量错误只停止对应组，其余组继续；Ctrl+C 会停止本批所有正在运行的容器。

只检查环境（无需填写 key）：

    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" 'D:\other\inclassProject\codeQL_agent\scripts\first_success\run.py' --suite all --check-only

预检不调用模型。正式运行读取当前 Codex provider 的地址、协议，丢弃配置中嵌入的凭据。
Key 优先级为该组专用环境变量、MY_API_KEY、OPENAI_API_KEY；仍缺失时才隐藏询问。
五组 key 通过各自 Docker 子进程环境传递，不写进实验配置、launch.json 或 Docker 命令参数。

## Docker 与读取限制

每个任务使用现有镜像创建独立 Docker 容器，结束后由 --rm 删除容器，结果通过 /results
挂载保留。并行四组时最多四个本实验任务容器，另有已有的 Chroma 等服务容器。
启动器没有设置每容器 CPU 或内存硬上限；并行数只限制同时执行的组数。

Ours 保留原后端的实验权限：禁止模型直接读取 CodeQL runtime，禁止读取当前结果目录以外的
实验输出，通过受控工具编译和检索；预检会运行实际 sandbox 读写探针，失败就不开始模型调用。
这些是指定路径的限制，不应理解为整个容器所有路径都不可读。

QLCoder 仍使用原 backend，其中有 --dangerously-bypass-approvals-and-sandbox。
它处于 Docker 中，源码和运行库部分挂载为只读，但只读仍允许读取，不能声称它具有 Ours
同等级的路径禁读。当前挂载的 QLCoder 项目也包括历史项目文件。
AutoChecker 使用程序构造 prompt 并直接调用模型，模型没有文件读取或 shell 工具；
其宿主程序仍可读取挂载的数据和知识库。保持这些差异是为了沿用原 workflow，未统一改写其权限。

也可分组运行：

    .\scripts\run_first_success.ps1 -Suite python -MaxRounds 15
    .\scripts\run_first_success.ps1 -Suite java -MaxRounds 15

小规模验证（会调用模型；标记为 smoke，不能当作正式完整数据集）：

    .\scripts\run_first_success.ps1 -Suite python -LimitTasks 1
    .\scripts\run_first_success.ps1 -Suite java -LimitTasks 1

LimitTasks 按数据集选择任务；all -LimitTasks 1 会保留五组，每组一条。

若只跑某个方法，例如：

    .\scripts\run_first_success.ps1 -Suite java -Methods qlcoder

## 轮数口径与续跑

Ours 和 QLCoder 的 15 是外层总尝试次数，包含首次生成。5/10/15 检查点从同一次 15 次轨迹计算，
不是分别以不同上限启动的三次独立实验。无需跑到 10 次后重启。

AutoChecker 原实现 max_round 是每个样本修复循环的局部上限，不是全规则上限；
因此保持其原算法并设置 max_round=15，不能称作与其他方法相同的 15 次外层尝试。
AutoChecker 的 5/10/15 外层成功数留空，使用首次全样本成功的 token 做配对比较。
全样本检查在原适配器已有的完整 SARIF 结果上进行，失败时不把新增的全样本信息反馈给生成器；
成功时直接返回当前 checker，保留原适配器的最终评测文件。

推荐正式实验直接使用 15。-MaxRounds 10 是独立的 10 上限批次；本工具不把一次已结束的 10 上限
实验冒充为可无损续接到 15。--resume 仅跳过已有 result.json 的已结束任务，不能恢复中断任务内部
的模型/修复状态，也不会自动重跑以隐藏额外消耗。已有部分轨迹的任务会阻止续跑。

    .\scripts\run_first_success.ps1 -Suite all -MaxRounds 15 -Batch 'first-success-all-实际批次名' -Resume

续跑要求任务选择、源代码指纹、镜像 ID 和 provider 路由保持一致。
知识库按原实验位置复用；批次运行期间不要导入/更新知识库。
两组 Python 使用各自项目的 Chroma 存储，可以并行。不要额外重复启动同一组。

## 输出与计量

所有新实验结果、预检日志、原始输出和汇总统一写入 output/token/first-success-*/。
每次启动创建独立批次目录，不覆盖已有批次。--batch / -Batch 可指定该目录下的批次名，
或 output/token 内的绝对路径；不允许写到 output/token 以外。

- manifest.json：固定模型、任务、轮数含义、源码/数据 SHA256、镜像 ID。
- provider/config.toml：不含密钥的路由。
- 每任务 events.jsonl：规划/生成会话 token 和候选评测，实时追加。
- 每任务 progress.json / result.json：当前状态、首次成功 token、首次成功耗时。
- 每任务 native/：原工作流输出；console.log：完整容器日志。
- comparison.json：每组成功数、共同成功且计量完整的配对成本、全部任务消耗。
- per_task.csv：逐规则可导入 Excel 的明细。

token = 全部输入 + 全部输出；缓存输入和 reasoning 如为子集，不重复相加。
读取 Codex 原始 turn.completed；兼容旧累计 token_count，避免累加累计值。
缺 usage、失败/中断请求标为不完整，真实总量和首次成功成本记 null，已知消耗记 observed 下界。
失败规则保留消耗。主配对表只比较各方法共同成功且 token 可用的同一批规则，并报告样本数。
规划、生成、工具反馈引起的后续模型调用均计入；离线知识库构建和本地 embedding 不计入 LLM token。
耗时包括本任务初始化、生成和评测；不含启动前的整批预检。

任意时间重新汇总：

    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" scripts/first_success/summarize.py 'output\token\实际批次目录'

查看当前任务日志（路径以终端打印为准）：

    Get-Content 'output\token\实际批次目录\java\qlcoder\CVE-2025-52520\console.log' -Tail 30 -Wait

遇到环境错误或不完整 token 计量，该组停止后续任务，其他组继续；错误写入 group_failures.json。
仅规则在预算内未成功则正常继续。Ctrl+C 停止当前批次的容器，保留已写日志。

## 无模型测试

    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m unittest discover -s scripts/first_success -p 'test_*.py' -v

这些文件只在实验进程内包装计量和首次成功停止条件，不修改三个项目原有生成器源文件。
