# 建筑方案汇报生成器 · Project Report Builder

从一份《汇报大纲.md》和项目素材生成可编辑的网页汇报，支持分析图动效、方案比选、原生表格和改稿后的大纲同步。自带「庭院工坊」虚构案例。

**收到安装请求的 Agent 请先阅读 [INSTALL.md](INSTALL.md)。** 支持自动准备 Python 和 Node.js，无需 Git 或 GitHub 账号。

## 复制给你的 Agent

> 请按 https://github.com/LuxiChen/project-report-builder 的 INSTALL.md，使用系统启动器为当前客户端安装这个 Skill，自动准备运行环境并完成自检。

豆包电脑版工作任务、独立豆包工作、WorkBuddy、TRAE 国内版、Qwen Code、Kimi Code、CodeBuddy Code、Qoder、Codex、Claude Code、Cursor、Gemini CLI、OpenClaw 都有对应目录规则。当前客户端不提供本地命令执行、技能加载或持久目录时，请改在支持这些能力的电脑端安装。

**豆包用户**请先在电脑端开始「本地电脑」工作任务，再发送上面的安装请求。安装参数为 `--agent doubao`。多个账号只选当前任务的目录，安装后新建工作任务核对技能加载。详见[豆包安装说明](INSTALL.md#豆包电脑版和独立豆包工作)。

## 不用 Git 怎么装

1. [下载 ZIP](https://github.com/LuxiChen/project-report-builder/archive/refs/heads/main.zip)，解压到下载目录。无需 GitHub 账号。
2. Windows 双击 **install.cmd**，macOS 或 Linux 在解压目录运行 `sh install.sh`。没有 Git 会自动选择 ZIP。安装器联网取得最新版，在临时目录完成测试。由 Agent 按 [INSTALL.md](INSTALL.md) 首装时可复用刚下载的原包，避免再次下载。
3. 按提示选择目标客户端。新开会话后发送「使用 project-report-builder 的庭院工坊大纲生成一份示例汇报」。

支持 Windows 10/11、macOS 和主流 glibc Linux 的 x64 / ARM64。启动器复用合适的 Python 和 Node.js，缺少时联网下载并校验后放到用户目录，不改系统 PATH。需要可访问 GitHub、nodejs.org 和 Python 包索引的网络及本机命令执行权限。

以 WorkBuddy 为例，在解压目录运行以下命令可直接指定客户端。

- Windows PowerShell 运行 `.\install.cmd --agent workbuddy --method zip`
- macOS 或 Linux 运行 `sh install.sh --agent workbuddy --method zip`

## 自动更新

按 SKILL.md 工作时，Agent 在会话首次使用前调用 `auto-update`，受管安装最多每天检查一次 main。没有常驻服务，不在后台定时运行。只有客户端执行这条指令才会检查。设置环境变量 `REPORT_SKILL_NO_AUTO_UPDATE=1` 可关闭自动检查。手动更新在安装目录运行 `.\run.cmd manage.py update` 或 `sh run.sh manage.py update`。

发现新版后才运行更新自检，版本未变时跳过构建。仅在信任此仓库时安装并启用自动更新。ZIP 更新会核对本地文件并保留上版备份，Git 更新仅支持快进。如本地有改动，先自行核对。更新不需要上传你的项目资料。

## 导出可编辑文字 PDF

可以直接告诉 Agent “把已保存的汇报网页导出为 16:9 满版 PDF，保留可编辑文字。” 支持整册、选页和在旧版副本中只替换改动页。网页文字可选择、搜索、复制，使用 PDF 编辑器改字可能需要安装原字体。图片内文字和已转曲图注保留原样。详见[使用示例](references/editable-pdf.md)。

## 使用与维护

- [安装目录与排错](INSTALL.md) · [空白大纲](assets/汇报大纲-template.md) · [示例大纲](assets/汇报大纲-example.md) · [图件示意](assets/reference-site/images/walk.svg)
- [分析图分层及动效](references/diagram-motion.md) · [改稿与大纲同步](references/revision-workflow.md) · [更新记录](CHANGELOG.md)

在技能目录执行 `.\run.cmd manage.py check` 或 `sh run.sh manage.py check` 可以离线验证已安装的依赖和示例。实际工程、模型、输出、标志与个人配置都要放在仓库外。

维护者使用独立 Git 工作区。检查 `git status` 和 `git diff`，人工核实所有待发布资料，再运行 `python -B manage.py sync -m "修改说明"` 或双击 **sync.cmd**。该操作会公开推送允许范围内的全部更改。自动检查不能替代发布前的人工审核。

## English quick start

Generate editable architecture presentations from Markdown and artwork. Have your local agent follow [INSTALL.md](INSTALL.md). Run `install.cmd --agent cursor --method zip` on Windows or `sh install.sh --agent cursor --method zip` on macOS/Linux, replacing cursor with the current client. The installer detects and provisions Python and Node.js in the user profile. Network access is required. No GitHub login or Git installation is needed.

维护者 [LuxiChen](https://github.com/LuxiChen) · [第三方组件及使用说明](NOTICE.md)
