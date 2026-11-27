import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import yaml from 'js-yaml';

test('declares only permissions registered by the platform snapshot', () => {
  const manifest = yaml.load(readFileSync('manifest.yaml', 'utf8'));
  const platform = JSON.parse(readFileSync('contracts/platform/permissions.json', 'utf8'));
  const registered = new Set(platform.scopes.map(({ code }) => code));

  assert.deepEqual(manifest.permissions.filter((permission) => !registered.has(permission)), []);
});
