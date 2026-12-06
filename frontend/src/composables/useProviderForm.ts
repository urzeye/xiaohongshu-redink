import { ref, type Ref } from 'vue'
import { useMessage } from 'naive-ui'
import {
  getConfig,
  updateConfig,
  testConnection,
  reloadConfig as apiReloadConfig,
  resetDefaultPresets as apiResetDefaultPresets,
  type Config,
  type ConfigMeta,
  type ProviderCategory,
  type TestConnectionPayload
} from '../api'

export type { ProviderCategory }

export interface Provider {
  type: string
  model: string
  base_url?: string
  api_key?: string
  api_key_masked?: string
  endpoint_type?: string
  high_concurrency?: boolean
  short_prompt?: boolean
  use_size_tag?: boolean
  enabled?: boolean
  _has_api_key?: boolean
  _clear_api_key?: boolean
  [key: string]: unknown
}

export interface ProviderConfig {
  active_provider: string
  providers: Record<string, Provider>
}

export interface SearchProviderConfig extends ProviderConfig {
  auto_test_on_startup: boolean
  max_results: number
  timeout_seconds: number
}

export interface ProviderForm {
  name: string
  type: string
  api_key: string
  api_key_masked?: string
  clear_api_key?: boolean
  base_url: string
  model: string
  endpoint_type?: string
  high_concurrency?: boolean
  short_prompt?: boolean
  use_size_tag?: boolean
  _has_api_key?: boolean
  enabled?: boolean
}

export interface ProtocolOption {
  value: string
  label: string
  description: string
}

export interface ProviderPreset {
  key: string
  label: string
  protocol: string
  defaultName: string
  base_url: string
  model: string
  endpoint?: string
  use_size_tag?: boolean
  short_prompt?: boolean
  high_concurrency?: boolean
  enabled?: boolean
  hint?: string
}

export interface ValidationErrors {
  name?: string
  type?: string
  api_key?: string
  base_url?: string
  model?: string
  endpoint_type?: string
}

type MessageApi = ReturnType<typeof useMessage>

const SEARCH_NO_KEY_REQUIRED_TYPES = new Set(['firecrawl', 'bing'])
const DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP = false
const DEFAULT_SEARCH_MAX_RESULTS = 10
const DEFAULT_SEARCH_TIMEOUT_SECONDS = 5
const MIN_SEARCH_MAX_RESULTS = 1
const MAX_SEARCH_MAX_RESULTS = 20
const MIN_SEARCH_TIMEOUT_SECONDS = 1
const MAX_SEARCH_TIMEOUT_SECONDS = 60

// ==================== 底层协议枚举（与后端 /api/config/test 严格对齐） ====================

export const textProtocolOptions: ProtocolOption[] = [
  {
    value: 'openai_compatible',
    label: 'OpenAI 兼容协议 (openai_compatible)',
    description: '适用于 DeepSeek、OpenAI、通义千问、智谱、Kimi、火山方舟、SiliconFlow 及各类中转'
  },
  {
    value: 'google_gemini',
    label: 'Google Gemini 原生协议 (google_gemini)',
    description: '使用 Google GenAI SDK，支持官方端点或自定义中转 Base URL'
  }
]

export const imageProtocolOptions: ProtocolOption[] = [
  {
    value: 'image_api',
    label: 'OpenAI 兼容生图协议 (image_api)',
    description: '适用于 SiliconFlow Flux、火山方舟 Seedream、即梦 AI 及标准 /v1/images/generations 接口'
  },
  {
    value: 'google_genai',
    label: 'Google GenAI 原生协议 (google_genai)',
    description: 'Google Imagen / Gemini 生图 SDK，支持留空官方端点或填写中转 Base URL'
  },
  {
    value: 'dashscope',
    label: '阿里百炼 DashScope SDK (dashscope)',
    description: '通义万相 / Qwen-Image 原生 SDK 协议'
  },
  {
    value: 'modelscope',
    label: 'ModelScope 魔搭社区 (modelscope)',
    description: 'ModelScope 异步生图接口（如 Z-Image-Turbo）'
  },
  {
    value: 'replicate',
    label: 'Replicate 异步 API (replicate)',
    description: '通过 Replicate 托管模型版本标识调用生图'
  }
]

export const searchProtocolOptions: ProtocolOption[] = [
  {
    value: 'bing',
    label: 'Bing（本地抓取 · 免 Key）',
    description: '无需 API Key，开箱即用'
  },
  {
    value: 'firecrawl',
    label: 'Firecrawl',
    description: '支持官方云端或自建 Firecrawl 端点（自建可免 Key）'
  },
  {
    value: 'exa',
    label: 'Exa',
    description: '语义检索接口，需配置 API Key'
  },
  {
    value: 'tavily',
    label: 'Tavily',
    description: '面向 AI 检索优化，需配置 API Key'
  },
  {
    value: 'perplexity',
    label: 'Perplexity',
    description: '联网问答搜索接口（默认模型 sonar），需配置 API Key'
  }
]

// 导出标准协议选项（兼容既有引用名）
export const textTypeOptions = textProtocolOptions
export const imageTypeOptions = imageProtocolOptions
export const searchTypeOptions = searchProtocolOptions

const VALID_PROTOCOLS: Record<ProviderCategory, Set<string>> = {
  text: new Set(textProtocolOptions.map(o => o.value)),
  image: new Set(imageProtocolOptions.map(o => o.value)),
  search: new Set(searchProtocolOptions.map(o => o.value))
}

const PROTOCOL_SHORT_LABELS: Record<string, string> = {
  openai_compatible: 'OpenAI 兼容',
  google_gemini: 'Google Gemini',
  image_api: 'OpenAI 兼容生图',
  google_genai: 'Google GenAI',
  dashscope: 'DashScope',
  modelscope: 'ModelScope',
  replicate: 'Replicate',
  bing: 'Bing',
  firecrawl: 'Firecrawl',
  exa: 'Exa',
  tavily: 'Tavily',
  perplexity: 'Perplexity'
}

// ==================== 厂商快速预设（仅用于一键填充表单，与底层协议解耦） ====================

export const textProviderPresets: Record<string, ProviderPreset> = {
  deepseek: {
    key: 'deepseek',
    label: 'DeepSeek',
    protocol: 'openai_compatible',
    defaultName: 'deepseek',
    base_url: 'https://api.deepseek.com',
    model: 'deepseek-chat',
    endpoint: '/v1/chat/completions'
  },
  qwen: {
    key: 'qwen',
    label: '通义千问 (Qwen)',
    protocol: 'openai_compatible',
    defaultName: 'qwen',
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode',
    model: 'qwen-turbo',
    endpoint: '/v1/chat/completions'
  },
  zhipu: {
    key: 'zhipu',
    label: '智谱 AI (GLM)',
    protocol: 'openai_compatible',
    defaultName: 'zhipu',
    base_url: 'https://open.bigmodel.cn/api/paas',
    model: 'glm-4-flash',
    endpoint: '/v4/chat/completions'
  },
  ark_doubao: {
    key: 'ark_doubao',
    label: '火山方舟 (豆包)',
    protocol: 'openai_compatible',
    defaultName: 'ark_doubao',
    base_url: 'https://ark.cn-beijing.volces.com/api/v3',
    model: 'ep-xxxxxx-xxxx',
    endpoint: '/chat/completions',
    hint: '模型需填写火山方舟推理接入点 ID（ep- 开头）'
  },
  moonshot: {
    key: 'moonshot',
    label: 'Moonshot (Kimi)',
    protocol: 'openai_compatible',
    defaultName: 'moonshot',
    base_url: 'https://api.moonshot.cn',
    model: 'moonshot-v1-8k',
    endpoint: '/v1/chat/completions'
  },
  siliconflow: {
    key: 'siliconflow',
    label: 'SiliconFlow',
    protocol: 'openai_compatible',
    defaultName: 'siliconflow',
    base_url: 'https://api.siliconflow.cn',
    model: 'deepseek-ai/DeepSeek-V3',
    endpoint: '/v1/chat/completions'
  },
  openai: {
    key: 'openai',
    label: 'OpenAI',
    protocol: 'openai_compatible',
    defaultName: 'openai',
    base_url: 'https://api.openai.com',
    model: 'gpt-4o-mini',
    endpoint: '/v1/chat/completions'
  },
  google_gemini: {
    key: 'google_gemini',
    label: 'Google Gemini',
    protocol: 'google_gemini',
    defaultName: 'google_gemini',
    base_url: 'https://generativelanguage.googleapis.com',
    model: 'gemini-2.0-flash-exp',
    hint: '国内用户可将 Base URL 替换为中转代理地址，留空则使用官方默认端点'
  }
}

export const imageProviderPresets: Record<string, ProviderPreset> = {
  siliconflow_flux: {
    key: 'siliconflow_flux',
    label: 'SiliconFlow (Flux)',
    protocol: 'image_api',
    defaultName: 'siliconflow_flux',
    base_url: 'https://api.siliconflow.cn',
    model: 'black-forest-labs/FLUX.1-schnell',
    endpoint: '/v1/images/generations',
    use_size_tag: false,
    short_prompt: false
  },
  dashscope: {
    key: 'dashscope',
    label: '阿里百炼 DashScope',
    protocol: 'dashscope',
    defaultName: 'dashscope',
    base_url: 'https://dashscope.aliyuncs.com',
    model: 'qwen-image-max'
  },
  ark_seedream: {
    key: 'ark_seedream',
    label: '火山方舟 (Seedream)',
    protocol: 'image_api',
    defaultName: 'ark_seedream',
    base_url: 'https://ark.cn-beijing.volces.com/api/v3',
    model: 'ep-xxxxxx-xxxx',
    endpoint: '/images/generations',
    use_size_tag: false,
    short_prompt: false,
    hint: '模型需填写火山方舟推理接入点 ID（ep- 开头）'
  },
  jimeng: {
    key: 'jimeng',
    label: '即梦 AI',
    protocol: 'image_api',
    defaultName: 'jimeng',
    base_url: 'https://api.jimeng.jianying.com',
    model: 'jimeng-2.0-pro',
    endpoint: '/v1/chat/completions',
    use_size_tag: false,
    short_prompt: true,
    hint: '即梦接口通常有 1600 字符限制，建议保持短 Prompt 模式开启'
  },
  google_genai: {
    key: 'google_genai',
    label: 'Google GenAI (Imagen)',
    protocol: 'google_genai',
    defaultName: 'google_genai',
    base_url: 'https://generativelanguage.googleapis.com',
    model: 'imagen-3.0-generate-002',
    hint: '国内用户可填写中转 Base URL，留空则使用官方默认端点'
  },
  modelscope: {
    key: 'modelscope',
    label: 'ModelScope Z-Image',
    protocol: 'modelscope',
    defaultName: 'modelscope',
    base_url: 'https://api-inference.modelscope.cn',
    model: 'Tongyi-MAI/Z-Image-Turbo'
  },
  replicate: {
    key: 'replicate',
    label: 'Replicate',
    protocol: 'replicate',
    defaultName: 'replicate',
    base_url: '',
    model: 'prunaai/z-image-turbo:0870559624690b3709350177b9d521d84e54d297026d725358b8f73193429e91'
  }
}

export const searchProviderPresets: Record<string, ProviderPreset> = {
  bing: {
    key: 'bing',
    label: 'Bing (本地抓取)',
    protocol: 'bing',
    defaultName: 'bing',
    base_url: '',
    model: '',
    enabled: true
  },
  firecrawl: {
    key: 'firecrawl',
    label: 'Firecrawl',
    protocol: 'firecrawl',
    defaultName: 'firecrawl',
    base_url: 'https://api.firecrawl.dev',
    model: '',
    enabled: true
  },
  exa: {
    key: 'exa',
    label: 'Exa',
    protocol: 'exa',
    defaultName: 'exa',
    base_url: '',
    model: '',
    enabled: true
  },
  tavily: {
    key: 'tavily',
    label: 'Tavily',
    protocol: 'tavily',
    defaultName: 'tavily',
    base_url: '',
    model: '',
    enabled: true
  },
  perplexity: {
    key: 'perplexity',
    label: 'Perplexity',
    protocol: 'perplexity',
    defaultName: 'perplexity',
    base_url: '',
    model: 'sonar',
    enabled: true
  }
}

export const textPresetList = Object.values(textProviderPresets)
export const imagePresetList = Object.values(imageProviderPresets)
export const searchPresetList = Object.values(searchProviderPresets)

// ==================== 工具与校验函数 ====================

function clampInt(value: unknown, fallback: number, min: number, max: number): number {
  const parsed = Number(value)
  const target = Number.isFinite(parsed) ? Math.round(parsed) : fallback
  if (target < min) return min
  if (target > max) return max
  return target
}

function deepClone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

export function notifyConfigUpdated(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('redink:config-updated'))
  }
}

export function getProtocolShortLabel(type: string): string {
  const normalized = String(type || '').trim().toLowerCase()
  return PROTOCOL_SHORT_LABELS[normalized] || normalized || '未知协议'
}

/**
 * 将历史配置中可能混入的厂商名（如 deepseek / jimeng / qwen）平滑映射为后端合法底层协议。
 */
export function normalizeProtocolType(category: ProviderCategory, rawType?: string): string {
  const normalized = String(rawType || '').trim().toLowerCase()
  if (VALID_PROTOCOLS[category].has(normalized)) {
    return normalized
  }

  if (category === 'text') {
    const preset = textProviderPresets[normalized]
    if (preset) return preset.protocol
    return 'openai_compatible'
  }

  if (category === 'image') {
    const preset = imageProviderPresets[normalized]
    if (preset) return preset.protocol
    return 'image_api'
  }

  const preset = searchProviderPresets[normalized]
  if (preset) return preset.protocol
  return 'bing'
}

export function isMaskedApiKey(value: string): boolean {
  const trimmed = String(value || '').trim()
  if (!trimmed) return false
  return trimmed.includes('****') || /^\*{3,}$/.test(trimmed)
}

export function isValidHttpUrl(value: string): boolean {
  const trimmed = String(value || '').trim()
  if (!trimmed) return true
  try {
    const parsed = new URL(trimmed)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

export function normalizeEndpointPath(value: string | undefined, fallback: string): string {
  const trimmed = String(value || '').trim()
  if (!trimmed) return fallback
  if (trimmed === 'chat') return '/v1/chat/completions'
  if (trimmed === 'images') return '/v1/images/generations'
  return trimmed.startsWith('/') ? trimmed : `/${trimmed}`
}

export function providerHasKey(provider: Provider | undefined): boolean {
  if (!provider) return false
  return Boolean(
    provider._has_api_key ||
    String(provider.api_key_masked || '').trim() ||
    String(provider.api_key || '').trim()
  )
}

export function isApiKeyRequired(category: ProviderCategory, protocolType: string): boolean {
  if (category !== 'search') return true
  return !SEARCH_NO_KEY_REQUIRED_TYPES.has(String(protocolType || '').trim().toLowerCase())
}

export function validateProviderForm(
  form: ProviderForm,
  options: {
    category: ProviderCategory
    isEditing: boolean
    existingNames: string[]
    forTest?: boolean
  }
): ValidationErrors {
  const { category, isEditing, existingNames, forTest = false } = options
  const errors: ValidationErrors = {}

  const trimmedName = form.name.trim()
  const protocol = String(form.type || '').trim().toLowerCase()
  const trimmedKey = form.api_key.trim()
  const trimmedBaseUrl = form.base_url.trim()
  const trimmedModel = form.model.trim()
  const needKey = isApiKeyRequired(category, protocol)

  // 名称校验（新增时校验）
  if (!isEditing && !forTest) {
    if (!trimmedName) {
      errors.name = '请填写服务商名称'
    } else if (!/^[a-zA-Z0-9._-]+$/.test(trimmedName)) {
      errors.name = '仅支持英文字母、数字、下划线（_）、连字符（-）和点号（.），不可包含空格'
    } else {
      const lowered = trimmedName.toLowerCase()
      const duplicate = existingNames.some(existing => existing.trim().toLowerCase() === lowered)
      if (duplicate) {
        errors.name = `已存在同名服务商「${trimmedName}」，请使用其他标识名称`
      }
    }
  }

  // 协议校验
  if (!protocol || !VALID_PROTOCOLS[category].has(protocol)) {
    errors.type = '请选择有效的底层协议类型'
  }

  // API Key 校验
  if (isMaskedApiKey(trimmedKey)) {
    errors.api_key = '检测到脱敏占位符（含 ****），请留空以保留原密钥，或粘贴完整的新 API Key'
  } else if (forTest) {
    if (needKey) {
      if (form.clear_api_key && !trimmedKey) {
        errors.api_key = '当前已标记清空密钥，无法测试连接，请先撤销清空或填入新密钥'
      } else if (!trimmedKey && !(isEditing && form._has_api_key)) {
        errors.api_key = '请先填写 API Key 后再测试连接'
      }
    }
  } else if (!isEditing && needKey && !trimmedKey) {
    errors.api_key = '请填写 API Key'
  }

  // Base URL 校验
  const requireBaseUrl =
    (category === 'text' && protocol === 'openai_compatible') ||
    (category === 'image' && protocol === 'image_api')

  if (trimmedBaseUrl) {
    if (!isValidHttpUrl(trimmedBaseUrl)) {
      errors.base_url = '请输入合法的 HTTP / HTTPS 地址（例如 https://api.example.com）'
    }
  } else if (requireBaseUrl) {
    errors.base_url = 'OpenAI 兼容协议需要填写 Base URL'
  }

  // 模型校验
  if (category !== 'search' && !trimmedModel) {
    errors.model = '请填写模型名称'
  }

  // 端点路径校验
  const showEndpoint =
    (category === 'text' && protocol === 'openai_compatible') ||
    (category === 'image' && protocol === 'image_api')
  if (showEndpoint && form.endpoint_type && /\s/.test(form.endpoint_type.trim())) {
    errors.endpoint_type = '端点路径中不可包含空格'
  }

  return errors
}

function createEmptyForm(category: ProviderCategory): ProviderForm {
  const isImage = category === 'image'
  const isSearch = category === 'search'

  return {
    name: '',
    type: isImage ? 'image_api' : isSearch ? 'bing' : 'openai_compatible',
    api_key: '',
    api_key_masked: '',
    clear_api_key: false,
    base_url: '',
    model: '',
    endpoint_type: isImage ? '/v1/images/generations' : '/v1/chat/completions',
    high_concurrency: false,
    short_prompt: false,
    use_size_tag: isImage ? false : undefined,
    _has_api_key: false,
    enabled: isSearch ? true : undefined
  }
}

function sanitizeProvidersForPayload(providers: Record<string, Provider>): Record<string, Provider> {
  const cleaned: Record<string, Provider> = {}
  for (const [key, item] of Object.entries(providers)) {
    if (!item || typeof item !== 'object') continue
    const copy: Provider = deepClone(item)
    delete copy.api_key_masked
    delete copy._has_api_key
    delete copy.api_key_env
    if (copy.api_key && isMaskedApiKey(String(copy.api_key))) {
      delete copy.api_key
    }
    cleaned[key] = copy
  }
  return cleaned
}

function pickFallbackActiveProvider(
  providers: Record<string, Provider>,
  category: ProviderCategory
): { name: string; hasKey: boolean } {
  const entries = Object.entries(providers)
  if (entries.length === 0) {
    return { name: '', hasKey: false }
  }

  // 优先选择已配置 Key（或免 Key）的服务商
  for (const [name, provider] of entries) {
    const protocol = normalizeProtocolType(category, provider.type || name)
    if (!isApiKeyRequired(category, protocol) || providerHasKey(provider)) {
      return { name, hasKey: true }
    }
  }

  return { name: entries[0][0], hasKey: false }
}

function createProviderHandler(
  config: Ref<ProviderConfig> | Ref<SearchProviderConfig>,
  form: Ref<ProviderForm>,
  showModal: Ref<boolean>,
  editing: Ref<string | null>,
  testing: Ref<boolean>,
  testingKeys: Ref<Record<string, boolean>>,
  category: ProviderCategory,
  message: MessageApi,
  commitCategoryConfig: (
    nextCategoryConfig: ProviderConfig | SearchProviderConfig,
    options?: { notify?: boolean; successMessage?: string }
  ) => Promise<boolean>
) {
  const isImage = category === 'image'
  const isSearch = category === 'search'

  const activate = async (name: string): Promise<boolean> => {
    const targetProvider = config.value.providers[name]
    if (!targetProvider) return false

    const protocol = normalizeProtocolType(category, targetProvider.type || name)
    const needApiKey = isApiKeyRequired(category, protocol)
    if (needApiKey && !providerHasKey(targetProvider)) {
      message.warning(`服务商「${name}」尚未配置 API Key，请先填入密钥后再激活使用`)
      openEdit(name, targetProvider)
      return false
    }

    const candidate = deepClone(config.value)
    candidate.active_provider = name
    if (isSearch && candidate.providers[name]) {
      candidate.providers[name].enabled = true
    }

    const label = isSearch ? '默认搜索服务' : isImage ? '图片生成服务商' : '文本生成服务商'
    return await commitCategoryConfig(candidate, {
      notify: true,
      successMessage: `已将「${name}」设为当前${label}`
    })
  }

  const openAdd = () => {
    editing.value = null
    form.value = createEmptyForm(category)
    showModal.value = true
  }

  const openEdit = (name: string, provider: Provider) => {
    editing.value = name
    const normalizedType = normalizeProtocolType(category, provider.type || name)
    const rawType = String(provider.type || '').trim().toLowerCase()
    const inferredPreset =
      category === 'text'
        ? textProviderPresets[rawType]
        : category === 'image'
          ? imageProviderPresets[rawType]
          : undefined

    form.value = {
      name,
      type: normalizedType,
      api_key: '',
      api_key_masked: provider.api_key_masked || '',
      clear_api_key: false,
      base_url: provider.base_url || '',
      model: provider.model || '',
      endpoint_type:
        provider.endpoint_type ||
        inferredPreset?.endpoint ||
        (isImage ? '/v1/images/generations' : '/v1/chat/completions'),
      high_concurrency: Boolean(provider.high_concurrency),
      short_prompt: Boolean(provider.short_prompt),
      use_size_tag: isImage ? (provider.use_size_tag ?? false) : undefined,
      _has_api_key: providerHasKey(provider),
      enabled: isSearch ? provider.enabled !== false : undefined
    }
    showModal.value = true
  }

  const close = () => {
    showModal.value = false
    editing.value = null
  }

  const save = async (): Promise<boolean> => {
    const errors = validateProviderForm(form.value, {
      category,
      isEditing: Boolean(editing.value),
      existingNames: Object.keys(config.value.providers)
    })
    const firstError = Object.values(errors)[0]
    if (firstError) {
      message.warning(firstError)
      return false
    }

    const name = editing.value || form.value.name.trim()
    const protocol = normalizeProtocolType(category, form.value.type)
    const apiKey = form.value.api_key.trim()
    const clearKey = Boolean(form.value.clear_api_key && !apiKey)

    const candidate = deepClone(config.value)
    const existing: Provider = candidate.providers[name]
      ? deepClone(candidate.providers[name])
      : { type: protocol, model: '' }

    const updated: Provider = {
      ...existing,
      type: protocol
    }

    // 处理密钥三态：替换新密钥 / 清空密钥 / 保留已保存密钥
    if (apiKey) {
      updated.api_key = apiKey
      delete updated._clear_api_key
    } else if (clearKey) {
      delete updated.api_key
      updated._clear_api_key = true
    } else {
      delete updated.api_key
      delete updated._clear_api_key
    }

    if (isSearch) {
      if (protocol === 'perplexity') {
        const persistedModel = String(form.value.model || existing.model || '').trim()
        updated.model = persistedModel || searchProviderPresets.perplexity.model
      }
      const baseUrl = form.value.base_url.trim()
      updated.base_url = protocol === 'firecrawl' ? baseUrl : ''
      updated.enabled = editing.value ? existing.enabled !== false : (form.value.enabled ?? true)
    } else {
      updated.model = form.value.model.trim()
      const baseUrl = form.value.base_url.trim()
      if (baseUrl) {
        updated.base_url = baseUrl
      } else {
        delete updated.base_url
      }
    }

    if (isImage) {
      updated.high_concurrency = Boolean(form.value.high_concurrency)
      updated.short_prompt = Boolean(form.value.short_prompt)
      if (protocol === 'image_api') {
        updated.endpoint_type = normalizeEndpointPath(form.value.endpoint_type, '/v1/images/generations')
        updated.use_size_tag = Boolean(form.value.use_size_tag)
      } else {
        delete updated.endpoint_type
        delete updated.use_size_tag
      }
    } else if (!isSearch) {
      if (protocol === 'openai_compatible') {
        updated.endpoint_type = normalizeEndpointPath(form.value.endpoint_type, '/v1/chat/completions')
      } else {
        delete updated.endpoint_type
      }
    }

    candidate.providers[name] = updated

    const ok = await commitCategoryConfig(candidate, {
      notify: true,
      successMessage: editing.value ? `服务商「${name}」配置已更新` : `已添加服务商「${name}」`
    })
    if (ok) {
      close()
    }
    return ok
  }

  const remove = async (name: string): Promise<boolean> => {
    const providerKeys = Object.keys(config.value.providers)
    if (providerKeys.length <= 1) {
      message.warning('至少需要保留一个服务商配置，无法删除唯一项')
      return false
    }

    const candidate = deepClone(config.value)
    delete candidate.providers[name]

    let switchNotice = ''
    let switchWarning = false
    if (candidate.active_provider === name) {
      const fallback = pickFallbackActiveProvider(candidate.providers, category)
      candidate.active_provider = fallback.name
      if (isSearch && fallback.name && candidate.providers[fallback.name]) {
        candidate.providers[fallback.name].enabled = true
      }
      if (fallback.name) {
        switchNotice = fallback.hasKey
          ? `已删除「${name}」，并自动切换至「${fallback.name}」`
          : `已删除「${name}」，已切换至「${fallback.name}」（尚未配置 API Key）`
        switchWarning = !fallback.hasKey
      }
    }

    const ok = await commitCategoryConfig(candidate, {
      notify: !switchWarning,
      successMessage: switchNotice || `已删除服务商「${name}」`
    })

    if (ok && switchWarning && switchNotice) {
      message.warning(switchNotice)
    }
    return ok
  }

  const test = async (): Promise<boolean> => {
    const errors = validateProviderForm(form.value, {
      category,
      isEditing: Boolean(editing.value),
      existingNames: Object.keys(config.value.providers),
      forTest: true
    })
    const firstError = Object.values(errors)[0]
    if (firstError) {
      message.warning(firstError)
      return false
    }

    testing.value = true
    try {
      const protocol = normalizeProtocolType(category, form.value.type)
      const trimmedKey = form.value.api_key.trim()
      const payload: TestConnectionPayload = {
        category,
        type: protocol,
        provider_name: editing.value || undefined,
        api_key: trimmedKey || undefined,
        base_url: form.value.base_url.trim() || undefined,
        model: form.value.model.trim() || undefined
      }

      if (isImage && protocol === 'image_api') {
        payload.endpoint_type = normalizeEndpointPath(form.value.endpoint_type, '/v1/images/generations')
      } else if (!isSearch && protocol === 'openai_compatible') {
        payload.endpoint_type = normalizeEndpointPath(form.value.endpoint_type, '/v1/chat/completions')
      }

      const result = await testConnection(payload)
      if (result.success) {
        message.success(result.message || '连接测试通过')
        return true
      }
      message.error('连接失败：' + (result.error || result.message || '未知错误'))
      return false
    } catch (e: any) {
      message.error('连接失败：' + (e?.response?.data?.error || e?.message || '未知错误'))
      return false
    } finally {
      testing.value = false
    }
  }

  const testInList = async (name: string, provider: Provider): Promise<boolean> => {
    if (testingKeys.value[name]) {
      return false
    }

    const protocol = normalizeProtocolType(category, provider.type || name)
    const needApiKey = isApiKeyRequired(category, protocol)
    if (needApiKey && !providerHasKey(provider)) {
      message.warning(`服务商「${name}」尚未配置 API Key，请先点击「编辑」填入密钥后再测试`)
      openEdit(name, provider)
      return false
    }

    testingKeys.value = { ...testingKeys.value, [name]: true }
    try {
      const payload: TestConnectionPayload = {
        category,
        type: protocol,
        provider_name: name,
        base_url: provider.base_url || undefined,
        model: provider.model || undefined
      }
      if (isImage && protocol === 'image_api') {
        payload.endpoint_type = normalizeEndpointPath(provider.endpoint_type, '/v1/images/generations')
      } else if (!isSearch && protocol === 'openai_compatible') {
        payload.endpoint_type = normalizeEndpointPath(provider.endpoint_type, '/v1/chat/completions')
      }

      const result = await testConnection(payload)
      if (result.success) {
        message.success(`「${name}」${result.message || '连接测试通过'}`)
        return true
      }
      message.error(`「${name}」连接失败：${result.error || result.message || '未知错误'}`)
      return false
    } catch (e: any) {
      message.error(`「${name}」连接失败：${e?.response?.data?.error || e?.message || '未知错误'}`)
      return false
    } finally {
      const next = { ...testingKeys.value }
      delete next[name]
      testingKeys.value = next
    }
  }

  return { activate, openAdd, openEdit, close, save, remove, test, testInList }
}

function normalizeProviderConfig(data: any, fallbackActive = ''): ProviderConfig {
  if (!data || typeof data !== 'object') {
    return { active_provider: fallbackActive, providers: {} }
  }
  return {
    active_provider: String(data.active_provider || fallbackActive),
    providers: data.providers && typeof data.providers === 'object' ? data.providers : {}
  }
}

function normalizeSearchConfig(data: any): SearchProviderConfig {
  const base = normalizeProviderConfig(data, 'bing')
  return {
    ...base,
    auto_test_on_startup: Boolean(
      data && typeof data === 'object'
        ? data.auto_test_on_startup ?? DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP
        : DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP
    ),
    max_results: clampInt(
      data && typeof data === 'object' ? data.max_results : undefined,
      DEFAULT_SEARCH_MAX_RESULTS,
      MIN_SEARCH_MAX_RESULTS,
      MAX_SEARCH_MAX_RESULTS
    ),
    timeout_seconds: clampInt(
      data && typeof data === 'object' ? data.timeout_seconds : undefined,
      DEFAULT_SEARCH_TIMEOUT_SECONDS,
      MIN_SEARCH_TIMEOUT_SECONDS,
      MAX_SEARCH_TIMEOUT_SECONDS
    )
  }
}

export function useProviderForm() {
  const message = useMessage()
  const loading = ref(true)
  const saving = ref(false)
  const testingText = ref(false)
  const testingImage = ref(false)
  const testingSearch = ref(false)
  const reloading = ref(false)
  const resetting = ref(false)

  const testingTextKeys = ref<Record<string, boolean>>({})
  const testingImageKeys = ref<Record<string, boolean>>({})
  const testingSearchKeys = ref<Record<string, boolean>>({})

  const configMeta = ref<ConfigMeta | null>(null)

  const textConfig = ref<ProviderConfig>({ active_provider: '', providers: {} })
  const imageConfig = ref<ProviderConfig>({ active_provider: '', providers: {} })
  const searchConfig = ref<SearchProviderConfig>({
    active_provider: 'bing',
    providers: {},
    auto_test_on_startup: DEFAULT_SEARCH_AUTO_TEST_ON_STARTUP,
    max_results: DEFAULT_SEARCH_MAX_RESULTS,
    timeout_seconds: DEFAULT_SEARCH_TIMEOUT_SECONDS
  })

  const showTextModal = ref(false)
  const editingTextProvider = ref<string | null>(null)
  const textForm = ref<ProviderForm>(createEmptyForm('text'))

  const showImageModal = ref(false)
  const editingImageProvider = ref<string | null>(null)
  const imageForm = ref<ProviderForm>(createEmptyForm('image'))

  const showSearchModal = ref(false)
  const editingSearchProvider = ref<string | null>(null)
  const searchForm = ref<ProviderForm>(createEmptyForm('search'))

  function applyConfigSnapshot(configData: Config, meta?: ConfigMeta) {
    textConfig.value = normalizeProviderConfig(configData.text_generation)
    imageConfig.value = normalizeProviderConfig(configData.image_generation)
    searchConfig.value = normalizeSearchConfig(configData.search)
    if (meta !== undefined) {
      configMeta.value = meta || null
    }
  }

  async function loadConfig(options?: { silent?: boolean }): Promise<boolean> {
    const silent = Boolean(options?.silent)
    if (!silent) {
      loading.value = true
    }
    try {
      const result = await getConfig()
      if (result.success && result.config) {
        applyConfigSnapshot(result.config, result.meta)
        return true
      }
      message.error('加载配置失败：' + (result.error || '未知错误'))
      return false
    } catch (e: any) {
      message.error('加载配置失败：' + (e?.message || String(e)))
      return false
    } finally {
      if (!silent) {
        loading.value = false
      }
    }
  }

  /**
   * 原子提交候选配置：先发送后端校验与落盘，成功后再同步最新状态并通知全局，失败天然保持本地原状态。
   */
  async function commitConfig(
    payload: Partial<Config>,
    options?: { notify?: boolean; successMessage?: string }
  ): Promise<boolean> {
    if (saving.value) return false
    saving.value = true
    try {
      const result = await updateConfig(payload)
      if (!result.success) {
        message.error('保存配置失败：' + (result.error || result.message || '未知错误'))
        return false
      }

      await loadConfig({ silent: true })
      notifyConfigUpdated()

      if (options?.notify) {
        message.success(options.successMessage || '配置已保存')
      }
      return true
    } catch (e: any) {
      const msg = e?.response?.data?.error || e?.message || '未知错误'
      message.error('保存配置失败：' + msg)
      return false
    } finally {
      saving.value = false
    }
  }

  async function commitCategoryConfig(
    category: ProviderCategory,
    nextCategoryConfig: ProviderConfig | SearchProviderConfig,
    options?: { notify?: boolean; successMessage?: string }
  ): Promise<boolean> {
    const cleanedProviders = sanitizeProvidersForPayload(nextCategoryConfig.providers)

    if (category === 'text') {
      return await commitConfig(
        {
          text_generation: {
            active_provider: nextCategoryConfig.active_provider,
            providers: cleanedProviders
          }
        },
        options
      )
    }

    if (category === 'image') {
      return await commitConfig(
        {
          image_generation: {
            active_provider: nextCategoryConfig.active_provider,
            providers: cleanedProviders
          }
        },
        options
      )
    }

    const searchCandidate = nextCategoryConfig as SearchProviderConfig
    return await commitConfig(
      {
        search: {
          active_provider: searchCandidate.active_provider,
          auto_test_on_startup: searchCandidate.auto_test_on_startup,
          max_results: searchCandidate.max_results,
          timeout_seconds: searchCandidate.timeout_seconds,
          providers: cleanedProviders
        }
      },
      options
    )
  }

  async function updateSearchRuntime(
    patch: Partial<Pick<SearchProviderConfig, 'auto_test_on_startup' | 'max_results' | 'timeout_seconds'>>
  ): Promise<boolean> {
    const candidate: SearchProviderConfig = {
      ...deepClone(searchConfig.value),
      ...patch
    }
    return await commitCategoryConfig('search', candidate, { notify: false })
  }

  async function enableSearchProvider(name: string): Promise<boolean> {
    const provider = searchConfig.value.providers[name]
    if (!provider || provider.enabled !== false) return true
    const candidate = deepClone(searchConfig.value)
    if (candidate.providers[name]) {
      candidate.providers[name].enabled = true
    }
    return await commitCategoryConfig('search', candidate, { notify: false })
  }

  const textHandler = createProviderHandler(
    textConfig,
    textForm,
    showTextModal,
    editingTextProvider,
    testingText,
    testingTextKeys,
    'text',
    message,
    (next, opts) => commitCategoryConfig('text', next, opts)
  )

  const imageHandler = createProviderHandler(
    imageConfig,
    imageForm,
    showImageModal,
    editingImageProvider,
    testingImage,
    testingImageKeys,
    'image',
    message,
    (next, opts) => commitCategoryConfig('image', next, opts)
  )

  const searchHandler = createProviderHandler(
    searchConfig,
    searchForm,
    showSearchModal,
    editingSearchProvider,
    testingSearch,
    testingSearchKeys,
    'search',
    message,
    (next, opts) => commitCategoryConfig('search', next, opts)
  )

  async function reloadAllConfig(): Promise<boolean> {
    if (reloading.value) return false
    reloading.value = true
    try {
      const result = await apiReloadConfig()
      if (result.success && result.config) {
        applyConfigSnapshot(result.config, result.meta)
        notifyConfigUpdated()
        message.success('配置文件已重新加载并立即生效')
        return true
      }
      message.error('重载配置失败：' + (result.error || '未知错误'))
      return false
    } catch (e: any) {
      message.error('重载配置失败：' + (e?.response?.data?.error || e?.message || String(e)))
      return false
    } finally {
      reloading.value = false
    }
  }

  async function resetAllDefaultPresets(): Promise<boolean> {
    if (resetting.value) return false
    resetting.value = true
    try {
      const result = await apiResetDefaultPresets()
      if (result.success && result.config) {
        applyConfigSnapshot(result.config, result.meta)
        notifyConfigUpdated()
        message.success('官方推荐服务商预设已载入（已保留您原有的 API Key 与自定义配置）')
        return true
      }
      message.error('载入预设失败：' + (result.error || '未知错误'))
      return false
    } catch (e: any) {
      message.error('载入预设失败：' + (e?.response?.data?.error || e?.message || String(e)))
      return false
    } finally {
      resetting.value = false
    }
  }

  return {
    loading,
    saving,
    testingText,
    testingImage,
    testingSearch,
    testingTextKeys,
    testingImageKeys,
    testingSearchKeys,
    configMeta,
    textConfig,
    imageConfig,
    searchConfig,
    showTextModal,
    editingTextProvider,
    textForm,
    showImageModal,
    editingImageProvider,
    imageForm,
    showSearchModal,
    editingSearchProvider,
    searchForm,
    loadConfig,
    // Text provider methods
    activateTextProvider: textHandler.activate,
    openAddTextModal: textHandler.openAdd,
    openEditTextModal: textHandler.openEdit,
    closeTextModal: textHandler.close,
    saveTextProvider: textHandler.save,
    deleteTextProvider: textHandler.remove,
    testTextConnection: textHandler.test,
    testTextProviderInList: textHandler.testInList,
    updateTextForm: (data: ProviderForm) => {
      textForm.value = data
    },
    // Image provider methods
    activateImageProvider: imageHandler.activate,
    openAddImageModal: imageHandler.openAdd,
    openEditImageModal: imageHandler.openEdit,
    closeImageModal: imageHandler.close,
    saveImageProvider: imageHandler.save,
    deleteImageProvider: imageHandler.remove,
    testImageConnection: imageHandler.test,
    testImageProviderInList: imageHandler.testInList,
    updateImageForm: (data: ProviderForm) => {
      imageForm.value = data
    },
    // Search provider methods
    activateSearchProvider: searchHandler.activate,
    openAddSearchModal: searchHandler.openAdd,
    openEditSearchModal: searchHandler.openEdit,
    closeSearchModal: searchHandler.close,
    saveSearchProvider: searchHandler.save,
    deleteSearchProvider: searchHandler.remove,
    testSearchConnection: searchHandler.test,
    testSearchProviderInList: searchHandler.testInList,
    updateSearchRuntime,
    enableSearchProvider,
    updateSearchForm: (data: ProviderForm) => {
      searchForm.value = data
    },
    // Config management methods
    reloading,
    resetting,
    reloadAllConfig,
    resetAllDefaultPresets
  }
}

// Type aliases for backward compatibility
export type TextProviderForm = ProviderForm
export type ImageProviderForm = ProviderForm
export type SearchProviderForm = ProviderForm
