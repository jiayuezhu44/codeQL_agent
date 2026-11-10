# Project integration
Upstream: https://github.com/neuralprogram/codeql-lsp-mcp
Commit: a33ea82bba156dc8352a0ecd85baff34cbb950ed

Local compatibility changes:
- Pin vscode-languageserver-protocol to 3.17.5; preserve upstream moduleResolution=node.
- Use pathToFileURL for Windows workspace URIs in start() and setWorkspaceFolders().
- package-lock.json records installed dependencies.
- dist/ built with TypeScript.
- check_startup.py tests tool discovery, Python diagnostics and surviving child processes without model calls.

Project modes: rag_atomic_mcp and rag_whole_mcp.
CODEQL_LSP_MCP_PATH defaults to this directory.
Backend passes CODEQL_PATH to the server.
Node must be available on PATH in the Windows experiment terminal.
MCP is configured for the invocation; Phase 1 tools are not technically isolated.
Initial prompt requests diagnostics; retry retains optional LSP guidance from QLCoder.
External query compilation and evaluation remain authoritative.

Known upstream limitation: getDiagnostics waits for a new nonempty diagnostic notification.
An empty (clean) diagnostic result may time out; a timeout must not be interpreted as a clean query.
This behavior is not changed in this minimal integration.
