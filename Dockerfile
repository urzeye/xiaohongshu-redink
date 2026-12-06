# ============================================
# RedInk (xiaohongshu-redink) AI图文生成器 - Docker 镜像
# ============================================

# 阶段1: 构建前端
FROM node:22-slim AS frontend-builder

WORKDIR /app/frontend

# 安装 pnpm
RUN npm install -g pnpm

# 复制前端依赖文件
COPY frontend/package.json frontend/pnpm-lock.yaml ./

# 安装依赖
RUN pnpm install --frozen-lockfile

# 复制前端源码
COPY frontend/ ./

# 构建前端
RUN pnpm build

# ============================================
# 阶段2: 最终镜像
FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv
RUN pip install --no-cache-dir uv

# 复制 Python 项目配置
COPY pyproject.toml uv.lock* ./

# 安装 Python 依赖
RUN uv sync --no-dev

# 复制后端代码与数据库迁移配置
COPY backend/ ./backend/
COPY alembic.ini ./

# 复制空白配置文件模板（运行时自动读取或由挂载配置覆盖）
COPY text_providers.yaml.example image_providers.yaml.example search_providers.yaml.example ./

# 仅复制内置默认模板，避免打包本地敏感运行数据
COPY data/template.json ./data/template.json

# 从构建阶段复制前端产物
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# 创建运行数据目录
RUN mkdir -p data output history logs

# 设置环境变量
ENV APP_ENV=production
ENV REDINK_DEBUG=false
ENV REDINK_HOST=0.0.0.0
ENV REDINK_PORT=12398

# 暴露端口
EXPOSE 12398

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:12398/api/health')" || exit 1

# 启动命令
CMD ["uv", "run", "python", "-m", "backend.app"]
