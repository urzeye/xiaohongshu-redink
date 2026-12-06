# RedInk 统一架构设计文档（v0.6.0）

> 本文档基于 RedInk v0.6.0 实际代码库编写，描述「小红书 AI 爆款图文引擎」与「概念可视化蓝图引擎」在端口适配器（Hexagonal / Layered）架构下的统一实现。

---

## 1. 架构目标与核心原则

- **双核统一平台**：将「小红书图文流水线 (`RedBookPipeline`)」与「概念可视化流水线 (`ConceptPipeline`)」统一于一套前后端应用与任务模型中。
- **端口与适配器解耦**：核心业务通过 `domain/ports/` 抽象外部依赖（配置存储、历史仓储、异步图片任务仓储、生图提供方、MCP 发布网关、联网搜索服务），便于在本地 SQLite/YAML 与云端 Supabase 间无缝切换。
- **本地优先与生产级可靠**：默认零外部依赖，采用 SQLite WAL 模式 + YAML 进程内锁原子写（`os.replace`），辅以路径穿越防护、SSRF 防护、API 脱敏保护与配置免重启热重载。
- **可扩展知识与模板资产**：统一管理 34 项理论框架、13 种图表类型、5 套视觉风格与 273 款小红书爆款模板。

---

## 2. 整体分层架构

```text
┌──────────────────────────────────────────────────────────────────────┐
│                   Frontend (Vue 3 + TypeScript + Pinia)              │
│   落地双核页 · 小红书工坊 · 模板市集 · 概念蓝图 · 知识库 · 历史 · 设置  │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ REST / SSE (Bearer Token 可选)
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│             Bootstrap & HTTP Layer (bootstrap/ · routes/)            │
│   Flask Factory · CORS/Limiter · Auth · 12 组子蓝图 · 统一响应封装     │
└──────────────────────────────────┬───────────────────────────────────┘
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                   Application Layer (application/)                   │
│  ┌─────────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │ Application Services│  │    Pipelines     │  │   Skills & Core  │ │
│  │ (12 个用例编排服务)  │  │ RedBook/Concept  │  │ Analyze/Design.. │ │
│  └──────────┬──────────┘  └────────┬─────────┘  └────────┬─────────┘ │
└─────────────┼──────────────────────┼─────────────────────┼───────────┘
              │                      │                     │
              ▼                      ▼                     ▼
┌──────────────────────────────────────────────────────────────────────┐
│                     Domain Ports (domain/ports/)                     │
│  ConfigStore · HistoryRepo · ImageJobRepo · ImageProvider · Publish  │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ 实现 (Adapters)
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│         Infrastructure, Config & Knowledge (infrastructure/)         │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ │
│  │ Persistence  │ │ Generators & │ │ MCP Gateway  │ │  Config &    │ │
│  │ SQLite/Alemb │ │ Text/Search  │ │ (xhs-mcp)    │ │  Knowledge   │ │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 3. 真实后端目录结构

```text
backend/
├── app.py                              # 应用入口（python -m backend.app）
├── middleware.py                       # 鉴权 (@require_auth) 等中间件
│
├── bootstrap/                          # 应用装配与运行时基础设施
│   ├── container.py                    # 依赖注入容器（服务/仓储/网关装配）
│   ├── flask_factory.py                # Flask 应用工厂、CORS、限流、SPA 静态托管与 404 处理
│   ├── settings.py                     # 环境变量与 pyproject 元信息解析
│   ├── logging.py                      # 结构化日志配置
│   ├── tracing.py                      # 请求追踪上下文
│   └── ssl_compat.py                   # 跨平台 SSL 证书兼容
│
├── routes/                             # HTTP / SSE 路由蓝图层（统一挂载于 /api）
│   ├── __init__.py                     # create_api_blueprint() 汇总注册 12 组子蓝图
│   ├── outline_routes.py               # 大纲生成与 AI 对话修订
│   ├── content_routes.py               # 标题/正文/标签生成
│   ├── image_routes.py                 # 图片生成、单页重绘与静态读取
│   ├── image_job_routes.py             # 异步图片任务状态查询与轮询
│   ├── pipeline_routes.py              # 统一双核流水线 SSE 流式执行
│   ├── concept_routes.py               # 概念可视化分析与出图
│   ├── knowledge_routes.py             # 理论框架/图表类型/视觉风格 CRUD
│   ├── template_routes.py              # 273 款爆款模板检索与分类
│   ├── history_routes.py               # 图文与概念图历史管理
│   ├── publish_routes.py               # 小红书多账号与 MCP 发布
│   ├── search_routes.py                # 联网搜索与网页正文抓取
│   ├── config_routes.py                # 系统设置、探活、元信息与热重载
│   └── utils.py                        # 路由公共工具
│
├── interfaces/http/                    # HTTP 接口协议封装
│   └── response.py                     # 标准化 JSON 响应构建器
│
├── application/                        # 应用编排层
│   ├── core/                           # 流水线/技能/客户端抽象基类与事件模型
│   │   ├── base_skill.py
│   │   ├── base_pipeline.py
│   │   ├── base_client.py
│   │   └── events.py
│   ├── pipelines/                      # 业务流水线编排
│   │   ├── redbook_pipeline.py         # 小红书图文流水线（支持取消）
│   │   └── concept_pipeline.py         # 概念可视化流水线（支持取消与 REDINK_DATA_DIR）
│   ├── skills/                         # 原子技能实现
│   │   ├── analyze.py / design.py / generate.py
│   │   ├── redbook/                    # outline / content 等小红书技能
│   │   └── concept/                    # map_framework / discover 等概念图技能
│   └── services/                       # 用例级 Application Services
│       ├── outline_application_service.py
│       ├── content_application_service.py
│       ├── image_generation_application_service.py
│       ├── image_job_application_service.py
│       ├── pipeline_application_service.py
│       ├── history_application_service.py
│       ├── concept_history_service.py
│       ├── publish_application_service.py
│       ├── knowledge_application_service.py
│       ├── template_application_service.py
│       ├── search_application_service.py
│       └── provider_config_service.py
│
├── domain/ports/                       # 领域抽象端口（Port 接口定义）
│   ├── config_store_port.py
│   ├── history_repository_port.py
│   ├── image_job_repository_port.py
│   ├── image_provider_port.py
│   ├── publish_gateway_port.py
│   ├── publish_repository_port.py
│   └── search_provider_port.py
│
├── infrastructure/                     # 基础设施与外部适配器层
│   ├── persistence/                    # SQLAlchemy 2.0 模型、SQLite WAL 会话与仓储实现
│   │   ├── base.py / models.py / session.py / repository_factory.py
│   │   ├── history_repository.py / concept_repository.py
│   │   └── image_job_repository.py / publish_repository.py
│   ├── generators/                     # 图像生成适配器（image_api/google_genai/dashscope/modelscope/replicate）
│   ├── clients/                        # 统一文本/图像客户端工厂 (factory.py, text/, image/)
│   ├── gateways/                       # 发布网关实现 (publish_mcp_gateway.py)
│   ├── history/ & concept_history/     # 本地与 Supabase 历史存储适配器
│   └── services/                       # 底层领域服务实现（account_manager、search_service、image、publish 等）
│
├── config/                             # 系统配置管理
│   ├── settings.py                     # 单入口 .env 加载与配置解析
│   └── service.py                      # 脱敏、原始 YAML 保留 ${ENV_VAR} 写盘、meta 元信息与热重载
│
├── knowledge/                          # 内置知识库（34 框架 · 13 图表 · 5 视觉风格）
│   ├── __init__.py                     # KnowledgeRegistry 单例注册中心
│   ├── frameworks/                     # 理论框架 YAML
│   ├── chart_types/                    # 图表类型 YAML
│   └── visual_styles/                  # 视觉风格 YAML
│
├── prompts/                            # 提示词模板文件
├── migrations/                         # Alembic 迁移脚本与 Supabase SQL 初始化脚本
└── utils/                              # 跨层基础工具
    ├── file_utils.py                   # 进程内 RLock + os.replace 原子文件写入
    ├── path_safety.py                  # validate_safe_id & resolve_within 路径防穿越
    ├── mcp_manager.py                  # xiaohongshu-mcp 生命周期管理与端口解析
    ├── supabase_client.py              # Supabase SDK / REST 回退客户端
    ├── text_client.py / genai_client.py
    └── image_compressor.py / image_size_helper.py / url_helper.py
```

---

## 4. 核心子系统设计亮点

### 4.1 双核创作流水线

- **小红书图文流水线 (`RedBookPipeline`)**：
  ```text
  主题 (+ 模板 / 联网搜索 / URL 引用) ➔ OutlineSkill ➔ AI 对话修订 ➔ ContentSkill ➔ 并发 ImageJob 生成 ➔ 历史持久化 ➔ MCP 多账号发布
  ```
- **概念可视化流水线 (`ConceptPipeline`)**：
  ```text
  长文 / 观点 ➔ AnalyzeSkill (概念提取) ➔ MapFrameworkSkill (34 框架映射) ➔ DesignSkill (13 图表 + 5 风格) ➔ GenerateImageSkill ➔ 概念历史
  ```
- 两条流水线均通过 SSE 流式回报阶段事件（`progress` / `step_complete` / `finish`），支持取消信号（`CANCELLED`）响应与执行结束后自动清理活跃实例句柄。

### 4.2 配置安全、协议解耦与免重启热重载

- **配置元信息透明 (`GET /api/config`)**：返回只读 `meta` 节点，暴露当前 `storage_mode`、`data_dir`、`.env` 路径、各配置文件落盘位置与来源及环境变量覆盖状态。
- **脱敏与环境变量保护**：写入配置前先通过 `load_raw_document()` 读取未展开原始文档，保留 `${ENV_VAR}` 占位符不落盘明文；拦截 `****` 脱敏串误写回或发送上游探活；支持 `_clear_api_key: true` 显式清空。
- **动态服务解析**：生图、文本与搜索应用服务在执行时动态解析当前生效配置，修改/重载后无需重启后端进程。
- **并发与写盘保护**：所有 YAML、历史索引、账号文件与知识库写入均经 `backend/utils/file_utils.py` 原子替换；SQLite 默认开启 `WAL`、`busy_timeout=5000` 与 `foreign_keys=ON`。

### 4.3 安全纵深防护

- **路径穿越防护**：`backend/utils/path_safety.py` 统一提供 `validate_safe_id` 与 `resolve_within`，约束 `/api/images/*`、历史记录、知识库写入及 `/api/concept/generate*`（禁用客户端传任意 `output_dir`）。
- **SSRF 与外部抓取安全**：`search_service.py` 对目标地址与重定向每一跳实施私网/回环 IP 拦截，强制证书校验并限制流式响应体积上限（5MB）。
- **精准 CORS、鉴权与限流**：按 `urlparse(origin).hostname` 严格校验白名单；可选开启 `REDINK_AUTH_TOKEN` 覆盖含 `/api/config/reload` 在内的写操作接口；全局限流自动豁免健康检查、静态图浏览与任务轮询。

---

## 5. 核心 API 与前端路由概览

### 5.1 后端 API 分组（前缀 `/api`）

| 模块 | 主要端点 | 说明 |
| :--- | :--- | :--- |
| **系统健康与配置** | `GET /api/health`、`GET/POST /api/config`、`POST /api/config/test`、`POST /api/config/reload`、`POST /api/config/reset-defaults` | 健康探测、配置读写与元信息、分类探活、热重载与预设恢复 |
| **小红书创作** | `/api/outline/*`、`/api/content/*`、`/api/images/*`、`/api/image-jobs/*` | 大纲规划修订、正文标签、同步/异步批量并发出图与单页重绘 |
| **联网搜索与模板** | `/api/search/*`、`/api/templates/*` | 5 大搜索服务与 URL 正文提取、273 款模板分类检索 |
| **双核流水线与概念图** | `/api/pipeline/*`、`/api/concept/*`、`/api/knowledge/*` | SSE 统一流水线、概念图生成、34 框架/13 图表/5 风格知识库 |
| **历史与小红书发布** | `/api/history/*`、`/api/publish/*` | 图文/概念历史 CRUD、MCP 服务启停、多账号扫码管理与图文发布 |

### 5.2 前端路由结构（全视图按需懒加载）

```text
/                       → LandingView           （双核模式选择首屏）
/redbook                → HomeView              （小红书选题与联网/模板增强）
/redbook/outline        → OutlineView           （智能大纲分块编辑与 AI 修订）
/redbook/generate       → GenerateView          （批量出图过渡与监控）
/redbook/result/:id?    → ResultView            （3:4 成片画廊、重绘、打包与文案）
/redbook/publish        → PublishView           （MCP 状态、多账号切换与一键直发）
/templates              → TemplateMarketView    （273 款爆款模板市集）
/concept                → ConceptView           （4 步概念可视化蓝图工作流）
/concept/history        → ConceptHistoryView    （概念图历史记录）
/history/:id?           → HistoryView           （统一历史资产统计与直发）
/knowledge              → KnowledgeView         （理论框架/图表/视觉风格知识库）
/settings               → SettingsView          （模型服务 / 联网搜索 / 本地配置与安全）
```

---

*文档版本: v2.0（对齐 RedInk v0.6.0）*  
*更新日期: 2026-12-07*
