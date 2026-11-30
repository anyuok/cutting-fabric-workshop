你在仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2` 工作。用中文写结论。技术标识保留英文。先读 `AGENTS.md`、`PLUGIN_AI.md`、`agent/rules/`、`agent/skills/plugin-requirement-research/SKILL.md`。

本次只做文档、规范增补，以及已经有设计说明的进度总控图。不要提交 git，不要 `git add`，不要改默认分支策略。不要把任何任务标成「完成」。不要采纳模型，不要把候选写成新的已接受 ADR。不要把参考仓库的业务代码、模型权重、训练数据、上传图片抄进本仓库。不要修改下面两个参考目录中的任何文件：

- `e:\anyu_work\new_pattern-workshop\pattern-workshop`
- `e:\Nine_Cats\tailoring-clothes-plugin`

## 路径事实，禁止改口

用户口头说旧 demo 在 `e:\anyu_work\new_pattern-workshop\pattern-workshop`，且后端在 `src/plugin-service`、前端在 `plugin-web`。实际核对结果：

- `pattern-workshop` 是 Python 本地裁片工坊。钢笔、PSD、语义选区在 `app/`（如 `pen.js`、`psd_import.py`、`semantic_selection.py`、`curve_fit.py`）。这里没有 `src/plugin-service`，也没有 `plugin-web`。
- `e:\Nine_Cats\tailoring-clothes-plugin` 才有 `src/plugin-service`（Java/Maven）和 `src/plugin-web`（Vite）。

迁移评估必须分开写这两棵树，并写明用户路径描述与磁盘事实不一致。

附带图片是建模师要得到的裁片排料结果：透明底上的分片、缝份虚线、布纹线和刀口。把它当作目标形态，不要当成已经标注好的训练数据。

## 1. 规范

对照 `AGENTS.md` 与 `AGENTS2.md`。把能并入且不冲突的习惯写进 `AGENTS.md` 新小节「协作习惯」。

禁止原样写入这些冲突项：

- 「不修改原文件，生成文件带版本」：本仓库必须修改契约、文档和已批准的脚本。
- 「文件一律归档到 `./output`」：事实源仍按 `AGENTS.md` 的表。
- 「小改动直接执行」不得覆盖先契约后实现、对抗性评审和平台变更停手规则。

另外检查 `AGENTS.md` 还缺什么项目级约束，只补充已经能从仓库规则推出的缺口，例如：参考仓库只读、模型未评审不得采纳、零偏差必须先有可测量公差才能当验收、外部 demo 不能反向改平台契约。把取舍写成 `docs/00-项目级/AGENTS规范增补说明-2026-11-30.md`。

## 2. 模型候选，只调研

用户目标：服装建模师上传 PSD，或上传效果图；系统按部位用钢笔工具描出裁片；线条流畅、该直则直；部位之间不能留白；不能有不可解释的偏差。

写 `docs/02-设计/开源钢笔描边模型候选-2026-11-30.md`。必须对照 `docs/02-设计/decisions/ADR-0001-模型主线与候选器.md`，状态保持「未采纳，待独立对抗性评审」。每个候选写：仓库、许可证、输入是否覆盖 PSD 分层和效果图、输出是光栅掩码还是贝塞尔/钢笔路径、能否约束相邻片共边、是否适合本地部署。找不到能直接输出共边钢笔路径的模型时，明确写「没有现成模型同时满足」，并拆成掩码、矢量化、共边约束三段，不要把掩码模型说成钢笔模型。不要发明毫米公差。

## 3. 迁移评估，不搬代码

写 `docs/02-设计/参考实现迁移评估-2026-11-30.md`。只列功能、入口文件、可复用点、与 V2 契约冲突点、建议阶段。V2 技术栈未定，禁止在 `services/` 落业务实现。

## 4. 需求与总览

按用户本次描述更新：

- `docs/00-项目级/项目总览-v0.1.md`
- `docs/01-需求/PRD-v0.1.md`
- `docs/01-需求/requirements.json`

角色按用户原文写成建模师；原 PRD 的「打版人员」保留为待确认差异，不要悄悄删掉。把「上传 PSD / 效果图、钢笔描边、流畅笔直、部位之间不留白、结果需人工确认」写成可测试方向。绝对化的「不能有偏差」不要写成已通过的验收，改成开放问题：公差由谁定义、用什么度量。平台字段、权限、EAG 仍不新增。Q1 不再保留「【待填】」占位；拆成已经由本次口述回答的结论，和仍然 open 的具体问题。任务板待确认区同步。相关任务最多标「待验证」，证据写本次改了哪些文档。

## 5. 进度页

已有规格 `docs/superpowers/specs/2026-11-27-project-progress-dashboard-design.md` 和计划 `docs/superpowers/plans/2026-11-27-project-progress-dashboard.md`。只实现其中 Task 1 和 Task 2：解析器、路线图、生成脚本、测试、`docs/07-计划/项目进度总控图.html`、`package.json` 脚本。页面只读，数据只来自任务板。不要做 Task 3 的自评通过，不要写 PASS 报告。不要 commit。跑 `node --test` 覆盖新增测试；失败就修到过。

## 收尾

最后在回复里按 1 到 5 列出：改了哪些文件、哪些规范没并入、模型结论一句话、两条参考树各自能搬什么、测试命令和退出结果。不确定就写 `TODO:Qn:待确认` 并登记任务板，不要猜。
