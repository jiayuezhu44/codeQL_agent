import { existsSync, realpathSync } from "node:fs";
import { basename, dirname, isAbsolute, relative, resolve } from "node:path";

const canonicalize = (input: string): string => {
  let cursor = resolve(input);
  const missing: string[] = [];
  while (!existsSync(cursor)) {
    const parent = dirname(cursor);
    if (parent === cursor) throw new Error(`No existing ancestor for path: ${input}`);
    missing.unshift(basename(cursor));
    cursor = parent;
  }
  return resolve(realpathSync(cursor), ...missing);
};

const isWithin = (candidate: string, root: string): boolean => {
  const rel = relative(root, candidate);
  return rel === "" || (!isAbsolute(rel) && rel !== ".." && !rel.startsWith(`..${process.platform === "win32" ? "\\" : "/"}`));
};

export type PathDecision = { allowed: true; path: string } | { allowed: false; path: string; reason: string };

/** Restrict model-controlled file tools to one workflow task directory. */
export function createTaskPathPolicy(cwd: string, experimentOutputRoot: string) {
  const root = canonicalize(experimentOutputRoot);
  const workspace = canonicalize(cwd);
  if (workspace === root || !isWithin(workspace, root)) {
    throw new Error(`Pi task directory must be a child of experiment output root: ${workspace}`);
  }

  const check = (rawPath: unknown): PathDecision => {
    if (typeof rawPath !== "string" || !rawPath.trim()) {
      return { allowed: false, path: "", reason: "File tool requires a non-empty path" };
    }
    // Pi built-ins accept an optional leading @; apply the same normalization
    // before resolving and checking the path.
    const normalized = rawPath.startsWith("@") ? rawPath.slice(1) : rawPath;
    const target = canonicalize(resolve(workspace, normalized));
    if (!isWithin(target, workspace)) {
      return {
        allowed: false,
        path: target,
        reason: "File access is restricted to the current task output directory",
      };
    }
    return { allowed: true, path: target };
  };

  return { root, workspace, check };
}
