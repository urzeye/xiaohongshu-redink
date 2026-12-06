<template>
  <div class="container settings-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">管理文本与图像模型、联网搜索服务及本地运行配置</p>
      </div>
    </div>

    <div
      v-if="loading"
      class="loading-container"
    >
      <div class="spinner" />
      <p>加载配置中...</p>
    </div>

    <div
      v-else
      class="settings-container"
    >
      <!-- 顶部三组导航标签（支持 ?tab= 路由记忆） -->
      <nav
        class="settings-tabs"
        role="tablist"
        aria-label="系统设置分组"
      >
        <button
          id="tab-models"
          type="button"
          role="tab"
          class="settings-tab"
          :class="{ active: activeTab === 'models' }"
          :aria-selected="activeTab === 'models'"
          aria-controls="panel-models"
          @click="switchTab('models')"
        >
          <span>模型服务</span>
          <span class="tab-count">{{ configuredModelReadyCount }}/2</span>
        </button>

        <button
          id="tab-search"
          type="button"
          role="tab"
          class="settings-tab"
          :class="{ active: activeTab === 'search' }"
          :aria-selected="activeTab === 'search'"
          aria-controls="panel-search"
          @click="switchTab('search')"
        >
          <span>联网搜索</span>
          <span class="tab-count">{{ searchProviderCount }}</span>
        </button>

        <button
          id="tab-local"
          type="button"
          role="tab"
          class="settings-tab"
          :class="{ active: activeTab === 'local' }"
          :aria-selected="activeTab === 'local'"
          aria-controls="panel-local"
          @click="switchTab('local')"
        >
          <span>本地配置与安全</span>
        </button>
      </nav>

      <!-- ==================== Tab 1：模型服务 ==================== -->
      <section
        v-show="activeTab === 'models'"
        id="panel-models"
        role="tabpanel"
        aria-labelledby="tab-models"
        class="tab-panel"
      >
        <!-- 紧凑运行摘要条 -->
        <div class="model-summary-bar">
          <div class="summary-item">
            <span
              class="summary-dot"
              :class="activeTextReady ? 'ready' : 'pending'"
              aria-hidden="true"
            />
            <span class="summary-label">文本模型</span>
            <span class="summary-value mono-text">
              {{ textConfig.active_provider || '未激活' }}
            </span>
            <button
              v-if="!activeTextReady && activeTextProviderObj"
              type="button"
              class="summary-fix-btn"
              @click="openEditTextModal(textConfig.active_provider, activeTextProviderObj)"
            >
              填入 Key
            </button>
          </div>

          <span
            class="summary-divider"
            aria-hidden="true"
          />

          <div class="summary-item">
            <span
              class="summary-dot"
              :class="activeImageReady ? 'ready' : 'pending'"
              aria-hidden="true"
            />
            <span class="summary-label">图片模型</span>
            <span class="summary-value mono-text">
              {{ imageConfig.active_provider || '未激活' }}
            </span>
            <button
              v-if="!activeImageReady && activeImageProviderObj"
              type="button"
              class="summary-fix-btn"
              @click="openEditImageModal(imageConfig.active_provider, activeImageProviderObj)"
            >
              填入 Key
            </button>
          </div>
        </div>

        <!-- 文本生成服务卡片 -->
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">文本生成服务</h2>
              <p class="section-desc">用于小红书图文大纲、文案润色与概念框架分析</p>
            </div>
            <button
              type="button"
              class="action-btn-secondary"
              :disabled="isGlobalBusy"
              @click="openAddTextModal"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
              添加服务商
            </button>
          </div>

          <ProviderTable
            :providers="textConfig.providers"
            :activeProvider="textConfig.active_provider"
            providerCategory="text"
            :testingKeys="testingTextKeys"
            :busy="isGlobalBusy"
            @activate="activateTextProvider"
            @edit="openEditTextModal"
            @delete="deleteTextProvider"
            @test="testTextProviderInList"
          />
        </div>

        <!-- 图片生成服务卡片 -->
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">图片生成服务</h2>
              <p class="section-desc">用于封面图、内页多图并发渲染与概念可视化出图</p>
            </div>
            <button
              type="button"
              class="action-btn-secondary"
              :disabled="isGlobalBusy"
              @click="openAddImageModal"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
              添加服务商
            </button>
          </div>

          <ProviderTable
            :providers="imageConfig.providers"
            :activeProvider="imageConfig.active_provider"
            providerCategory="image"
            :testingKeys="testingImageKeys"
            :busy="isGlobalBusy"
            @activate="activateImageProvider"
            @edit="openEditImageModal"
            @delete="deleteImageProvider"
            @test="testImageProviderInList"
          />
        </div>
      </section>

      <!-- ==================== Tab 2：联网搜索 ==================== -->
      <section
        v-show="activeTab === 'search'"
        id="panel-search"
        role="tabpanel"
        aria-labelledby="tab-search"
        class="tab-panel"
      >
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">搜索服务商</h2>
              <p class="section-desc">用于抓取网页正文与实时检索，注入大纲生成上下文；点击「测试连接」验证真实可用性</p>
            </div>
            <button
              type="button"
              class="action-btn-secondary"
              :disabled="isGlobalBusy"
              @click="openAddSearchModal"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2.2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <line x1="12" y1="5" x2="12" y2="19" />
                <line x1="5" y1="12" x2="19" y2="12" />
              </svg>
              添加服务商
            </button>
          </div>

          <ProviderTable
            :providers="searchConfig.providers"
            :activeProvider="searchConfig.active_provider"
            providerCategory="search"
            :searchStatuses="searchStatuses"
            :testingKeys="testingSearchKeys"
            :busy="isGlobalBusy"
            @activate="activateSearchProviderWithStatus"
            @edit="openEditSearchModal"
            @delete="deleteSearchProviderWithStatus"
            @test="testSearchProviderInListWithStatus"
          />
        </div>

        <!-- 平级独立的检索运行参数卡片（移除重复的默认搜索下拉框） -->
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">检索运行参数</h2>
              <p class="section-desc">控制网页检索条数上限、单次请求超时与启动检测策略</p>
            </div>
          </div>

          <div class="runtime-list">
            <div class="runtime-row">
              <div class="runtime-label">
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
                  <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
                </svg>
                <div class="runtime-text">
                  <span class="runtime-title">启动时自动测试连接</span>
                  <span class="runtime-desc">服务启动后自动探测默认搜索通道连通性</span>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                class="runtime-switch"
                :class="{ active: searchConfig.auto_test_on_startup }"
                :aria-checked="searchConfig.auto_test_on_startup"
                aria-label="切换启动时自动测试连接"
                :disabled="searchRuntimeSaving || isGlobalBusy"
                @click="toggleSearchAutoTest"
              >
                <span class="runtime-switch-dot" />
              </button>
            </div>

            <div class="runtime-row">
              <div class="runtime-label">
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
                  <line x1="8" y1="6" x2="21" y2="6" />
                  <line x1="8" y1="12" x2="21" y2="12" />
                  <line x1="8" y1="18" x2="21" y2="18" />
                  <line x1="3" y1="6" x2="3.01" y2="6" />
                  <line x1="3" y1="12" x2="3.01" y2="12" />
                  <line x1="3" y1="18" x2="3.01" y2="18" />
                </svg>
                <div class="runtime-text">
                  <span class="runtime-title">最大结果数</span>
                  <span class="runtime-desc">单次联网搜索注入参考上下文的条数范围（1–20）</span>
                </div>
              </div>
              <div class="runtime-stepper">
                <button
                  type="button"
                  class="stepper-btn"
                  aria-label="减少最大结果数"
                  :disabled="searchRuntimeSaving || isGlobalBusy || searchConfig.max_results <= 1"
                  @click="changeSearchMaxResults(-1)"
                >
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                </button>
                <span class="stepper-value">{{ searchConfig.max_results }}</span>
                <button
                  type="button"
                  class="stepper-btn"
                  aria-label="增加最大结果数"
                  :disabled="searchRuntimeSaving || isGlobalBusy || searchConfig.max_results >= 20"
                  @click="changeSearchMaxResults(1)"
                >
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                  >
                    <line x1="12" y1="5" x2="12" y2="19" />
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                </button>
              </div>
            </div>

            <div class="runtime-row">
              <div class="runtime-label">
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
                  <circle cx="12" cy="12" r="9" />
                  <polyline points="12 7 12 12 15 15" />
                </svg>
                <div class="runtime-text">
                  <span class="runtime-title">超时时间（秒）</span>
                  <span class="runtime-desc">单次搜索或抓取请求的最大等待时长（1–60 秒）</span>
                </div>
              </div>
              <div class="runtime-stepper">
                <button
                  type="button"
                  class="stepper-btn"
                  aria-label="减少超时时间"
                  :disabled="searchRuntimeSaving || isGlobalBusy || searchConfig.timeout_seconds <= 1"
                  @click="changeSearchTimeoutSeconds(-1)"
                >
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                </button>
                <span class="stepper-value">{{ searchConfig.timeout_seconds }}</span>
                <button
                  type="button"
                  class="stepper-btn"
                  aria-label="增加超时时间"
                  :disabled="searchRuntimeSaving || isGlobalBusy || searchConfig.timeout_seconds >= 60"
                  @click="changeSearchTimeoutSeconds(1)"
                >
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                  >
                    <line x1="12" y1="5" x2="12" y2="19" />
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== Tab 3：本地配置与安全 ==================== -->
      <section
        v-show="activeTab === 'local'"
        id="panel-local"
        role="tabpanel"
        aria-labelledby="tab-local"
        class="tab-panel"
      >
        <!-- 本地配置源与热管理 -->
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">本地配置源与热管理</h2>
              <p class="section-desc">查看当前生效的配置存储方式、文件路径与环境变量状态，支持免重启热重载</p>
            </div>

            <div class="header-action-group">
              <button
                type="button"
                class="action-btn-secondary"
                :disabled="reloading || saving || resetting"
                title="外部手工修改 YAML 或 .env 后点击，无需重启即可生效"
                @click="reloadAllConfig"
              >
                <span
                  v-if="reloading"
                  class="btn-spinner"
                />
                <svg
                  v-else
                  width="14"
                  height="14"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <polyline points="23 4 23 10 17 10" />
                  <polyline points="1 20 1 14 7 14" />
                  <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
                </svg>
                {{ reloading ? '重载中...' : '重载配置文件' }}
              </button>

              <n-popconfirm
                positive-text="确认载入预设"
                negative-text="取消"
                @positive-click="resetAllDefaultPresets"
              >
                <template #trigger>
                  <button
                    type="button"
                    class="action-btn-secondary"
                    :disabled="resetting || saving || reloading"
                  >
                    <span
                      v-if="resetting"
                      class="btn-spinner"
                    />
                    <svg
                      v-else
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
                    </svg>
                    {{ resetting ? '载入中...' : '载入推荐预设' }}
                  </button>
                </template>
                将补充 DeepSeek、通义千问、火山方舟、智谱等官方主流服务商模板，已填写的 API Key 与自定义项会被保留。是否继续？
              </n-popconfirm>
            </div>
          </div>

          <!-- 后端 meta 元信息展示（老后端未返回时优雅降级） -->
          <div
            v-if="configMeta"
            class="meta-section"
          >
            <div class="meta-kv-grid">
              <div class="meta-kv-item">
                <span class="meta-kv-label">当前存储模式</span>
                <div class="meta-kv-val">
                  <span
                    class="meta-badge"
                    :class="configMeta.storage_mode === 'supabase' ? 'info' : 'neutral'"
                  >
                    {{ formatStorageMode(configMeta.storage_mode) }}
                  </span>
                </div>
              </div>

              <div class="meta-kv-item">
                <span class="meta-kv-label">环境变量覆盖</span>
                <div class="meta-kv-val env-pill-group">
                  <span
                    class="meta-badge"
                    :class="configMeta.env_overrides?.auth_enabled ? 'warning' : 'neutral'"
                  >
                    访问令牌 {{ configMeta.env_overrides?.auth_enabled ? '已启用' : '未启用' }}
                  </span>
                  <span
                    class="meta-badge"
                    :class="configMeta.env_overrides?.debug ? 'warning' : 'neutral'"
                  >
                    调试模式 {{ configMeta.env_overrides?.debug ? '开启' : '关闭' }}
                  </span>
                  <span
                    class="meta-badge"
                    :class="configMeta.env_overrides?.redink_data_dir_set ? 'info' : 'neutral'"
                  >
                    数据目录 {{ configMeta.env_overrides?.redink_data_dir_set ? '自定义' : '默认' }}
                  </span>
                </div>
              </div>

              <div
                v-if="configMeta.data_dir"
                class="meta-kv-item full-span"
              >
                <span class="meta-kv-label">数据目录 (data_dir)</span>
                <div class="path-copy-row">
                  <code class="meta-path">{{ configMeta.data_dir }}</code>
                  <button
                    type="button"
                    class="copy-path-btn"
                    @click="copyText(configMeta.data_dir, '数据目录路径')"
                  >
                    复制
                  </button>
                </div>
              </div>

              <div
                v-if="configMeta.env_file"
                class="meta-kv-item full-span"
              >
                <span class="meta-kv-label">环境文件 (.env)</span>
                <div class="path-copy-row">
                  <code class="meta-path">{{ configMeta.env_file }}</code>
                  <button
                    type="button"
                    class="copy-path-btn"
                    @click="copyText(configMeta.env_file, '.env 文件路径')"
                  >
                    复制
                  </button>
                </div>
              </div>
            </div>

            <div
              v-if="metaFileRows.length > 0"
              class="meta-files-block"
            >
              <h3 class="meta-subheading">配置文件来源</h3>
              <div class="meta-file-list">
                <div
                  v-for="item in metaFileRows"
                  :key="item.key"
                  class="meta-file-row"
                >
                  <div class="meta-file-head">
                    <span class="meta-file-title">{{ item.label }}</span>
                    <div class="meta-file-badges">
                      <span
                        class="meta-badge"
                        :class="item.exists ? 'success' : 'neutral'"
                      >
                        {{ item.exists ? '已落盘' : '未创建' }}
                      </span>
                      <span
                        class="meta-badge"
                        :class="item.source === 'local' ? 'info' : 'neutral'"
                      >
                        来源：{{ formatConfigSource(item.source) }}
                      </span>
                    </div>
                  </div>
                  <div
                    v-if="item.path"
                    class="path-copy-row"
                  >
                    <code class="meta-path">{{ item.path }}</code>
                    <button
                      type="button"
                      class="copy-path-btn"
                      @click="copyText(item.path, `${item.label}路径`)"
                    >
                      复制
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <p
            v-else
            class="meta-fallback-hint"
          >
            当前后端接口未返回配置文件路径元信息。若您在外部手工编辑了本地 YAML 或 <code>.env</code> 文件，保存后点击上方「重载配置文件」即可免重启生效。
          </p>
        </div>

        <!-- 访问安全卡片 -->
        <div class="card settings-card">
          <div class="card-header settings-card-header">
            <div>
              <h2 class="section-title">访问安全</h2>
              <p class="section-desc">配置前端访问令牌（仅保存在当前浏览器本地，用于受保护部署环境）</p>
            </div>
            <button
              type="button"
              class="action-btn-secondary"
              :disabled="authChecking"
              @click="refreshAuthStatus"
            >
              <span
                v-if="authChecking"
                class="btn-spinner"
              />
              {{ authChecking ? '检测中...' : '刷新状态' }}
            </button>
          </div>

          <div class="security-status">
            <span
              class="status-pill"
              :class="authRequired ? 'required' : 'optional'"
            >
              {{ authRequired ? '服务端已开启令牌认证' : '服务端未开启令牌认证' }}
            </span>
            <span
              v-if="rateLimit"
              class="status-pill optional rate-limit-pill"
            >
              限流：{{ rateLimit }}
            </span>
          </div>

          <form
            class="token-form"
            @submit.prevent="saveAccessTokenSetting"
          >
            <label
              class="token-label"
              for="access-token-input"
            >
              访问令牌
            </label>
            <div class="token-row">
              <input
                id="access-token-input"
                v-model="accessTokenInput"
                class="token-input"
                :type="showToken ? 'text' : 'password'"
                placeholder="输入服务端配置的访问令牌（例如 REDINK_AUTH_TOKEN）"
                autocomplete="off"
                spellcheck="false"
              />
              <button
                type="button"
                class="action-btn-secondary token-toggle-btn"
                @click="showToken = !showToken"
              >
                {{ showToken ? '隐藏' : '显示' }}
              </button>
            </div>
            <p class="security-hint">
              说明：令牌仅保存在当前浏览器本地存储中，请求后端时会自动附带
              <code class="inline-code">Authorization: Bearer ...</code>
              请求头；按下回车即可直接保存并验证。
            </p>

            <div class="token-actions">
              <button
                type="submit"
                class="btn btn-primary action-btn-primary"
                :disabled="authChecking"
              >
                <span
                  v-if="authChecking"
                  class="btn-spinner"
                />
                {{ authChecking ? '验证中...' : '保存并验证' }}
              </button>
              <button
                type="button"
                class="btn btn-secondary action-btn-normal"
                :disabled="authChecking"
                @click="clearAccessTokenSetting"
              >
                清除本地令牌
              </button>
            </div>
          </form>

          <p
            v-if="tokenMessage"
            class="token-message"
            :class="tokenMessageType"
            role="status"
          >
            {{ tokenMessage }}
          </p>
        </div>
      </section>
    </div>

    <!-- 文本服务商弹窗 -->
    <ProviderModal
      :visible="showTextModal"
      :isEditing="Boolean(editingTextProvider)"
      :formData="textForm"
      :testing="testingText"
      :saving="saving"
      :typeOptions="textTypeOptions"
      :existingNames="textProviderNames"
      providerCategory="text"
      @close="closeTextModal"
      @save="saveTextProvider"
      @test="testTextConnection"
      @update:formData="updateTextForm"
    />

    <!-- 图片服务商弹窗 -->
    <ImageProviderModal
      :visible="showImageModal"
      :isEditing="Boolean(editingImageProvider)"
      :formData="imageForm"
      :testing="testingImage"
      :saving="saving"
      :typeOptions="imageTypeOptions"
      :existingNames="imageProviderNames"
      @close="closeImageModal"
      @save="saveImageProvider"
      @test="testImageConnection"
      @update:formData="updateImageForm"
    />

    <!-- 搜索服务商弹窗 -->
    <ProviderModal
      :visible="showSearchModal"
      :isEditing="Boolean(editingSearchProvider)"
      :formData="searchForm"
      :testing="testingSearch"
      :saving="saving"
      :typeOptions="searchTypeOptions"
      :existingNames="searchProviderNames"
      providerCategory="search"
      @close="closeSearchModal"
      @save="saveSearchProviderWithStatus"
      @test="testSearchConnectionWithStatus"
      @update:formData="updateSearchForm"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NPopconfirm, useMessage } from 'naive-ui'
import {
  getHealth,
  getAccessToken,
  setAccessToken,
  clearAccessToken,
  verifyAccessToken,
  type ConfigFileMeta
} from '../api'
import ProviderTable, { type SearchTestStatus } from '../components/settings/ProviderTable.vue'
import ProviderModal from '../components/settings/ProviderModal.vue'
import ImageProviderModal from '../components/settings/ImageProviderModal.vue'
import {
  useProviderForm,
  textTypeOptions,
  imageTypeOptions,
  searchTypeOptions,
  providerHasKey,
  type Provider
} from '../composables/useProviderForm'

type SettingsTab = 'models' | 'search' | 'local'

const VALID_TABS: SettingsTab[] = ['models', 'search', 'local']

const route = useRoute()
const router = useRouter()
const message = useMessage()

function parseTabFromQuery(raw: unknown): SettingsTab {
  const val = Array.isArray(raw) ? raw[0] : raw
  if (typeof val === 'string' && VALID_TABS.includes(val as SettingsTab)) {
    return val as SettingsTab
  }
  return 'models'
}

const activeTab = ref<SettingsTab>(parseTabFromQuery(route.query.tab))

watch(
  () => route.query.tab,
  (nextTab) => {
    const parsed = parseTabFromQuery(nextTab)
    if (parsed !== activeTab.value) {
      activeTab.value = parsed
    }
  }
)

function switchTab(tab: SettingsTab) {
  activeTab.value = tab
  const currentQueryTab = Array.isArray(route.query.tab) ? route.query.tab[0] : route.query.tab
  if (currentQueryTab !== tab) {
    router.replace({
      query: {
        ...route.query,
        tab
      }
    })
  }
}

// ==================== 访问令牌安全状态 ====================

const accessTokenInput = ref(getAccessToken())
const showToken = ref(false)
const authChecking = ref(false)
const authRequired = ref(false)
const rateLimit = ref('')
const tokenMessage = ref('')
const tokenMessageType = ref<'ok' | 'error'>('ok')

async function refreshAuthStatus() {
  authChecking.value = true
  try {
    const health = await getHealth()
    authRequired.value = Boolean(health.auth_required)
    rateLimit.value = health.rate_limit || ''
    if (!health.success) {
      tokenMessageType.value = 'error'
      tokenMessage.value = `健康检查失败：${health.message || '未知错误'}`
    } else {
      tokenMessage.value = ''
    }
  } finally {
    authChecking.value = false
  }
}

async function saveAccessTokenSetting() {
  const token = accessTokenInput.value.trim()

  if (!token) {
    if (authRequired.value) {
      tokenMessageType.value = 'error'
      tokenMessage.value = '服务端已开启令牌认证，请输入有效令牌。'
      return
    }
    clearAccessToken()
    tokenMessageType.value = 'ok'
    tokenMessage.value = '服务端未开启认证，已清除本地令牌。'
    return
  }

  setAccessToken(token)

  if (!authRequired.value) {
    tokenMessageType.value = 'ok'
    tokenMessage.value = '令牌已保存。当前服务端未开启令牌认证。'
    return
  }

  authChecking.value = true
  try {
    const ok = await verifyAccessToken()
    if (ok) {
      tokenMessageType.value = 'ok'
      tokenMessage.value = '令牌验证通过，后续请求将自动携带该令牌。'
      return
    }

    // 验证失败仅清除本地持久化令牌，保留输入框内容方便用户检查并微调重试
    clearAccessToken()
    tokenMessageType.value = 'error'
    tokenMessage.value = '令牌验证失败，未保存至本地会话，请核对上方输入后重试。'
  } finally {
    authChecking.value = false
  }
}

function clearAccessTokenSetting() {
  clearAccessToken()
  accessTokenInput.value = ''
  tokenMessageType.value = 'ok'
  tokenMessage.value = '本地令牌已清除。'
}

// ==================== 服务商配置状态 ====================

const {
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
  activateTextProvider,
  openAddTextModal,
  openEditTextModal,
  closeTextModal,
  saveTextProvider,
  deleteTextProvider,
  testTextConnection,
  testTextProviderInList,
  updateTextForm,
  activateImageProvider,
  openAddImageModal,
  openEditImageModal,
  closeImageModal,
  saveImageProvider,
  deleteImageProvider,
  testImageConnection,
  testImageProviderInList,
  updateImageForm,
  activateSearchProvider,
  openAddSearchModal,
  openEditSearchModal,
  closeSearchModal,
  saveSearchProvider,
  deleteSearchProvider,
  testSearchConnection,
  testSearchProviderInList,
  updateSearchRuntime,
  enableSearchProvider,
  updateSearchForm,
  reloading,
  resetting,
  reloadAllConfig,
  resetAllDefaultPresets
} = useProviderForm()

const isGlobalBusy = computed(() => saving.value || reloading.value || resetting.value)

const textProviderNames = computed(() => Object.keys(textConfig.value.providers || {}))
const imageProviderNames = computed(() => Object.keys(imageConfig.value.providers || {}))
const searchProviderNames = computed(() => Object.keys(searchConfig.value.providers || {}))
const searchProviderCount = computed(() => searchProviderNames.value.length)

const activeTextProviderObj = computed<Provider | undefined>(() => {
  const key = textConfig.value.active_provider
  return key ? textConfig.value.providers[key] : undefined
})

const activeImageProviderObj = computed<Provider | undefined>(() => {
  const key = imageConfig.value.active_provider
  return key ? imageConfig.value.providers[key] : undefined
})

const activeTextReady = computed(() => providerHasKey(activeTextProviderObj.value))
const activeImageReady = computed(() => providerHasKey(activeImageProviderObj.value))
const configuredModelReadyCount = computed(() => {
  return (activeTextReady.value ? 1 : 0) + (activeImageReady.value ? 1 : 0)
})

// ==================== 搜索服务商诚实连通性状态 ====================

const searchStatuses = ref<Record<string, SearchTestStatus>>({})
const searchRuntimeSaving = ref(false)

/**
 * 仅清理已删除服务商的残留状态，绝不未经测试将任意服务商伪造为「已连接」。
 */
function syncSearchStatuses() {
  const providers = searchConfig.value.providers || {}
  const next: Record<string, SearchTestStatus> = {}
  for (const name of Object.keys(providers)) {
    const existing = searchStatuses.value[name]
    if (existing) {
      next[name] = existing
    }
  }
  searchStatuses.value = next
}

watch(
  () => Object.keys(searchConfig.value.providers || {}).join('|'),
  () => {
    syncSearchStatuses()
  },
  { immediate: true }
)

async function activateSearchProviderWithStatus(name: string) {
  await activateSearchProvider(name)
}

async function deleteSearchProviderWithStatus(name: string) {
  const ok = await deleteSearchProvider(name)
  if (ok && !searchConfig.value.providers[name]) {
    const next = { ...searchStatuses.value }
    delete next[name]
    searchStatuses.value = next
  }
}

async function testSearchProviderInListWithStatus(name: string, provider: Provider) {
  if (testingSearchKeys.value[name]) return
  searchStatuses.value = { ...searchStatuses.value, [name]: 'testing' }
  const ok = await testSearchProviderInList(name, provider)
  searchStatuses.value = { ...searchStatuses.value, [name]: ok ? 'success' : 'failed' }
  if (ok) {
    await enableSearchProvider(name)
  }
}

async function testSearchConnectionWithStatus() {
  // 仅编辑已存在的服务商时，才把测试结果同步到列表状态；未保存的新增临时项不写入游离状态
  const persistedTarget = editingSearchProvider.value
  if (persistedTarget && searchConfig.value.providers[persistedTarget]) {
    searchStatuses.value = { ...searchStatuses.value, [persistedTarget]: 'testing' }
  }
  const ok = await testSearchConnection()
  if (persistedTarget && searchConfig.value.providers[persistedTarget]) {
    searchStatuses.value = { ...searchStatuses.value, [persistedTarget]: ok ? 'success' : 'failed' }
    if (ok) {
      await enableSearchProvider(persistedTarget)
    }
  }
}

async function saveSearchProviderWithStatus() {
  const target = editingSearchProvider.value || searchForm.value.name.trim()
  const ok = await saveSearchProvider()
  if (ok && target) {
    // 配置发生变更后重置测试状态为未测试，避免沿用旧配置的测试结论
    const next = { ...searchStatuses.value }
    delete next[target]
    searchStatuses.value = next
  }
}

async function persistSearchRuntimePatch(
  patch: Partial<{ auto_test_on_startup: boolean; max_results: number; timeout_seconds: number }>
) {
  if (searchRuntimeSaving.value) return
  searchRuntimeSaving.value = true
  try {
    await updateSearchRuntime(patch)
  } finally {
    searchRuntimeSaving.value = false
  }
}

async function toggleSearchAutoTest() {
  await persistSearchRuntimePatch({
    auto_test_on_startup: !searchConfig.value.auto_test_on_startup
  })
}

async function changeSearchMaxResults(delta: number) {
  const next = Math.min(20, Math.max(1, searchConfig.value.max_results + delta))
  if (next === searchConfig.value.max_results) return
  await persistSearchRuntimePatch({ max_results: next })
}

async function changeSearchTimeoutSeconds(delta: number) {
  const next = Math.min(60, Math.max(1, searchConfig.value.timeout_seconds + delta))
  if (next === searchConfig.value.timeout_seconds) return
  await persistSearchRuntimePatch({ timeout_seconds: next })
}

// ==================== 本地配置元信息展示工具 ====================

interface MetaFileRow {
  key: string
  label: string
  path: string
  exists: boolean
  source: string
}

const metaFileRows = computed<MetaFileRow[]>(() => {
  const files = configMeta.value?.files
  if (!files) return []

  const items: Array<{ key: 'text' | 'image' | 'search'; label: string; meta?: ConfigFileMeta }> = [
    { key: 'text', label: '文本模型配置', meta: files.text },
    { key: 'image', label: '图片模型配置', meta: files.image },
    { key: 'search', label: '搜索服务配置', meta: files.search }
  ]

  return items
    .filter((entry): entry is { key: 'text' | 'image' | 'search'; label: string; meta: ConfigFileMeta } => Boolean(entry.meta))
    .map(entry => ({
      key: entry.key,
      label: entry.label,
      path: entry.meta.path || '',
      exists: Boolean(entry.meta.exists),
      source: entry.meta.source || 'default'
    }))
})

function formatStorageMode(mode?: string): string {
  if (mode === 'supabase') return 'Supabase 云端同步'
  if (mode === 'yaml') return 'YAML 本地文件'
  return mode || '本地文件'
}

function formatConfigSource(source?: string): string {
  if (source === 'local') return '本地配置'
  if (source === 'example') return '示例模板'
  if (source === 'default') return '内置默认'
  return source || '未知'
}

async function copyText(text: string, label: string) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    message.success(`已复制${label}`)
  } catch {
    message.warning('复制失败，请手动选中复制')
  }
}

onMounted(async () => {
  await Promise.all([loadConfig(), refreshAuthStatus()])
  if (!accessTokenInput.value) {
    accessTokenInput.value = getAccessToken()
  }
})
</script>

<style scoped>
.settings-page {
  padding-bottom: 32px;
}

.settings-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* ========== 三组 Tabs（对齐 DESIGN.md Tabs 规范） ========== */
.settings-tabs {
  display: flex;
  align-items: center;
  gap: 28px;
  border-bottom: 1px solid var(--border-color);
  overflow-x: auto;
  scrollbar-width: none;
}

.settings-tabs::-webkit-scrollbar {
  display: none;
}

.settings-tab {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 12px 2px;
  border: none;
  background: transparent;
  color: var(--text-sub);
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: color var(--transition-fast);
}

.settings-tab:hover {
  color: var(--text-main);
}

.settings-tab.active {
  color: var(--primary);
  font-weight: 600;
}

.settings-tab.active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: var(--primary);
  border-radius: 2px 2px 0 0;
}

.tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 20px;
  padding: 0 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
}

.settings-tab.active .tab-count {
  background: var(--primary-light);
  border-color: rgba(255, 36, 66, 0.35);
  color: var(--primary);
}

.tab-panel {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* ========== 模型运行摘要条 ========== */
.model-summary-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px 20px;
  padding: 12px 18px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-card);
}

.summary-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.summary-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.summary-dot.ready {
  background: var(--color-success);
}

.summary-dot.pending {
  background: var(--color-warning);
}

.summary-label {
  font-size: 13px;
  color: var(--text-secondary);
}

.summary-value {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.summary-divider {
  width: 1px;
  height: 16px;
  background: var(--border-color);
}

.summary-fix-btn {
  min-height: 28px;
  padding: 2px 10px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--color-warning-border);
  background: var(--color-warning-bg);
  color: var(--color-warning);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity var(--transition-fast);
}

.summary-fix-btn:hover {
  opacity: 0.88;
}

/* ========== 卡片与头部操作统一 ========== */
.settings-card {
  margin-bottom: 0;
  padding: 24px 28px;
}

.settings-card-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.header-action-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.action-btn-secondary {
  min-height: 36px;
  padding: 7px 14px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-main);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  white-space: nowrap;
  transition: background-color var(--transition-fast), border-color var(--transition-fast), color var(--transition-fast);
}

.action-btn-secondary:hover:not(:disabled) {
  background: var(--bg-card);
  border-color: var(--border-hover);
}

.action-btn-secondary:disabled {
  opacity: 0.52;
  cursor: not-allowed;
}

/* ========== 搜索运行参数列表 ========== */
.runtime-list {
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--border-color);
}

.runtime-row {
  min-height: 64px;
  padding: 14px 4px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.runtime-row + .runtime-row {
  border-top: 1px solid var(--border-color);
}

.runtime-label {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  min-width: 0;
}

.runtime-label svg {
  color: var(--text-sub);
  margin-top: 2px;
  flex-shrink: 0;
}

.runtime-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.runtime-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}

.runtime-desc {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.45;
}

.runtime-switch {
  width: 46px;
  height: 28px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  padding: 2px;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color var(--transition-fast), border-color var(--transition-fast);
}

.runtime-switch.active {
  border-color: var(--color-success);
  background: var(--color-success);
}

.runtime-switch:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.runtime-switch-dot {
  display: block;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--text-on-primary);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
  transition: transform var(--transition-fast);
}

.runtime-switch.active .runtime-switch-dot {
  transform: translateX(18px);
}

.runtime-stepper {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.stepper-btn {
  width: 34px;
  height: 34px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-elevated);
  color: var(--text-main);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color var(--transition-fast), border-color var(--transition-fast);
}

.stepper-btn:hover:not(:disabled) {
  background: var(--bg-card);
  border-color: var(--border-hover);
}

.stepper-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.stepper-value {
  min-width: 36px;
  text-align: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
}

/* ========== 本地配置元信息展示 ========== */
.meta-section {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.meta-kv-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 20px;
  padding-top: 14px;
  border-top: 1px solid var(--border-color);
}

.meta-kv-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.meta-kv-item.full-span {
  grid-column: 1 / -1;
}

.meta-kv-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-secondary);
}

.meta-kv-val {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.env-pill-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.meta-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 9px;
  border-radius: var(--radius-xs);
  font-size: 12px;
  font-weight: 500;
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
}

.meta-badge.success {
  color: var(--color-success);
  background: var(--color-success-bg);
  border-color: var(--color-success-border);
}

.meta-badge.info {
  color: var(--color-info);
  background: var(--color-info-bg);
  border-color: var(--color-info-border);
}

.meta-badge.warning {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: var(--color-warning-border);
}

.path-copy-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-input);
  min-width: 0;
}

.meta-path {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-sub);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.copy-path-btn {
  min-height: 28px;
  padding: 2px 10px;
  border-radius: var(--radius-xs);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition: color var(--transition-fast), border-color var(--transition-fast);
}

.copy-path-btn:hover {
  color: var(--text-main);
  border-color: var(--border-hover);
}

.meta-files-block {
  border-top: 1px solid var(--border-color);
  padding-top: 16px;
}

.meta-subheading {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
  margin: 0 0 12px;
}

.meta-file-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.meta-file-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.meta-file-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.meta-file-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.meta-file-badges {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.meta-fallback-hint {
  margin: 0;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
  font-size: 13px;
  color: var(--text-sub);
  line-height: 1.65;
}

/* ========== 访问安全表单 ========== */
.security-status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  font-size: 12px;
  font-weight: 500;
  border-radius: var(--radius-pill);
  padding: 4px 10px;
  border: 1px solid transparent;
}

.status-pill.required {
  color: var(--color-error);
  background: var(--color-error-bg);
  border-color: var(--color-error-border);
}

.status-pill.optional {
  color: var(--text-sub);
  background: var(--bg-elevated);
  border-color: var(--border-color);
}

.rate-limit-pill {
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum' 1;
}

.token-form {
  display: flex;
  flex-direction: column;
}

.token-label {
  display: block;
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}

.token-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.token-input {
  flex: 1;
  min-width: 0;
  height: 44px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  padding: 0 14px;
  font-size: 14px;
  background: var(--bg-input);
  color: var(--text-main);
  transition: border-color var(--transition-fast), box-shadow var(--transition-fast), background-color var(--transition-fast);
}

.token-input::placeholder {
  color: var(--text-placeholder);
}

.token-input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px var(--primary-fade);
  background: var(--bg-card);
}

.token-toggle-btn {
  height: 44px;
  padding: 0 16px;
}

.security-hint {
  margin: 10px 0 0;
  font-size: 13px;
  color: var(--text-sub);
  line-height: 1.6;
}

.inline-code {
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 2px 6px;
  border-radius: var(--radius-xs);
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  color: var(--text-main);
}

.token-actions {
  margin-top: 16px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.action-btn-primary,
.action-btn-normal {
  min-height: 40px;
  padding: 9px 20px;
  font-size: 14px;
}

.token-message {
  margin: 12px 0 0;
  font-size: 13px;
  line-height: 1.5;
}

.token-message.ok {
  color: var(--color-success);
}

.token-message.error {
  color: var(--color-error);
}

.mono-text {
  font-family: var(--font-mono);
}

.btn-spinner {
  width: 13px;
  height: 13px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: settings-spin 0.8s linear infinite;
}

@keyframes settings-spin {
  to {
    transform: rotate(360deg);
  }
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 80px 20px;
  color: var(--text-sub);
}

@media (prefers-reduced-motion: reduce) {
  .runtime-switch-dot {
    transition: none;
  }
}

@media (max-width: 768px) {
  .settings-card {
    padding: 20px 16px;
  }

  .settings-tabs {
    gap: 20px;
  }

  .summary-divider {
    display: none;
  }

  .meta-kv-grid {
    grid-template-columns: 1fr;
  }

  .runtime-row {
    align-items: flex-start;
    flex-direction: column;
    gap: 12px;
  }

  .token-row {
    flex-direction: column;
    align-items: stretch;
  }

  .token-toggle-btn {
    width: 100%;
  }
}
</style>
