export function toolMode(value: unknown, sandboxActive: boolean) {
  const mode = value ?? "files";
  if (mode !== "files" && mode !== "bash") throw new Error("PI_TOOL_MODE must be files or bash");
  if (mode === "bash" && !sandboxActive) throw new Error("bash mode requires the Docker/bwrap sandbox");
  return { mode, tools: mode === "files" ? ["read", "write", "edit"] : ["bash"],
    instruction: mode === "files"
      ? "Use read, write and edit to inspect and create requested files. No shell is available."
      : "Use bash to inspect and create requested files in the current task workspace. Work within the filesystem sandbox." };
}
