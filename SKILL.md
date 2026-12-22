---
name: project-report-builder
description: 制作、修改建筑方案汇报网页，同步汇报大纲，处理分析图动效和原生表格，导出可编辑文字 PDF、单文件 HTML 或交接包。Use for architectural report websites, outline sync and exports.
---

# 建筑方案汇报

在技能目录运行，项目文件使用绝对路径。文档中的 `python` 或 `python -B` 在 Windows 换成 `.\run.cmd`，macOS/Linux 换成 `sh run.sh`。安装、手动更新见 [INSTALL.md](INSTALL.md)。

每个会话首次使用前运行 `python manage.py auto-update`，离线、禁止联网或 `REPORT_SKILL_NO_AUTO_UPDATE=1` 时跳过。受管安装每 24 小时最多检查一次。已更新则重读本文件，网络失败继续用原版。项目资料留在技能目录外，只在维护者明确要求时同步通用代码。

## 先选任务，只读对应说明

| 任务 | 入口与交付要求 |
| --- | --- |
| 仅导出 PDF 或局部换页 | [文字 PDF](references/editable-pdf.md) → `scripts/export_editable_pdf.py`。默认 16:9 满版、保留原图和真实文字，展开交通流线，分析图显示定稿。核验文字和画面。 |
| 单文件 HTML 或交接 ZIP | [外发与交接](references/packaging.md) → `scripts/package_report.py`。交接包另需正式大纲、引用源文件和解压复核。 |
| 改已有网页、增删调页或只同步大纲 | 按下方改稿规则。即使有计划文件，也先核对现稿。 |
| 从大纲新建或经核准重新构建 | 按下方构建规则。编写或诊断大纲时再读[大纲格式](references/outline-schema.md)。 |

单独导出 PDF 或 HTML 直接用确认过的已保存网页，无需大纲或重建。改稿后再导出时，先完成改稿复核。

## 改稿与大纲同步

**每次改网页都同步正式《汇报大纲.md》，除非用户明确要求不动大纲。** 只同步大纲时，网页、计划和交付文件保持只读。

按[改稿与交付复核](references/revision-workflow.md)执行。改前用 `scripts/outline_sync.py inspect` 核对现稿与依赖，保留可回退副本和无关修改。以实际 #deck 和已保存文案为准，沿用项目、页面和编辑字段标识。局部修改只读相关片段。手改、计划不全或来源不明时保留定制页面，确需重建则在新目录预演。

文案、图件、表格、版式、交互都要同步对应小节。增删、调序、合并或拆分时按页面 ID 核对全文页码、区间、图注、目录及交叉引用。复核语义后再记录基线，替换正式大纲前后都做一致性检查。

## 构建与验收

按[构建流程](references/deterministic-pipeline.md)校验一份 UTF-8 大纲，再用 `scripts/report_pipeline.py prepare`。返回 0 可直接 build，10 只处理 `needs-ai.json` 列出的异常和对应素材，20 先修正输入。按 decisionOwner 区分需要用户提供的事实和可由模型处理的版式问题。修改与挂表通过 resolve 串联，build 使用最后一份计划。项目生成只读技能模板。

按需加载以下规则，优先使用脚本和缓存，避免把整站代码、全套图片或路径数据送进模型。不得调用外部 AI API 或要求提供 AI 密钥。

- [版式与交互](references/layout-system.md)用于自定义排版、视觉例外或修改共用模板。沿用现有视觉系统，一页突出一个结论，遵从用户指定的分页和版式。遇到固定模板无法保留内容或交互时，暂停该页并说明具体问题和可行调整。
- [分层分析与动效](references/diagram-motion.md)仅用于指定分析图组。保留已有坐标与定制交互。图层不明确时先保留静态原图。效果图不套用分析动效。
- [原生表格](references/native-tables.md)用于表格附件和指标图。技术、财务数据以原始来源为准，逐值核对，禁止猜测或用模型补丁改数。

新建或改网页后按[验收清单](references/qa-checklist.md)复核相关项。复用同一版本通过的结构校验，浏览器抽查实际版式、异常页和受影响页面，覆盖桌面 16:9、手机横屏与竖屏。
