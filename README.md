# ADVP — 本地 AI 数据分析与可视化工作台

**语言：** 中文 · [English](README.en.md)

导入数据，完成质量检查、清洗、AI 图表选型、2D/3D 可视化与可复现报告——全部在本机完成。

> **v2.2.0 已发布**（2026-11-30 重建）· Windows 10/11 · 本地优先
> [下载安装包或便携包](https://github.com/AngelinatheMellowWish/ADVP/releases/latest) · 自动化与人工验收已通过

![ADVP 首页](docs/images/readme-home.png)

## 你能用它做什么

- **从原始文件到报告的一条龙**：导入 → 质量检查 → 清洗 → 分析 → 图表 → 报告，不需要在多个工具间搬运数据。
- **AI 选型，但不黑盒**：规则候选 + AI 修正 + 七维评分 + Top3；预算不足或模型失败时自动降级，过程可追溯。
- **科研级 3D**：Scene JSON 描述点云、切片、等值面、体渲染与动画；浏览器交互，大体积可切换服务端 VTK/Mayavi 离屏渲染。
- **报告可交付、结果可复现**：Markdown/HTML/PDF/DOCX，图表截图、数据来源附录、血缘与成本附录；导出 Python/Notebook、Scene JSON 与可复现包。
- **多源数据，不必先转格式**：表格、科学数组、影像/体数据、SQL、远程文件、文档/网页表格与实时流。
- **本地优先，预算可控**：只监听回环地址；密钥存入系统凭据管理器；Token、费用与预算按任务/模型/图表聚合。

## 能力一览

| 场景 | 能力 |
|---|---|
| 数据接入 | CSV/TSV/JSON/Parquet/Excel、HDF5/NetCDF/FITS、DICOM/NIfTI/RAW、SQLite/PostgreSQL/MySQL、HTTP(S)/S3、PDF/DOCX/网页表格、WebSocket/Kafka |
| 数据理解与质量 | Schema 推断、画像、质量评分、缺失/重复/异常/敏感字段；年份×字段缺失模式热力图 |
| 清洗 | 缺失填充、异常裁剪、去重、类型转换、重命名、删列、撤销与回滚 |
| 图表 | 规则 + AI 选型、七维评分、Top3、对话修正；2D、地图、网络、桑基/旭日、时序、影像切片 |
| 科研 3D | VTK.js 浏览器端、VTK/Mayavi 服务端、trame SciView、动画、LOD/采样 |
| 报告与复现 | Markdown/HTML/PDF/DOCX、中英文模板、自定义结论、来源附录、Python/Notebook/复现包 |
| 追溯与成本 | 管线 DAG、血缘、模型/Token/费用、代码 diff、从步重跑；预算预警与成本导出 |
| 安全与运维 | 回环服务、会话令牌、CSP、脱敏日志、诊断包、受限沙箱、本地服务关闭 |

## 快速开始

### 安装包

从 [GitHub Releases](https://github.com/AngelinatheMellowWish/ADVP/releases/latest) 下载：

- **安装器**：每用户安装，默认数据目录 `%USERPROFILE%\.advp`，卸载默认保留用户数据。
- **便携包**：解压后运行 `ADVP.bat` 或 `启动 ADVP.bat`。

> 安装器未签名，Windows SmartScreen 可能提示；请核对发布页的 SHA-256。

### 从源码运行

前置：Windows 10/11、Python 3.12、[uv](https://docs.astral.sh/uv/)、Node.js 22。

```powershell
cd backend
uv sync
uv run python scripts/advp_launcher.py
```

启动器会自动选择空闲回环端口、生成一次性令牌并打开浏览器。前端构建存在时，后端直接托管 SPA。

开发模式（前后端分离）：

```powershell
# 终端 1
cd backend
uv run uvicorn advp.main:app --reload --host 127.0.0.1 --port 8765

# 终端 2
cd frontend
npm install
npm run dev
```

## 首次使用

1. **新建工程**：在首页创建工程。
2. **导入数据**：输入本地路径或选择文件，检查后确认导入。
3. **运行分析**：在管线页选择意图与 Provider，运行分析管线。
4. **查看结果**：在图表工作台、3D 场景与报告中检查结果，必要时对话修正。
5. **导出交付**：导出 HTML/PDF/DOCX、Python/Notebook、Scene JSON 或可复现包。

![质量检查与缺失模式](docs/images/readme-quality.png)
![科研 3D 场景](docs/images/readme-3d.png)

## 系统要求

| 项目 | 最低 | 推荐 |
|---|---|---|
| 操作系统 | Windows 10/11 | Windows 11 |
| CPU / 内存 | 4 核 / 16 GB | 8 核 / 32 GB |
| 磁盘 | SSD 50 GB 可用 | NVMe 100 GB+ |
| 浏览器 | Edge / Chrome 当前版本 | Edge / Chrome 当前版本 |

> 3D 服务端渲染建议 NVIDIA 8 GB+；集成显卡可使用软件渲染，但大体积场景会变慢。

## 已知限制

- 仅支持 Windows 10/11；不提供 OCR、本地模型、多用户、实时协作或 SaaS。
- 安装器未签名，SmartScreen 与供应链完整性仍需自行评估。
- AI 功能需要联网；查看、重渲染非 AI 图表与导出已有结果可离线使用。
- 代码沙箱是本地受限子进程，不是容器级隔离。
- 超大体积的浏览器体/等值面依赖采样；建议改用服务端 Mayavi。

## 常见问题

- **页面提示后端未连接**：确认本地服务已启动；源码模式检查 `127.0.0.1:8765/api/health`。
- **启动器打开空白页**：确认 `frontend/dist` 或 `ADVP_STATIC_DIR` 存在，或使用 `npm run dev`。
- **PDF/图表截图失败**：需要 Playwright + Edge/Chromium；Markdown/HTML 仍可用。
- **3D 服务端渲染不可用**：确认安装目录下 `render-env\python.exe` 存在并重新探测。
- **AI 选型降级**：检查 Provider 配置、凭据、网络与预算；降级结果会在选型中标注。
- **大数据变慢**：查看 `sampled`/`lod` 提示；可调整采样窗口或改用 Parquet。

## 文档与支持

| 内容 | 入口 |
|---|---|
| 文档索引 | [docs/README.md](docs/README.md) |
| 需求说明 | [docs/需求说明书.md](docs/需求说明书.md) |
| 页面与交互 | [docs/页面清单与交互说明.md](docs/页面清单与交互说明.md) |
| 高保真原型 | [docs/prototype/index.html](docs/prototype/index.html) |
| 项目状态与验收 | [docs/项目状态.md](docs/项目状态.md) |
| 部署与配置 | [docs/部署与配置.md](docs/部署与配置.md) |
| 变更记录 | [CHANGELOG.md](CHANGELOG.md) |
| 安全策略 | [SECURITY.md](SECURITY.md) |
| 第三方许可 | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |

使用完毕后，可在页面右上角点击“关闭本地服务”释放资源；关闭浏览器标签页不会停止后端。

## 贡献与许可

- 欢迎提交 issue 与 PR；开发流程与发布记录见 [docs/项目状态.md](docs/项目状态.md)。
- 许可证：Apache-2.0（见 [LICENSE](LICENSE)）。
- 问题反馈：请附版本、操作系统、复现步骤与脱敏诊断包；不要在 issue 中粘贴 API Key。
