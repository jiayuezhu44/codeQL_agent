import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { createTaskPathPolicy } from "./path-policy.js";

test("only the current task directory is accessible", () => {
  const temporary = mkdtempSync(join(tmpdir(), "pi-policy-"));
  try {
    const root = join(temporary, "experiment");
    const current = join(root, "current");
    const other = join(root, "other");
    mkdirSync(current, { recursive: true });
    mkdirSync(other);
    writeFileSync(join(current, "query.ql"), "select 1");
    writeFileSync(join(other, "secret.ql"), "private");
    const policy = createTaskPathPolicy(current, root);

    assert.equal(policy.check("query.ql").allowed, true);
    assert.equal(policy.check("new/sub/query.ql").allowed, true);
    assert.equal(policy.check("../other/secret.ql").allowed, false);
    assert.equal(policy.check(join(other, "secret.ql")).allowed, false);

    const link = join(current, "escape");
    symlinkSync(other, link, "junction");
    assert.equal(policy.check("escape/secret.ql").allowed, false);
  } finally {
    rmSync(temporary, { recursive: true, force: true });
  }
});

test("task directory cannot equal or escape the experiment root", () => {
  const temporary = mkdtempSync(join(tmpdir(), "pi-policy-root-"));
  try {
    const root = join(temporary, "experiment");
    mkdirSync(root);
    assert.throws(() => createTaskPathPolicy(root, root), /must be a child/);
    assert.throws(() => createTaskPathPolicy(temporary, root), /must be a child/);
  } finally {
    rmSync(temporary, { recursive: true, force: true });
  }
});
