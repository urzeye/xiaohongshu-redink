import axios from 'axios'

export function getApiBaseUrl(): string {
  const envBase = (import.meta as any).env?.VITE_API_BASE_URL
  if (envBase) return String(envBase).replace(/\/+$/, '')
  return '/api'
}

export function getBackendBaseUrl(): string {
  const envBase = (import.meta as any).env?.VITE_BACKEND_URL
  if (envBase) return String(envBase).replace(/\/+$/, '')
  return ''
}

export let API_BASE_URL = getApiBaseUrl()
const ACCESS_TOKEN_KEY = 'redink_access_token'

let accessToken = localStorage.getItem(ACCESS_TOKEN_KEY) || ''

function getAuthHeaders(): Record<string, string> {
  if (!accessToken) return {}
  return { Authorization: `Bearer ${accessToken}` }
}

export function getAccessToken(): string {
  return accessToken
}

export function setAccessToken(token: string) {
  accessToken = token.trim()
  if (accessToken) {
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken)
  } else {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
  }
}

export function clearAccessToken() {
  accessToken = ''
  localStorage.removeItem(ACCESS_TOKEN_KEY)
}

/**
 * 为 URL 追加查询参数（会覆盖同名参数）。
 */
export function appendUrlParams(
  rawUrl: string,
  params: Record<string, string | number | boolean | undefined>
): string {
  if (!rawUrl) return rawUrl

  const hashIndex = rawUrl.indexOf('#')
  const hash = hashIndex >= 0 ? rawUrl.slice(hashIndex) : ''
  const withoutHash = hashIndex >= 0 ? rawUrl.slice(0, hashIndex) : rawUrl
  const [basePath, queryString = ''] = withoutHash.split('?')
  const searchParams = new URLSearchParams(queryString)

  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    searchParams.set(key, String(value))
  })

  const nextQuery = searchParams.toString()
  return `${basePath}${nextQuery ? `?${nextQuery}` : ''}${hash}`
}

/**
 * 为 API / 资源 URL 自动附加 access_token（用于 img/src、a[href] 等无法带请求头的场景）。
 */
export function withAccessToken(rawUrl: string): string {
  if (!rawUrl) return rawUrl
  let resolvedUrl = rawUrl

  if (!accessToken) return resolvedUrl
  const isAbsoluteHttp = /^https?:\/\//i.test(resolvedUrl)

  if (isAbsoluteHttp) {
    try {
      const parsed = new URL(resolvedUrl)
      const backendBase = getBackendBaseUrl()
      let isBackendOrigin = false
      if (backendBase) {
        try {
          const backendOrigin = new URL(backendBase).origin
          if (parsed.origin === backendOrigin) {
            isBackendOrigin = true
          }
        } catch {
          // ignore
        }
      }
      const isLoopbackBackend =
        (parsed.hostname === '127.0.0.1' || parsed.hostname === 'localhost') &&
        (parsed.port === '12398' || !parsed.port)
      const isWindowOrigin = typeof window !== 'undefined' && parsed.origin === window.location.origin

      const isTargetApi =
        (isWindowOrigin || isBackendOrigin || isLoopbackBackend) &&
        (parsed.pathname.startsWith('/api/') || parsed.pathname.startsWith('/output/'))

      if (!isTargetApi) return resolvedUrl
    } catch {
      return resolvedUrl
    }
  } else if (!resolvedUrl.startsWith('/api/') && !resolvedUrl.startsWith('/output/')) {
    return resolvedUrl
  }

  return appendUrlParams(resolvedUrl, { access_token: accessToken })
}

axios.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers = config.headers || {}
    if (!('Authorization' in config.headers)) {
      ;(config.headers as any).Authorization = `Bearer ${accessToken}`
    }
  }
  return config
})

// ==================== 通用工具函数 ====================

/**
 * 处理 axios 错误的通用函数
 */
function handleAxiosError(error: any, defaultMessage: string, defaultReturn: any = {}): any {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return { success: false, ...defaultReturn, error: '请求超时，请检查网络连接' }
    }
    if (!error.response) {
      return { success: false, ...defaultReturn, error: '网络连接失败，请检查本地后端服务是否启动' }
    }
    if (error.response.status === 404) {
      return { success: false, ...defaultReturn, error: '资源不存在' }
    }
    const errorMessage =
      error.response?.data?.error ||
      error.response?.data?.message ||
      error.message ||
      defaultMessage
    return { success: false, ...defaultReturn, error: errorMessage }
  }
  return { success: false, ...defaultReturn, error: '未知错误，请稍后重试' }
}

function extractDownloadFilename(contentDisposition: string): string | undefined {
  if (!contentDisposition) return undefined

  const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8Match && utf8Match[1]) {
    try {
      return decodeURIComponent(utf8Match[1]).trim()
    } catch {
      return utf8Match[1].trim()
    }
  }

  const plainMatch = contentDisposition.match(/filename="?([^";]+)"?/i)
  return plainMatch && plainMatch[1] ? plainMatch[1].trim() : undefined
}

/**
 * SSE 事件处理器类型
 */
type SSEEventHandlers = Record<string, (data: any) => void>

/**
 * 通用 SSE 流处理函数
 */
async function handleSSEStream(
  url: string,
  body: any,
  handlers: SSEEventHandlers,
  onStreamError: (error: Error) => void
) {
  try {
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
    const headers: Record<string, string> = { ...getAuthHeaders() }
    if (!isFormData) {
      headers['Content-Type'] = 'application/json'
    }

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: isFormData ? body : JSON.stringify(body)
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const reader = response.body?.getReader()
    if (!reader) {
      throw new Error('无法读取响应流')
    }

    const decoder = new TextDecoder()
    let buffer = ''
    let currentEventType = 'message'
    let currentDataLines: string[] = []

    const dispatchEvent = () => {
      if (currentDataLines.length === 0) {
        currentEventType = 'message'
        return
      }

      const rawData = currentDataLines.join('\n').trim()
      currentDataLines = []
      if (!rawData) {
        currentEventType = 'message'
        return
      }

      try {
        const parsed = JSON.parse(rawData)
        const handler = handlers[currentEventType]
        if (handler) handler(parsed)
      } catch (e) {
        console.error('解析 SSE 数据失败:', e)
      } finally {
        currentEventType = 'message'
      }
    }

    const consumeBufferByLine = (flushRemaining: boolean) => {
      let newlineIndex = buffer.indexOf('\n')
      while (newlineIndex >= 0) {
        let line = buffer.slice(0, newlineIndex)
        buffer = buffer.slice(newlineIndex + 1)

        if (line.endsWith('\r')) {
          line = line.slice(0, -1)
        }

        // 空行表示一个 SSE 事件结束，触发分发
        if (!line.trim()) {
          dispatchEvent()
          newlineIndex = buffer.indexOf('\n')
          continue
        }

        if (line.startsWith('event:')) {
          currentEventType = line.slice(6).trim() || 'message'
        } else if (line.startsWith('data:')) {
          currentDataLines.push(line.slice(5).trimStart())
        }

        newlineIndex = buffer.indexOf('\n')
      }

      if (!flushRemaining) return

      // 处理尾包未换行的最后一行
      if (buffer.length > 0) {
        let line = buffer
        buffer = ''
        if (line.endsWith('\r')) {
          line = line.slice(0, -1)
        }

        if (line.startsWith('event:')) {
          currentEventType = line.slice(6).trim() || 'message'
        } else if (line.startsWith('data:')) {
          currentDataLines.push(line.slice(5).trimStart())
        }
      }

      dispatchEvent()
    }

    while (true) {
      const { done, value } = await reader.read()

      if (value) {
        buffer += decoder.decode(value, { stream: true })
        consumeBufferByLine(false)
      }

      if (done) {
        buffer += decoder.decode()
        consumeBufferByLine(true)
        break
      }
    }
  } catch (error) {
    onStreamError(error as Error)
  }
}

// ==================== 类型定义 ====================

export interface Page {
  index: number
  type: 'cover' | 'content' | 'summary'
  content: string
  user_image?: string // 页面级参考图（Base64）
  image_suggestion?: string // AI 生成的配图建议
}

export interface OutlineResponse {
  success: boolean
  outline?: string
  pages?: Page[]
  error?: string
  has_images?: boolean
}

export interface OutlineStreamStartEvent {
  success: boolean
  message?: string
}

export interface OutlineStreamFinishEvent extends OutlineResponse {
  elapsed?: number
}

export interface OutlineStreamParams {
  topic: string
  images?: File[]
  sourceContent?: string
  templateRef?: TemplateReferencePayload
  enableSearch?: boolean
  searchProvider?: string
}

export interface OutlineEditStreamParams {
  topic: string
  current_outline?: string
  current_pages?: Page[]
  revision_request?: string
  mode?: 'suggest_only' | 'revise'
  template_ref?: TemplateReferencePayload
}

export interface OutlineEditStreamPageEvent {
  success: boolean
  mode: 'suggest_only' | 'revise'
  page: Page
}

export interface OutlineEditStreamFinishEvent {
  success: boolean
  mode: 'suggest_only' | 'revise'
  outline: string
  pages: Page[]
}

export interface ProgressEvent {
  index: number
  status: 'generating' | 'done' | 'error'
  current?: number
  total?: number
  image_url?: string
  message?: string
}

export interface FinishEvent {
  success: boolean
  task_id: string
  images: string[]
}

export interface ImagePromptContext {
  userPrompt?: string
  systemPrompt?: string
}

export interface ImageJobItem {
  page_index: number
  status: 'queued' | 'success' | 'failed'
  image_url?: string
  error?: string
  updated_at?: string
}

export interface ImageJobDetail {
  id: string
  status: 'queued' | 'running' | 'success' | 'failed' | 'cancelled'
  task_id?: string | null
  payload?: Record<string, any>
  result?: Record<string, any>
  error?: string | null
  total_pages: number
  completed_pages: number
  failed_pages: number
  items?: ImageJobItem[]
}

export interface PublishRecordItem {
  account_id?: string
  account_name: string
  account_alias?: string
  post_url?: string
  published_at: string
}

export interface PublishInfo {
  is_published: boolean
  last_published_at?: string | null
  records: PublishRecordItem[]
}

export interface HistoryRecord {
  id: string
  title: string
  created_at: string
  updated_at: string
  status: string
  thumbnail: string | null
  page_count: number
  task_id: string | null
  is_published?: boolean
  published_accounts?: string[]
  last_published_at?: string
  post_url?: string
  publish_info?: PublishInfo
}

export interface HistoryDetail {
  id: string
  title: string
  created_at: string
  updated_at: string
  outline: { raw: string; pages: Page[] }
  images: { task_id: string | null; generated: string[] }
  content?: { titles: string[]; copywriting: string; tags: string[] }
  status: string
  thumbnail: string | null
  is_published?: boolean
  published_accounts?: string[]
  last_published_at?: string
  post_url?: string
  publish_info?: PublishInfo
}

export interface UpdateHistoryParams {
  outline?: { raw: string; pages: Page[] }
  images?: { task_id: string | null; generated: string[] }
  status?: string
  thumbnail?: string
  content?: { titles: string[]; copywriting: string; tags: string[] }
}

export interface VibeSurfStatus {
  running: boolean
  message: string
  version?: string
  binary_installed?: boolean
  binary_path?: string
  url?: string
  pid?: number | null
}

export interface XiaohongshuAccount {
  id: string
  username: string
  red_num?: string
  avatar?: string
  alias?: string
  is_active: boolean
  creator_authorized?: boolean
  status?: string
  created_at?: string
  updated_at?: string
  last_used_at?: string
}

export interface LoginStatus {
  logged_in: boolean
  creator_authorized?: boolean
  username?: string
  active_account?: XiaohongshuAccount | null
  message: string
}

export interface PublishProgressEvent {
  step: string
  message: string
  progress?: number
  success?: boolean
  error?: string
  post_url?: string
}

export interface PublishData {
  images: string[]
  title: string
  content: string
  tags: string[]
  record_id?: string
}

export interface ContentResponse {
  success: boolean
  titles?: string[]
  copywriting?: string
  tags?: string[]
  error?: string
}

export interface HealthResponse {
  success: boolean
  message?: string
  auth_required?: boolean
  rate_limit?: string
}

export interface SearchStatusResponse {
  success: boolean
  active_provider?: string
  provider?: string
  enabled?: boolean
  configured?: boolean
  error?: string
}

export interface ScrapeResultData {
  title: string
  content: string
  word_count: number
  url: string
}

export interface ScrapeResult {
  success: boolean
  data?: ScrapeResultData
  error?: string
}

export interface TemplateReferencePayload {
  id: string
  title: string
  category?: string
  description?: string
  prompt?: string
  stylePrompt?: string
  tags?: string[]
}

export interface TemplateItem {
  id: string
  title: string
  description: string
  category: string
  coverImage: string
  fullImage: string
  tags: string[]
  prompt: string
  usageCount: number
  isHot: boolean
  isNew: boolean
  createdAt?: string
  stylePrompt?: string
}

export interface TemplateCategory {
  name: string
  count: number
}

export interface TemplatesResponse {
  success: boolean
  templates: TemplateItem[]
  total: number
  q?: string
  category?: string
  error?: string
}

export interface TemplateCategoriesResponse {
  success: boolean
  categories: TemplateCategory[]
  error?: string
}

export interface TemplateDetailResponse {
  success: boolean
  template?: TemplateItem
  error?: string
}

export async function getHealth(): Promise<HealthResponse> {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      headers: { ...getAuthHeaders() }
    })
    if (!response.ok) {
      return { success: false, message: `HTTP ${response.status}` }
    }
    return await response.json()
  } catch (error: any) {
    return { success: false, message: error?.message || 'health check failed' }
  }
}

export async function verifyAccessToken(): Promise<boolean> {
  try {
    const response = await axios.get(`${API_BASE_URL}/config`, { timeout: 5000 })
    return response.data?.success === true
  } catch {
    return false
  }
}

export async function getSearchStatus(provider?: string): Promise<SearchStatusResponse> {
  try {
    const response = await axios.get(`${API_BASE_URL}/search/status`, {
      timeout: 8000,
      params: provider ? { provider } : undefined
    })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取搜索服务状态失败', {
      enabled: false,
      configured: false
    })
  }
}

export async function scrapeUrl(url: string, provider?: string): Promise<ScrapeResult> {
  try {
    const response = await axios.post(`${API_BASE_URL}/search/scrape`, {
      url,
      provider: provider || undefined
    }, { timeout: 90000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '抓取网页失败')
  }
}

export async function getTemplates(params?: {
  q?: string
  category?: string
  limit?: number
}): Promise<TemplatesResponse> {
  try {
    const response = await axios.get(`${API_BASE_URL}/templates`, { params, timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取模板列表失败', { templates: [], total: 0 })
  }
}

export async function getTemplateCategories(): Promise<TemplateCategoriesResponse> {
  try {
    const response = await axios.get(`${API_BASE_URL}/templates/categories`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取模板分类失败', { categories: [] })
  }
}

export async function getTemplateDetail(templateId: string): Promise<TemplateDetailResponse> {
  try {
    const response = await axios.get(`${API_BASE_URL}/templates/${templateId}`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取模板详情失败')
  }
}

// ==================== 大纲生成 API ====================

export async function generateOutline(
  topic: string,
  images?: File[],
  sourceContent?: string,
  templateRef?: TemplateReferencePayload,
  searchProvider?: string
): Promise<OutlineResponse> {
  if (images && images.length > 0) {
    const formData = new FormData()
    formData.append('topic', topic)
    if (sourceContent) {
      formData.append('source_content', sourceContent)
    }
    if (templateRef) {
      formData.append('template_ref', JSON.stringify(templateRef))
    }
    if (searchProvider) {
      formData.append('search_provider', searchProvider)
    }
    images.forEach(file => formData.append('images', file))
    const response = await axios.post<OutlineResponse>(`${API_BASE_URL}/outline`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    return response.data
  }
  const response = await axios.post<OutlineResponse>(`${API_BASE_URL}/outline`, {
    topic,
    source_content: sourceContent || undefined,
    template_ref: templateRef || undefined,
    search_provider: searchProvider || undefined
  })
  return response.data
}

export async function generateOutlineStream(
  params: OutlineStreamParams,
  onStart: (event: OutlineStreamStartEvent) => void,
  onFinish: (event: OutlineStreamFinishEvent) => void,
  onError: (event: { success: boolean; error?: string }) => void,
  onStreamError: (error: Error) => void
) {
  const { topic, images, sourceContent, templateRef, enableSearch, searchProvider } = params
  let body: FormData | Record<string, any>

  if (images && images.length > 0) {
    const formData = new FormData()
    formData.append('topic', topic)
    formData.append('enable_search', String(!!enableSearch))
    if (sourceContent) {
      formData.append('source_content', sourceContent)
    }
    if (templateRef) {
      formData.append('template_ref', JSON.stringify(templateRef))
    }
    if (searchProvider) {
      formData.append('search_provider', searchProvider)
    }
    images.forEach(file => formData.append('images', file))
    body = formData
  } else {
    body = {
      topic,
      enable_search: !!enableSearch,
      source_content: sourceContent || undefined,
      template_ref: templateRef || undefined,
      search_provider: searchProvider || undefined
    }
  }

  await handleSSEStream(
    `${API_BASE_URL}/outline/stream`,
    body,
    {
      start: onStart,
      finish: onFinish,
      error: onError
    },
    onStreamError
  )
}

export async function editOutlineStream(
  params: OutlineEditStreamParams,
  onStart: (event: { success: boolean; mode: 'suggest_only' | 'revise'; message?: string }) => void,
  onPage: (event: OutlineEditStreamPageEvent) => void,
  onFinish: (event: OutlineEditStreamFinishEvent) => void,
  onError: (event: { success: boolean; mode: 'suggest_only' | 'revise'; error?: string }) => void,
  onStreamError: (error: Error) => void
) {
  await handleSSEStream(
    `${API_BASE_URL}/outline/edit/stream`,
    params,
    {
      start: onStart,
      page: onPage,
      finish: onFinish,
      error: onError
    },
    onStreamError
  )
}

// ==================== 图片生成 API ====================

export function getImageUrl(
  taskId: string | null | undefined,
  filename: string | null | undefined,
  thumbnail = true
): string {
  if (!taskId || !filename) return ''

  return withAccessToken(
    appendUrlParams(`${API_BASE_URL}/images/${taskId}/${filename}`, {
      thumbnail
    })
  )
}

async function toBase64Images(userImages?: File[]): Promise<string[]> {
  if (!userImages || userImages.length === 0) return []
  return Promise.all(
    userImages.map(file => new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result as string)
      reader.onerror = reject
      reader.readAsDataURL(file)
    }))
  )
}

export async function createImageJob(
  pages: Page[],
  taskId: string | null,
  fullOutline: string,
  userImages?: File[],
  userTopic?: string,
  promptContext?: ImagePromptContext,
  recordId?: string | null
): Promise<{ success: boolean; job_id?: string; status?: string; error?: string }> {
  try {
    const userImagesBase64 = await toBase64Images(userImages)
    const response = await axios.post(`${API_BASE_URL}/image-jobs`, {
      pages,
      task_id: taskId,
      record_id: recordId || undefined,
      full_outline: fullOutline,
      user_images: userImagesBase64.length > 0 ? userImagesBase64 : undefined,
      user_topic: userTopic || '',
      user_prompt: promptContext?.userPrompt,
      system_prompt: promptContext?.systemPrompt
    })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '创建图片任务失败')
  }
}

export async function getImageJob(jobId: string): Promise<{
  success: boolean
  data?: ImageJobDetail
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/image-jobs/${jobId}`, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取图片任务失败')
  }
}

export async function regenerateImage(
  taskId: string,
  page: Page,
  useReference = true,
  context?: {
    fullOutline?: string
    userTopic?: string
    userPrompt?: string
    systemPrompt?: string
  }
): Promise<{ success: boolean; index: number; image_url?: string; error?: string }> {
  const response = await axios.post(`${API_BASE_URL}/regenerate`, {
    task_id: taskId,
    page,
    use_reference: useReference,
    full_outline: context?.fullOutline,
    user_topic: context?.userTopic,
    user_prompt: context?.userPrompt,
    system_prompt: context?.systemPrompt
  })
  return response.data
}

export async function retryFailedImages(
  taskId: string,
  pages: Page[],
  onProgress: (event: ProgressEvent) => void,
  onComplete: (event: ProgressEvent) => void,
  onError: (event: ProgressEvent) => void,
  onFinish: (event: { success: boolean; total: number; completed: number; failed: number }) => void,
  onStreamError: (error: Error) => void,
  promptContext?: ImagePromptContext
) {
  await handleSSEStream(
    `${API_BASE_URL}/retry-failed`,
    {
      task_id: taskId,
      pages,
      user_prompt: promptContext?.userPrompt,
      system_prompt: promptContext?.systemPrompt
    },
    {
      retry_start: (data) => onProgress({ index: -1, status: 'generating', message: data.message }),
      complete: onComplete,
      error: onError,
      retry_finish: onFinish
    },
    onStreamError
  )
}

// ==================== 历史记录 API ====================

export async function createHistory(
  topic: string,
  outline: { raw: string; pages: Page[] },
  taskId?: string,
  content?: { titles: string[]; copywriting: string; tags: string[] }
): Promise<{ success: boolean; record_id?: string; error?: string }> {
  try {
    const response = await axios.post(
      `${API_BASE_URL}/history`,
      { topic, outline, task_id: taskId, content },
      { timeout: 10000 }
    )
    return response.data
  } catch (error) {
    return handleAxiosError(error, '创建历史记录失败')
  }
}

export async function getHistoryList(
  page = 1,
  pageSize = 20,
  status?: string
): Promise<{
  success: boolean
  records: HistoryRecord[]
  total: number
  page: number
  page_size: number
  total_pages: number
  error?: string
}> {
  const defaultReturn = { records: [], total: 0, page: 1, page_size: pageSize, total_pages: 0 }
  try {
    const params: any = { page, page_size: pageSize }
    if (status) params.status = status
    const response = await axios.get(`${API_BASE_URL}/history`, { params, timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取历史记录列表失败', defaultReturn)
  }
}

export async function getHistory(recordId: string): Promise<{
  success: boolean
  record?: HistoryDetail
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/history/${recordId}`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取历史记录详情失败')
  }
}

export async function updateHistory(
  recordId: string,
  data: UpdateHistoryParams
): Promise<{ success: boolean; error?: string }> {
  try {
    const response = await axios.put(`${API_BASE_URL}/history/${recordId}`, data, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '更新历史记录失败')
  }
}

export async function recordHistoryPublish(
  recordId: string,
  data: {
    account_id?: string
    account_name?: string
    account_alias?: string
    post_url?: string
    published_at?: string
  }
): Promise<{ success: boolean; error?: string }> {
  try {
    const response = await axios.post(`${API_BASE_URL}/history/${recordId}/publish-record`, data, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '记录发布信息失败')
  }
}

export async function checkHistoryExists(recordId: string): Promise<boolean> {
  try {
    const response = await axios.get(`${API_BASE_URL}/history/${recordId}/exists`, { timeout: 5000 })
    return response.data.exists === true
  } catch {
    return false
  }
}

export async function deleteHistory(recordId: string): Promise<{ success: boolean; error?: string }> {
  try {
    const response = await axios.delete(`${API_BASE_URL}/history/${recordId}`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '删除历史记录失败')
  }
}

export async function searchHistory(keyword: string): Promise<{
  success: boolean
  records: HistoryRecord[]
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/history/search`, { params: { keyword }, timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '搜索历史记录失败', { records: [] })
  }
}

export async function getHistoryStats(): Promise<{
  success: boolean
  total: number
  by_status: Record<string, number>
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/history/stats`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取统计信息失败', { total: 0, by_status: {} })
  }
}

export async function scanAllTasks(): Promise<{
  success: boolean
  total_tasks?: number
  synced?: number
  failed?: number
  orphan_tasks?: string[]
  results?: any[]
  error?: string
}> {
  const response = await axios.post(`${API_BASE_URL}/history/scan-all`)
  return response.data
}

// ==================== 配置管理 API ====================

export type ProviderCategory = 'text' | 'image' | 'search'

export interface ConfigFileMeta {
  path?: string
  exists?: boolean
  source?: 'local' | 'example' | 'default' | string
}

export interface ConfigMeta {
  storage_mode?: 'yaml' | 'supabase' | string
  data_dir?: string
  env_file?: string
  files?: {
    text?: ConfigFileMeta
    image?: ConfigFileMeta
    search?: ConfigFileMeta
  }
  env_overrides?: {
    auth_enabled?: boolean
    debug?: boolean
    redink_data_dir_set?: boolean
  }
}

export interface Config {
  text_generation: { active_provider: string; providers: Record<string, any> }
  image_generation: { active_provider: string; providers: Record<string, any> }
  search: {
    active_provider: string
    auto_test_on_startup?: boolean
    max_results?: number
    timeout_seconds?: number
    providers: Record<string, {
      type: string
      enabled?: boolean
      base_url?: string
      model?: string
      api_key?: string
      api_key_masked?: string
      _has_api_key?: boolean
      _clear_api_key?: boolean
    }>
  }
}

export interface ConfigResponse {
  success: boolean
  config?: Config
  meta?: ConfigMeta
  message?: string
  error?: string
}

export interface TestConnectionPayload {
  category?: ProviderCategory
  type: string
  provider_name?: string
  api_key?: string
  base_url?: string
  model?: string
  endpoint_type?: string
}

export async function downloadHistoryZip(
  recordId: string,
  content?: { titles: string[]; copywriting: string; tags: string[] }
): Promise<{ blob: Blob; filename: string }> {
  const hasContent = Boolean(
    content && (
      (Array.isArray(content.titles) && content.titles.some(t => String(t || '').trim())) ||
      String(content.copywriting || '').trim() ||
      (Array.isArray(content.tags) && content.tags.some(t => String(t || '').trim()))
    )
  )

  const requestConfig = {
    responseType: 'blob' as const,
    timeout: 60000,
    params: { _: Date.now() }
  }

  const response = hasContent
    ? await axios.post(`${API_BASE_URL}/history/${recordId}/download`, { content }, requestConfig)
    : await axios.get(`${API_BASE_URL}/history/${recordId}/download`, requestConfig)

  const contentDisposition = String(response.headers['content-disposition'] || '')
  const filename = extractDownloadFilename(contentDisposition) || 'images.zip'

  return {
    blob: response.data,
    filename
  }
}

export async function getConfig(): Promise<ConfigResponse> {
  try {
    const response = await axios.get(`${API_BASE_URL}/config`, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取配置失败')
  }
}

export async function updateConfig(config: Partial<Config>): Promise<{ success: boolean; message?: string; error?: string }> {
  try {
    const response = await axios.post(`${API_BASE_URL}/config`, config, { timeout: 20000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '更新配置失败')
  }
}

export async function testConnection(
  config: TestConnectionPayload
): Promise<{ success: boolean; message?: string; error?: string }> {
  try {
    const response = await axios.post(`${API_BASE_URL}/config/test`, config, { timeout: 35000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '测试连接失败')
  }
}

export const testConfig = testConnection

export async function reloadConfig(): Promise<ConfigResponse> {
  try {
    const response = await axios.post(`${API_BASE_URL}/config/reload`, {}, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '重新加载配置失败')
  }
}

export async function resetDefaultPresets(): Promise<ConfigResponse> {
  try {
    const response = await axios.post(`${API_BASE_URL}/config/reset-defaults`, {}, { timeout: 20000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '载入默认预设失败')
  }
}

// ==================== 内容生成 API ====================

export async function generateContent(
  topic: string,
  outline: string,
  recordId?: string
): Promise<ContentResponse> {
  const response = await axios.post<ContentResponse>(`${API_BASE_URL}/content`, {
    topic,
    outline,
    record_id: recordId
  })
  return response.data
}

// ==================== 知识库 API ====================

export async function getKnowledgeFrameworks(): Promise<{
  success: boolean
  frameworks?: any[]
  total?: number
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/knowledge/frameworks`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取理论框架失败', { frameworks: [] })
  }
}

export async function getKnowledgeChartTypes(): Promise<{
  success: boolean
  chart_types?: any[]
  total?: number
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/knowledge/chart-types`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取图表类型失败', { chart_types: [] })
  }
}

export async function getKnowledgeVisualStyles(): Promise<{
  success: boolean
  visual_styles?: any[]
  total?: number
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/knowledge/visual-styles`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取视觉风格失败', { visual_styles: [] })
  }
}

// ==================== 发布 API (VibeSurf) ====================

export async function checkVibeSurfStatus(): Promise<{ success: boolean; status?: VibeSurfStatus; error?: string }> {
  try {
    const response = await axios.get(`${API_BASE_URL}/publish/status`, { timeout: 20000 })
    const data = response.data || {}
    if (data.success === false) {
      return { success: false, error: data.error || 'check status failed' }
    }

    const running = Boolean(data.running)
    const binaryInstalled = data.binary_installed !== false
    const message = String(
      data.message ||
      (running ? '服务运行中' : (binaryInstalled ? '服务未运行' : '未安装 xiaohongshu-mcp'))
    )

    return {
      success: true,
      status: {
        running,
        message,
        version: data.version,
        binary_installed: data.binary_installed,
        binary_path: data.binary_path,
        url: data.url,
        pid: data.pid
      }
    }
  } catch (error) {
    return handleAxiosError(error, '检查状态失败')
  }
}

export async function startVibeSurfService(): Promise<{
  success: boolean
  running?: boolean
  error?: string
  status?: VibeSurfStatus
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/start`, {}, { timeout: 65000 })
    const data = response.data || {}
    const running = Boolean(data.running)
    return {
      success: data.success !== false && running,
      running,
      error: data.error,
      status: {
        running,
        message: data.message || (running ? '服务已启动' : '服务未运行'),
        version: data.version,
        binary_installed: data.binary_installed,
        binary_path: data.binary_path,
        url: data.url,
        pid: data.pid
      }
    }
  } catch (error) {
    return handleAxiosError(error, '启动 VibeSurf 服务失败')
  }
}

export async function installXiaohongshuMcp(): Promise<{
  success: boolean
  message?: string
  error?: string
  output?: string
  status?: VibeSurfStatus
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/install-tools`, {}, { timeout: 360000 })
    return response.data || { success: false, error: '安装失败' }
  } catch (error) {
    return handleAxiosError(error, '安装 xiaohongshu-mcp 失败')
  }
}

export async function checkXiaohongshuLogin(): Promise<{ success: boolean; status?: LoginStatus; error?: string }> {
  try {
    const response = await axios.get(`${API_BASE_URL}/publish/login-check`, { timeout: 90000 })
    const data = response.data || {}
    if (data.success === false) {
      return { success: false, error: data.error || data.message || 'check login failed' }
    }

    const loggedIn = Boolean(data.logged_in)
    const creatorAuthorized = Boolean(data.creator_authorized ?? loggedIn)
    return {
      success: true,
      status: {
        logged_in: loggedIn,
        creator_authorized: creatorAuthorized,
        username: data.username || data.user_info?.username,
        active_account: data.active_account || null,
        message: String(data.message || (loggedIn ? '已登录' : '未登录，请先登录小红书'))
      }
    }
  } catch (error) {
    return handleAxiosError(error, '检查登录状态失败')
  }
}

export async function openCreatorLogin(): Promise<{
  success: boolean
  message?: string
  error?: string
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/creator-login`, {}, { timeout: 30000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '打开创作者中心登录失败')
  }
}

export async function openXiaohongshuLogin(): Promise<{
  success: boolean
  message?: string
  error?: string
  qrcode?: string
  login_mode?: string
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/login`, {}, { timeout: 30000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '打开登录页面失败')
  }
}

// ==================== 多账号管理 API ====================

export async function fetchXiaohongshuAccounts(): Promise<{
  success: boolean
  accounts: XiaohongshuAccount[]
  active_account_id?: string | null
  active_account?: XiaohongshuAccount | null
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/publish/accounts`, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取小红书账号列表失败')
  }
}

export async function switchXiaohongshuAccount(accountId: string): Promise<{
  success: boolean
  message?: string
  active_account?: XiaohongshuAccount
  error?: string
}> {
  try {
    const response = await axios.post(
      `${API_BASE_URL}/publish/accounts/switch`,
      { account_id: accountId },
      { timeout: 30000 }
    )
    return response.data
  } catch (error) {
    return handleAxiosError(error, '切换小红书账号失败')
  }
}

export async function startAddXiaohongshuAccount(): Promise<{
  success: boolean
  qrcode?: string
  timeout?: number
  message?: string
  error?: string
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/accounts/start-add`, {}, { timeout: 45000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '启动扫码添加账号失败')
  }
}

export async function checkAddXiaohongshuAccountStatus(): Promise<{
  success: boolean
  logged_in?: boolean
  account?: XiaohongshuAccount
  message?: string
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/publish/accounts/check-add-status`, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '检查账号添加状态失败')
  }
}

export async function cancelAddXiaohongshuAccount(): Promise<{
  success: boolean
  message?: string
  active_account?: XiaohongshuAccount | null
  error?: string
}> {
  try {
    const response = await axios.post(`${API_BASE_URL}/publish/accounts/cancel-add`, {}, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '取消添加账号失败')
  }
}

export async function importXiaohongshuCookies(
  cookieInput: string,
  alias?: string
): Promise<{
  success: boolean
  message?: string
  account?: XiaohongshuAccount
  error?: string
}> {
  try {
    const response = await axios.post(
      `${API_BASE_URL}/publish/accounts/import`,
      { cookie_input: cookieInput, alias: alias || '' },
      { timeout: 30000 }
    )
    return response.data
  } catch (error) {
    return handleAxiosError(error, '导入 Cookie 失败')
  }
}

export async function updateXiaohongshuAccountAlias(
  accountId: string,
  alias: string
): Promise<{
  success: boolean
  account?: XiaohongshuAccount
  error?: string
}> {
  try {
    const response = await axios.put(
      `${API_BASE_URL}/publish/accounts/${accountId}`,
      { alias },
      { timeout: 15000 }
    )
    return response.data
  } catch (error) {
    return handleAxiosError(error, '修改账号备注失败')
  }
}

export async function deleteXiaohongshuAccount(accountId: string): Promise<{
  success: boolean
  message?: string
  accounts?: XiaohongshuAccount[]
  active_account?: XiaohongshuAccount | null
  error?: string
}> {
  try {
    const response = await axios.delete(`${API_BASE_URL}/publish/accounts/${accountId}`, { timeout: 15000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '删除小红书账号失败')
  }
}

export async function refreshXiaohongshuAccountStatus(accountId?: string): Promise<{
  success: boolean
  message?: string
  account?: XiaohongshuAccount
  error?: string
}> {
  try {
    const response = await axios.post(
      `${API_BASE_URL}/publish/accounts/refresh`,
      { account_id: accountId },
      { timeout: 20000 }
    )
    return response.data
  } catch (error) {
    return handleAxiosError(error, '刷新账号状态失败')
  }
}

export async function publishToXiaohongshu(
  data: PublishData,
  onProgress: (event: PublishProgressEvent) => void,
  onComplete: (event: PublishProgressEvent) => void,
  onError: (event: PublishProgressEvent) => void,
  onStreamError: (error: Error) => void
) {
  try {
    onProgress({
      step: '提交请求',
      message: '正在发布到小红书...',
      progress: 30
    })

    const response = await axios.post(`${API_BASE_URL}/publish/xiaohongshu`, data, { timeout: 300000 })
    const result = response.data || {}

    if (result.success) {
      onComplete({
        step: '发布完成',
        message: result.message || '发布成功',
        progress: 100,
        success: true,
        post_url: result.post_url
      })
      return
    }

    const failMessage = result.error || result.message || '发布失败'
    onError({
      step: '发布失败',
      message: failMessage,
      success: false,
      error: failMessage
    })
  } catch (error: any) {
    const parsed = handleAxiosError(error, '发布失败')
    const errorMessage = String(parsed?.error || error?.message || '发布失败')
    onError({
      step: '发布异常',
      message: errorMessage,
      success: false,
      error: errorMessage
    })
    onStreamError(new Error(errorMessage))
  }
}

// ==================== 概念可视化历史 API ====================

export interface ConceptHistoryRecord {
  id: string
  title: string
  created_at: string
  updated_at: string
  status: string
  task_id: string
  style: string | null
  article_preview: string
  thumbnail: string | null
  image_count: number
}

export interface ConceptHistoryDetail extends ConceptHistoryRecord {
  article_full: string
  pipeline_data: {
    analyze: any
    map: any
    design: any
    generate: any
  }
}

export async function getConceptHistoryList(
  page = 1,
  pageSize = 20,
  status?: string
): Promise<{
  success: boolean
  data?: {
    records: ConceptHistoryRecord[]
    total: number
    page: number
    page_size: number
    total_pages: number
  }
  error?: string
}> {
  try {
    const params: any = { page, page_size: pageSize }
    if (status) params.status = status
    const response = await axios.get(`${API_BASE_URL}/concept/history`, { params, timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取概念历史列表失败', { data: { records: [], total: 0, page: 1, page_size: pageSize, total_pages: 0 } })
  }
}

export async function getConceptHistory(recordId: string): Promise<{
  success: boolean
  data?: ConceptHistoryDetail
  error?: string
}> {
  try {
    const response = await axios.get(`${API_BASE_URL}/concept/history/${recordId}`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '获取概念历史详情失败')
  }
}

export async function deleteConceptHistory(recordId: string): Promise<{ success: boolean; error?: string }> {
  try {
    const response = await axios.delete(`${API_BASE_URL}/concept/history/${recordId}`, { timeout: 10000 })
    return response.data
  } catch (error) {
    return handleAxiosError(error, '删除概念历史记录失败')
  }
}
