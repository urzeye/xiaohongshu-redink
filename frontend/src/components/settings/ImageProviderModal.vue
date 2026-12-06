<template>
  <n-modal
    :show="visible"
    :mask-closable="false"
    :close-on-esc="false"
    :auto-focus="false"
    @mask-click="handleRequestClose"
    @esc="handleRequestClose"
  >
    <div
      class="provider-dialog"
      role="dialog"
      aria-modal="true"
      aria-labelledby="image-provider-modal-title"
    >
      <header class="provider-dialog-header">
        <div class="provider-dialog-title-group">
          <h3 id="image-provider-modal-title">
            {{ isEditing ? '编辑图片服务商' : '添加图片服务商' }}
          </h3>
          <span
            v-if="isDirty"
            class="dirty-pill"
          >
            未保存
          </span>
        </div>
        <button
          type="button"
          class="dialog-close-btn"
          aria-label="关闭弹窗"
          :disabled="saving"
          @click="handleRequestClose"
        >
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </header>

      <div class="provider-dialog-scroll">
        <!-- 控件 ①：快速填充厂商预设 -->
        <section
          v-if="!isEditing"
          class="preset-section"
        >
          <div class="field-label-row">
            <span class="field-label">快速填充厂商预设</span>
            <span class="field-tag">可选</span>
          </div>
          <div class="preset-grid">
            <button
              v-for="preset in imagePresetList"
              :key="preset.key"
              type="button"
              class="preset-chip"
              :class="{ active: selectedPresetKey === preset.key }"
              @click="applyPreset(preset)"
            >
              {{ preset.label }}
            </button>
          </div>
          <p
            v-if="activePresetHint"
            class="field-hint preset-hint"
          >
            {{ activePresetHint }}
          </p>
          <p
            v-else
            class="field-hint"
          >
            点选厂商将自动填充推荐的协议、地址、模型与端点参数，随后可按需修改
          </p>
        </section>

        <!-- 服务商标识 -->
        <div
          v-if="!isEditing"
          class="form-field"
        >
          <label
            class="field-label"
            for="image-provider-name"
          >
            服务商标识 <span class="required-mark">*</span>
          </label>
          <input
            id="image-provider-name"
            type="text"
            class="field-input"
            :class="{ invalid: Boolean(visibleErrors.name) }"
            :value="formData.name"
            placeholder="例如：siliconflow_flux、jimeng"
            autocomplete="off"
            spellcheck="false"
            @input="handleNameInput(($event.target as HTMLInputElement).value)"
            @blur="markTouched('name')"
          />
          <p
            v-if="visibleErrors.name"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.name }}
          </p>
          <p
            v-else
            class="field-hint"
          >
            唯一配置键名（仅字母、数字、下划线、连字符或点号）
          </p>
        </div>

        <div
          v-else
          class="form-field"
        >
          <span class="field-label">服务商标识</span>
          <div class="field-readonly">
            <span class="mono-text">{{ formData.name }}</span>
          </div>
        </div>

        <!-- 控件 ②：底层协议类型 -->
        <div class="form-field">
          <label
            class="field-label"
            for="image-provider-protocol"
          >
            底层协议类型 <span class="required-mark">*</span>
          </label>
          <select
            id="image-provider-protocol"
            class="field-select"
            :class="{ invalid: Boolean(visibleErrors.type) }"
            :value="formData.type"
            @change="handleProtocolChange(($event.target as HTMLSelectElement).value)"
            @blur="markTouched('type')"
          >
            <option
              v-for="opt in typeOptions"
              :key="opt.value"
              :value="opt.value"
            >
              {{ opt.label }}
            </option>
          </select>
          <p
            v-if="visibleErrors.type"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.type }}
          </p>
          <p
            v-else-if="currentProtocolOption?.description"
            class="field-hint"
          >
            {{ currentProtocolOption.description }}
          </p>
        </div>

        <!-- API Key（密码框 + 显隐 + 三态 + 脱敏拦截） -->
        <div class="form-field">
          <div class="field-label-row">
            <label
              class="field-label"
              for="image-provider-apikey"
            >
              API Key
              <span
                v-if="!isEditing"
                class="required-mark"
              >*</span>
            </label>

            <button
              v-if="isEditing && formData._has_api_key && !formData.clear_api_key"
              type="button"
              class="inline-action-btn danger"
              @click="handleToggleClearKey(true)"
            >
              清空已保存密钥
            </button>
            <button
              v-else-if="isEditing && formData._has_api_key && formData.clear_api_key"
              type="button"
              class="inline-action-btn"
              @click="handleToggleClearKey(false)"
            >
              撤销清空
            </button>
          </div>

          <div
            v-if="isEditing && formData._has_api_key"
            class="key-status-bar"
            :class="keyStatusClass"
          >
            <span v-if="formData.clear_api_key">
              保存后将清空已保存的 API Key
            </span>
            <span v-else-if="formData.api_key.trim()">
              保存后将使用下方新密钥替换已保存密钥
            </span>
            <span v-else>
              已保存密钥：<code class="mono-inline">{{ formData.api_key_masked || '已配置' }}</code>（留空保持不变）
            </span>
          </div>

          <div class="password-input-wrap">
            <input
              id="image-provider-apikey"
              :type="showApiKey ? 'text' : 'password'"
              class="field-input has-suffix"
              :class="{ invalid: Boolean(visibleErrors.api_key) }"
              :value="formData.api_key"
              :disabled="Boolean(formData.clear_api_key)"
              :placeholder="apiKeyPlaceholder"
              autocomplete="new-password"
              spellcheck="false"
              @input="handleApiKeyInput(($event.target as HTMLInputElement).value)"
              @blur="markTouched('api_key')"
            />
            <button
              type="button"
              class="input-suffix-btn"
              :disabled="Boolean(formData.clear_api_key)"
              :aria-label="showApiKey ? '隐藏 API Key' : '显示 API Key'"
              @click="showApiKey = !showApiKey"
            >
              <svg
                v-if="showApiKey"
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                <line x1="1" y1="1" x2="23" y2="23" />
              </svg>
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
                <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                <circle cx="12" cy="12" r="3" />
              </svg>
            </button>
          </div>

          <p
            v-if="visibleErrors.api_key"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.api_key }}
          </p>
        </div>

        <!-- Base URL（放开 google_genai 可选 Base URL 编辑） -->
        <div
          v-if="showBaseUrl"
          class="form-field"
        >
          <div class="field-label-row">
            <label
              class="field-label"
              for="image-provider-baseurl"
            >
              Base URL
              <span
                v-if="isBaseUrlRequired"
                class="required-mark"
              >*</span>
              <span
                v-else
                class="field-tag"
              >可选</span>
            </label>
          </div>
          <input
            id="image-provider-baseurl"
            type="url"
            class="field-input"
            :class="{ invalid: Boolean(visibleErrors.base_url) }"
            :value="formData.base_url"
            :placeholder="baseUrlPlaceholder"
            autocomplete="off"
            spellcheck="false"
            @input="updateField('base_url', ($event.target as HTMLInputElement).value)"
            @blur="markTouched('base_url')"
          />
          <p
            v-if="visibleErrors.base_url"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.base_url }}
          </p>
          <p
            v-else-if="previewUrl"
            class="field-hint mono-preview"
          >
            请求预览：{{ previewUrl }}
          </p>
          <p
            v-else-if="formData.type === 'google_genai'"
            class="field-hint"
          >
            留空默认使用 Google AI Studio 官方端点；国内用户可填写中转代理 Base URL。
          </p>
        </div>

        <!-- 模型名称 -->
        <div class="form-field">
          <label
            class="field-label"
            for="image-provider-model"
          >
            模型名称 <span class="required-mark">*</span>
          </label>
          <input
            id="image-provider-model"
            type="text"
            class="field-input"
            :class="{ invalid: Boolean(visibleErrors.model) }"
            :value="formData.model"
            :placeholder="modelPlaceholder"
            autocomplete="off"
            spellcheck="false"
            @input="updateField('model', ($event.target as HTMLInputElement).value)"
            @blur="markTouched('model')"
          />
          <p
            v-if="visibleErrors.model"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.model }}
          </p>
        </div>

        <!-- API 端点路径（仅 image_api 协议） -->
        <div
          v-if="showEndpointType"
          class="form-field"
        >
          <label
            class="field-label"
            for="image-provider-endpoint"
          >
            API 端点路径
          </label>
          <input
            id="image-provider-endpoint"
            type="text"
            class="field-input"
            :class="{ invalid: Boolean(visibleErrors.endpoint_type) }"
            :value="formData.endpoint_type"
            placeholder="例如：/v1/images/generations 或 /v1/chat/completions"
            autocomplete="off"
            spellcheck="false"
            @input="updateField('endpoint_type', ($event.target as HTMLInputElement).value)"
            @blur="markTouched('endpoint_type')"
          />
          <p
            v-if="visibleErrors.endpoint_type"
            class="field-error"
            role="alert"
          >
            {{ visibleErrors.endpoint_type }}
          </p>
          <p
            v-else
            class="field-hint"
          >
            常用端点：/v1/images/generations（标准生图）、/images/generations（火山方舟）、/v1/chat/completions（即梦等返回链接接口）。
          </p>
        </div>

        <!-- 生图策略开关区 -->
        <section class="switch-group">
          <div class="switch-row">
            <div class="switch-copy">
              <span class="switch-title">高并发模式</span>
              <span class="field-hint">
                并行生成多页图片以缩短等待时间，需要接口具备较高并发限额。
              </span>
            </div>
            <button
              type="button"
              role="switch"
              class="dialog-switch"
              :class="{ active: Boolean(formData.high_concurrency) }"
              :aria-checked="Boolean(formData.high_concurrency)"
              aria-label="切换高并发模式"
              @click="updateField('high_concurrency', !formData.high_concurrency)"
            >
              <span class="dialog-switch-thumb" />
            </button>
          </div>

          <div class="switch-row">
            <div class="switch-copy">
              <span class="switch-title">短 Prompt 模式</span>
              <span class="field-hint">
                发送精简版画面提示词，适合存在字符上限的生图接口（如即梦 1600 字符限制）。
              </span>
            </div>
            <button
              type="button"
              role="switch"
              class="dialog-switch"
              :class="{ active: Boolean(formData.short_prompt) }"
              :aria-checked="Boolean(formData.short_prompt)"
              aria-label="切换短 Prompt 模式"
              @click="updateField('short_prompt', !formData.short_prompt)"
            >
              <span class="dialog-switch-thumb" />
            </button>
          </div>

          <div
            v-if="showEndpointType"
            class="switch-row"
          >
            <div class="switch-copy">
              <span class="switch-title">使用原始尺寸标签</span>
              <span class="field-hint">
                开启后透传 4K / HD 等标签；关闭后自动转换为 1024x1024 等标准像素分辨率。
              </span>
            </div>
            <button
              type="button"
              role="switch"
              class="dialog-switch"
              :class="{ active: Boolean(formData.use_size_tag) }"
              :aria-checked="Boolean(formData.use_size_tag)"
              aria-label="切换原始尺寸标签"
              @click="updateField('use_size_tag', !formData.use_size_tag)"
            >
              <span class="dialog-switch-thumb" />
            </button>
          </div>
        </section>
      </div>

      <!-- 未保存变更关闭确认条 -->
      <div
        v-if="showDiscardConfirm"
        class="discard-banner"
        role="alert"
      >
        <span class="discard-text">当前有未保存的修改，确定放弃并关闭吗？</span>
        <div class="discard-actions">
          <button
            type="button"
            class="dialog-btn dialog-btn-ghost dialog-btn-sm"
            @click="showDiscardConfirm = false"
          >
            继续编辑
          </button>
          <button
            type="button"
            class="dialog-btn dialog-btn-danger dialog-btn-sm"
            @click="confirmDiscardClose"
          >
            放弃修改
          </button>
        </div>
      </div>

      <footer class="provider-dialog-footer">
        <button
          type="button"
          class="dialog-btn dialog-btn-ghost"
          :disabled="saving"
          @click="handleRequestClose"
        >
          取消
        </button>
        <button
          type="button"
          class="dialog-btn dialog-btn-secondary"
          :disabled="testing || saving"
          @click="handleTestClick"
        >
          <span
            v-if="testing"
            class="btn-spinner"
          />
          {{ testing ? '测试中...' : '测试连接' }}
        </button>
        <button
          type="button"
          class="dialog-btn dialog-btn-primary"
          :disabled="saving || testing"
          @click="handleSaveClick"
        >
          <span
            v-if="saving"
            class="btn-spinner"
          />
          {{ saving ? '保存中...' : isEditing ? '保存修改' : '添加服务商' }}
        </button>
      </footer>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NModal } from 'naive-ui'
import {
  imagePresetList,
  validateProviderForm,
  normalizeEndpointPath,
  type ProviderForm,
  type ProtocolOption,
  type ProviderPreset,
  type ValidationErrors
} from '../../composables/useProviderForm'

const props = withDefaults(defineProps<{
  visible: boolean
  isEditing: boolean
  formData: ProviderForm
  testing: boolean
  saving?: boolean
  typeOptions: ProtocolOption[]
  existingNames?: string[]
}>(), {
  saving: false,
  existingNames: () => []
})

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'save'): void
  (e: 'test'): void
  (e: 'update:formData', data: ProviderForm): void
}>()

const showApiKey = ref(false)
const showDiscardConfirm = ref(false)
const submitted = ref(false)
const testAttempted = ref(false)
const touched = ref<Record<string, boolean>>({})
const selectedPresetKey = ref('')
const userEditedName = ref(false)
const initialSnapshot = ref('')

function snapshotForm(data: ProviderForm): string {
  return JSON.stringify({
    name: data.name || '',
    type: data.type || '',
    api_key: data.api_key || '',
    clear_api_key: Boolean(data.clear_api_key),
    base_url: data.base_url || '',
    model: data.model || '',
    endpoint_type: data.endpoint_type || '',
    high_concurrency: Boolean(data.high_concurrency),
    short_prompt: Boolean(data.short_prompt),
    use_size_tag: Boolean(data.use_size_tag)
  })
}

watch(
  () => props.visible,
  (isOpen) => {
    if (isOpen) {
      showApiKey.value = false
      showDiscardConfirm.value = false
      submitted.value = false
      testAttempted.value = false
      touched.value = {}
      selectedPresetKey.value = ''
      userEditedName.value = false
      initialSnapshot.value = snapshotForm(props.formData)
    }
  }
)

const isDirty = computed(() => {
  if (!props.visible) return false
  return snapshotForm(props.formData) !== initialSnapshot.value
})

const activePresetHint = computed(() => {
  const found = imagePresetList.find(p => p.key === selectedPresetKey.value)
  return found?.hint || ''
})

const currentProtocolOption = computed(() => {
  return props.typeOptions.find((opt: ProtocolOption) => opt.value === props.formData.type)
})

// 放开 google_genai / dashscope / modelscope / image_api 的 Base URL 编辑（仅 replicate 无需 Base URL）
const showBaseUrl = computed(() => props.formData.type !== 'replicate')
const isBaseUrlRequired = computed(() => props.formData.type === 'image_api')
const showEndpointType = computed(() => props.formData.type === 'image_api')

const apiKeyPlaceholder = computed(() => {
  if (props.formData.clear_api_key) {
    return '已标记清空密钥，点击上方「撤销清空」可恢复'
  }
  if (props.isEditing && props.formData._has_api_key) {
    return '输入新密钥以替换，或留空保持不变'
  }
  return '输入 API Key'
})

const keyStatusClass = computed(() => {
  if (props.formData.clear_api_key) return 'clearing'
  if (props.formData.api_key.trim()) return 'replacing'
  return 'saved'
})

const baseUrlPlaceholder = computed(() => {
  if (props.formData.type === 'google_genai') {
    return '留空默认 Google 官方端点，或填写中转代理地址'
  }
  if (props.formData.type === 'dashscope') {
    return '默认：https://dashscope.aliyuncs.com'
  }
  if (props.formData.type === 'modelscope') {
    return '默认：https://api-inference.modelscope.cn'
  }
  return '例如：https://api.siliconflow.cn'
})

const modelPlaceholder = computed(() => {
  if (props.formData.type === 'google_genai') return '例如：imagen-3.0-generate-002'
  if (props.formData.type === 'dashscope') return '例如：qwen-image-max'
  if (props.formData.type === 'modelscope') return '例如：Tongyi-MAI/Z-Image-Turbo'
  if (props.formData.type === 'replicate') return '例如：owner/model:version-hash'
  return '例如：black-forest-labs/FLUX.1-schnell'
})

const previewUrl = computed(() => {
  const rawBase = props.formData.base_url.trim()
  if (!rawBase) return ''

  const baseUrl = rawBase.replace(/\/+$/, '')

  if (props.formData.type === 'google_genai') {
    const cleanBase = baseUrl.replace(/\/v1beta$/, '').replace(/\/v1$/, '')
    return `${cleanBase}/v1beta/models/${props.formData.model.trim() || '{model}'}:generateImages`
  }

  if (props.formData.type === 'dashscope') {
    return baseUrl
  }

  if (props.formData.type === 'modelscope') {
    return `${baseUrl}/v1/images/generations`
  }

  let endpoint = normalizeEndpointPath(props.formData.endpoint_type, '/v1/images/generations')
  if (/\/(v\d+|api\/v\d+)$/i.test(baseUrl) && /^\/v\d+\//i.test(endpoint)) {
    endpoint = endpoint.replace(/^\/v\d+/, '')
  } else if (!/\/(v\d+|api\/v\d+)$/i.test(baseUrl) && !/^\/v\d+\//i.test(endpoint)) {
    endpoint = `/v1${endpoint}`
  }

  return `${baseUrl}${endpoint}`
})

const validationErrors = computed<ValidationErrors>(() => {
  return validateProviderForm(props.formData, {
    category: 'image',
    isEditing: props.isEditing,
    existingNames: props.existingNames,
    forTest: testAttempted.value && !submitted.value
  })
})

const visibleErrors = computed<ValidationErrors>(() => {
  const out: ValidationErrors = {}
  const all = validationErrors.value
  const fields: (keyof ValidationErrors)[] = ['name', 'type', 'api_key', 'base_url', 'model', 'endpoint_type']
  for (const field of fields) {
    if (all[field] && (submitted.value || testAttempted.value || touched.value[field])) {
      out[field] = all[field]
    }
  }
  return out
})

function markTouched(field: keyof ValidationErrors) {
  touched.value = { ...touched.value, [field]: true }
}

function updateField<K extends keyof ProviderForm>(field: K, value: ProviderForm[K]) {
  showDiscardConfirm.value = false
  emit('update:formData', {
    ...props.formData,
    [field]: value
  })
}

function handleNameInput(value: string) {
  userEditedName.value = value.trim().length > 0
  updateField('name', value)
}

function handleApiKeyInput(value: string) {
  showDiscardConfirm.value = false
  markTouched('api_key')
  emit('update:formData', {
    ...props.formData,
    api_key: value,
    clear_api_key: value.trim() ? false : props.formData.clear_api_key
  })
}

function handleToggleClearKey(shouldClear: boolean) {
  showDiscardConfirm.value = false
  markTouched('api_key')
  emit('update:formData', {
    ...props.formData,
    api_key: shouldClear ? '' : props.formData.api_key,
    clear_api_key: shouldClear
  })
}

function suggestUniquePresetName(baseName: string): string {
  const loweredExisting = new Set(props.existingNames.map((n: string) => n.trim().toLowerCase()))
  if (!loweredExisting.has(baseName.toLowerCase())) {
    return baseName
  }
  let index = 2
  while (loweredExisting.has(`${baseName}_${index}`.toLowerCase())) {
    index += 1
  }
  return `${baseName}_${index}`
}

function applyPreset(preset: ProviderPreset) {
  showDiscardConfirm.value = false
  selectedPresetKey.value = preset.key

  const nextName =
    !props.isEditing && (!userEditedName.value || !props.formData.name.trim())
      ? suggestUniquePresetName(preset.defaultName)
      : props.formData.name

  emit('update:formData', {
    ...props.formData,
    name: nextName,
    type: preset.protocol,
    base_url: preset.base_url,
    model: preset.model,
    endpoint_type: preset.endpoint || props.formData.endpoint_type || '/v1/images/generations',
    use_size_tag: preset.use_size_tag ?? props.formData.use_size_tag ?? false,
    short_prompt: preset.short_prompt ?? props.formData.short_prompt ?? false,
    high_concurrency: preset.high_concurrency ?? props.formData.high_concurrency ?? false
  })
}

function handleProtocolChange(newProtocol: string) {
  showDiscardConfirm.value = false
  markTouched('type')
  const next: ProviderForm = {
    ...props.formData,
    type: newProtocol
  }
  if (newProtocol === 'image_api' && !next.endpoint_type) {
    next.endpoint_type = '/v1/images/generations'
  }
  emit('update:formData', next)
}

function handleRequestClose() {
  if (props.saving) return
  if (isDirty.value) {
    showDiscardConfirm.value = true
    return
  }
  emit('close')
}

function confirmDiscardClose() {
  showDiscardConfirm.value = false
  emit('close')
}

function handleTestClick() {
  testAttempted.value = true
  const errs = validateProviderForm(props.formData, {
    category: 'image',
    isEditing: props.isEditing,
    existingNames: props.existingNames,
    forTest: true
  })
  if (Object.keys(errs).length > 0) return
  emit('test')
}

function handleSaveClick() {
  submitted.value = true
  const errs = validateProviderForm(props.formData, {
    category: 'image',
    isEditing: props.isEditing,
    existingNames: props.existingNames,
    forTest: false
  })
  if (Object.keys(errs).length > 0) return
  emit('save')
}
</script>

<style scoped>
.provider-dialog {
  width: min(560px, calc(100vw - 32px));
  max-height: 88vh;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  color: var(--text-main);
}

.provider-dialog-header {
  padding: 20px 24px;
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.provider-dialog-title-group {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.provider-dialog-header h3 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  color: var(--text-main);
  letter-spacing: -0.01em;
}

.dirty-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 600;
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border: 1px solid var(--color-warning-border);
}

.dialog-close-btn {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-sub);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color var(--transition-fast), color var(--transition-fast), border-color var(--transition-fast);
  flex-shrink: 0;
}

.dialog-close-btn:hover:not(:disabled) {
  background: var(--bg-elevated);
  border-color: var(--border-color);
  color: var(--text-main);
}

.dialog-close-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.provider-dialog-scroll {
  padding: 22px 24px;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.preset-section {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.preset-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.preset-chip {
  min-height: 32px;
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color var(--transition-fast), color var(--transition-fast), background-color var(--transition-fast);
}

.preset-chip:hover {
  border-color: var(--border-hover);
  color: var(--text-main);
}

.preset-chip.active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
  font-weight: 600;
}

.preset-hint {
  color: var(--color-info);
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.field-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.required-mark {
  color: var(--primary);
  font-weight: 700;
}

.field-tag {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  padding: 1px 6px;
  border-radius: var(--radius-xs);
}

.field-input,
.field-select {
  width: 100%;
  min-height: 40px;
  padding: 9px 12px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  font-size: 14px;
  background: var(--bg-input);
  color: var(--text-main);
  transition: border-color var(--transition-fast), box-shadow var(--transition-fast), background-color var(--transition-fast);
}

.field-input::placeholder {
  color: var(--text-placeholder);
}

.field-input:focus,
.field-select:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px var(--primary-fade);
  background: var(--bg-card);
}

.field-input.invalid,
.field-select.invalid {
  border-color: var(--color-error);
}

.field-input:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.field-select {
  cursor: pointer;
  appearance: none;
  padding-right: 34px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%2371717a' stroke-width='2.2'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
}

.field-select option {
  background: var(--bg-card);
  color: var(--text-main);
}

.field-readonly {
  min-height: 40px;
  padding: 9px 12px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-elevated);
  color: var(--text-sub);
  font-size: 14px;
  display: flex;
  align-items: center;
}

.mono-text,
.mono-inline,
.mono-preview {
  font-family: var(--font-mono);
}

.mono-inline {
  font-size: 12px;
  padding: 1px 5px;
  border-radius: var(--radius-xs);
  background: var(--bg-input);
  border: 1px solid var(--border-color);
  color: var(--text-main);
}

.password-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.field-input.has-suffix {
  padding-right: 44px;
}

.input-suffix-btn {
  position: absolute;
  right: 4px;
  width: 34px;
  height: 34px;
  border: none;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--text-sub);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast), background-color var(--transition-fast);
}

.input-suffix-btn:hover:not(:disabled) {
  color: var(--text-main);
  background: var(--bg-hover);
}

.input-suffix-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.key-status-bar {
  font-size: 12px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  line-height: 1.45;
}

.key-status-bar.replacing {
  color: var(--color-info);
  background: var(--color-info-bg);
  border-color: var(--color-info-border);
}

.key-status-bar.clearing {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: var(--color-warning-border);
}

.inline-action-btn {
  border: none;
  background: transparent;
  padding: 4px 8px;
  min-height: 28px;
  border-radius: var(--radius-xs);
  font-size: 12px;
  font-weight: 500;
  color: var(--text-sub);
  cursor: pointer;
  transition: color var(--transition-fast), background-color var(--transition-fast);
}

.inline-action-btn:hover {
  color: var(--text-main);
  background: var(--bg-elevated);
}

.inline-action-btn.danger {
  color: var(--color-error);
}

.inline-action-btn.danger:hover {
  background: var(--color-error-bg);
}

.field-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
  word-break: break-all;
}

.field-error {
  margin: 0;
  font-size: 12px;
  color: var(--color-error);
  line-height: 1.45;
}

.switch-group {
  border-top: 1px solid var(--border-color);
  padding-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.switch-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.switch-copy {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.switch-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.dialog-switch {
  width: 44px;
  height: 26px;
  padding: 2px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  cursor: pointer;
  flex-shrink: 0;
  position: relative;
  transition: background-color var(--transition-fast), border-color var(--transition-fast);
}

.dialog-switch.active {
  background: var(--primary);
  border-color: var(--primary);
}

.dialog-switch-thumb {
  display: block;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--text-sub);
  transition: transform var(--transition-fast), background-color var(--transition-fast);
}

.dialog-switch.active .dialog-switch-thumb {
  transform: translateX(18px);
  background: var(--text-on-primary);
}

.discard-banner {
  padding: 12px 24px;
  background: var(--color-warning-bg);
  border-top: 1px solid var(--color-warning-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.discard-text {
  font-size: 13px;
  font-weight: 500;
  color: var(--color-warning);
}

.discard-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.provider-dialog-footer {
  padding: 16px 24px;
  border-top: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-shrink: 0;
}

.dialog-btn {
  min-height: 36px;
  padding: 8px 16px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  transition: background-color var(--transition-fast), border-color var(--transition-fast), color var(--transition-fast), transform var(--transition-fast);
}

.dialog-btn-sm {
  min-height: 32px;
  padding: 5px 12px;
  font-size: 12px;
}

.dialog-btn-ghost {
  background: transparent;
  border: 1px solid transparent;
  color: var(--text-sub);
}

.dialog-btn-ghost:hover:not(:disabled) {
  background: var(--bg-elevated);
  border-color: var(--border-color);
  color: var(--text-main);
}

.dialog-btn-secondary {
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  color: var(--text-main);
}

.dialog-btn-secondary:hover:not(:disabled) {
  background: var(--bg-card);
  border-color: var(--border-hover);
}

.dialog-btn-primary {
  background: var(--primary);
  border: 1px solid var(--primary);
  color: var(--text-on-primary);
  box-shadow: 0 4px 12px rgba(255, 36, 66, 0.26);
}

.dialog-btn-primary:hover:not(:disabled) {
  background: var(--primary-hover);
  border-color: var(--primary-hover);
  transform: translateY(-1px);
}

.dialog-btn-danger {
  background: var(--color-error);
  border: 1px solid var(--color-error);
  color: var(--text-on-primary);
}

.dialog-btn-danger:hover:not(:disabled) {
  opacity: 0.92;
}

.dialog-btn:disabled {
  opacity: 0.52;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.btn-spinner {
  width: 13px;
  height: 13px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: dialog-spin 0.8s linear infinite;
}

@keyframes dialog-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .dialog-btn-primary:hover:not(:disabled) {
    transform: none;
  }

  .dialog-switch-thumb {
    transition: none;
  }
}

@media (max-width: 560px) {
  .provider-dialog-header,
  .provider-dialog-scroll,
  .provider-dialog-footer,
  .discard-banner {
    padding-left: 16px;
    padding-right: 16px;
  }

  .provider-dialog-footer {
    flex-wrap: wrap;
  }
}
</style>
