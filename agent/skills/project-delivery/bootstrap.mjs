#!/usr/bin/env node
/**
 * project-delivery bootstrap
 *
 * 用法：
 *   node bootstrap.mjs <目标目录> [--name 名称] [--level L1|L2|L3] [--stack 技术栈]
 *                       [--owner 负责人] [--answers answers.json] [--date YYYY-MM-DD]
 *                       [--dry-run] [--force] [--no-git]
 *
 * 只依赖 Node，无第三方包；Claude Code / Codex / WorkBuddy / 终端均可执行。
 */
import fs from 'node:fs'
import path from 'node:path'
import { execSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const TPL = path.join(HERE, 'templates')

const valueFlags = new Set(['--name', '--level', '--stack', '--owner', '--answers', '--date'])
const opts = {
  name: '',
  level: 'L2',
  stack: '',
  owner: '',
  answers: '',
  date: today(),
  dryRun: false,
  force: false,
  noGit: false,
}

const positional = []
for (let i = 0; i < process.argv.length - 2; i++) {
  const a = process.argv[i + 2]
  if (a === '--dry-run') opts.dryRun = true
  else if (a === '--force') opts.force = true
  else if (a === '--no-git') opts.noGit = true
  else if (a === '--help' || a === '-h') {
    printHelp()
    process.exit(0)
  } else if (valueFlags.has(a)) {
    const v = process.argv[++i + 2]
    if (v === undefined) fail(`参数 ${a} 缺少值`)
    opts[a.slice(2)] = v
  } else if (a.startsWith('--')) {
    fail(`未知参数 ${a}（--help 查看用法）`)
  } else {
    positional.push(a)
  }
}

const target = path.resolve(positional[0] || process.cwd())
opts.name = opts.name || path.basename(target)

if (!['L1', 'L2', 'L3'].includes(opts.level)) fail('--level 只能是 L1 / L2 / L3')
if (fs.existsSync(target) && !fs.statSync(target).isDirectory()) fail(`目标不是目录：${target}`)

let answers = {}
if (opts.answers) {
  let p = path.resolve(process.cwd(), opts.answers)
  if (!fs.existsSync(p)) p = path.resolve(HERE, opts.answers)
  if (!fs.existsSync(p)) fail(`答案文件不存在：${opts.answers}`)
  try {
    answers = JSON.parse(fs.readFileSync(p, 'utf8'))
  } catch (e) {
    fail(`答案文件不是合法 JSON：${opts.answers} — ${e.message}`)
  }
}

const asList = (v, fallback = '【待填】') => {
  if (v === undefined || v === null || v === '') return fallback
  if (Array.isArray(v)) {
    return v.map((x) => `- ${typeof x === 'object' ? JSON.stringify(x) : x}`).join('\n')
  }
  return String(v)
}

const vars = {
  projectName: opts.name,
  date: opts.date,
  owner: opts.owner || '【待填】',
  level: opts.level,
  stack: opts.stack || '【待填】',
  oneLine: asList(answers.oneLine, '【待填：一句话说明项目为谁解决什么问题】'),
  problem: asList(answers.problem),
  goals: asList(answers.goals),
  inScope: asList(answers.inScope),
  outScope: asList(answers.outScope),
  stakeholders: asList(answers.stakeholders),
  options: asList(answers.options),
  recommendation: asList(answers.recommendation),
  risks: asList(answers.risks),
  acceptance: asList(answers.acceptance),
  openQuestions: asList(answers.openQuestions),
}

const readTpl = (rel) => fs.readFileSync(path.join(TPL, rel), 'utf8')
const render = (text) => text.replace(/\{\{(\w+)\}\}/g, (_, k) => vars[k] ?? `【待填:${k}】`)

const plan = []
const addDir = (rel) => plan.push({ kind: 'dir', rel })
const addFile = (rel, content) => plan.push({ kind: 'file', rel, content })

// 目录与目录说明
const dirs = JSON.parse(readTpl('dirs.json'))
for (const [rel, desc] of Object.entries(dirs)) {
  if (opts.level === 'L1' && (rel === 'contracts' || rel === 'generated')) continue
  addDir(rel)
  addFile(
    `${rel}/README.md`,
    `# ${path.basename(rel)}\n\n${desc}\n\n> 本文件说明目录用途；不要放与目录无关的内容。\n`
  )
}

// 根文件
addFile('README.md', render(readTpl('README.md.tpl')))
addFile('AGENTS.md', render(readTpl('AGENTS.md.tpl')))
addFile('.gitignore', readTpl('.gitignore'))

// 项目级文档
addFile('docs/00-项目级/项目章程.md', render(readTpl('docs/00-项目级/项目章程.tpl.md')))
addFile('docs/00-项目级/方案书.md', render(readTpl('docs/00-项目级/方案书.tpl.md')))
addFile(
  'docs/02-设计/decisions/ADR-template.md',
  readTpl('docs/02-设计/decisions/ADR-template.md')
)
addFile(
  'docs/00-项目级/追溯矩阵.csv',
  'id,type,title,parent,owner,status,evidence\n'
)

// 执行
console.log(`项目：${opts.name}（${opts.level}）`)
console.log(`目标：${target}`)
if (opts.dryRun) console.log('模式：dry-run（不写文件）')
console.log('')

if (!opts.dryRun) fs.mkdirSync(target, { recursive: true })

let written = 0
let skipped = 0
for (const item of plan) {
  const dest = path.join(target, item.rel)
  if (item.kind === 'dir') {
    if (!opts.dryRun) fs.mkdirSync(dest, { recursive: true })
    continue
  }
  if (fs.existsSync(dest) && !opts.force) {
    console.log(`跳过（已存在） ${item.rel}`)
    skipped++
    continue
  }
  if (opts.dryRun) {
    console.log(`[dry] ${item.rel}`)
    written++
    continue
  }
  fs.mkdirSync(path.dirname(dest), { recursive: true })
  fs.writeFileSync(dest, item.content.endsWith('\n') ? item.content : item.content + '\n', 'utf8')
  console.log(`写入 ${item.rel}`)
  written++
}

if (!opts.dryRun && !opts.noGit && !fs.existsSync(path.join(target, '.git'))) {
  try {
    execSync('git init', { cwd: target, stdio: 'ignore' })
    console.log('已初始化 git 仓库')
  } catch {
    console.log('git init 跳过（未安装 git 或目标不可写）')
  }
}

console.log(`\n完成：写入 ${written}，跳过 ${skipped}。`)
console.log('\n下一步：')
console.log('  1. 编辑 docs/00-项目级/项目章程.md')
console.log('  2. 编辑 docs/00-项目级/方案书.md（补齐【待填】，或转入第 12 章待决策项）')
console.log('  3. 方案评审后进入 docs/01-需求/')
console.log('  4. 项目级技能放 agent/skills/，各 harness 目录由同步脚本生成')

function today() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function fail(msg) {
  console.error(`[ERROR] ${msg}`)
  process.exit(1)
}

function printHelp() {
  console.log(`用法：
  node bootstrap.mjs <目标目录> [选项]

选项：
  --name <名称>       项目名（默认：目标目录名）
  --level L1|L2|L3    裁剪级别（默认 L2）
  --stack <技术栈>    写入章程与方案书
  --owner <负责人>    写入章程与 README
  --answers <文件>    方案书答案 JSON（见 templates/answers.example.json）
  --date YYYY-MM-DD   文档日期（默认今天）
  --dry-run           只打印计划
  --force             覆盖已存在文件
  --no-git            不执行 git init
  --help              显示帮助

示例：
  node bootstrap.mjs ./my-project --name "我的项目" --level L2 --owner "张三"
  node bootstrap.mjs ./my-project --name "我的项目" --answers ./answers.json
`)
}
