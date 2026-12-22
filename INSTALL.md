# 安装与更新 · Agent instructions

用户要求安装或更新 LuxiChen/project-report-builder 时，按下列步骤执行。无需登录 GitHub 或索取令牌。只处理当前用户选定的客户端，不修改其他客户端，不推送。

## 1. 确认客户端

已知自己是什么客户端时，直接传入下表参数。**豆包本地工作任务和独立豆包工作用 doubao，WorkBuddy 用 workbuddy，CodeBuddy Code 用 codebuddy**。不确定时先取得下面的启动器，再运行 `run.cmd manage.py detect` 或 `sh run.sh manage.py detect`，按当前安装位置、会话标记和配置目录判断。多个候选时请用户选定。并非每款客户端都会提供会话标记。

| 客户端 | --agent 参数 | 用户目录 |
| --- | --- | --- |
| [豆包工作](https://docs.volcengine.com/docs/agent-toolkit/force-skill-installation-guide?lang=zh) / 豆包电脑版工作任务 | doubao | 当前本地任务的 `workspace/.user_skills`，见下节 |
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

### 豆包电脑版和独立豆包工作

在「本地电脑」环境开始工作任务，按第 2 节下载，命令中的 AGENT 换成 `doubao`。例如在已解压的技能目录中运行 `.\install.cmd --agent doubao --method zip` 或 `sh install.sh --agent doubao --method zip`。有同次下载的 ZIP 时可按第 2 节复用。需要客户端允许本地命令、网络和持久化存储。网页版、手机聊天和云电脑不在本地安装范围内。

- 根据[火山引擎的宿主安装说明](https://docs.volcengine.com/docs/agent-toolkit/agent-auto-install-guide?lang=zh)区分两种客户端。Windows 检查 `%LOCALAPPDATA%/<应用>/User Data` 和 `%APPDATA%/<应用>`，macOS 检查 `~/Library/Application Support/<应用>`。应用名为 `Doubao` 时只查找 `<配置>/.doubao/agent_mode/workspace/.user_skills`，应用名为 `DoubaoWork` 时只查找 `<配置>/.doubaowork/agent_mode/workspace/.user_skills`。
- 需要核对时运行 `.\run.cmd manage.py detect --agent doubao`（macOS 用 `sh run.sh`）。只匹配一个时使用它。多配置时按当前任务选择一个，或给安装命令加 `--doubao-dir "<已确认的 .user_skills 绝对路径>"`。未找到先启动一次本地工作任务再检测。仅当客户端已确认读取 `~/Doubao/skills` 时才显式指定此旧目录。避免创建猜测路径、写入内置 `.skills` 或同时写多个配置。
- 安装后在豆包新建本地工作任务，确认可加载 `project-report-builder`，用自带示例大纲验证。安装器通过只代表本地文件和脚本通过检查。自动更新由当前安装目录执行，依赖和备份置于 `~/.project-report-builder/doubao/<目录标识>/`，不会写入任务的用户技能列表。

## 2. 下载并安装

**不要求用户提前安装 Python、Node.js、Git 或登录 GitHub。** 不要用尚未安装的 Python 下载本仓库。请在客户端能持久使用的本地机器执行。需要联网、用户目录写权限、执行本地命令和下载程序的权限。遵守系统策略，遇到拦截时说明哪一步需要放行，不修改系统安全策略。

优先用系统自带的下载和解压能力，将 [main.zip](https://codeload.github.com/LuxiChen/project-report-builder/zip/refs/heads/main) 解压到新的临时目录，进入 project-report-builder-main。如果已有最新仓库副本但没有同次下载的原始 ZIP，使用该副本启动，省略 --archive 及其路径。已有安装直接按第 3 节更新。下面命令中的 AGENT 必须替换为表格中的客户端参数。无需把脚本内容复制到聊天中，也无需下载项目资料。

### Windows 10/11（PowerShell）

~~~powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $folder | Out-Null
$zip = Join-Path $folder 'skill.zip'
Invoke-WebRequest -UseBasicParsing -Uri 'https://codeload.github.com/LuxiChen/project-report-builder/zip/refs/heads/main' -OutFile $zip
Expand-Archive -LiteralPath $zip -DestinationPath $folder
Set-Location -LiteralPath (Join-Path $folder 'project-report-builder-main')
.\install.cmd --agent AGENT --method zip --archive "$zip"
~~~

### macOS / Linux（终端）

~~~sh
folder=$(mktemp -d) || exit 1
cd "$folder" || exit 1
curl -fsSL --proto '=https' --proto-redir '=https' https://codeload.github.com/LuxiChen/project-report-builder/zip/refs/heads/main -o skill.zip &&
unzip -q skill.zip &&
cd project-report-builder-main &&
sh install.sh --agent AGENT --method zip --archive ../skill.zip
~~~

首次安装只复用本次从 GitHub 下载且与解压目录一致的原包。已有安装请在对应安装目录运行下方 update 命令，沿用 Git 或 ZIP 渠道，不传 --archive。

## 3. 后续使用

从技能安装目录运行。下文以 WorkBuddy 举例。启动器负责为当前进程找到 Python、Node.js、依赖包，不能假设系统 PATH 已改变。

| 任务 | Windows PowerShell | macOS / Linux |
| --- | --- | --- |
| 自检 | `.\run.cmd manage.py check` | `sh run.sh manage.py check` |
| 更新 | `.\run.cmd manage.py update --agent workbuddy` | `sh run.sh manage.py update --agent workbuddy` |
| 当天首次使用前 | `.\run.cmd manage.py auto-update` | `sh run.sh manage.py auto-update` |
| 执行技能脚本 | `.\run.cmd scripts/report_pipeline.py --help` | `sh run.sh scripts/report_pipeline.py --help` |

首次安装或升级后核对实际位置、SKILL.md 和内置自检结果。安装器已在临时目录执行测试，无需重复。更新检查发现版本未变时直接返回。遇到非受管目录、修改过的文件或分叉的 Git 仓库时保留原文件并说明原因。首次启用需重开会话的客户端请提示用户。能列出可用技能时再核对加载结果，不要把文件安装等同于客户端已加载。

## 4. 运行环境与排错

- 支持现代 Windows、macOS 和 glibc Linux 的 x64 / ARM64 目录和下载规则。依赖系统自带的 PowerShell 和 tar，或 POSIX shell、tar、curl 或 wget、sha256sum 或 shasum。精简镜像、企业策略和不支持本地脚本的云端客户端可能无法使用。部分平台可能没有可用的 Python 依赖包。
- 检测本机 Python 3.11–3.14（含 venv 和 ensurepip）和 Node.js 20+。缺少时按 runtimes.lock 中的 SHA-256 校验 [Astral 便携 Python](https://docs.astral.sh/python-build-standalone/) 和 [官方 Node.js](https://nodejs.org/dist/) 后装到用户目录 `~/.project-report-builder/runtime`。Node 仅包含运行所需的可执行文件和许可。Python 依赖按需通过 pip 安装到目标 skills 同级的 skill-envs/project-report-builder。不会写系统 PATH 或请求管理员权限。
- 需要能访问 GitHub、GitHub Releases、nodejs.org 和 Python 包索引。网络或校验失败时请报告下载来源和错误，不要跳过校验。除豆包任务配置外，ZIP 更新备份位于 skills 同级 skill-backups/project-report-builder。使用时最多每 24 小时检查一次，环境变量 REPORT_SKILL_NO_AUTO_UPDATE=1 可禁用。无后台服务。
- English: Use the native launcher for your platform. Substitute your client identifier for AGENT. No preinstalled Python, Node.js, Git or GitHub account is needed on supported systems. Verify the test output and reopen the client.
