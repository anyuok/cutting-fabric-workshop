# project-delivery（harness 无关）

这个目录可以在 Claude Code、Codex、WorkBuddy 或纯终端里使用。

## 最快用法

```bash
node agent/skills/project-delivery/bootstrap.mjs ./my-project \
  --name "我的项目" \
  --level L2 \
  --owner "张三"
```

想先看会创建什么：

```bash
node agent/skills/project-delivery/bootstrap.mjs ./my-project \
  --name "我的项目" --dry-run
```

## 生成方案书

```bash
cp agent/skills/project-delivery/templates/answers.example.json ./answers.json
# 编辑 answers.json
node agent/skills/project-delivery/bootstrap.mjs ./my-project \
  --name "我的项目" --answers ./answers.json
```

生成文件：`my-project/docs/00-项目级/方案书.md`。

## 目录与文件

- `bootstrap.mjs`：初始化脚本（只依赖 Node，无第三方包）；
- `templates/`：章程、方案书、ADR、目录说明、答案示例；
- `SKILL.MD`：Claude Code 的技能说明（其他 harness 可忽略 frontmatter，直接读正文）。

## 注意

- 默认不覆盖已有文件；需要覆盖加 `--force`。
- 默认执行 `git init`；不需要加 `--no-git`。
- 生成的是骨架，不是填好的项目；`【待填】` 必须补齐或进待决策项。
