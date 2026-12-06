<template>
  <div class="container home-container">
    <!-- 图片网格轮播背景 -->
    <ShowcaseBackground />

    <!-- Hero Area -->
    <div class="hero-section">
      <div class="hero-content">
        <h1 class="page-title">灵感一触即发</h1>
        <p class="page-subtitle">
          输入选题或创意灵感，智能规划大纲并批量渲染 3:4 原生爆款图文卡片
        </p>
      </div>

      <div v-if="appliedTemplate" class="template-applied-banner">
        <div class="banner-left">
          <div class="banner-icon">
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
            >
              <path d="M20 7h-9"></path>
              <path d="M14 17H5"></path>
              <circle cx="17" cy="17" r="3"></circle>
              <circle cx="7" cy="7" r="3"></circle>
            </svg>
          </div>
          <div class="banner-text">
            <div class="banner-title">
              已载入模板：{{ appliedTemplate.title }}
            </div>
            <div class="banner-sub">
              分类：{{ appliedTemplate.category }} · 将承接此模板的排版与视觉风格
            </div>
          </div>
        </div>

        <div class="banner-actions">
          <button type="button" class="banner-btn" @click="openTemplateMarket">
            切换模板
          </button>
          <button type="button" class="banner-btn ghost" @click="clearTemplate">
            取消使用
          </button>
        </div>
      </div>

      <!-- 主题输入组合框 -->
      <ComposerInput
        ref="composerRef"
        v-model="topic"
        :loading="loading"
        :search-provider-enabled="searchProviderEnabled"
        :search-provider="searchProvider"
        :search-provider-options="searchProviderOptions"
        :page-count="pageCount"
        :enable-search="enableSearch"
        @update:pageCount="handlePageCountChange"
        @update:enableSearch="handleEnableSearchChange"
        @update:searchProvider="handleSearchProviderChange"
        @generate="handleGenerate"
        @imagesChange="handleImagesChange"
        @urlContentChange="handleUrlContentChange"
      />
    </div>

    <!-- 版权信息 -->
    <div class="page-footer">
      <div class="footer-tip">RedInk (红墨) · 让传播不再需要门槛，让创作从未如此简单</div>
      <div class="footer-copyright">© 2026 RedInk (xiaohongshu-redink)</div>
      <div class="footer-license">
        Licensed under
        <a
          href="https://creativecommons.org/licenses/by-nc-sa/4.0/"
          target="_blank"
          rel="noopener noreferrer"
          >CC BY-NC-SA 4.0</a
        >
      </div>
    </div>

    <!-- 错误提示 -->
    <div v-if="error" class="error-toast">
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <circle cx="12" cy="12" r="10"></circle>
        <line x1="12" y1="8" x2="12" y2="12"></line>
        <line x1="12" y1="16" x2="12.01" y2="16"></line>
      </svg>
      <span class="error-text">{{ error }}</span>
      <button
        class="error-toast-close"
        @click="error = ''"
        aria-label="关闭提示"
      >
        ✕
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useGeneratorStore } from "../stores/generator";
import {
  API_BASE_URL,
  getAccessToken,
  getSearchStatus,
  getConfig,
  getTemplateDetail,
  type Config,
  type OutlineStreamFinishEvent,
  type OutlineStreamParams,
  type Page,
  type ScrapeResult,
  type TemplateItem,
} from "../api";

// 引入组件
import ShowcaseBackground from "../components/home/ShowcaseBackground.vue";
import ComposerInput from "../components/home/ComposerInput.vue";

const router = useRouter();
const route = useRoute();
const store = useGeneratorStore();

// 状态
const topic = ref("");
const loading = ref(false);
const error = ref("");
interface ComposerInputRef {
  clearPreviews: () => void;
  clearUrlState?: () => void;
}
const composerRef = ref<ComposerInputRef | null>(null);

// 上传的图片文件
const uploadedImageFiles = ref<File[]>([]);
// 搜索服务可用状态
const searchProviderEnabled = ref(false);
const searchProvider = ref("auto");
const searchProviderOptions = ref<Array<{ label: string; value: string }>>([
  { label: "跟随默认", value: "auto" },
]);
const urlContent = ref<ScrapeResult | null>(null);
const appliedTemplate = ref<TemplateItem | null>(null);
const pageCount = ref(5);
const enableSearch = ref(true);

let templateRequestSeq = 0;
let isComponentAlive = true;
let outlineAbortController: AbortController | null = null;

const SEARCH_PROVIDER_LABELS: Record<string, string> = {
  bing: "Bing (Local)",
  firecrawl: "Firecrawl",
  exa: "Exa",
  tavily: "Tavily",
  perplexity: "Perplexity",
};

function formatSearchProviderLabel(name: string, provider: any): string {
  const normalizedName = String(name || "").trim();
  const type = String(provider?.type || normalizedName)
    .trim()
    .toLowerCase();
  const typeLabel = SEARCH_PROVIDER_LABELS[type] || type || normalizedName;

  if (!normalizedName || normalizedName === type) {
    return typeLabel;
  }
  return `${normalizedName} (${typeLabel})`;
}

function isSearchProviderReady(name: string, provider: any): boolean {
  if (!provider || !provider.enabled) {
    return false;
  }
  const type = String(provider.type || name)
    .trim()
    .toLowerCase();
  if (["exa", "tavily", "perplexity"].includes(type)) {
    return !!(provider._has_api_key || provider.api_key_masked);
  }
  return true;
}

function updateSearchProviderOptions(
  searchConfig: Config["search"] | undefined,
) {
  const providers = searchConfig?.providers || {};
  const activeProvider = String(searchConfig?.active_provider || "").trim();

  const available = Object.entries(providers)
    .filter(([name, provider]) => isSearchProviderReady(name, provider))
    .map(([name, provider]) => ({
      value: name,
      label: formatSearchProviderLabel(name, provider),
    }));

  const activeLabel = available.find(
    (item) => item.value === activeProvider,
  )?.label;
  searchProviderOptions.value = [
    {
      value: "auto",
      label: activeLabel ? `跟随默认（${activeLabel}）` : "跟随默认",
    },
    ...available,
  ];

  if (
    searchProvider.value !== "auto" &&
    !available.some((item) => item.value === searchProvider.value)
  ) {
    searchProvider.value = "auto";
  }
}

async function checkSearchStatus() {
  const [result, configResult] = await Promise.all([
    getSearchStatus(),
    getConfig(),
  ]);
  searchProviderEnabled.value =
    result.success && !!result.enabled && !!result.configured;

  if (configResult.success && configResult.config?.search) {
    updateSearchProviderOptions(configResult.config.search);
    return;
  }

  searchProviderOptions.value = [{ label: "跟随默认", value: "auto" }];
  searchProvider.value = "auto";
}

async function applyTemplateById(templateId: string) {
  const reqId = ++templateRequestSeq;
  const result = await getTemplateDetail(templateId);
  if (reqId !== templateRequestSeq) return;

  if (result.success && result.template) {
    appliedTemplate.value = result.template;
    error.value = "";
  } else {
    appliedTemplate.value = null;
    error.value = result.error || "模板加载失败，请重试";
  }
}

function openTemplateMarket() {
  router.push("/templates");
}

function clearTemplate() {
  appliedTemplate.value = null;
  const query = { ...route.query };
  delete query.template_id;
  router.replace({ path: "/redbook", query });
}

/**
 * 处理图片变化
 */
function handleImagesChange(images: File[]) {
  uploadedImageFiles.value = images;
}

function handleUrlContentChange(content: ScrapeResult | null) {
  urlContent.value = content;
}

function handlePageCountChange(value: number) {
  if (!Number.isFinite(value)) {
    pageCount.value = 5;
    return;
  }
  pageCount.value = Math.max(1, Math.min(15, Math.trunc(value)));
}

function handleEnableSearchChange(value: boolean) {
  enableSearch.value = !!value;
}

function handleSearchProviderChange(value: string) {
  searchProvider.value = value || "auto";
}

function buildTopicWithPageCount(rawTopic: string, totalPages: number): string {
  const normalizedPages = Math.max(1, Math.min(15, Math.trunc(totalPages)));
  return (
    `${rawTopic}\n\n` +
    `【页数要求】必须严格生成 ${normalizedPages} 页（包括封面和总结页），总计 ${normalizedPages} 页，不得多也不得少。`
  );
}

/**
 * 兜底解析大纲文本，避免后端偶发缺失 pages 时阻断流程。
 */
function parsePagesFromRawOutline(rawOutline: string): Page[] {
  const raw = String(rawOutline || "")
    .replace(/\r\n/g, "\n")
    .trim();
  if (!raw) return [];

  const chunks = raw
    .split(/\n?\s*<page>\s*\n?/gi)
    .map((item) => item.trim())
    .filter(Boolean);

  if (chunks.length === 0) return [];

  return chunks.map((content, index) => {
    let type: "cover" | "content" | "summary" = "content";
    if (index === 0) type = "cover";
    else if (index === chunks.length - 1) type = "summary";

    return {
      index,
      type,
      content,
    };
  });
}

/**
 * 支持 AbortController 的大纲流式生成请求（切走页面时自动中断底层 SSE 流）
 */
async function streamOutlineWithAbort(
  params: OutlineStreamParams,
  signal: AbortSignal,
): Promise<OutlineStreamFinishEvent> {
  const { topic: reqTopic, images, sourceContent, templateRef, enableSearch: reqSearch, searchProvider: reqProvider } = params;
  const token = getAccessToken();
  const headers: Record<string, string> = token
    ? { Authorization: `Bearer ${token}` }
    : {};

  let body: FormData | string;
  if (images && images.length > 0) {
    const formData = new FormData();
    formData.append("topic", reqTopic);
    formData.append("enable_search", String(!!reqSearch));
    if (sourceContent) formData.append("source_content", sourceContent);
    if (templateRef) formData.append("template_ref", JSON.stringify(templateRef));
    if (reqProvider) formData.append("search_provider", reqProvider);
    images.forEach((file) => formData.append("images", file));
    body = formData;
  } else {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify({
      topic: reqTopic,
      enable_search: !!reqSearch,
      source_content: sourceContent || undefined,
      template_ref: templateRef || undefined,
      search_provider: reqProvider || undefined,
    });
  }

  const response = await fetch(`${API_BASE_URL}/outline/stream`, {
    method: "POST",
    headers,
    body,
    signal,
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("无法读取响应流");
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let currentEventType = "message";
  let currentDataLines: string[] = [];
  let finalResult: OutlineStreamFinishEvent | null = null;

  const dispatchEvent = () => {
    if (currentDataLines.length === 0) {
      currentEventType = "message";
      return;
    }
    const rawData = currentDataLines.join("\n").trim();
    currentDataLines = [];
    if (!rawData) {
      currentEventType = "message";
      return;
    }
    try {
      const parsed = JSON.parse(rawData);
      if (currentEventType === "finish") {
        finalResult = parsed as OutlineStreamFinishEvent;
      } else if (currentEventType === "error") {
        finalResult = {
          success: false,
          error: parsed?.error || "生成大纲失败",
        };
      }
    } catch (e) {
      console.error("解析大纲 SSE 数据失败:", e);
    } finally {
      currentEventType = "message";
    }
  };

  const consumeBuffer = (flushRemaining: boolean) => {
    let newlineIndex = buffer.indexOf("\n");
    while (newlineIndex >= 0) {
      let line = buffer.slice(0, newlineIndex);
      buffer = buffer.slice(newlineIndex + 1);
      if (line.endsWith("\r")) line = line.slice(0, -1);

      if (!line.trim()) {
        dispatchEvent();
      } else if (line.startsWith("event:")) {
        currentEventType = line.slice(6).trim() || "message";
      } else if (line.startsWith("data:")) {
        currentDataLines.push(line.slice(5).trimStart());
      }
      newlineIndex = buffer.indexOf("\n");
    }

    if (flushRemaining) {
      if (buffer.length > 0) {
        let line = buffer;
        buffer = "";
        if (line.endsWith("\r")) line = line.slice(0, -1);
        if (line.startsWith("event:")) {
          currentEventType = line.slice(6).trim() || "message";
        } else if (line.startsWith("data:")) {
          currentDataLines.push(line.slice(5).trimStart());
        }
      }
      dispatchEvent();
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (value) {
      buffer += decoder.decode(value, { stream: true });
      consumeBuffer(false);
    }
    if (done) {
      buffer += decoder.decode();
      consumeBuffer(true);
      break;
    }
  }

  return finalResult || { success: false, error: "未收到大纲生成结果" };
}

/**
 * 生成大纲
 */
async function handleGenerate() {
  if (loading.value) return;
  const rawTopic = topic.value.trim();
  if (!rawTopic) return;

  loading.value = true;
  error.value = "";
  outlineAbortController?.abort();
  const controller = new AbortController();
  outlineAbortController = controller;

  try {
    const imageFiles = uploadedImageFiles.value;
    const sourceContent = urlContent.value?.success
      ? urlContent.value.data?.content
      : undefined;
    const topicForOutline = buildTopicWithPageCount(rawTopic, pageCount.value);
    const templateRef = appliedTemplate.value
      ? {
          id: appliedTemplate.value.id,
          title: appliedTemplate.value.title,
          category: appliedTemplate.value.category,
          description: appliedTemplate.value.description,
          prompt: appliedTemplate.value.prompt,
          stylePrompt: appliedTemplate.value.stylePrompt,
          tags: appliedTemplate.value.tags,
        }
      : undefined;

    const result = await streamOutlineWithAbort(
      {
        topic: topicForOutline,
        images: imageFiles.length > 0 ? imageFiles : undefined,
        sourceContent,
        templateRef,
        enableSearch: enableSearch.value,
        searchProvider:
          enableSearch.value && searchProvider.value !== "auto"
            ? searchProvider.value
            : undefined,
      },
      controller.signal,
    );

    if (!isComponentAlive || controller.signal.aborted) {
      return;
    }

    const resolvedOutline = result.outline || "";
    const resolvedPages =
      Array.isArray(result.pages) && result.pages.length > 0
        ? result.pages
        : parsePagesFromRawOutline(resolvedOutline);

    if (
      result.success &&
      (resolvedPages.length > 0 || !!resolvedOutline.trim())
    ) {
      // 新主题成功生成大纲后，先清空旧任务上下文，避免复用历史图片/任务ID。
      store.resetGenerationContext();

      // 设置主题和大纲到 store
      store.setTopic(rawTopic);
      store.setOutline(resolvedOutline, resolvedPages);

      // 保存用户上传的图片到 store
      if (imageFiles.length > 0) {
        store.userImages = imageFiles;
      } else {
        store.userImages = [];
      }

      // 清理 ComposerInput 的预览
      composerRef.value?.clearPreviews();
      composerRef.value?.clearUrlState?.();
      uploadedImageFiles.value = [];
      urlContent.value = null;

      // 启动 store 级互斥落库（OutlineView 将复用同一 Promise，彻底避免双写）
      void store.ensureHistoryRecord(rawTopic, {
        raw: resolvedOutline,
        pages: resolvedPages,
      });

      // 仅在组件仍存活且停留在当前页时跳转，避免用户切走后被强行拉回
      if (isComponentAlive && route.path === "/redbook") {
        void router.push("/redbook/outline");
      }
    } else {
      error.value = result.error || "生成大纲失败";
    }
  } catch (err: any) {
    if (err?.name === "AbortError" || !isComponentAlive) {
      return;
    }
    error.value = err.message || "网络错误，请重试";
  } finally {
    if (outlineAbortController === controller) {
      outlineAbortController = null;
    }
    loading.value = false;
  }
}

onMounted(() => {
  isComponentAlive = true;
  checkSearchStatus();
});

onBeforeUnmount(() => {
  isComponentAlive = false;
  outlineAbortController?.abort();
  outlineAbortController = null;
});

watch(
  () => route.query.template_id,
  (value) => {
    const templateId = Array.isArray(value) ? value[0] : value;
    if (templateId && typeof templateId === "string") {
      applyTemplateById(templateId);
    } else {
      appliedTemplate.value = null;
    }
  },
  { immediate: true },
);
</script>

<style scoped>
.home-container {
  max-width: 1100px;
  width: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  margin: 0 auto;
  position: relative;
  z-index: 1;
}

/* Hero Section - 深色模式优化 */
.hero-section {
  text-align: center;
  margin: auto 0; /* 垂直居中核心窗体 */
  padding: 56px 64px;
  animation: fadeIn 0.6s ease-out;
  background: var(--bg-card);
  border-radius: var(--radius-xl);
  border: 1px solid var(--border-color);
}

.hero-content {
  margin-bottom: 40px;
}

.prompt-config-card {
  margin-top: 20px;
  padding: 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  text-align: left;
}

.prompt-config-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}

.prompt-config-desc {
  margin-top: 6px;
  font-size: 12px;
  color: var(--text-sub);
}

.prompt-config-grid {
  margin-top: 12px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.prompt-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.prompt-field label {
  font-size: 12px;
  color: var(--text-sub);
}

.prompt-field textarea {
  width: 100%;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-main);
  padding: 10px 12px;
  resize: vertical;
  font-size: 13px;
  line-height: 1.45;
}

.prompt-field textarea:focus {
  outline: none;
  border-color: var(--primary);
}

.template-applied-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
  padding: 14px 16px;
  border: 1px solid var(--primary);
  border-radius: var(--radius-md);
  background: var(--primary-fade);
}

.banner-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.banner-icon {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--primary);
  color: var(--primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--primary-light);
}

.banner-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}

.banner-sub {
  font-size: 12px;
  color: var(--text-sub);
  margin-top: 2px;
}

.banner-actions {
  display: flex;
  gap: 8px;
}

.banner-btn {
  border: 1px solid var(--primary);
  background: var(--primary);
  color: var(--text-on-primary);
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.banner-btn:hover {
  opacity: 0.92;
}

.banner-btn.ghost {
  background: transparent;
  color: var(--primary);
}

.hero-content {
  margin-bottom: 28px;
}

.hero-content .page-title {
  font-size: 36px;
  font-weight: 800;
  letter-spacing: -0.025em;
  color: var(--text-main);
  text-wrap: balance;
}

.hero-content .page-subtitle {
  font-size: 16px;
  color: var(--text-sub);
  margin-top: 10px;
  line-height: 1.6;
  text-wrap: pretty;
}

/* Page Footer */
.page-footer {
  text-align: center;
  padding: 0 0 16px;
  margin-top: 0;
}

.footer-copyright {
  font-size: var(--small-size);
  color: var(--text-main);
  font-weight: 500;
  margin-bottom: 8px;
}

.footer-copyright a {
  color: var(--primary);
  text-decoration: none;
  font-weight: 600;
}

.footer-copyright a:hover {
  color: var(--primary-hover);
}

.footer-license {
  font-size: var(--caption-size);
  color: var(--text-secondary);
}

.footer-license a {
  color: var(--text-sub);
  text-decoration: none;
}

.footer-license a:hover {
  color: var(--primary);
}

.footer-tip {
  margin-bottom: 8px;
  color: var(--text-sub);
}

/* Animations */
@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 错误 Toast 提示 */
.error-toast {
  position: fixed;
  bottom: 32px;
  left: 50%;
  transform: translateX(-50%);
  background: var(--bg-card);
  border: 1px solid var(--color-error-border, rgba(239, 68, 68, 0.4));
  color: var(--text-main);
  padding: 12px 20px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  gap: 12px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4), 0 0 16px rgba(239, 68, 68, 0.15);
  z-index: 1000;
  animation: slideUpToast 0.3s cubic-bezier(0.16, 1, 0.3, 1);
  max-width: min(560px, 92vw);
}

.error-toast svg {
  color: var(--color-error);
  flex-shrink: 0;
}

.error-text {
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-main);
}

.error-toast-close {
  background: transparent;
  border: none;
  color: var(--text-sub);
  cursor: pointer;
  padding: 4px 8px;
  margin-left: auto;
  border-radius: var(--radius-xs);
  transition: all var(--transition-fast);
  font-size: 13px;
}

.error-toast-close:hover {
  color: var(--text-main);
  background: var(--bg-hover);
}

@keyframes slideUpToast {
  from {
    opacity: 0;
    transform: translate(-50%, 16px);
  }
  to {
    opacity: 1;
    transform: translate(-50%, 0);
  }
}

@media (max-width: 900px) {
  .template-applied-banner {
    flex-direction: column;
    align-items: flex-start;
  }

  .prompt-config-grid {
    grid-template-columns: 1fr;
  }
}
</style>
