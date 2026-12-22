# 建筑方案汇报生成器 · Project Report Builder

从一份《汇报大纲.md》和项目素材生成可编辑的网页汇报，支持分析图动效、方案比选、原生表格和改稿后的大纲同步。自带「庭院工坊」虚构案例。

**收到安装请求的 Agent 请先阅读 [INSTALL.md](INSTALL.md)。** 仓库支持免 Git、免登录安装。

## 复制给你的 Agent

> 请按 https://github.com/LuxiChen/project-report-builder 仓库的 INSTALL.md 为你当前的客户端安装或更新这个 Skill，没有 Git 就用 ZIP，完成后运行示例自检。

WorkBuddy、TRAE 国内版、Qwen Code、Kimi Code、CodeBuddy Code、Qoder、Codex、Claude Code、Cursor、Gemini CLI、OpenClaw 都有对应目录规则。当前客户端不提供本地命令执行、技能加载或持久目录时，请改在支持这些能力的电脑端安装。

## 不用 Git 怎么装

1. [下载 ZIP](https://github.com/LuxiChen/project-report-builder/archive/refs/heads/main.zip)，解压到下载目录。无需 GitHub 账号。
2. Windows 双击 **install.cmd**，macOS 或 Linux 在解压目录运行 `sh install.sh`。没有 Git 会自动选择 ZIP。安装器联网取得最新版，在临时目录完成测试。
3. 按提示选择目标客户端。新开会话后发送「使用 project-report-builder 的庭院工坊大纲生成一份示例汇报」。

需要 Python 3.11+、Node.js 20+ 和可访问 GitHub 的网络。安装器优先使用已满足要求的 Python 环境，缺少库时会尝试在独立环境补齐。下载 ZIP 不是完整离线安装包。

以 WorkBuddy 为例，在解压目录运行以下命令可直接指定客户端。

~~~sh
python -B manage.py install --agent workbuddy --method zip
~~~

## 自动更新

按 SKILL.md 工作时，Agent 在会话首次使用前调用 `auto-update`，受管安装最多每天检查一次 main。没有常驻服务，不在后台定时运行。只有客户端执行这条指令才会检查。设置环境变量 `REPORT_SKILL_NO_AUTO_UPDATE=1` 可关闭自动检查。手动更新在安装目录运行 `python -B manage.py update`。

更新会执行来自本仓库的新版本自检。仅在信任此仓库时安装并启用自动更新。ZIP 更新会核对本地文件并保留上版备份，Git 更新仅支持快进。如本地有改动，先自行核对。更新不需要上传你的项目资料。

## 使用与维护

- [安装目录与排错](INSTALL.md) · [空白大纲](assets/汇报大纲-template.md) · [示例大纲](assets/汇报大纲-example.md) · [图件示意](assets/reference-site/images/walk.svg)
- [分析图分层及动效](references/diagram-motion.md) · [改稿与大纲同步](references/revision-workflow.md) · [更新记录](CHANGELOG.md)

在技能目录执行 `python -B manage.py check` 可以离线验证已安装的依赖和示例。实际工程、模型、输出、标志与个人配置都要放在仓库外。

维护者使用独立 Git 工作区。检查 `git status` 和 `git diff`，人工核实所有待发布资料，再运行 `python -B manage.py sync -m "修改说明"` 或双击 **sync.cmd**。该操作会公开推送允许范围内的全部更改。自动检查不能替代发布前的人工审核。

## English quick start

Generate editable architectural presentations from a Markdown outline and supplied artwork. Ask your local agent to follow [INSTALL.md](INSTALL.md) for its own client. No GitHub login is needed. Download and extract the ZIP, then run `python -B manage.py install --agent cursor --method zip` with the appropriate client name. Requires Python 3.11+, Node.js 20+ and network access. Test with `python -B manage.py check`. Managed installations check for updates on use when the agent follows SKILL.md. Set `REPORT_SKILL_NO_AUTO_UPDATE=1` to opt out.

维护者 [LuxiChen](https://github.com/LuxiChen) · [第三方组件及使用说明](NOTICE.md)
