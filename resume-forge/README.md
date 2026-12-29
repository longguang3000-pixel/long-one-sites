# ResumeForge 简历工坊

免费简历制作 + 评分工具，面向「不知道怎么写简历」的人。纯前端、零依赖、无服务端、不收集个人信息。

## 组成

- **电脑版编辑器**：`builder.html` — 表单 + 实时预览 + 八维评分 + JD 关键词匹配 + 投递信生成 + 旧简历导入 + 版本快照回滚
- **首页**：`index.html` — 模板库（真实渲染预览）、评分维度、投递 checklist、常见问题
- **求职指南**：`guide.html` — 句式、量化、时间线、ATS 解析原理
- **公众号手机版（H5）**：`mp/resume-h5.html` — 分步表单，导出 PNG 可在微信长按发送
- **ATS 体检**：`ats.html` — 粘一段现有简历文本，直接给分数与逐条修法（不用先建简历）
- **自测**：`test/engine.test.mjs`（命令行 55 项，含 DOCX zip 结构校验）、`test/test.html`（浏览器 82 项）
- **探针**：`deploy/probe.html`（390px 溢出）、`deploy/probe-ats.html`（体检端到端）、
  `deploy/server/probe-live-*.html`（线上版，跑完要从服务器删掉，不进上线包）

## 目录结构

```
index.html  builder.html  guide.html  ats.html  privacy.html  404.html
mp/resume-h5.html  mp/mp.css  mp/mp.js
assets/base.css  assets/templates.css  assets/resume-schema.js
assets/render.js  assets/scoring.js  assets/content.js
assets/parser.js  assets/letter.js  assets/export.js  assets/app.js
serve.mjs                 静态服务（本地预览 / 服务器直跑）
deploy/                   nginx、Caddy、IIS、宝塔配置与上线脚本
docs/deploy.md  docs/wechat-setup.md  docs/blockers.md
test/engine.test.mjs  test/test.html
```

## 能力清单

| 能力 | 说明 |
| --- | --- |
| 6 套模板 | clean / editorial / compact / classic / tech / fresh，全部单栏 ATS 友好 |
| 中英双语排版 | 标题、日期、技能等级按语言切换 |
| 主题色 | 可改 accent，预览与导出一致 |
| 八维评分 | 结构完整、量化、动词与成果、岗位相关、篇幅、时间线、负信号、ATS 排版 |
| 逐条修法 | 每个问题给可执行修法，不是空泛评价 |
| JD 匹配 | 粘贴 JD → 命中率、命中词、缺失词、建议投放位置 |
| 行业关键词库 | 16 类行业，点击写入技能栏 |
| 句式模板 | 动词+对象+方法+数字骨架（中/英），一键插入 |
| 弱句改写 | 「参与/协助」开头自动改写成成果句，数字留占位符；英文 Participated/Assisted 同样处理 |
| 示例简历 | 完整可投示例，载入后改写 |
| 旧简历导入 | 粘贴 Word/PDF 文字 → 结构化拆解 + 解析摘要 |
| 投递信 | 邮件 / 招聘平台打招呼 / 微信自荐 / 正式自荐信，四种渠道文案 |
| 投递记录 | 本机记录公司/岗位/渠道/日期/评分/状态/跟进次数，导出 CSV |
| 导出 | PDF（打印生成，文字可复制）、DOCX、DOC、PNG、TXT、MD、JSON |
| 版本快照 | 每 30 秒一份，最多 12 份，可回滚 |
| 快捷键 | Ctrl/⌘+P 打印，Ctrl/⌘+S 保存 |
| 离线 | 断网也能用（资源全本地） |

## 本地跑

```powershell
node serve.mjs            # http://127.0.0.1:8787
node test/engine.test.mjs # 引擎自测
```

## 上线状态

**线上地址**：`https://kingkong.long-one.run`（手机版 `https://kingkong.long-one.run/mp/resume-h5.html`）
部署细节、更新流程、证书与回滚见 `docs/deploy.md`；当前卡点只剩公众号 AppID，见 `docs/blockers.md`。

## 上线

见 `docs/deploy.md`。静态目录直接交给 nginx / Caddy / IIS / 宝塔即可，无构建步骤、无后端。
需要 YG 提供的只有：公众号 AppID（挂菜单与 H5；纯静态不需要 AppSecret）。
