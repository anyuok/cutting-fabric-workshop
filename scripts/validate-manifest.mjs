#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import yaml from 'js-yaml';
import Ajv2020 from 'ajv/dist/2020.js';

function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index > -1 ? process.argv[index + 1] : fallback;
}

const cwd = process.cwd();
const file = path.resolve(cwd, argValue('--file', process.argv.find((a) => !a.startsWith('--') && a.endsWith('.yaml')) || 'manifest.yaml'));
const explicitSchema = argValue('--schema', null);
const strictWarnings = process.argv.includes('--strict-warnings');

function findSchema() {
  if (explicitSchema) return path.resolve(cwd, explicitSchema);
  const candidates = [
    'vendor/platform-contracts/manifest.schema.json',
    'contracts/platform/manifest.schema.json',
  ];
  for (const candidate of candidates) {
    const full = path.join(cwd, candidate);
    if (fs.existsSync(full)) return full;
  }
  return null;
}

if (!fs.existsSync(file)) {
  console.error(`[ERROR] manifest 不存在：${file}`);
  process.exit(1);
}

const schemaFile = findSchema();
if (!schemaFile || !fs.existsSync(schemaFile)) {
  console.error('[ERROR] 找不到 manifest schema。用 --schema 指定，或在插件根目录运行。');
  process.exit(1);
}

let manifest;
try {
  manifest = yaml.load(fs.readFileSync(file, 'utf8'));
} catch (e) {
  console.error(`[ERROR] manifest 不是合法 YAML/JSON：${e.message}`);
  process.exit(1);
}

const schema = JSON.parse(fs.readFileSync(schemaFile, 'utf8'));
const ajv = new Ajv2020({ allErrors: true, strict: false });
const validate = ajv.compile(schema);
const valid = validate(manifest);

const warnings = [];
if (valid) {
  const manifestDir = path.dirname(file);
  const apisSpec = manifest?.contracts?.apis?.spec;
  if (apisSpec) {
    const specPath = path.resolve(manifestDir, apisSpec);
    if (!fs.existsSync(specPath)) {
      console.error(`[ERROR] contracts.apis.spec 指向的文件不存在：${apisSpec}`);
      process.exitCode = 1;
    }
  }
  if (manifest?.type === 'app' && !manifest?.ui?.routes?.length) {
    warnings.push('type=app 但没有 ui.routes；若确实无页面应改为 type=tool');
  }
  for (const service of manifest?.services || []) {
    const serviceDir = path.join(manifestDir, 'services', service.name);
    if (!fs.existsSync(serviceDir)) {
      warnings.push(`服务目录不存在：services/${service.name}（runtime=${service.runtime}）`);
    }
  }
}

if (!valid) {
  console.error(`[ERROR] Manifest 校验失败：${path.relative(cwd, file)}`);
  for (const err of validate.errors || []) {
    console.error(`  - ${err.instancePath || '/'} ${err.message}${err.params ? ` ${JSON.stringify(err.params)}` : ''}`);
  }
  process.exit(1);
}

const permissions = manifest.permissions || [];
console.log(`[OK] Manifest 通过：${path.relative(cwd, file)}`);
console.log(`     id=${manifest.id} type=${manifest.type} version=${manifest.version}`);
console.log(`     services=${manifest.services.length} permissions=${permissions.join(', ')}`);
for (const warning of warnings) {
  console.log(`[WARN] ${warning}`);
}
if (strictWarnings && warnings.length) process.exit(1);
