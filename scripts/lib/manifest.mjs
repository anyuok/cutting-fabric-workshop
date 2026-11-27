const ID_RE = /^com\.jomall\.[a-z0-9-]+$/;
const SHORT_RE = /^[a-z][a-z0-9-]{1,31}$/;
const DECISIONS = new Set(['yes', 'no', 'unknown']);

export function validateOptions(opts) {
  const errors = [];
  if (!opts.id || !ID_RE.test(opts.id)) {
    errors.push('--id 必须匹配 com.jomall.<小写短名>，例如 com.jomall.demo');
  }
  if (!opts.short || !SHORT_RE.test(opts.short)) {
    errors.push('--short 必须匹配 ^[a-z][a-z0-9-]{1,31}$');
  }
  if (opts.id && opts.short && opts.id !== `com.jomall.${opts.short}`) {
    errors.push(`--id 必须是 com.jomall.${opts.short}（当前 ${opts.id}）`);
  }
  if (!DECISIONS.has(opts.page)) errors.push('--page 只能是 yes、no 或 unknown');
  if (!DECISIONS.has(opts.api)) errors.push('--api 只能是 yes、no 或 unknown');
  if (!opts.name || !opts.name.trim()) errors.push('--name 必填');
  if (!opts.version || !/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?$/.test(opts.version)) {
    errors.push('--version 必须是 SemVer，例如 0.1.0');
  }
  return errors;
}

export function resolveProfile(opts) {
  const uncertain = opts.page === 'unknown' || opts.api === 'unknown';
  const hasPage = opts.page === 'yes';
  const hasApi = opts.api === 'yes';
  const docsOnly = uncertain || (!hasPage && !hasApi);
  return {
    uncertain,
    hasPage,
    hasApi,
    docsOnly,
    type: docsOnly ? null : (hasPage ? 'app' : 'tool'),
  };
}

function q(value) {
  return JSON.stringify(String(value));
}

export function buildManifest(opts) {
  const profile = resolveProfile(opts);
  if (profile.docsOnly) throw new Error('需求尚未确认时不生成 manifest');

  const { short, name, version, owner } = opts;
  const capabilityDomain = short.replace(/-/g, '');
  const lines = [];

  lines.push('# 契约唯一声明位。字段以 contracts/platform/manifest.schema.json 为准。');
  lines.push('# 本文件只描述平台接缝，不约束后端语言、前端框架或依赖管理器。');
  lines.push('manifestVersion: "1.0"');
  lines.push(`id: ${q(opts.id)}`);
  lines.push(`name: ${q(name)}`);
  lines.push(`version: ${q(version)}`);
  lines.push(`type: ${q(profile.type)}`);
  lines.push(`owner: ${q(owner)}`);
  lines.push('services:');
  if (profile.hasApi) lines.push(`  - { name: "api", runtime: "service", entry: "/api/v1/${short}" }`);
  if (profile.hasPage) lines.push(`  - { name: "web", runtime: "frontend", entry: "/${short}" }`);
  lines.push('compatibility:');
  lines.push('  platform: ">=1.0.0"');
  lines.push('  erp: ">=2026.10"');
  lines.push('capabilities:');
  lines.push(`  - { code: "${capabilityDomain}.item", name: ${q(name + '能力')}, kind: "normal" }`);
  lines.push('permissions:');
  lines.push(`  - "${short}:read"`);
  if (profile.hasApi) lines.push(`  - "${short}:write"`);
  lines.push('# 如需调用 EAG，取消注释并精确声明 method（禁通配）：');
  lines.push('# externalCalls:');
  lines.push('#   - { method: "erp.order.get", reason: "读取订单" }');
  if (profile.hasApi) {
    lines.push('contracts:');
    lines.push('  apis:');
    lines.push('    spec: "contracts/openapi.yaml"');
    lines.push('  # 有 ERP 回写时启用；字段级契约只增不改：');
    lines.push('  # writeback:');
    lines.push('  #   - name: "demo.status"');
    lines.push('  #     version: "1.0.0"');
    lines.push('  #     target: "erp.demo.status"');
    lines.push('  #     semanticOwner: "erp"');
    lines.push('  #     idempotency: "{bizNo}+{seq}"');
    lines.push('  #     fields:');
    lines.push('  #       - { name: "bizNo", type: "string", required: true, owner: "erp" }');
  }
  if (profile.hasPage) {
    lines.push('ui:');
    lines.push('  routes:');
    lines.push(`    - { path: "/${short}", component: "main" }`);
  }
  lines.push('# 默认不向 Agent 暴露操作；接口与风险评审完成后再显式开放。');
  lines.push('aiCapabilities:');
  lines.push('  exposed: false');
  lines.push('# 需要插件私有表时启用（表由平台统一建，插件不得自行跑 DDL）：');
  lines.push('# pluginData:');
  lines.push(`#   - table: "pd_${short.replace(/-/g, '_')}_example"`);
  lines.push('#     fields:');
  lines.push('#       name: { type: "string", length: 128, nullable: false }');
  lines.push('');
  return lines.join('\n');
}
