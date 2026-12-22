# 建筑方案汇报生成器

从一份《汇报大纲.md》和项目素材生成可编辑的 HTML 汇报，支持图层动效、分户切换、原生表格、章节导航与改稿后大纲同步。仓库中的「庭院工坊」为虚构演示，图件与项目参数均不对应实际工程。

## 首次安装和后续更新

需要 Git、Python 3.11 或更高版本、Node.js 20 或更高版本。先接受仓库访问邀请，并在本机 Git 中登录有读取权限的 GitHub 账号。Codex 中连接的账号与本机 Git 可以不同。

1. 在 GitHub 仓库页面选择 **Code → Download ZIP** 并完整解压到下载目录。也可以在普通目录克隆仓库。
2. Windows 双击 **install.cmd**。macOS 或 Linux 在解压目录中运行 `sh install.sh`。
3. 程序从私有仓库拉取 main，检查依赖、执行测试并生成临时样例。完成后重新打开 Codex 会话。
4. 后续再次运行相同入口即可更新。只执行快进更新，遇到本地改动、分叉或已有非 Git 目录会停止。

默认位置为 `~/.codex/skills/project-report-builder`。自定义 CODEX_HOME 时安装到该目录下的 skills。不要将 ZIP 直接解压在目标位置。Python 环境缺少依赖时，安装器会在 CODEX_HOME 下的 `skill-envs/project-report-builder` 建立独立环境。以安装器输出的 Python 路径为准。安装或更新需要联网，仓库权限由所有者单独授予。

## 试用

在 Codex 中输入

> 用 $project-report-builder 根据自带的庭院工坊示例生成一份可打开的汇报，放到当前工作区的新目录中。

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
