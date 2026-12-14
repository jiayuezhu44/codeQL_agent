import { test } from 'node:test';
import assert from 'node:assert/strict';
import { toolMode } from './tool-mode.js';

test('mutually exclusive builtin tool sets', () => {
  assert.deepEqual(toolMode('files', false).tools, ['read', 'write', 'edit']);
  assert.deepEqual(toolMode('bash', true).tools, ['bash']);
  assert.ok(!toolMode('bash', true).instruction.includes('No shell'));
});
test('bash cannot start without filesystem sandbox', () => {
  assert.throws(() => toolMode('bash', false), /sandbox/);
  assert.throws(() => toolMode('both', true), /files or bash/);
});
