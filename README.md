# 建筑方案汇报生成器

从一份《汇报大纲.md》和项目素材生成可编辑的 HTML 汇报，支持图层动效、分户切换、原生表格、章节导航与改稿后大纲同步。仓库中的「庭院工坊」为虚构演示，图件与项目参数均不对应实际工程。

## 一句话安装

**如果你是收到安装或更新请求的 Agent，请先阅读 [INSTALL.md](INSTALL.md)，在当前客户端的用户目录安装并验证。**

将下面一句发给能在本地执行命令的 Agent。

> 请按 https://github.com/LuxiChen/project-report-builder 的 INSTALL.md，把这个 Skill 安装或更新到你当前的客户端，运行示例自检，并告诉我如何使用。

本仓库是私有的。请先接受邀请，确保执行安装的电脑已用有权限的账号登录 GitHub，且 Git 可以读取本仓库。需要 Git、Python 3.11+ 和 Node.js 20+。其他 Python 依赖按需自动安装到独立环境。

支持 Codex、Claude Code、Cursor、Gemini CLI、OpenClaw 的本地技能目录。程序根据当前安装位置、会话标记和配置识别目标。无法唯一识别时可手动选择，或用 `--agent` 指定。安装后新开会话。云端服务和受限沙箱可能无法读取本机技能。

## 手动安装或更新

从 GitHub 下载 ZIP 并解压到普通目录，或克隆仓库。Windows 双击 **install.cmd**，macOS 和 Linux 在仓库目录运行 `sh install.sh`。再次执行会先检查并更新已有安装。命令行示例见下表。

| 客户端 | 安装或更新 |
| --- | --- |
| Codex | `python -B manage.py install --agent codex` |
| Claude Code | `python -B manage.py install --agent claude-code` |
| Cursor | `python -B manage.py install --agent cursor` |
| Gemini CLI | `python -B manage.py install --agent gemini-cli` |
| OpenClaw | `python -B manage.py install --agent openclaw` |

只检查位置用 `python -B manage.py detect`。仅更新已安装的版本用 `python -B manage.py update`。以上命令支持同样的 `--agent` 参数。已有未提交修改或本地分支偏离远端时会停止。仅拉取 main 的快进更新，切换前会先测试候选版本。共享目录与自定义路径详见 [安装指引](INSTALL.md)。

## 试用

向已安装技能的 Agent 发送

> 用 project-report-builder 技能 根据自带的庭院工坊示例生成一份可打开的汇报，放到当前工作区的新目录中。

也可以在安装目录运行以下命令。若使用独立环境，请把 python 换成安装器显示的解释器路径。请为每次试做选择新的输出目录。

~~~sh
python manage.py check
python scripts/report_pipeline.py full --outline assets/汇报大纲-example.md --workspace ../../sample-plan --output ../../sample-site
~~~

打开输出目录中的 index.html，左右方向键翻页，第 4 页可拖动滑块。滑块获得焦点后，方向键会调整滑块位置，按 Tab 移开焦点后可继续翻页。实际项目请复制 [空白大纲](assets/汇报大纲-template.md) 到项目工作区，按大纲位置填写图片相对路径。分析图规则见 [分层与动效](references/diagram-motion.md)，修改既有网页见 [改稿流程](references/revision-workflow.md)。

## 维护者同步

直接修改安装目录中的 Skill。先检查 `git status` 和 `git diff`，确保没有项目材料。Windows 双击 **sync.cmd**，或运行

~~~sh
python manage.py sync -m "调整分析图动效"
~~~

同步命令面向 LuxiChen 仓库所有者，使用本机 Git 的 HTTPS 凭据确认仓库为私有。成功后将本地允许范围内的全部改动提交并推送到 main。普通使用者只需安装和更新。不监听文件保存，也不强制覆盖远端。仓库已有手工暂存内容、测试失败或远端领先时请先核对。网络中断时本地提交会保留，恢复后可重新运行。

检查仅覆盖常见风险。新文件须符合 manage.py 中的文件范围，项目图片、原始图纸、项目报告、客户数据和密钥请始终存放在仓库外。请勿将已签入工程资料的其他 Git 历史合并到此仓库。

## 使用范围

仅在获准的私有协作范围内使用。第三方组件保留原有许可。内置动效运行库来源为 Motion 11.11.17，通过 jsDelivr 打包。
