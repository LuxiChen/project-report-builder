# 给本地 Agent 的安装与更新指引

适用于用户要求安装或更新 **LuxiChen/project-report-builder** 时。用户级安装，一次只处理当前 Agent。仓库提供生成汇报的 Python 程序和 SKILL.md，不需要额外的 AI 服务密钥。

## 1. 确认运行位置

在实际执行技能的机器上操作。需要文件写入、命令执行权限和私有仓库读取权限。仅支持对本机技能目录持久化的客户端。仅能读网页的聊天助手无法完成本机安装。

| 当前客户端 | `--agent` | 默认用户目录 |
| --- | --- | --- |
| Codex | `codex` | 新装用 `~/.agents/skills`，已有 `~/.codex/skills/project-report-builder` 或设置 CODEX_HOME 时沿用 Codex 目录 |
| Claude Code | `claude-code` | `~/.claude/skills`，支持 CLAUDE_CONFIG_DIR |
| Cursor | `cursor` | `~/.cursor/skills` |
| Gemini CLI | `gemini-cli` | `~/.gemini/skills` |
| OpenClaw | `openclaw` | `~/.openclaw/skills`，支持 OPENCLAW_STATE_DIR |

安装目录名均为 `project-report-builder`。对于能发现共享目录的 Cursor、Gemini CLI 和默认状态的 OpenClaw，已有同名共享安装时优先复用，避免重复注册。共享目录可能被本机其他 Agent 同时读取。自定义目录请用绝对路径。

## 2. 获取代码

- 检查本机 Git、Python 3.11+ 和 Node.js 20+。缺少基础工具时先通过当前系统允许的软件包管理方式补齐。安装器只自动补齐 Python 包。Windows 可选 `python` 或 `py -3`，macOS/Linux 通常为 `python3`。下文用 `python` 代表已确认版本的解释器。
- 用户需先接受 GitHub 私有仓库邀请，在执行环境中登录能读取该仓库的 Git 账号。仓库连接器和本机 Git 可能使用不同的账号。权限失败时提示用户完成 Git 登录或接受邀请，不索要令牌，不把令牌写入 URL。
- 首次安装请在新建的临时目录内执行以下命令。使用普通 HTTPS Git，不把项目目录或下载目录当作最终安装位置。若已取得最新仓库副本，可直接进入副本目录。

~~~sh
git clone --branch main --single-branch https://github.com/LuxiChen/project-report-builder.git source
cd source
~~~

## 3. 运行

若已知当前客户端，主动将下方 AGENT 换成表格中的实际值，无需再问用户。只有用户明确要求其他目标时才切换客户端。若无法获知，省略 `--agent AGENT` 尝试自动识别。无唯一结果时再让用户选择。

~~~sh
python -B manage.py detect --agent AGENT
python -B manage.py install --agent AGENT
~~~

`detect` 只读输出 JSON。安装器打印版本、目标目录和解释器路径。安装入口可重复运行。请求仅更新时，在已安装目录或最新临时副本执行以下命令，未安装会停止。

~~~sh
python -B manage.py update --agent AGENT
~~~

- 如果旧版还没有 update 命令，使用上面的最新临时副本执行。已安装目录只做安全快进。遇到未提交文件、来源不符、分支分叉、重复安装或测试失败时保留本地内容，报告具体原因。不要执行强制重置、自动暂存、删除原目录或推送。
- 新安装和版本变更都会先在临时目录运行单元测试、五页示例构建和脚本校验。无需再开浏览器或创建用户项目。若要单独验证，可在已安装目录运行 `python -B manage.py check`。
- 当前解释器满足要求时直接复用。否则在目标 skills 的同级目录 `skill-envs/project-report-builder` 建立独立 Python 环境。运行汇报脚本时使用安装器输出的解释器。
- 安装结束后检查输出目录内的 SKILL.md 及 Git 提交号。若客户端能列出已加载技能，请核对名称。否则提示用户新开会话后试用。明确区分文件安装成功与客户端已加载。沙箱、远程执行环境或技能白名单可能需要额外配置。
- 仅清理本次创建的临时副本。不要删除安装目标、用户材料或其他工作目录。
