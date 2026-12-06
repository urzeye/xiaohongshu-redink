<div align="center">

<img src="frontend/public/logo.png" alt="RedInk Logo" width="168" />

# RedInk (红墨) · 小红书 AI 爆款图文创作与本地安全发布引擎

**让传播不再需要门槛，让创作从未如此简单**

一句话选题（模板 / 联网增强） ➔ 智能大纲与 AI 对话修订 ➔ 3:4 并发出图与单页重绘 ➔ 家庭宽带多账号一键直发

[![GitHub Release](https://img.shields.io/github/v/release/urzeye/xiaohongshu-redink?color=d91b36&label=Release&style=flat-square)](https://github.com/urzeye/xiaohongshu-redink/releases)
[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-555555?style=flat-square)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Vue 3.4+](https://img.shields.io/badge/Vue-3.4%2B-4FC08D?style=flat-square&logo=vue.js&logoColor=white)](https://vuejs.org/)
[![Docker Ready](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](./docker-compose.yml)

[核心亮点](#核心能力亮点) · [实景预览](#全新界面与闭环效果展示) · [快速开始](#3-分钟快速开始) · [模型与配置](#模型与系统配置指南) · [小红书发布](#小红书一键发布配置) · [技术架构](#技术架构与目录概览) · [版本历史](#版本历史) · [常见问题](#常见问题-faq)

*本项目基于 [HisMax/RedInk](https://github.com/HisMax/RedInk) 持续重构与演进，在此衷心感谢原作者的卓越开源贡献。*

<br />

![RedInk v0.6.0 双核创作工坊首屏](./docs/assets/01-landing-hero.png)

</div>

---

## 核心能力亮点

RedInk (红墨) 是专为社媒多图叙事与知识可视化打造的端到端开源创作引擎，全面采用 **The Viral Press（深色印鉴工坊） / Quiet Canvas（浅色纸感）** 双主题设计体系，打通从灵感到发布的完整闭环：

| 维度 | 核心能力 |
| :--- | :--- |
| 🧠 **双核创作引擎** | 同一工作台覆盖**小红书爆款图文**与**概念可视化蓝图**双模式；内置 **34 项理论分析框架、13 种图表类型与 5 套视觉风格**，提供可视化知识库检索与自定义维护。 |
| 📚 **273 款模板 + 联网 / URL 增强** | 内置 **273 款爆款模板市集**，支持分类筛选、关键词搜索与一键带入工坊；支持 **Bing（免 Key 默认启用）/ Firecrawl / Exa / Tavily / Perplexity** 联网搜索增强与网页 URL 正文引用（内置 SSRF 与体积限制防护）。 |
| 🎨 **3:4 并发出图与单页精准重绘** | 大纲支持拖拽排序、双击编辑与浮窗 **AI 自然语言修订**；严格遵循 3:4 社媒竖版比例并发出图，配备跨页悬浮进度胶囊、Lightbox 键盘预览、ZIP 一键打包及高对比度单页精准重绘与失败自动重试。 |
| 🚀 **家庭宽带多账号一键直发** | 基于本地 `xiaohongshu-mcp` 运行于创作者**家庭宽带原生 IP**，显著降低云端服务器 IP 触发的风控与滑块验证；支持多小红书账号独立凭证切换、扫码登录态自动恢复及创作历史已发布状态自动关联。 |
| ⚙️ **全新分组设置 · 协议解耦 · 热重载** | 设置中心重构为**模型服务 / 联网搜索 / 本地配置与安全**三组 Tabs；厂商预设与底层协议彻底解耦，API Key 全链路脱敏保护并原样保留 `${ENV_VAR}` 占位符，本地落盘路径一目了然，配置变更**免重启实时热重载**。 |
| 💾 **本地优先 + 可选 Supabase 同步** | 零外部依赖开箱即用，默认采用本地 **SQLite (WAL 模式) + YAML 原子写**持久化数据与历史；亦可按需开启 **Supabase** 云端配置/历史同步，支持深色 / 浅色 / 跟随系统三态主题。 |

---

## 全新界面与闭环效果展示

### 主线 4 步创作与发布闭环

#### Step 1 · 一句话选题与联网 / 模板增强
输入一句想法即可开写，支持自由设定页数、注入参考图与视觉风格提示词、开启联网检索（默认免 Key Bing）或引入外部网页正文素材。

![Step 1 选题与联网增强](./docs/assets/02-redbook-composer.png)

#### Step 2 · 智能大纲分块编辑与 AI 浮窗修订
AI 自动规划封面与内页叙事结构，每页卡片支持自由编辑文案与配图建议、拖拽排序，也可在底部浮窗用自然语言（如“把第 3 页改成时间轴清单”）实时修订整份大纲。

![Step 2 智能大纲编辑与 AI 修订](./docs/assets/03-outline-editor.png)

#### Step 3 · 3:4 并发出图画廊与单页重绘
多页并发渲染并保持风格高度一致，同步生成爆款标题、正文与话题标签；支持大图 Lightbox 键盘预览、单页不满意一键重绘、全套图片 ZIP 打包下载与跨页任务进度感知。

![Step 3 3:4 并发出图与成片画廊](./docs/assets/04-result-gallery.png)

#### Step 4 · 多账号切换与一键直发小红书
实时监测本地 `xiaohongshu-mcp` 在线状态，支持多创作者账号独立管理与无缝切换、发布前编辑标题（带 20 字计数）与图文预览，一键直发并自动回写历史发布记录。

![Step 4 多账号一键发布中心](./docs/assets/05-publish-hub.png)

---

### 进阶工作台与配置能力一览

<details open>
<summary><b>展开 / 收起：模板市集 · 概念可视化 · 统一历史资产 · 全新系统设置与本地配置透明管理</b></summary>

<br />

<table>
<tr>
<td width="50%" valign="top">

**📚 273 款爆款模板市集（`/templates`）**  
按垂类快速筛选与搜索精选版式封面，预览结构后一键带入小红书创作工坊。

![模板市集](./docs/assets/06-template-market.png)

</td>
<td width="50%" valign="top">

**🧠 概念可视化与蓝图引擎（`/concept`）**  
输入长文或复杂方法论，4 步完成概念抽取、34 项理论框架映射与技术蓝图出图。

![概念可视化蓝图](./docs/assets/07-concept-blueprint.png)

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🗂️ 统一历史资产管理（`/history`）**  
汇总图文与概念图历史统计概览，区分待发布 / 已发布账号徽章，支持按状态筛选与历史一键直发。

![创作历史管理](./docs/assets/08-history-dashboard.png)

</td>
<td width="50%" valign="top">

**⚙️ 分组系统设置与脱敏状态（`/settings`）**  
厂商快捷预设与底层协议解耦，表格展示脱敏 Key 与诚实连通状态，支持按服务商独立探活。

![系统设置模型服务](./docs/assets/09-settings-providers.png)

</td>
</tr>
</table>

**🔒 本地配置透明路径与安全热管理（`/settings?tab=local`）**  
清晰呈现当前存储模式、实际数据目录、`.env` 与各 YAML 配置文件落盘路径（支持一键复制）、环境变量覆盖状态、API 访问令牌及免重启「重载配置文件」。

![本地配置与安全管理](./docs/assets/10-settings-local.png)

</details>

---

## 3 分钟快速开始

无论你是普通内容创作者、容器运维还是二次开发者，都可按需选择以下任一方式启动。

### 方式一：GitHub Release 免构建便携包（🔥 强烈推荐 · 创作者安全防封首选）

针对小红书创作者在**家庭宽带环境**下的安全发布诉求，免除 Node.js / pnpm 前端编译步骤：

1. 前往 [GitHub Releases](https://github.com/urzeye/xiaohongshu-redink/releases) 下载最新版本的 `RedInk-<version>.zip`（Windows）或 `RedInk-<version>.tar.gz`（macOS / Linux）；
2. 解压后确保本机已安装 Python 3.9+ 或 [uv](https://docs.astral.sh/uv/getting-started/installation/)（强烈推荐 `uv`，自动按 `uv.lock` 极速同步隔离环境）；
3. 启动服务（自动拉起后端托管预编译前端，并在默认浏览器打开 `http://127.0.0.1:12398`）：
   - **Windows**：双击根目录 **`start.bat`**
   - **macOS / Linux**：终端执行 **`./start.sh`**
4. 打开页面右上角 / 侧边栏进入 **「系统设置」**，选择任意厂商预设填入 API Key 并测试连通，即可开始创作！

> 🛡️ **为什么推荐本地运行？**  
> 整个创作、登录态保存与发布流程 100% 运行于创作者本地家庭宽带网络，使用真实家庭 IP，大幅降低云端机房 IP 导致的平台风控与异常校验。

---

### 方式二：Docker Compose 一键部署

适合希望零环境侵入、快速运行 Web 创作服务的用户（已预置 `./data:/app/data` 数据持久化卷，重启或升级镜像不会丢失 SQLite 数据库与账号登录态）：

```bash
git clone https://github.com/urzeye/xiaohongshu-redink.git
cd xiaohongshu-redink

# 使用现代 Docker Compose 启动（默认映射 12398 端口）
docker compose up -d
```

启动完成后访问 <http://localhost:12398> 即可使用。

<details>
<summary>查看 Docker 持久化卷与可选安全环境变量说明</summary>

`docker-compose.yml` 默认挂载以下目录以持久化全部数据与产物：
- `./data:/app/data`：SQLite 数据库（`redink.db`）、小红书多账号登录态与本地配置文件
- `./history:/app/history`：本地历史元数据目录
- `./output:/app/output`：生成图片输出目录

如需公网或局域网共享部署，建议在 `docker-compose.yml` 的 `environment` 中取消注释并设置 `REDINK_AUTH_TOKEN` 开启访问令牌保护。

</details>

---

### 方式三：开发者源码模式

适合二次开发、前后端联调或定制模板/知识库：

**前置环境要求**：
- **Python 3.9+** 与 **[uv](https://docs.astral.sh/uv/getting-started/installation/)**
- **Node.js 20+**（CI 构建环境使用 **Node.js 22**）
- **pnpm 12+**

```bash
# 1. 克隆仓库
git clone https://github.com/urzeye/xiaohongshu-redink.git
cd xiaohongshu-redink

# 2. 安装后端与前端依赖
uv sync
pnpm --dir frontend install
```

**开发联调启动（二选一）**：

- **选项 A · 全栈一键脚本（联动启动 `xiaohongshu-mcp` + 后端 + 前端开发服务器）**：
  - macOS / Linux：`./scripts/start-all.sh`（自动检测并调用 `scripts/install-tools.sh` 安装 MCP，前端访问 `http://localhost:5173`）
  - Windows：双击运行 `scripts/start-windows.bat`
- **选项 B · 分终端手动启动**：
  ```bash
  # 终端 A：启动后端 API 服务（默认监听 http://127.0.0.1:12398）
  uv run python -m backend.app

  # 终端 B：启动前端 Vite 热更新服务（默认监听 http://localhost:5173）
  pnpm --dir frontend dev
  ```

> 💡 **脚本区别说明**：根目录 `start.sh` / `start.bat` 面向生产托管模式（单端口 `12398` 直接托管 `frontend/dist`）；`scripts/start-all.sh` 面向源码开发模式（同时拉起 Vite `5173`、Flask `12398` 与 `xiaohongshu-mcp` `18060`）。

---

## 模型与系统配置指南

### 推荐路径：Web 设置页零痛点配置（支持免重启热重载）

无需手写 YAML 或重启进程，直接在 Web 侧边栏进入 **「系统设置」**：

1. **厂商预设与协议解耦**：点击任意厂商预设芯片（如 DeepSeek、通义千问、火山方舟、Google GenAI 等）一键填充默认参数，底层自动绑定标准协议枚举，不混淆中转与原生接口；
2. **安全脱敏与连通测试**：API Key 全程密文输入、前端仅展示脱敏串（后端绝不发送脱敏占位符探活）；配置保存与测试按 `text` / `image` / `search` 精准路由，探活即刻生效；
3. **透明落盘与实时热重载**：切换至「本地配置与安全」标签即可查看 `.env` 与各 `*_providers.yaml` 的真实磁盘路径并一键复制；若你在外部编辑器修改了 YAML，点击「重载配置文件」即可**免重启生效**，且保存时原样保留 `${ENV_VAR}` 引用。

### 完整支持的模型与搜索服务商

#### 1. 文本生成模型（大纲规划 / 文案标签 / 概念分析）

| 厂商预设 | 底层协议 (`type`) | 推荐默认模型示例 | 说明 |
| :--- | :--- | :--- | :--- |
| **DeepSeek** | `openai_compatible` | `deepseek-chat` | 高性价比中文长文本与结构化大纲 |
| **通义千问 (Qwen)** | `openai_compatible` | `qwen-turbo` / `qwen-max` | 阿里云百炼兼容端点，支持多模态参考图 |
| **智谱 AI (GLM)** | `openai_compatible` | `glm-4-flash` | 端点 `/v4/chat/completions` |
| **火山方舟 (豆包)** | `openai_compatible` | `ep-xxxxxx-xxxx` | 需填写火山方舟推理接入点 Endpoint ID |
| **Moonshot (Kimi)** | `openai_compatible` | `moonshot-v1-8k` | 长上下文文案与资料整理 |
| **SiliconFlow** | `openai_compatible` | `deepseek-ai/DeepSeek-V3` | 聚合主流开源大语言模型 |
| **OpenAI 及任意兼容中转** | `openai_compatible` | `gpt-4o-mini` / `gpt-4o` | 支持 OpenRouter 等自定义 `base_url` 与 `endpoint_type` |
| **Google Gemini** | `google_gemini` | `gemini-2.0-flash-exp` | 原生 Google GenAI SDK，支持官方或自定义中转 `base_url` |

#### 2. 图像生成模型（3:4 竖版卡片 / 概念蓝图）

| 厂商预设 | 底层协议 (`type`) | 推荐默认模型示例 | 说明 |
| :--- | :--- | :--- | :--- |
| **SiliconFlow (Flux / Qwen-Image)** | `image_api` | `black-forest-labs/FLUX.1-schnell` | 标准 `/v1/images/generations` 协议，严格尊重自定义模型名 |
| **阿里百炼 DashScope** | `dashscope` | `qwen-image-max` | 原生 DashScope SDK，支持轻量不扣费连通性测试 |
| **火山方舟 (Seedream)** | `image_api` | `ep-xxxxxx-xxxx` | 端点 `/images/generations`，支持 2K 3:4 高清输出 |
| **即梦 AI** | `image_api` | `jimeng-2.0-pro` | 端点 `/v1/chat/completions`，自动开启短 Prompt 适配 |
| **Google GenAI (Imagen)** | `google_genai` | `imagen-3.0-generate-002` | 原生 SDK，支持留空官方端点或自定义中转 `base_url` |
| **ModelScope (魔搭社区)** | `modelscope` | `Tongyi-MAI/Z-Image-Turbo` | 魔搭异步生图接口，轻量探活不扣费 |
| **Replicate** | `replicate` | `prunaai/z-image-turbo:...` | Replicate 异步托管模型版本调用 |

#### 3. 联网搜索与网页抓取服务

| 服务商 | 是否需要 API Key | 特点与说明 |
| :--- | :---: | :--- |
| **Bing（本地抓取）** | 免 Key（默认启用） | 开箱即用，零门槛开启联网选题增强 |
| **Firecrawl** | 云端需要 / 自建免 Key | 支持配置自建 `base_url`（如 `http://localhost:3002`）与高质量正文抓取 |
| **Exa** | 需要 | 语义检索增强，适合深度资料收集 |
| **Tavily** | 需要 | 面向 AI 检索优化的实时搜索接口 |
| **Perplexity** | 需要 | 联网问答搜索接口（内置 `sonar` 模型） |

### 进阶 `.env` 安全与存储配置

本地运行时一般无需手动创建 `.env`；如需开启安全鉴权、自定义数据落盘目录或切换云端存储，可复制 `.env.example` 为 `.env` 按需设置：

| 环境变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `REDINK_AUTH_TOKEN` | 空（不启用） | 设置后全站启用 Bearer Token 认证，Web 端可在设置页输入令牌解锁（含配置热重载接口保护）。 |
| `REDINK_DATA_DIR` | `./data` | 统一指定本地数据目录；设置后 YAML 配置、SQLite 数据库、生成图与多账号凭证将全部落盘于该目录。 |
| `REDINK_PORT` / `REDINK_HOST` | `12398` / `0.0.0.0` | 后端监听端口与绑定地址。 |
| `REDINK_RATE_LIMIT` | `60 per minute` | 全局限流规则（自动豁免 `/api/health`、图片预览与任务轮询）。 |
| `REDINK_CORS_ORIGINS` | 本地开发端口白名单 | 额外允许的跨域来源，多个用英文逗号分隔。 |
| `CONFIG_STORAGE_MODE` | `yaml` | 配置存储后端：`yaml`（本地原子写）或 `supabase`（需配 `SUPABASE_URL` / `SUPABASE_KEY`）。 |
| `HISTORY_STORAGE_MODE` | `local` | 图文历史存储后端：`local`（本地 SQLite）或 `supabase`。 |
| `CONCEPT_HISTORY_STORAGE_MODE` | `local` | 概念图历史存储后端：`local` 或 `supabase`。 |
| `IMAGE_RETRY_COUNT` | `1` | 单页生图失败自动重试次数（设为 `0` 关闭重试）。 |
| `DASHSCOPE_API_KEY` | 空 | DashScope API Key 兜底变量（仅在设置页 / YAML 未配置时回退使用）。 |

---

## 小红书一键发布配置

RedInk 通过开源工具 [`xpzouying/xiaohongshu-mcp`](https://github.com/xpzouying/xiaohongshu-mcp) 在本地完成小红书创作者中心会话管理与图文发布：

1. **安装发布工具（二选一）**：
   - **Web 端一键安装（推荐）**：进入「小红书发布」页面，若检测到未安装，直接点击页面提示按钮即可自动下载并启动 `xiaohongshu-mcp`。
   - **命令行脚本安装**：
     ```bash
     # macOS / Linux
     ./scripts/install-tools.sh

     # Windows (PowerShell)
     .\scripts\install-tools.ps1
     ```
2. **多账号独立管理与扫码登录**：
   - 支持添加并切换多个小红书创作者账号，各账号 Cookie 凭证独立持久化于本地数据目录；
   - 扫码登录过程中如取消或失败，后端自动恢复此前已备份的登录态，防止误清凭证；
   - 发布成功后，系统自动将发布账号与笔记信息回写至「历史记录」，在历史页直观呈现「已发布」徽章并支持随时复发或二次发布。

---

## 技术架构与目录概览

<table>
<tr>
<td width="50%" valign="top">

### 后端技术栈 (Backend)

| 层级 | 技术选型 |
| :--- | :--- |
| **运行时与依赖** | Python 3.9+ · uv (`uv.lock`) |
| **Web 与并发** | Flask · Flask-CORS · Flask-Limiter · SSE 流式响应 |
| **持久化与迁移** | SQLAlchemy 2.0 · SQLite (WAL) / PostgreSQL · Alembic · 可选 Supabase |
| **架构与安全** | 分层端口适配器架构 · YAML 原子写 (`RLock` + `os.replace`) · 路径安全校验 · SSRF 防护 |
| **模型与生态** | OpenAI 兼容 · Google GenAI · DashScope · ModelScope · Replicate · `xiaohongshu-mcp` |

</td>
<td width="50%" valign="top">

### 前端技术栈 (Frontend)

| 层级 | 技术选型 |
| :--- | :--- |
| **核心框架** | Vue 3.4+ · TypeScript · Vite 5 |
| **状态与路由** | Pinia · Vue Router 4（全视图按需懒加载） |
| **组件与图标** | Naive UI 2.43+ · 自定义高对比度语义主题覆写 |
| **视觉设计体系** | The Viral Press（深色工坊） & Quiet Canvas（浅色纸感）双主题 · `tabular-nums` · 减弱动效适配 |
| **质量保障** | `vue-tsc 3.4+` 严格类型校验 · pnpm 12 单一锁文件 |

</td>
</tr>
</table>

### 精简项目目录树

```text
xiaohongshu-redink/
├── backend/                        # Python 后端（端口适配器分层架构）
│   ├── app.py                      # 应用入口（python -m backend.app）
│   ├── bootstrap/                  # Flask 工厂、DI 容器、运行时配置、日志与追踪
│   ├── routes/                     # 12 组子蓝图 REST / SSE API 路由
│   ├── interfaces/http/            # 统一 HTTP 响应封装
│   ├── application/                # 应用服务、双核流水线 (redbook/concept) 与技能层
│   ├── domain/ports/               # 仓储、配置、生图、发布、搜索抽象端口
│   ├── infrastructure/             # SQLAlchemy 持久化、多厂商生图器、MCP 网关与客户端
│   ├── config/                     # YAML/Supabase 配置服务、脱敏、热重载与元信息
│   ├── knowledge/                  # 34 框架 + 13 图表 + 5 视觉风格注册中心
│   ├── migrations/                 # Alembic 迁移脚本与 Supabase 初始化 SQL
│   └── utils/                      # 原子写 file_utils、路径安全 path_safety、MCP 管理等
├── frontend/                       # Vue 3 + TypeScript + Vite 前端工坊
│   ├── public/                     # 轻量化 Logo 与背景展示图资源
│   └── src/                        # views / components / composables / stores / api / styles
├── data/                           # 内置 273 款模板 (template.json) 与默认本地运行数据目录
├── scripts/                        # xiaohongshu-mcp 安装脚本与全栈开发启动脚本
├── docs/                           # 架构设计文档与 README 高清实景截图 (docs/assets/)
├── tests/                          # Pytest 后端自动化测试套件（含安全与配置热重载测试）
├── start.sh / start.bat            # 跨平台本地一键启动脚本（托管生产构建产物）
└── Dockerfile / docker-compose.yml # 容器化构建与 Compose 编排
```

> 📐 想深入了解后端端口适配器分层、双核流水线与知识库扩展机制，请查阅 [架构设计文档 (docs/ARCHITECTURE.md)](./docs/ARCHITECTURE.md)。

---

## 版本历史

- **`v0.6.0` (2026-12-07)**：系统设置三组 Tabs 与厂商预设/底层协议彻底解耦、本地配置路径透明与免重启热重载；后端安全与稳定性深度加固（路径穿越/CORS/SSRF/SQLite WAL/YAML 原子写/发布历史回写）；全站创作主流程竞态修复与 Impeccable 双主题对比度升级；Docker/CI 便携包加固与 README / 10 张高清截图全面焕新。
- **`v0.5.1` (2026-11-23)**：路由按需懒加载、步骤条真实进度驱动、空状态引导与 1200px 溢出修复。
- **`v0.5.0` (2026-11-20)**：Impeccable 深色工坊设计系统、跨页动态任务胶囊、Lightbox 键盘预览与小红书多账号管理。

完整变更记录请查看 **[CHANGELOG.md](./CHANGELOG.md)**。

---

## 常见问题 (FAQ)

<details>
<summary><b>1. 为什么设置页修改图片或文本服务商后不需要重启服务？</b></summary>

v0.6.0 起前后端均已接入配置原子落盘与动态服务解析机制。通过 Web 设置页保存、激活服务商或点击「重载配置文件」后，文本、生图与搜索实例会在下一次请求时即时读取最新配置。若你直接在磁盘编辑了 YAML，点击「本地配置与安全 → 重载配置文件」即可生效。

</details>

<details>
<summary><b>2. 如何在配置文件中通过环境变量注入 API Key 而不明文写入磁盘？</b></summary>

你可以在 `text_providers.yaml` / `image_providers.yaml` 中使用 `${YOUR_API_KEY}` 占位符，并在 `.env` 或系统环境变量中提供对应值。v0.6.0 后端已实现原始文档读写保护，在 Web 端修改其他非密钥字段或执行「载入推荐预设」时，不会把 `${ENV_VAR}` 展开为明文覆盖写回文件。

</details>

<details>
<summary><b>3. 使用便携包运行 <code>./start.sh</code> 或 <code>start.bat</code> 时提示找不到 <code>uv</code> 或依赖？</b></summary>

推荐先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，便携包已内置 `uv.lock`，首次运行会自动创建隔离环境并按锁文件极速安装依赖；若仅安装系统 Python 3.9+，也可先执行 `pip install -e .` 后再运行启动脚本。

</details>

<details>
<summary><b>4. 批量生成图片耗时较长或个别页失败怎么办？</b></summary>

批量并发出图耗时取决于外部模型接口的响应速度与限流配额。出图期间可自由浏览其他页面，顶部悬浮进度胶囊会实时播报进度；若个别页因上游超时失败，系统会按 `IMAGE_RETRY_COUNT` 自动重试，成片页也支持针对单张卡片一键「重绘此页」。

</details>

<details>
<summary><b>5. 安全与隐私提示</b></summary>

请勿将包含个人 API Key、`.env`、`*_providers.yaml`、`cookies.json` 或 `data/redink.db` 的本地运行文件提交到任何公开代码仓库；若部署在公网或多人内网，请务必配置 `REDINK_AUTH_TOKEN` 启用接口访问令牌认证。

</details>

---

## 开源协议

本项目沿用原项目协议，采用 **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)** 知识共享署名-非商业性使用-相同方式共享 4.0 国际许可协议开源：

- **你可以自由地**：用于个人学习、研究与创作；在任意媒介以任何形式共享本项目；基于本项目进行修改与二次创作。
- **你必须遵守**：**署名**（保留对原始项目及本项目的清晰署名与链接）、**非商业性使用**（不得用于商业用途）、**相同方式共享**（二次修改须以相同协议开源）。

---

## 致谢

- **[HisMax/RedInk](https://github.com/HisMax/RedInk)**：本项目衍生的原始开源仓库，由衷感谢原作者卓越的创意与早期工程设计。
- **[xpzouying/xiaohongshu-mcp](https://github.com/xpzouying/xiaohongshu-mcp)**：提供稳定的小红书本地 MCP 自动化发布能力。

---

<div align="center">

**RedInk (红墨)** · 让 AI 帮创作者释放无限可能

</div>
