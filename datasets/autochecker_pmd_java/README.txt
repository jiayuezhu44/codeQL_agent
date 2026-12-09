本数据包从 AutoChecker 随附的 PMD Java 源码离线提取，不是论文实验子集。
283 条规则，3842 个用例：1740 个违规、2102 个合规。
rules.jsonl：规则自然语言、原始规则 XML、关联测试 ID。
cases.jsonl：Java 源码、预期告警数、完整测试 XML（保留参数、Java 版本、告警位置等）。
java/：逐用例导出的源码，文件名是样本编号，编译时可能需要按类名重命名。
raw/：原始规则 XML、测试 XML、辅助源码与资源，以及 PMD LICENSE。
manifest.json：统计与未导出别名。NonSerializableClass 别名没有重复导出。
expected_problems > 0 表示违规；等于 0 表示合规。
Java 文件未编译验证，可能需要依赖、多文件上下文、特定 Java 版本和规则参数。
codeQL_agent 当前 analyze_task 仅接受 Python，复制数据不代表已适配 Java 执行流程。
复现：在原 Autochecker 工作目录运行 ./export_pmd_java_dataset.ps1 -OutputPath <新的输出目录>。
