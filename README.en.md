# ADVP — Local AI Data Analysis and Visualization Workbench

**Languages:** English · [中文](README.md)

Import data, run quality checks and cleaning, let AI select charts, explore 2D/3D, and deliver reproducible reports — all on your machine.

> **v2.2.0 is available** (rebuilt 2026-11-30) · Windows 10/11 · local-first
> [Download the installer or portable package](https://github.com/AngelinatheMellowWish/ADVP/releases/latest) · Automated and manual acceptance passed

![ADVP home](docs/images/readme-home.png)

## What you can do

- **One path from raw files to a report**: import → quality checks → cleaning → analysis → charts → report, without moving data between tools.
- **AI-assisted selection without a black box**: rule candidates + AI correction + seven-dimension scoring + Top3; budgets and failures degrade gracefully and stay traceable.
- **Research-grade 3D**: Scene JSON for point clouds, slices, isosurfaces, volume rendering, and animation; browser interaction with server-side VTK/Mayavi for larger data.
- **Deliverable reports, reproducible results**: Markdown/HTML/PDF/DOCX with chart captures, data-source, lineage, and cost appendices; export Python/Notebook, Scene JSON, and reproducible packages.
- **Many sources without pre-conversion**: tables, scientific arrays, imaging/volumes, SQL, remote files, document/web tables, and live streams.
- **Local-first with visible budgets**: loopback-only service; keys live in the OS credential manager; tokens, cost, and budgets aggregate by task/model/chart.

## Capabilities

| Area | Capability |
|---|---|
| Data access | CSV/TSV/JSON/Parquet/Excel, HDF5/NetCDF/FITS, DICOM/NIfTI/RAW, SQLite/PostgreSQL/MySQL, HTTP(S)/S3, PDF/DOCX/web tables, WebSocket/Kafka |
| Understanding and quality | Schema inference, profiling, quality score, missing/duplicate/outlier/sensitive fields, year-by-field missingness heatmap |
| Cleaning | Fill missing values, clip outliers, deduplicate, cast types, rename, drop columns, undo and rollback |
| Charts | Rule + AI selection, seven-dimension scoring, Top3, conversational correction; 2D, maps, networks, Sankey/sunburst, time series, image slices |
| Research 3D | VTK.js in the browser, server-side VTK/Mayavi, trame SciView, animation, LOD/sampling |
| Reports and reproducibility | Markdown/HTML/PDF/DOCX, bilingual templates, custom conclusions, source appendix, Python/Notebook/reproducible package |
| Traceability and cost | Pipeline DAG, lineage, model/token/cost, code diff, rerun from a step, budget warnings and cost export |
| Security and operations | Loopback service, session token, CSP, redacted logs, diagnostics bundle, restricted sandbox, local shutdown |

## Quick start

### Installer

Download from [GitHub Releases](https://github.com/AngelinatheMellowWish/ADVP/releases/latest):

- **Installer**: per-user install, default data directory `%USERPROFILE%\.advp`, uninstall keeps user data by default.
- **Portable package**: unzip and run `ADVP.bat` or `启动 ADVP.bat`.

> The installer is unsigned, so Windows SmartScreen may warn; verify the SHA-256 on the release page.

### Run from source

Prerequisites: Windows 10/11, Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js 22.

```powershell
cd backend
uv sync
uv run python scripts/advp_launcher.py
```

The launcher picks a free loopback port, creates a one-time token, and opens the browser. When a frontend build exists, the backend serves the SPA directly.

Development mode (split frontend and backend):

```powershell
# terminal 1
cd backend
uv run uvicorn advp.main:app --reload --host 127.0.0.1 --port 8765

# terminal 2
cd frontend
npm install
npm run dev
```

## First run

1. **Create a project** on the home page.
2. **Import data** by path or file picker; review the inspection before confirming.
3. **Run analysis** from the pipeline page with an intent and provider.
4. **Review results** in the chart workbench, 3D scene, and report; correct charts conversationally if needed.
5. **Export** HTML/PDF/DOCX, Python/Notebook, Scene JSON, or a reproducible package.

![Quality checks and missingness](docs/images/readme-quality.png)
![Research 3D scene](docs/images/readme-3d.png)

## Requirements

| Item | Minimum | Recommended |
|---|---|---|
| OS | Windows 10/11 | Windows 11 |
| CPU / RAM | 4 cores / 16 GB | 8 cores / 32 GB |
| Disk | 50 GB free on SSD | 100 GB+ on NVMe |
| Browser | Current Edge / Chrome | Current Edge / Chrome |

> Server-side 3D rendering benefits from an NVIDIA GPU with 8 GB+; integrated graphics can use software rendering but will be slower for large scenes.

## Known limitations

- Windows 10/11 only; no OCR, local models, multi-user, real-time collaboration, or SaaS.
- The installer is unsigned; SmartScreen and supply-chain integrity remain your call.
- AI features need network access; viewing, non-AI re-rendering, and exporting existing results work offline.
- The code sandbox is a restricted local subprocess, not container-level isolation.
- Very large browser volumes/isosurfaces rely on sampling; prefer server-side Mayavi.

## FAQ

- **Backend not connected**: confirm the local service is running; from source check `127.0.0.1:8765/api/health`.
- **Launcher opens a blank page**: confirm `frontend/dist` or `ADVP_STATIC_DIR` exists, or use `npm run dev`.
- **PDF/chart capture fails**: requires Playwright + Edge/Chromium; Markdown/HTML still work.
- **Server-side 3D unavailable**: confirm `render-env\python.exe` exists in the install directory and re-probe.
- **AI selection degrades**: check provider configuration, credentials, network, and budgets; the degraded result is labeled.
- **Large data is slow**: look for `sampled`/`lod` notices; adjust sampling or use Parquet.

## Docs and support

| Topic | Entry |
|---|---|
| Documentation index | [docs/README.md](docs/README.md) |
| Requirements | [docs/需求说明书.md](docs/需求说明书.md) |
| Pages and interactions | [docs/页面清单与交互说明.md](docs/页面清单与交互说明.md) |
| High-fidelity prototype | [docs/prototype/index.html](docs/prototype/index.html) |
| Project status and acceptance | [docs/项目状态.md](docs/项目状态.md) |
| Deployment and configuration | [docs/部署与配置.md](docs/部署与配置.md) |
| Changelog | [CHANGELOG.md](CHANGELOG.md) |
| Security policy | [SECURITY.md](SECURITY.md) |
| Third-party notices | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |

Detailed documents are currently maintained in Chinese. When you are done, use “关闭本地服务” in the top-right corner to release resources; closing the browser tab does not stop the backend.

## Contributing and license

- Issues and PRs are welcome; development and release records live in [docs/项目状态.md](docs/项目状态.md).
- License: Apache-2.0 (see [LICENSE](LICENSE)).
- When reporting a problem, include the version, OS, reproduction steps, and a redacted diagnostics bundle; never paste API keys in an issue.
