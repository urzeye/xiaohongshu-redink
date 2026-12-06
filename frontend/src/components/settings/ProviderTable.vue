<template>
  <!-- 搜索服务商列表 -->
  <div
    v-if="providerCategory === 'search'"
    class="search-provider-list"
  >
    <div
      v-for="(provider, name) in providers"
      :key="name"
      class="search-provider-row"
      :class="{ active: activeProvider === name }"
    >
      <div class="search-provider-main">
        <span
          class="provider-logo"
          :class="`provider-logo-${getProviderType(name, provider)}`"
          aria-hidden="true"
        >
          <svg
            v-if="getProviderType(name, provider) === 'perplexity'"
            viewBox="0 0 24 24"
          >
            <path
              d="M22.3977 7.0896h-2.3106V.0676l-7.5094 6.3542V.1577h-1.1554v6.1966L4.4904 0v7.0896H1.6023v10.3976h2.8882V24l6.932-6.3591v6.2005h1.1554v-6.0469l6.9318 6.1807v-6.4879h2.8882V7.0896zm-3.4657-4.531v4.531h-5.355l5.355-4.531zm-13.2862.0676 4.8691 4.4634H5.6458V2.6262zM2.7576 16.332V8.245h7.8476l-6.1149 6.1147v1.9723H2.7576zm2.8882 5.0404v-3.8852h.0001v-2.6488l5.7763-5.7764v7.0111l-5.7764 5.2993zm12.7086.0248-5.7766-5.1509V9.0618l5.7766 5.7766v6.5588zm2.8882-5.0652h-1.733v-1.9723L13.3948 8.245h7.8478v8.087z"
            />
          </svg>
          <svg
            v-else-if="getProviderType(name, provider) === 'exa'"
            viewBox="0 0 24 24"
          >
            <path d="M5 4h4l3 4 3-4h4l-5 7 5 9h-4l-3-5-3 5H5l5-9z" />
          </svg>
          <svg
            v-else-if="getProviderType(name, provider) === 'tavily'"
            viewBox="0 0 24 24"
          >
            <circle
              cx="12"
              cy="12"
              r="8.5"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
            />
            <path d="m8 14 8-4-4 8-1-3-3-1z" />
          </svg>
          <svg
            v-else-if="getProviderType(name, provider) === 'firecrawl'"
            viewBox="0 0 24 24"
          >
            <path
              d="M12 2c2.8 3.1 4.1 5.1 4.1 7.2 0 1.9-1.2 3.6-3.2 4.8.3-2.2-.5-3.8-2.4-4.8-1 2.7-3.6 3.6-3.6 6.8A5 5 0 0 0 12 21a5 5 0 0 0 5-5c0-5.4-4.5-8.3-5-14Z"
            />
          </svg>
          <svg
            v-else
            viewBox="0 0 24 24"
          >
            <path d="M7 3v17l9-4.6-4.4-3 4.4-3.2L7 3Z" />
          </svg>
        </span>

        <div class="search-provider-text">
          <div class="search-provider-heading">
            <span class="search-provider-name">{{ getProviderDisplayName(name, provider) }}</span>
            <span
              v-if="activeProvider === name"
              class="default-seal-badge"
            >
              当前默认
            </span>
          </div>
          <div class="search-provider-meta">
            <span
              v-if="shouldShowProviderType(name, provider)"
              class="meta-item"
            >
              {{ getProviderTypeLabel(name, provider) }}
            </span>
            <span
              v-if="provider.api_key_masked"
              class="meta-item mono-text"
            >
              {{ provider.api_key_masked }}
            </span>
            <span
              v-else-if="getProviderType(name, provider) === 'bing'"
              class="meta-item"
            >
              免 API Key
            </span>
          </div>
        </div>
      </div>

      <div class="search-provider-actions">
        <span
          class="search-status"
          :class="getSearchStatusMeta(name, provider).className"
        >
          <span
            class="status-dot"
            aria-hidden="true"
          />
          {{ getSearchStatusMeta(name, provider).text }}
        </span>

        <button
          v-if="activeProvider !== name"
          type="button"
          class="btn-activate"
          :disabled="busy || isRowTesting(name)"
          @click="$emit('activate', name)"
        >
          设为默认
        </button>

        <n-tooltip trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="btn-icon"
              :disabled="isRowTesting(name) || busy"
              :aria-label="`测试 ${getProviderDisplayName(name, provider)} 连接`"
              @click="$emit('test', name, provider)"
            >
              <span
                v-if="isRowTesting(name)"
                class="row-spinner"
              />
              <svg
                v-else
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
              </svg>
            </button>
          </template>
          {{ isRowTesting(name) ? '正在测试连接...' : '测试连接' }}
        </n-tooltip>

        <n-tooltip trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="btn-icon"
              :disabled="busy"
              :aria-label="`编辑 ${getProviderDisplayName(name, provider)}`"
              @click="$emit('edit', name, provider)"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
              </svg>
            </button>
          </template>
          编辑配置
        </n-tooltip>

        <n-popconfirm
          v-if="canDelete"
          positive-text="确认删除"
          negative-text="取消"
          @positive-click="$emit('delete', name)"
        >
          <template #trigger>
            <button
              type="button"
              class="btn-icon danger"
              :disabled="busy || isRowTesting(name)"
              :aria-label="`删除 ${getProviderDisplayName(name, provider)}`"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
              </svg>
            </button>
          </template>
          {{
            activeProvider === name
              ? `确定删除当前默认搜索服务「${getProviderDisplayName(name, provider)}」吗？删除后将自动切换至其他可用服务。`
              : `确定删除搜索服务「${getProviderDisplayName(name, provider)}」吗？`
          }}
        </n-popconfirm>
        <n-tooltip
          v-else
          trigger="hover"
        >
          <template #trigger>
            <button
              type="button"
              class="btn-icon danger"
              disabled
              aria-label="至少保留一个搜索服务"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
              </svg>
            </button>
          </template>
          至少需要保留一个搜索服务
        </n-tooltip>
      </div>
    </div>

    <div
      v-if="providerCount === 0"
      class="empty-providers-placeholder"
    >
      <p class="empty-hint">暂无搜索服务配置，可点击右上角「添加服务商」或前往「本地配置与安全」载入推荐预设。</p>
    </div>
  </div>

  <!-- 文本 / 图片模型服务商列表 -->
  <div
    v-else
    class="provider-table-shell"
  >
    <div class="provider-table-scroll">
      <div class="provider-table">
        <div class="table-header">
          <div class="col-status">状态</div>
          <div class="col-name">服务商</div>
          <div class="col-model">模型</div>
          <div class="col-apikey">API Key</div>
          <div class="col-actions">操作</div>
        </div>

        <div
          v-for="(provider, name) in providers"
          :key="name"
          class="table-row"
          :class="{ active: activeProvider === name }"
        >
          <div class="col-status">
            <button
              type="button"
              class="btn-activate"
              :class="{ active: activeProvider === name }"
              :disabled="activeProvider === name || busy"
              @click="$emit('activate', name)"
            >
              {{ activeProvider === name ? '已激活' : '激活' }}
            </button>
          </div>

          <div class="col-name">
            <div class="name-stack">
              <span
                class="table-provider-name"
                :title="name"
              >
                {{ name }}
              </span>
              <span class="protocol-tag">
                {{ getModelProtocolLabel(provider) }}
              </span>
            </div>
          </div>

          <div class="col-model">
            <span class="mobile-field-label">模型</span>
            <span
              class="model-name"
              :title="provider.model || '未设置模型'"
            >
              {{ provider.model || '未设置模型' }}
            </span>
          </div>

          <div class="col-apikey">
            <span class="mobile-field-label">API Key</span>
            <span
              class="apikey-masked"
              :class="{ empty: !hasConfiguredKey(provider) }"
              :title="provider.api_key_masked || '未配置 Key'"
            >
              {{ provider.api_key_masked || '未配置 Key' }}
            </span>
          </div>

          <div class="col-actions">
            <n-tooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="btn-icon"
                  :disabled="isRowTesting(name) || busy"
                  :aria-label="`测试 ${name} 连接`"
                  @click="$emit('test', name, provider)"
                >
                  <span
                    v-if="isRowTesting(name)"
                    class="row-spinner"
                  />
                  <svg
                    v-else
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
                  </svg>
                </button>
              </template>
              {{ isRowTesting(name) ? '正在测试连接...' : '测试连接' }}
            </n-tooltip>

            <n-tooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="btn-icon"
                  :disabled="busy"
                  :aria-label="`编辑 ${name}`"
                  @click="$emit('edit', name, provider)"
                >
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                  </svg>
                </button>
              </template>
              编辑配置
            </n-tooltip>

            <n-popconfirm
              v-if="canDelete"
              positive-text="确认删除"
              negative-text="取消"
              @positive-click="$emit('delete', name)"
            >
              <template #trigger>
                <button
                  type="button"
                  class="btn-icon danger"
                  :disabled="busy || isRowTesting(name)"
                  :aria-label="`删除 ${name}`"
                >
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <polyline points="3 6 5 6 21 6" />
                    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                  </svg>
                </button>
              </template>
              {{
                activeProvider === name
                  ? `确定删除当前激活的服务商「${name}」吗？删除后将自动切换至下一个可用服务商。`
                  : `确定删除服务商「${name}」吗？`
              }}
            </n-popconfirm>
            <n-tooltip
              v-else
              trigger="hover"
            >
              <template #trigger>
                <button
                  type="button"
                  class="btn-icon danger"
                  disabled
                  aria-label="至少保留一个服务商"
                >
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <polyline points="3 6 5 6 21 6" />
                    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                  </svg>
                </button>
              </template>
              至少需要保留一个服务商
            </n-tooltip>
          </div>
        </div>

        <div
          v-if="providerCount === 0"
          class="empty-providers-placeholder"
        >
          <p class="empty-hint">
            暂无配置的服务商。可点击右上角「添加服务商」或前往「本地配置与安全」载入官方推荐预设。
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { NTooltip, NPopconfirm } from 'naive-ui'
import {
  getProtocolShortLabel,
  normalizeProtocolType,
  providerHasKey,
  type Provider
} from '../../composables/useProviderForm'

export type SearchTestStatus = 'idle' | 'testing' | 'success' | 'failed'

const props = withDefaults(defineProps<{
  providers: Record<string, Provider>
  activeProvider: string
  providerCategory?: 'text' | 'image' | 'search'
  searchStatuses?: Record<string, SearchTestStatus>
  testingKeys?: Record<string, boolean>
  busy?: boolean
}>(), {
  providerCategory: 'text',
  searchStatuses: () => ({}),
  testingKeys: () => ({}),
  busy: false
})

defineEmits<{
  (e: 'activate', name: string): void
  (e: 'edit', name: string, provider: Provider): void
  (e: 'delete', name: string): void
  (e: 'test', name: string, provider: Provider): void
}>()

const providerCount = computed(() => Object.keys(props.providers || {}).length)
const canDelete = computed(() => providerCount.value > 1)

const SEARCH_PROVIDER_LABELS: Record<string, string> = {
  perplexity: 'Perplexity',
  exa: 'Exa',
  tavily: 'Tavily',
  firecrawl: 'Firecrawl',
  bing: 'Bing (本地抓取)'
}

function isRowTesting(name: string): boolean {
  return Boolean(props.testingKeys[name] || props.searchStatuses[name] === 'testing')
}

function hasConfiguredKey(provider: Provider): boolean {
  return providerHasKey(provider)
}

function getModelProtocolLabel(provider: Provider): string {
  const category = props.providerCategory === 'image' ? 'image' : 'text'
  return getProtocolShortLabel(normalizeProtocolType(category, provider.type))
}

function getProviderType(name: string, provider: Provider): string {
  return String(provider.type || name).trim().toLowerCase()
}

function getProviderLabel(name: string, provider: Provider): string {
  const providerType = getProviderType(name, provider)
  return SEARCH_PROVIDER_LABELS[providerType] || name
}

function getProviderDisplayName(name: string, provider: Provider): string {
  const normalizedName = String(name || '').trim()
  const providerType = getProviderType(name, provider)
  if (normalizedName.toLowerCase() === providerType) {
    return getProviderLabel(name, provider)
  }
  return normalizedName || getProviderLabel(name, provider)
}

function getProviderTypeLabel(name: string, provider: Provider): string {
  return getProviderLabel(name, provider)
}

function shouldShowProviderType(name: string, provider: Provider): boolean {
  const normalizedName = String(name || '').trim().toLowerCase()
  return normalizedName.length > 0 && normalizedName !== getProviderType(name, provider)
}

/**
 * 诚实展示搜索服务商连通性状态：
 * - 只有真实测试通过后才显示绿色「已连接」；
 * - 未测试时明确区分「已配置（未测试）」与「未配置 Key」，杜绝虚假绿灯误导。
 */
function getSearchStatusMeta(name: string, provider: Provider): { text: string; className: string } {
  if (isRowTesting(name)) {
    return { text: '测试中', className: 'testing' }
  }

  const status = props.searchStatuses[name]
  if (status === 'success') {
    return { text: '已连接', className: 'connected' }
  }
  if (status === 'failed') {
    return { text: '连接失败', className: 'failed' }
  }

  const providerType = getProviderType(name, provider)
  const hasKey = hasConfiguredKey(provider)
  const allowEmptyApiKey = providerType === 'bing' || providerType === 'firecrawl'

  if (!hasKey && !allowEmptyApiKey) {
    return { text: '未配置 Key', className: 'unconfigured' }
  }

  return { text: '已配置（未测试）', className: 'configured' }
}
</script>

<style scoped>
/* ========== 搜索服务商列表 ========== */
.search-provider-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.search-provider-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-elevated);
  transition: border-color var(--transition-fast), background-color var(--transition-fast);
}

.search-provider-row:hover {
  border-color: var(--border-hover);
}

.search-provider-row.active {
  border-color: rgba(255, 36, 66, 0.42);
  background: var(--primary-fade);
}

.search-provider-main {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  flex: 1;
}

.search-provider-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.search-provider-heading {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.search-provider-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
  white-space: nowrap;
}

.default-seal-badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 600;
  color: var(--primary);
  background: var(--primary-light);
  border: 1px solid rgba(255, 36, 66, 0.35);
}

.search-provider-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--text-secondary);
}

.meta-item {
  line-height: 1.3;
}

.mono-text {
  font-family: var(--font-mono);
}

.provider-logo {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-sub);
}

.provider-logo svg {
  width: 17px;
  height: 17px;
  fill: currentColor;
}

.provider-logo-tavily svg {
  fill: none;
}

.provider-logo-perplexity {
  color: var(--color-cyan);
}

.provider-logo-exa {
  color: var(--color-info);
}

.provider-logo-tavily {
  color: var(--color-purple);
}

.provider-logo-firecrawl {
  color: var(--color-rose);
}

.provider-logo-bing {
  color: var(--color-cyan);
}

.search-provider-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.search-status {
  height: 26px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 10px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
  border: 1px solid transparent;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  flex-shrink: 0;
}

.search-status.connected {
  color: var(--color-success);
  background: var(--color-success-bg);
  border-color: var(--color-success-border);
}

.search-status.testing {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: var(--color-warning-border);
}

.search-status.failed {
  color: var(--color-error);
  background: var(--color-error-bg);
  border-color: var(--color-error-border);
}

.search-status.configured {
  color: var(--text-sub);
  background: var(--bg-card);
  border-color: var(--border-color);
}

.search-status.unconfigured {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: var(--color-warning-border);
}

/* ========== 模型服务商表格 ========== */
.provider-table-shell {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-card);
  overflow: hidden;
}

.provider-table-scroll {
  overflow-x: auto;
  width: 100%;
}

.provider-table {
  min-width: 640px;
}

.table-header {
  display: grid;
  grid-template-columns: 88px minmax(120px, 0.95fr) minmax(136px, 1.2fr) minmax(124px, 0.95fr) 124px;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-elevated);
  border-bottom: 1px solid var(--border-color);
  font-size: var(--caption-size);
  font-weight: 600;
  color: var(--text-sub);
  letter-spacing: 0.04em;
}

.table-row {
  display: grid;
  grid-template-columns: 88px minmax(120px, 0.95fr) minmax(136px, 1.2fr) minmax(124px, 0.95fr) 124px;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-color);
  align-items: center;
  transition: background-color var(--transition-fast);
}

.table-header > div,
.table-row > div {
  min-width: 0;
}

.table-row:last-child {
  border-bottom: none;
}

.table-row:hover {
  background: var(--bg-hover);
}

.table-row.active {
  background: var(--primary-fade);
}

.mobile-field-label {
  display: none;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 3px;
}

.name-stack {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.table-provider-name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.protocol-tag {
  display: inline-block;
  width: fit-content;
  max-width: 100%;
  font-size: 11px;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.model-name {
  display: inline-block;
  max-width: 100%;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-sub);
  background: var(--bg-input);
  padding: 4px 8px;
  border-radius: var(--radius-xs);
  border: 1px solid var(--border-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: middle;
}

.apikey-masked {
  display: block;
  font-size: 12px;
  font-family: var(--font-mono);
  color: var(--text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.apikey-masked.empty {
  font-family: var(--font-family);
  font-weight: 500;
  color: var(--color-warning);
}

.col-actions {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
  align-items: center;
}

.btn-activate {
  min-height: 32px;
  padding: 5px 12px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 600;
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  cursor: pointer;
  transition: border-color var(--transition-fast), color var(--transition-fast), background-color var(--transition-fast);
  white-space: nowrap;
}

.btn-activate:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
  background: var(--primary-fade);
}

.btn-activate.active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
  cursor: default;
}

.btn-activate:disabled:not(.active) {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-icon {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: border-color var(--transition-fast), color var(--transition-fast), background-color var(--transition-fast);
}

.btn-icon:hover:not(:disabled) {
  border-color: var(--border-hover);
  color: var(--text-main);
  background: var(--bg-card);
}

.btn-icon.danger:hover:not(:disabled) {
  border-color: var(--color-error-border);
  color: var(--color-error);
  background: var(--color-error-bg);
}

.btn-icon:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.row-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid var(--border-hover);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: table-spin 0.8s linear infinite;
}

@keyframes table-spin {
  to {
    transform: rotate(360deg);
  }
}

.empty-providers-placeholder {
  padding: 36px 20px;
  text-align: center;
  color: var(--text-sub);
  font-size: 13px;
}

.empty-hint {
  margin: 0;
  line-height: 1.6;
}

/* ========== 移动端卡片式布局（保留模型与 API Key，零信息丢失） ========== */
@media (max-width: 768px) {
  .search-provider-row {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
  }

  .search-provider-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .provider-table-scroll {
    overflow-x: visible;
  }

  .provider-table {
    min-width: 0;
  }

  .table-header {
    display: none;
  }

  .table-row {
    display: grid;
    grid-template-columns: 1fr auto;
    grid-template-areas:
      'name status'
      'model model'
      'apikey apikey'
      'actions actions';
    gap: 10px 12px;
    padding: 16px;
  }

  .col-name {
    grid-area: name;
  }

  .col-status {
    grid-area: status;
    justify-self: end;
  }

  .col-model {
    grid-area: model;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }

  .col-apikey {
    grid-area: apikey;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }

  .col-actions {
    grid-area: actions;
    justify-content: flex-end;
    padding-top: 8px;
    border-top: 1px dashed var(--border-color);
  }

  .mobile-field-label {
    display: block;
  }
}
</style>
