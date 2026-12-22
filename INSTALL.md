# 安装与更新 · Agent instructions

用户要求安装或更新 LuxiChen/project-report-builder 时，按下列步骤执行。无需登录 GitHub 或索取令牌。只处理当前用户选定的客户端，不修改其他客户端，不推送。

## 1. 确认客户端

已知自己是什么客户端时，直接传入下表参数。**WorkBuddy 用 workbuddy，CodeBuddy Code 用 codebuddy**。不确定时先运行 `python -B manage.py detect`，按当前安装位置、会话标记和配置目录判断。多个候选时请用户选定。并非每款客户端都会提供会话标记。

| 客户端 | --agent 参数 | 用户目录 |
| --- | --- | --- |
| [WorkBuddy](https://wb.tencentbuddy.com/docs/workbuddy/From-Beginner-to-Expert-Guide/FAQ) | workbuddy | ~/.workbuddy/skills |
| [TRAE 国内版](https://docs.trae.cn/work_skills) | trae-cn | ~/.trae-cn/skills |
| [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/) | qwen-code | ~/.qwen/skills |
| [Kimi Code CLI](https://www.kimi.com/code/docs/en/kimi-code-cli/customization/skills) | kimi-code | ~/.kimi-code/skills，可设 KIMI_CODE_HOME |
| [CodeBuddy Code](https://www.codebuddy.ai/docs/cli/skills) | codebuddy | ~/.codebuddy/skills |
| [Qoder](https://docs.qoder.com/qoder/skills) | qoder | ~/.qoder/skills |
| Codex | codex | ~/.agents/skills，已有 ~/.codex/skills 下的同名安装或设置 CODEX_HOME 时沿用原目录 |
| Claude Code | claude-code | ~/.claude/skills，可设 CLAUDE_CONFIG_DIR |
| Cursor | cursor | ~/.cursor/skills |
| Gemini CLI | gemini-cli | ~/.gemini/skills |
| OpenClaw | openclaw | ~/.openclaw/skills，可设 OPENCLAW_STATE_DIR |

安装的子目录名为 project-report-builder。部分客户端能共享 ~/.agents/skills 下的同名安装。已有共享版本时先核对 detect 输出，避免重复。配置目录必须为绝对路径。表中路径在 Windows 的 ~ 表示当前用户主目录。

## 2. 取得最新安装器

在运行技能的机器上检查 Python 3.11+、Node.js 20+。缺少基础工具时通过当前系统允许的方式安装。安装器自动处理 Python 依赖，不会安装系统软件。下文的 python 在 macOS/Linux 可换成 python3，在 Windows 可换成 py -3。

已有最新副本时进入副本。首次安装时在独立临时目录中任选一种方式，不要把下载文件解压进用户项目或最终技能目录。

- 无 Git 或 Git 网络不可用时，下载 [main.zip](https://github.com/LuxiChen/project-report-builder/archive/refs/heads/main.zip) 并用系统解压工具展开，进入 project-report-builder-main。也可以直接下载 https://codeload.github.com/LuxiChen/project-report-builder/zip/refs/heads/main 。
- 有 Git 时可运行 `git clone --branch main --single-branch https://github.com/LuxiChen/project-report-builder.git source`，进入 source。

## 3. 执行并核对

将 AGENT 换成实际客户端参数。在最新副本中执行下列命令。

~~~sh
python -B manage.py detect --agent AGENT
python -B manage.py install --agent AGENT
~~~

- 自动选择 Git 或 ZIP，若 Git 不可用或访问失败，可显式加 `--method zip`。现有 Git 安装不会被 ZIP 覆盖。ZIP 安装始终沿用 ZIP 更新。首次安装和变更版本都会下载代码并在临时目录运行测试以及五页示例构建。请仅从可信仓库安装。
- 仅更新时使用 `python -B manage.py update --agent AGENT`。旧安装器没有该命令时请从最新版临时副本执行。更新失败时保留用户的原始资料，不强制重置或删除旧目录。早期私有仓库用户若提示分叉，请保留原克隆备份后重新安装。
- ZIP 更新不能覆盖本地修改。上版备份位于 skills 的同级 skill-backups/project-report-builder 目录。不要编辑标记文件 .report-install.json。受管安装在 Agent 执行 `python -B manage.py auto-update` 时最多每 24 小时检查一次，环境变量 REPORT_SKILL_NO_AUTO_UPDATE=1 可禁用。网络不可用时继续使用已验证的版本。无常驻进程。
- 解释器优先使用输出的 Python 路径，独立环境在 skills 同级的 skill-envs/project-report-builder 下。Windows 用 Scripts/python.exe，macOS/Linux 用 bin/python。
- 核对实际安装路径、SKILL.md 和自检结果。需要重新验证时在安装目录运行 `python -B manage.py check`。客户端能列出技能时核对加载状态，否则提示用户重开会话。目录测试通过不等于在所有客户端均实机验证。不得声称无法核对的客户端已加载。

**English** — Select your client in the table. Extract the public ZIP in a temporary folder and run `python -B manage.py install --agent AGENT --method zip` from its root. Replace AGENT with the actual client. Use `update` to refresh an existing installation. Check the resolved location and restart the client. No Git or account is required for ZIP installs.
