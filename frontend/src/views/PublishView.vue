<template>
  <div class="container publish-view">
    <!-- 创作流程指示器 -->
    <CreationStepper current-step="publish" />

    <!-- 页面标题与顶部操作栏 -->
    <div class="page-header publish-page-header">
      <div class="publish-header-main">
        <h1 class="page-title">发布到小红书</h1>
        <p class="page-subtitle">
          将生成的内容一键发布至小红书创作者平台，支持多账号安全切换与自主管理
        </p>
      </div>
      <div class="header-actions">
        <button
          type="button"
          class="btn btn-secondary"
          @click="goBack"
          title="返回并查看已生成的图文卡片"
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
            <path d="M19 12H5"></path>
            <path d="m12 19-7-7 7-7"></path>
          </svg>
          返回查看图文
        </button>
        <button
          type="button"
          class="btn btn-secondary"
          @click="startNewNote"
          title="清空当前图文并开始新创作"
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
            <line x1="12" y1="5" x2="12" y2="19"></line>
            <line x1="5" y1="12" x2="19" y2="12"></line>
          </svg>
          再来一篇
        </button>
      </div>
    </div>

    <!-- 首屏初始化加载态 -->
    <div v-if="initialLoading" class="card publish-loading-card">
      <n-spin size="medium" />
      <div class="publish-loading-text">正在检测发布服务与小红书账号登录状态...</div>
    </div>

    <template v-else>
    <!-- 发布服务状态检测 -->
    <div class="card service-status-card">
      <div class="service-status-row">
        <div class="service-status-title">
          <span
            class="service-status-dot"
            :class="vibeSurfStatus?.running ? 'is-running' : 'is-stopped'"
          ></span>
          <span class="service-status-name">小红书发布服务</span>
        </div>
        <span class="service-status-msg">
          {{ vibeSurfStatus?.message || "检测中..." }}
        </span>
        <button
          v-if="!vibeSurfStatus?.running"
          type="button"
          class="btn btn-secondary btn-sm service-action-btn"
          :disabled="vibeSurfActionDisabled"
          @click="handleVibeSurfAction"
        >
          {{ vibeSurfActionLabel }}
        </button>
      </div>
    </div>

    <!-- 小红书登录状态与多账号管理 -->
    <div
      v-if="vibeSurfStatus?.running"
      class="card account-status-card"
    >
      <div class="account-card-layout">
        <!-- 账号基本信息区 -->
        <div class="account-primary-info">
          <div
            class="status-dot"
            :class="
              loginStatus?.logged_in &&
              (activeAccount?.creator_authorized ?? loginStatus?.creator_authorized)
                ? 'dot-ready'
                : loginStatus?.logged_in
                  ? 'dot-warning'
                  : 'dot-idle'
            "
          ></div>

          <!-- 已登录展示账号卡片 -->
          <div v-if="loginStatus?.logged_in" class="logged-in-profile">
            <n-avatar
              round
              :size="38"
              :src="activeAccount?.avatar || undefined"
              fallback-src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2371717a'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E"
              class="profile-avatar"
            />
            <div class="profile-meta">
              <div class="profile-name-line">
                <span class="profile-name">{{ activeAccount?.username || loginStatus?.username || "小红书用户" }}</span>
                <span v-if="activeAccount?.alias" class="account-alias-badge">
                  {{ activeAccount.alias }}
                </span>
                <span
                  v-if="activeAccount?.creator_authorized ?? loginStatus?.creator_authorized"
                  class="creator-badge creator-ready"
                >
                  创作者中心已就绪
                </span>
                <span v-else class="creator-badge creator-needed">
                  创作者中心未授权
                </span>
              </div>
              <div class="profile-id-line">
                <span v-if="activeAccount?.red_num">小红书号：{{ activeAccount.red_num }}</span>
                <span v-else>{{ loginStatus?.message || "登录态就绪" }}</span>
              </div>
            </div>
          </div>

          <!-- 未登录提示 -->
          <div v-else class="logged-out-profile">
            <span class="logged-out-title">小红书登录状态</span>
            <span class="logged-out-desc">
              {{ loginStatus?.message || "未登录，请添加或登录小红书账号" }}
            </span>
          </div>
        </div>

        <!-- 动作操作组 -->
        <div class="account-actions-area">
          <!-- 账号切换下拉 -->
          <n-popover
            v-if="accounts.length > 0"
            trigger="click"
            placement="bottom-end"
            v-model:show="showSwitcherPopover"
          >
            <template #trigger>
              <button
                type="button"
                class="btn btn-secondary account-switch-trigger"
                :disabled="switchingAccount"
                title="选择发布账号"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M16 3h5v5M4 20L21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/>
                </svg>
                <span>{{ switchingAccount ? "切换中..." : "切换账号" }}</span>
                <span v-if="accounts.length > 1" class="account-count-badge">{{ accounts.length }}</span>
              </button>
            </template>
            <div class="account-switcher-popover">
              <div class="popover-header">
                <div class="popover-title">选择发布账号</div>
                <div class="popover-subtitle">
                  点击直接切换，各账号登录态独立保存
                </div>
              </div>
              <div class="popover-list">
                <button
                  v-for="acc in accounts"
                  :key="acc.id"
                  type="button"
                  class="popover-item"
                  :class="{ 'item-active': acc.id === activeAccount?.id }"
                  @click="handleSelectAccount(acc.id)"
                >
                  <n-avatar
                    round
                    :size="30"
                    :src="acc.avatar || undefined"
                    fallback-src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2371717a'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E"
                  />
                  <div class="popover-item-info">
                    <div class="popover-item-name">
                      {{ acc.username }}
                      <span v-if="acc.alias" class="account-alias-badge">{{ acc.alias }}</span>
                    </div>
                    <div class="popover-item-sub">
                      {{ acc.red_num ? `小红书号: ${acc.red_num}` : (acc.creator_authorized ? '创作者已就绪' : '需授权') }}
                    </div>
                  </div>
                  <span v-if="acc.id === activeAccount?.id" class="popover-active-check">✓</span>
                </button>
              </div>
              <div class="popover-footer">
                <button type="button" class="popover-footer-btn" @click="openAddAccountModal">
                  + 添加新账号
                </button>
                <button type="button" class="popover-footer-btn" @click="openManageModal">
                  管理全部账号 ({{ accounts.length }})
                </button>
              </div>
            </div>
          </n-popover>

          <!-- 添加账号按钮 -->
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            @click="openAddAccountModal"
          >
            + 添加账号
          </button>

          <!-- 管理账号按钮 -->
          <button
            v-if="accounts.length > 0"
            type="button"
            class="btn btn-ghost btn-sm"
            @click="showAccountManageModal = true"
            title="管理多账号"
          >
            管理
          </button>

          <!-- 授权创作者中心按钮（仅在主站已登录但创作者中心未授权时出现） -->
          <button
            v-if="loginStatus?.logged_in && !loginStatus?.creator_authorized"
            type="button"
            class="btn btn-secondary btn-sm"
            @click="openCreator"
            :disabled="openingCreator"
          >
            {{ openingCreator ? "打开中..." : "授权创作者中心" }}
          </button>

          <!-- 初始无账号时扫码登录 -->
          <button
            v-if="!loginStatus?.logged_in && accounts.length === 0"
            type="button"
            class="btn btn-secondary btn-sm"
            @click="openAddAccountModal"
          >
            扫码登录主站
          </button>

          <!-- 刷新状态按钮 -->
          <button
            type="button"
            class="btn btn-ghost btn-sm"
            :disabled="checkingLogin"
            @click="handleRefreshAll"
          >
            {{ checkingLogin ? "刷新中..." : "刷新状态" }}
          </button>
        </div>
      </div>
    </div>

    <!-- 发布成功全宽祝贺横幅与快捷流转 -->
    <div
      v-if="publishResult?.success || store.isPublished"
      class="card publish-celebration-card"
    >
      <div class="celebration-badge">
        <svg
          width="28"
          height="28"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.5"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path>
          <polyline points="22 4 12 14.01 9 11.01"></polyline>
        </svg>
      </div>
      <div class="celebration-content">
        <div class="celebration-title">
          笔记已成功发布到小红书
        </div>
        <div class="celebration-desc">
          已发布至账号「<span class="user-highlight">{{ activeAccount?.username || loginStatus?.username || "小红书账号" }}</span>」<span v-if="activeAccount?.alias">({{ activeAccount.alias }})</span>，创作者中心后台已同步。你可以前往手机 App 查看，或直接开始下一篇创作。
        </div>
        <div
          v-if="publishResult?.post_url || store.publishedUrl"
          class="celebration-link-row"
        >
          <span class="link-label">笔记链接：</span>
          <a
            :href="publishResult?.post_url || store.publishedUrl!"
            target="_blank"
            rel="noopener noreferrer"
            class="celebration-link"
          >
            {{ publishResult?.post_url || store.publishedUrl }}
          </a>
        </div>
      </div>
      <div class="celebration-actions">
        <button type="button" class="btn btn-primary" @click="startNewNote">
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
            <line x1="12" y1="5" x2="12" y2="19"></line>
            <line x1="5" y1="12" x2="19" y2="12"></line>
          </svg>
          创作新笔记
        </button>
        <a
          v-if="publishResult?.post_url || store.publishedUrl"
          :href="publishResult?.post_url || store.publishedUrl!"
          target="_blank"
          rel="noopener noreferrer"
          class="btn btn-secondary"
        >
          在小红书查看
        </a>
        <button
          v-if="publishResult?.post_url || store.publishedUrl"
          type="button"
          class="btn btn-secondary"
          @click="copyPostUrl"
        >
          复制链接
        </button>
        <button type="button" class="btn btn-ghost" @click="router.push('/history')">
          查看历史记录
        </button>
      </div>
    </div>

    <!-- 内容预览与发布操作 -->
    <div
      v-if="vibeSurfStatus?.running && store.images.length > 0"
      class="card"
    >
      <h2 class="preview-card-heading">
        发布预览
      </h2>

      <!-- 发布目标账号横幅提示 -->
      <div class="publish-target-banner">
        <div class="target-left">
          <span class="target-label">当前将发布至：</span>
          <n-avatar
            round
            :size="26"
            :src="activeAccount?.avatar || undefined"
            fallback-src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2371717a'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E"
          />
          <span class="target-account-name">
            {{ activeAccount?.username || loginStatus?.username || "当前活跃账号" }}
          </span>
          <span v-if="activeAccount?.alias" class="account-alias-badge">
            {{ activeAccount.alias }}
          </span>
          <span v-if="activeAccount?.red_num" class="target-account-id">
            (号: {{ activeAccount.red_num }})
          </span>
          <span
            v-if="activeAccount?.creator_authorized ?? loginStatus?.creator_authorized"
            class="creator-badge creator-ready"
          >
            创作者就绪
          </span>
          <span v-else class="creator-badge creator-needed">
            需创作者授权
          </span>
        </div>

        <div v-if="accounts.length > 1" class="target-right">
          <n-popover
            v-model:show="showTargetSwitcherPopover"
            trigger="click"
            placement="bottom-end"
          >
            <template #trigger>
              <button type="button" class="target-switch-btn">
                切换目标账号 ▾
              </button>
            </template>
            <div class="account-switcher-popover">
              <div class="popover-header">
                <div class="popover-title">选择本次发布的小红书账号</div>
              </div>
              <div class="popover-list">
                <button
                  v-for="acc in accounts"
                  :key="acc.id"
                  type="button"
                  class="popover-item"
                  :class="{ 'item-active': acc.id === activeAccount?.id }"
                  @click="handleSelectAccount(acc.id)"
                >
                  <n-avatar round :size="28" :src="acc.avatar || undefined" />
                  <div class="popover-item-info">
                    <div class="popover-item-name">
                      {{ acc.username }}
                      <span v-if="acc.alias" class="account-alias-badge">{{ acc.alias }}</span>
                    </div>
                    <div class="popover-item-sub">
                      {{ acc.red_num ? `小红书号: ${acc.red_num}` : (acc.creator_authorized ? '就绪' : '需授权') }}
                    </div>
                  </div>
                  <span v-if="acc.id === activeAccount?.id" class="popover-active-check">✓</span>
                </button>
              </div>
            </div>
          </n-popover>
        </div>
      </div>

      <!-- 图片预览 -->
      <div class="form-section">
        <h3 class="form-section-label tabular-nums">
          图片 ({{ store.images.length }} 张)
        </h3>
        <n-image-group>
          <div class="preview-images-strip">
            <div
              v-for="image in store.images"
              :key="image.index"
              class="preview-image-wrapper"
            >
              <n-image
                :src="image.url"
                :alt="`第 ${image.index + 1} 页`"
                object-fit="cover"
              />
            </div>
          </div>
        </n-image-group>
      </div>

      <!-- 标题（支持手动编辑 + 备选快选 + 20 字计数） -->
      <div class="form-section">
        <div class="form-section-head">
          <h3 class="form-section-label">标题</h3>
          <span
            class="title-char-counter tabular-nums"
            :class="{ 'is-over-limit': selectedTitle.length > 20 }"
          >
            {{ selectedTitle.length }} / 20 字{{ selectedTitle.length > 20 ? "（超出小红书 20 字限制，建议精简）" : "" }}
          </span>
        </div>
        <n-input
          v-model:value="selectedTitle"
          size="large"
          placeholder="输入或点击下方推荐标题进行微调（小红书限制 20 字以内）"
          clearable
        />
        <div v-if="store.content.titles.length > 0" class="title-quick-picks">
          <span class="quick-pick-label">推荐备选：</span>
          <button
            v-for="(t, idx) in store.content.titles"
            :key="idx"
            type="button"
            class="title-pick-chip"
            :class="{ active: selectedTitle === t }"
            @click="selectedTitle = t"
          >
            {{ t }}
          </button>
        </div>
      </div>

      <!-- 正文 -->
      <div class="form-section">
        <h3 class="form-section-label">
          正文
        </h3>
        <n-input
          v-model:value="copywriting"
          type="textarea"
          :autosize="{
            minRows: 10,
            maxRows: 20,
          }"
          placeholder="请输入正文"
          size="large"
          maxlength="1000"
          show-count
        />
      </div>

      <!-- 标签 -->
      <div class="form-section">
        <div class="form-section-head">
          <h3 class="form-section-label">
            <span>标签</span>
            <span class="label-hint">（点击标签可复制）</span>
          </h3>
          <button
            v-if="store.content.tags && store.content.tags.length > 0"
            type="button"
            class="btn btn-ghost btn-sm"
            @click="copyAllTags"
            title="一键复制全部标签"
          >
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            >
              <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
            </svg>
            复制全部
          </button>
        </div>
        <div class="tags-wrap">
          <button
            v-for="(tag, idx) in store.content.tags"
            :key="idx"
            type="button"
            class="xhs-tag"
            :class="{ 'is-copied': copiedTagIndex === idx }"
            @click="copySingleTag(tag, idx)"
            :title="`点击复制 #${tag}`"
          >
            <span v-if="copiedTagIndex === idx" class="tag-copied-icon">✓</span>
            #{{ tag }}
          </button>
        </div>
      </div>

      <!-- 发布按钮（已发布成功时降级为二级按钮，保证单屏仅 1 个顶级主 CTA） -->
      <div class="publish-submit-area">
        <n-tooltip trigger="hover" :disabled="!publishBlockReason">
          <template #trigger>
            <button
              type="button"
              class="btn publish-submit-btn"
              :class="isPublishedSuccess ? 'btn-secondary' : 'btn-primary'"
              :disabled="!canPublish || isPublishing"
              @click="startPublish"
            >
              <span
                v-if="isPublishing"
                class="spinner-sm"
              ></span>
              {{
                isPublishing
                  ? "正在安全发布至小红书..."
                  : isPublishedSuccess
                    ? "再次发布到小红书"
                    : "确认发布到小红书"
              }}
            </button>
          </template>
          {{ publishBlockReason }}
        </n-tooltip>
        <span
          v-if="publishBlockReason && !isPublishing"
          class="publish-block-hint"
        >
          {{ publishBlockReason }}
        </span>
      </div>

      <!-- 发布进度 -->
      <div
        v-if="isPublishing && publishProgress.length > 0"
        class="publish-progress-section"
      >
        <h3 class="form-section-label">
          发布进度
        </h3>
        <div class="progress-steps-list">
          <div
            v-for="(step, idx) in publishProgress"
            :key="idx"
            class="progress-step-item"
          >
            <div
              class="progress-step-circle tabular-nums"
              :class="
                step.success === true
                  ? 'is-success'
                  : step.success === false
                    ? 'is-error'
                    : 'is-pending'
              "
            >
              <span v-if="step.success === true">✓</span>
              <span v-else-if="step.success === false">✗</span>
              <span v-else>{{ idx + 1 }}</span>
            </div>
            <div class="progress-step-body">
              <div class="progress-step-title">{{ step.step }}</div>
              <div class="progress-step-msg">
                {{ step.message }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 发布结果面板 -->
      <div
        v-if="publishResult"
        class="publish-result-panel"
        :class="{ 'is-success': publishResult.success, 'is-error': !publishResult.success }"
      >
        <div class="result-status-line">
          <span class="result-status-icon">{{ publishResult.success ? "✓" : "!" }}</span>
          <span class="result-status-title">
            {{ publishResult.success ? "发布成功！" : "发布失败" }}
          </span>
        </div>

        <div v-if="publishResult.post_url || store.publishedUrl" class="result-url-box">
          <div class="result-url-label">已生成文章链接：</div>
          <a
            :href="publishResult.post_url || store.publishedUrl!"
            target="_blank"
            rel="noopener noreferrer"
            class="result-link"
          >
            {{ publishResult.post_url || store.publishedUrl }}
          </a>
          <div class="result-btn-row">
            <button type="button" class="btn btn-secondary btn-sm" @click="copyPostUrl">
              复制链接
            </button>
            <a
              :href="publishResult.post_url || store.publishedUrl!"
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-secondary btn-sm"
            >
              在新窗口打开
            </a>
            <button type="button" class="btn btn-secondary btn-sm" @click="startNewNote">
              开启下一篇创作
            </button>
          </div>
        </div>

        <div v-if="publishResult.error" class="result-error-box">
          {{ publishResult.error }}
        </div>
      </div>
    </div>

    <!-- 无内容提示 -->
    <div
      v-else-if="store.images.length === 0"
      class="card empty-content-card"
    >
      <div class="empty-state-content">
        <svg
          width="56"
          height="56"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.5"
          class="empty-state-svg"
        >
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          <circle cx="8.5" cy="8.5" r="1.5"></circle>
          <polyline points="21 15 16 10 5 21"></polyline>
        </svg>
        <p class="empty-title">
          {{ store.isPublished ? "上一篇图文已发布完成" : "还没有可发布的图文内容" }}
        </p>
        <p class="empty-subtitle">
          {{ store.isPublished ? "可以开启新选题创作，或前往历史记录查看以往作品" : "请先前往灵感选题输入主题并生成图文卡片" }}
        </p>
        <div class="empty-actions">
          <button
            type="button"
            class="btn btn-primary"
            @click="startNewNote"
          >
            开启新创作
          </button>
          <button
            type="button"
            class="btn btn-secondary"
            @click="router.push('/history')"
          >
            查看历史记录
          </button>
        </div>
      </div>
    </div>
    </template>

    <!-- 弹窗 1：添加小红书账号弹窗 -->
    <n-modal v-model:show="showAddAccountModal" :mask-closable="false">
      <n-card
        style="width: 440px; border-radius: 16px; background: var(--bg-card, #16161a);"
        title="添加小红书账号"
        :bordered="false"
        size="large"
        role="dialog"
        aria-modal="true"
        closable
        @close="handleCloseAddModal"
      >
        <p style="color: var(--text-sub); font-size: 13px; margin-bottom: 16px; line-height: 1.5;">
          登录新的小红书账号，系统将隔离存储各账号登录凭证，不会覆盖或删除现有账号。
        </p>

        <n-tabs v-model:value="addAccountTab" type="segment" animated>
          <!-- 选项卡 1：扫码添加 -->
          <n-tab-pane name="qrcode" tab="扫码登录添加">
            <div style="padding-top: 14px; text-align: center;">
              <p style="color: var(--text-sub); font-size: 12px; margin-bottom: 14px;">
                {{ addAccountMessage || "请使用手机小红书 App 扫描下方二维码登录" }}
              </p>

              <div style="display: flex; justify-content: center; align-items: center; min-height: 220px; margin-bottom: 16px;">
                <n-spin v-if="startingAddAccount" size="large" />
                <img
                  v-else-if="addAccountQrcode"
                  :src="addAccountQrcode"
                  alt="小红书登录二维码"
                  style="width: 210px; height: 210px; border-radius: 8px; border: 1px solid var(--border-color, #27272a)"
                />
                <div v-else style="color: var(--color-error); font-size: 13px;">
                  获取二维码失败，请检查服务状态
                </div>
              </div>

              <div style="display: flex; gap: 10px; justify-content: center;">
                <button
                  class="btn btn-primary"
                  style="padding: 8px 18px; font-size: 14px;"
                  @click="handleManualDoneQr"
                >
                  我已完成扫码
                </button>
                <button
                  class="btn"
                  style="padding: 8px 16px; font-size: 14px;"
                  @click="startQrAddFlow"
                  :disabled="startingAddAccount"
                >
                  刷新二维码
                </button>
                <button
                  class="btn btn-ghost"
                  style="padding: 8px 16px; font-size: 14px;"
                  @click="handleCloseAddModal"
                >
                  取消
                </button>
              </div>
            </div>
          </n-tab-pane>

          <!-- 选项卡 2：Cookie 导入 -->
          <n-tab-pane name="cookie" tab="Cookie 快速导入">
            <div style="padding-top: 14px;">
              <p style="color: var(--text-sub); font-size: 12px; margin-bottom: 12px; line-height: 1.5;">
                支持直接粘贴浏览器 Cookie（JSON 列表或 web_session 键值对字符串），系统将自动校验其创作者权限并绑定。
              </p>

              <div style="margin-bottom: 14px;">
                <div style="font-size: 13px; margin-bottom: 6px; font-weight: 500;">
                  Cookie 内容 <span style="color: var(--color-error);">*</span>
                </div>
                <n-input
                  v-model:value="importCookieText"
                  type="textarea"
                  :autosize="{ minRows: 4, maxRows: 8 }"
                  placeholder="粘贴 JSON 格式 Cookie 或 web_session=...; a1=... 字符串"
                  size="small"
                />
              </div>

              <div style="margin-bottom: 18px;">
                <div style="font-size: 13px; margin-bottom: 6px; font-weight: 500;">
                  账号备注别名（选填）
                </div>
                <n-input
                  v-model:value="importCookieAlias"
                  placeholder="例如：好物分享号、数码备用号"
                  maxlength="20"
                  size="small"
                />
              </div>

              <div style="display: flex; gap: 10px; justify-content: flex-end;">
                <button class="btn" @click="handleCloseAddModal">取消</button>
                <button
                  class="btn btn-primary"
                  :disabled="importingCookie || !importCookieText.trim()"
                  @click="handleImportCookie"
                >
                  {{ importingCookie ? "验证并导入中..." : "验证并导入" }}
                </button>
              </div>
            </div>
          </n-tab-pane>
        </n-tabs>
      </n-card>
    </n-modal>

    <!-- 弹窗 2：小红书多账号管理弹窗 -->
    <n-modal v-model:show="showAccountManageModal">
      <n-card
        style="width: 640px; border-radius: 16px; background: var(--bg-card, #16161a);"
        title="小红书多账号管理"
        :bordered="false"
        size="large"
        role="dialog"
        aria-modal="true"
        closable
        @close="showAccountManageModal = false"
      >
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px;">
          <span style="color: var(--text-sub); font-size: 13px;">
            已绑定 {{ accounts.length }} 个账号，随时选择发布目标，凭据互不干扰。
          </span>
          <button class="btn btn-primary" style="padding: 6px 14px; font-size: 13px;" @click="openAddFromManage">
            + 添加新账号
          </button>
        </div>

        <!-- 账号列表 -->
        <div class="manage-account-list">
          <div
            v-for="acc in accounts"
            :key="acc.id"
            class="manage-account-item"
            :class="{ 'item-active': acc.id === activeAccount?.id }"
          >
            <n-avatar
              round
              :size="42"
              :src="acc.avatar || undefined"
              fallback-src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2371717a'%3E%3Cpath d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/%3E%3C/svg%3E"
            />
            <div class="manage-account-info">
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                <span class="manage-account-name">{{ acc.username }}</span>
                <span v-if="acc.alias" class="account-alias-badge">{{ acc.alias }}</span>
                <span v-if="acc.id === activeAccount?.id" class="active-badge">当前发布账号</span>
              </div>
              <div style="font-size: 12px; color: var(--text-sub); margin-top: 5px;">
                <span v-if="acc.red_num">小红书号: {{ acc.red_num }}</span>
                <span v-if="acc.red_num" style="margin: 0 6px;">·</span>
                <span :style="{ color: acc.creator_authorized ? 'var(--color-success, #10b981)' : 'var(--color-warning, #f59e0b)' }">
                  {{ acc.creator_authorized ? '创作者中心已授权' : '创作者中心未授权' }}
                </span>
              </div>
            </div>

            <div class="manage-account-actions">
              <button
                v-if="acc.id !== activeAccount?.id"
                class="btn btn-secondary"
                style="padding: 4px 12px; font-size: 12px;"
                :disabled="switchingAccount"
                @click="handleSelectAccount(acc.id)"
              >
                设为发布账号
              </button>
              <button
                class="btn btn-ghost"
                style="padding: 4px 8px; font-size: 12px;"
                @click="openAliasModal(acc)"
                title="修改别名备注"
              >
                备注
              </button>
              <button
                class="btn btn-ghost"
                style="padding: 4px 8px; font-size: 12px;"
                @click="handleRefreshSingleAccount(acc.id)"
                title="刷新此账号信息"
              >
                刷新
              </button>
              <n-popconfirm @positive-click="handleDeleteAccount(acc.id)">
                <template #trigger>
                  <button
                    class="btn btn-ghost"
                    style="padding: 4px 8px; font-size: 12px; color: var(--color-error, #ef4444);"
                    title="删除账号"
                  >
                    删除
                  </button>
                </template>
                确定要删除账号“{{ acc.username }}”的登录凭据吗？删除后不可撤销。
              </n-popconfirm>
            </div>
          </div>
        </div>
      </n-card>
    </n-modal>

    <!-- 弹窗 3：修改账号备注弹窗 -->
    <n-modal v-model:show="showAliasModal">
      <n-card
        style="width: 380px; border-radius: 14px; background: var(--bg-card, #16161a);"
        title="修改账号备注"
        :bordered="false"
        size="medium"
      >
        <p style="font-size: 13px; color: var(--text-sub); margin-bottom: 12px;">
          设置易于识别的备注别名（例如：日常穿搭、科技数码）：
        </p>
        <n-input
          v-model:value="newAliasValue"
          placeholder="输入账号备注"
          maxlength="20"
          show-count
          clearable
          style="margin-bottom: 16px;"
        />
        <div style="display: flex; gap: 10px; justify-content: flex-end;">
          <button class="btn" @click="showAliasModal = false">取消</button>
          <button class="btn btn-primary" @click="handleSaveAlias">保存备注</button>
        </div>
      </n-card>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useGeneratorStore } from "../stores/generator";
import {
  checkVibeSurfStatus,
  startVibeSurfService,
  installXiaohongshuMcp,
  checkXiaohongshuLogin,
  openCreatorLogin,
  publishToXiaohongshu,
  fetchXiaohongshuAccounts,
  switchXiaohongshuAccount,
  startAddXiaohongshuAccount,
  checkAddXiaohongshuAccountStatus,
  cancelAddXiaohongshuAccount,
  importXiaohongshuCookies,
  updateXiaohongshuAccountAlias,
  deleteXiaohongshuAccount,
  refreshXiaohongshuAccountStatus,
  getHistory,
  getImageUrl,
  recordHistoryPublish,
  type VibeSurfStatus,
  type LoginStatus,
  type PublishProgressEvent,
  type XiaohongshuAccount,
} from "../api";
import {
  useMessage,
  NTooltip,
  NImage,
  NImageGroup,
  NInput,
  NModal,
  NCard,
  NAvatar,
  NPopover,
  NPopconfirm,
  NTabs,
  NTabPane,
  NSpin,
} from "naive-ui";
import CreationStepper from "../components/home/CreationStepper.vue";

const router = useRouter();
const route = useRoute();
const store = useGeneratorStore();
const message = useMessage();

// 首屏加载状态
const initialLoading = ref(true);

// 发布服务与通用登录状态
const vibeSurfStatus = ref<VibeSurfStatus | null>(null);
const loginStatus = ref<LoginStatus | null>(null);
const openingCreator = ref(false);
const checkingLogin = ref(false);
const startingVibeSurf = ref(false);
const installingMcp = ref(false);

// 多账号管理状态
const accounts = ref<XiaohongshuAccount[]>([]);
const activeAccountId = ref<string | null>(null);
const switchingAccount = ref(false);
const showSwitcherPopover = ref(false);
const showTargetSwitcherPopover = ref(false);
const showAddAccountModal = ref(false);
const showAccountManageModal = ref(false);
const showAliasModal = ref(false);

// 添加账号弹窗内部状态
const addAccountTab = ref<"qrcode" | "cookie">("qrcode");
const startingAddAccount = ref(false);
const addAccountQrcode = ref("");
const addAccountMessage = ref("");
const addAccountPolling = ref<number | null>(null);
const importCookieText = ref("");
const importCookieAlias = ref("");
const importingCookie = ref(false);

// 修改别名内部状态
const editingAliasAccount = ref<XiaohongshuAccount | null>(null);
const newAliasValue = ref("");

// 发布相关状态
const isPublishing = ref(false);
const publishProgress = ref<PublishProgressEvent[]>([]);
const publishResult = ref<{
  success: boolean;
  post_url?: string;
  error?: string;
} | null>(null);

// 表单数据
const selectedTitle = ref("");
const copywriting = ref("");

// 计算当前活跃账号
const activeAccount = computed<XiaohongshuAccount | null>(() => {
  if (!accounts.value.length) return null;
  const found = accounts.value.find((a) => a.id === activeAccountId.value);
  return found || accounts.value[0] || null;
});

// 计算是否已发布成功
const isPublishedSuccess = computed(
  () => Boolean(publishResult.value?.success || store.isPublished),
);

// 计算是否可发布
const canPublish = computed(() => {
  const hasAccountReady = Boolean(
    activeAccount.value?.creator_authorized ?? loginStatus.value?.creator_authorized
  );
  return Boolean(
    vibeSurfStatus.value?.running &&
    loginStatus.value?.logged_in &&
    hasAccountReady &&
    store.images.length > 0 &&
    selectedTitle.value.trim() &&
    copywriting.value.trim()
  );
});

const publishBlockReason = computed(() => {
  if (isPublishing.value) return "正在发布到小红书平台中，请勿重复操作";
  if (!vibeSurfStatus.value?.running) return "小红书发布服务未启动";
  if (!loginStatus.value?.logged_in) return "小红书账号未登录，请先添加并扫码登录";
  const hasAccountReady = Boolean(
    activeAccount.value?.creator_authorized ?? loginStatus.value?.creator_authorized
  );
  if (!hasAccountReady) return "创作者中心未授权，请点击上方「授权创作者中心」";
  if (store.images.length === 0) return "暂无已完成的图文素材";
  if (!selectedTitle.value.trim()) return "请选择或输入小红书笔记标题";
  if (!copywriting.value.trim()) return "正文文案不能为空";
  return "";
});

const canStartService = computed(() => {
  const status = vibeSurfStatus.value;
  return Boolean(
    status && !status.running && status.binary_installed !== false,
  );
});

const needInstallMcp = computed(() => {
  const status = vibeSurfStatus.value;
  return Boolean(
    status && !status.running && status.binary_installed === false,
  );
});

const vibeSurfActionLabel = computed(() => {
  if (needInstallMcp.value) {
    return installingMcp.value ? "安装中..." : "安装并检测";
  }
  if (canStartService.value) {
    return startingVibeSurf.value ? "启动中..." : "启动服务";
  }
  return "重新检测";
});

const vibeSurfActionDisabled = computed(
  () => startingVibeSurf.value || installingMcp.value,
);

// ---------------- 基础导航方法 ----------------

const goBack = () => {
  if (store.recordId) {
    router.push({ path: "/redbook/result", query: { recordId: store.recordId } });
  } else {
    router.push("/redbook/result");
  }
};

const startNewNote = () => {
  store.reset();
  router.push("/redbook");
};

// ---------------- 发布服务控制 ----------------

const checkVibeSurf = async () => {
  try {
    const result = await checkVibeSurfStatus();
    if (result.success && result.status) {
      vibeSurfStatus.value = result.status;
    } else {
      vibeSurfStatus.value = {
        running: false,
        message: result.error || "检测失败",
      };
    }
  } catch (e: any) {
    vibeSurfStatus.value = { running: false, message: e.message };
  }
};

const startVibeSurf = async () => {
  if (startingVibeSurf.value) return;
  startingVibeSurf.value = true;
  try {
    vibeSurfStatus.value = {
      running: false,
      message: "正在启动服务...",
    };
    const res = await startVibeSurfService();
    if (res.success || res.running) {
      message.success("VibeSurf 服务已启动");
    } else {
      message.error("启动服务失败: " + (res.error || "未知错误"));
    }
    await checkVibeSurf();
    if (vibeSurfStatus.value?.running) {
      await loadAccounts();
      await checkLogin();
    }
  } catch (e: any) {
    vibeSurfStatus.value = { running: false, message: e.message || "启动失败" };
    message.error("启动服务失败: " + (e?.message || "未知错误"));
  } finally {
    startingVibeSurf.value = false;
  }
};

const installMcp = async () => {
  if (installingMcp.value) return;
  installingMcp.value = true;
  try {
    vibeSurfStatus.value = {
      running: false,
      binary_installed: false,
      message: "正在安装 xiaohongshu-mcp...",
    };

    const result = await installXiaohongshuMcp();
    if (!result.success) {
      message.error("安装失败: " + (result.error || "未知错误"));
      await checkVibeSurf();
      return;
    }

    message.success(result.message || "安装完成");
    await checkVibeSurf();
    if (canStartService.value) {
      await startVibeSurf();
    }
  } catch (e: any) {
    message.error("安装失败: " + (e?.message || "未知错误"));
    await checkVibeSurf();
  } finally {
    installingMcp.value = false;
  }
};

const handleVibeSurfAction = async () => {
  if (needInstallMcp.value) {
    await installMcp();
    return;
  }
  if (canStartService.value) {
    await startVibeSurf();
    return;
  }
  await checkVibeSurf();
};

// ---------------- 登录状态检测 ----------------

const checkLogin = async () => {
  if (checkingLogin.value) return;
  checkingLogin.value = true;
  try {
    const result = await checkXiaohongshuLogin();
    if (result.success && result.status) {
      loginStatus.value = result.status;
      if (result.status.active_account) {
        activeAccountId.value = result.status.active_account.id;
      }
    } else {
      loginStatus.value = {
        logged_in: false,
        creator_authorized: false,
        message: result.error || "检测失败",
      };
    }
  } catch (e: any) {
    loginStatus.value = { logged_in: false, creator_authorized: false, message: e.message };
  } finally {
    checkingLogin.value = false;
  }
};

const openCreator = async () => {
  openingCreator.value = true;
  try {
    const result = await openCreatorLogin();
    if (!result.success) {
      message.error("打开创作者中心登录失败: " + (result.error || "未知错误"));
    } else {
      message.info(result.message || "请在创作者平台完成登录，登录后点击【刷新状态】");
    }
  } catch (e: any) {
    message.error("打开创作者中心失败: " + e.message);
  } finally {
    openingCreator.value = false;
  }
};

// ---------------- 多账号操作 ----------------

const loadAccounts = async () => {
  try {
    const res = await fetchXiaohongshuAccounts();
    if (res.success && Array.isArray(res.accounts)) {
      accounts.value = res.accounts;
      if (res.active_account_id) {
        activeAccountId.value = res.active_account_id;
      } else if (res.accounts.length > 0) {
        activeAccountId.value = res.accounts[0].id;
      }
    }
  } catch (e: any) {
    console.error("加载账号列表失败:", e);
  }
};

const handleSelectAccount = async (accId: string) => {
  showSwitcherPopover.value = false;
  showTargetSwitcherPopover.value = false;
  if (accId === activeAccountId.value) {
    return;
  }
  switchingAccount.value = true;
  try {
    const res = await switchXiaohongshuAccount(accId);
    if (res.success) {
      message.success(res.message || "账号切换成功！");
      await loadAccounts();
      await checkLogin();
    } else {
      message.error(res.error || "切换账号失败");
    }
  } catch (e: any) {
    message.error("切换账号异常: " + (e?.message || "未知错误"));
  } finally {
    switchingAccount.value = false;
  }
};

const openAddAccountModal = async () => {
  showSwitcherPopover.value = false;
  showAddAccountModal.value = true;
  addAccountTab.value = "qrcode";
  await startQrAddFlow();
};

const openAddFromManage = async () => {
  showAccountManageModal.value = false;
  await openAddAccountModal();
};

const openManageModal = () => {
  showSwitcherPopover.value = false;
  showAccountManageModal.value = true;
};

// 扫码流程
const startQrAddFlow = async () => {
  startingAddAccount.value = true;
  addAccountQrcode.value = "";
  addAccountMessage.value = "正在获取小红书登录二维码...";
  stopAddAccountPolling();

  try {
    const res = await startAddXiaohongshuAccount();
    if (res.success && res.qrcode) {
      addAccountQrcode.value = res.qrcode;
      addAccountMessage.value = res.message || "请使用手机小红书 App 扫描二维码添加账号";
      startAddAccountPolling();
    } else {
      addAccountMessage.value = res.error || "获取二维码失败";
      message.error(res.error || "获取二维码失败，请确保服务已启动并重试");
    }
  } catch (e: any) {
    addAccountMessage.value = e?.message || "获取二维码异常";
    message.error("获取二维码失败: " + (e?.message || "未知错误"));
  } finally {
    startingAddAccount.value = false;
  }
};

const startAddAccountPolling = () => {
  stopAddAccountPolling();
  addAccountPolling.value = window.setInterval(async () => {
    try {
      const res = await checkAddXiaohongshuAccountStatus();
      if (res.success && res.logged_in) {
        stopAddAccountPolling();
        message.success(res.message || "小红书账号添加成功！");
        showAddAccountModal.value = false;
        await loadAccounts();
        await checkLogin();
      }
    } catch {
      // 静默轮询
    }
  }, 2000);
};

const stopAddAccountPolling = () => {
  if (addAccountPolling.value) {
    clearInterval(addAccountPolling.value);
    addAccountPolling.value = null;
  }
};

const handleCloseAddModal = async () => {
  stopAddAccountPolling();
  showAddAccountModal.value = false;
  try {
    await cancelAddXiaohongshuAccount();
    await loadAccounts();
    await checkLogin();
  } catch {
    // 静默兜底
  }
};

const handleManualDoneQr = async () => {
  try {
    const res = await checkAddXiaohongshuAccountStatus();
    if (res.success && res.logged_in) {
      stopAddAccountPolling();
      message.success(res.message || "小红书账号添加成功！");
      showAddAccountModal.value = false;
      await loadAccounts();
      await checkLogin();
    } else {
      message.warning("尚未检测到扫码成功，请在手机端确认授权登录后重试");
    }
  } catch (e: any) {
    message.error("检测登录状态失败: " + (e?.message || "未知错误"));
  }
};

// Cookie 导入流程
const handleImportCookie = async () => {
  if (!importCookieText.value.trim()) {
    message.warning("请粘贴 Cookie 内容");
    return;
  }
  importingCookie.value = true;
  try {
    const res = await importXiaohongshuCookies(
      importCookieText.value.trim(),
      importCookieAlias.value.trim()
    );
    if (res.success) {
      message.success(res.message || "Cookie 导入成功！已切换至新账号");
      importCookieText.value = "";
      importCookieAlias.value = "";
      showAddAccountModal.value = false;
      await loadAccounts();
      await checkLogin();
    } else {
      message.error(res.error || "导入失败，请检查 Cookie 有效性");
    }
  } catch (e: any) {
    message.error("导入失败: " + (e?.message || "未知错误"));
  } finally {
    importingCookie.value = false;
  }
};

// 账号备注修改
const openAliasModal = (acc: XiaohongshuAccount) => {
  editingAliasAccount.value = acc;
  newAliasValue.value = acc.alias || "";
  showAliasModal.value = true;
};

const handleSaveAlias = async () => {
  if (!editingAliasAccount.value) return;
  try {
    const res = await updateXiaohongshuAccountAlias(
      editingAliasAccount.value.id,
      newAliasValue.value.trim()
    );
    if (res.success) {
      message.success("备注别名已保存");
      showAliasModal.value = false;
      await loadAccounts();
    } else {
      message.error(res.error || "保存失败");
    }
  } catch (e: any) {
    message.error("保存失败: " + (e?.message || "未知错误"));
  }
};

// 账号删除
const handleDeleteAccount = async (accId: string) => {
  try {
    const res = await deleteXiaohongshuAccount(accId);
    if (res.success) {
      message.success(res.message || "账号已删除");
      await loadAccounts();
      await checkLogin();
    } else {
      message.error(res.error || "删除失败");
    }
  } catch (e: any) {
    message.error("删除账号失败: " + (e?.message || "未知错误"));
  }
};

// 账号状态刷新
const handleRefreshAll = async () => {
  await loadAccounts();
  await checkLogin();
  if (activeAccountId.value) {
    await refreshXiaohongshuAccountStatus(activeAccountId.value);
    await loadAccounts();
  }
};

const handleRefreshSingleAccount = async (accId: string) => {
  try {
    const res = await refreshXiaohongshuAccountStatus(accId);
    if (res.success) {
      message.success(res.message || "账号状态已更新");
      await loadAccounts();
    } else {
      message.error(res.error || "刷新失败");
    }
  } catch (e: any) {
    message.error("刷新失败: " + (e?.message || "未知错误"));
  }
};

// ---------------- 发布流程 ----------------

const copiedTagIndex = ref<number | null>(null);

const copySingleTag = async (tag: string, index: number) => {
  const formattedTag = `#${tag.replace(/^#+/, "").trim()}`;
  try {
    await navigator.clipboard.writeText(formattedTag);
    copiedTagIndex.value = index;
    message.success(`已复制标签：${formattedTag}`);
    window.setTimeout(() => {
      if (copiedTagIndex.value === index) {
        copiedTagIndex.value = null;
      }
    }, 1500);
  } catch (err: any) {
    message.error("复制失败: " + (err?.message || "未知错误"));
  }
};

const copyAllTags = async () => {
  if (!store.content.tags?.length) return;
  const allText = store.content.tags
    .map((t) => `#${t.replace(/^#+/, "").trim()}`)
    .join(" ");
  try {
    await navigator.clipboard.writeText(allText);
    message.success(`已复制全部 ${store.content.tags.length} 个标签`);
  } catch (err: any) {
    message.error("复制失败: " + (err?.message || "未知错误"));
  }
};

const copyPostUrl = async () => {
  const url = publishResult.value?.post_url || store.publishedUrl;
  if (!url) return;
  try {
    await navigator.clipboard.writeText(url);
    message.success("链接已复制");
  } catch (e: any) {
    message.error("复制失败: " + (e?.message || "未知错误"));
  }
};

const startPublish = async () => {
  if (!canPublish.value) return;

  isPublishing.value = true;
  publishProgress.value = [];
  publishResult.value = null;

  const imageUrls = store.images.map((img) => img.url);

  publishToXiaohongshu(
    {
      images: imageUrls,
      title: selectedTitle.value.trim(),
      content: copywriting.value,
      tags: store.content.tags,
      record_id: store.recordId || undefined,
    },
    // onProgress
    (event: PublishProgressEvent) => {
      publishProgress.value.push(event);
    },
    // onComplete
    (event: PublishProgressEvent) => {
      isPublishing.value = false;
      const success = event.success || false;
      publishResult.value = {
        success,
        post_url: event.post_url,
        error: event.error,
      };
      if (success) {
        store.markAsPublished(event.post_url);
        message.success("小红书笔记发布成功！");
        if (store.recordId) {
          recordHistoryPublish(store.recordId, {
            account_id: activeAccount.value?.id,
            account_name: activeAccount.value?.username || loginStatus.value?.username,
            account_alias: activeAccount.value?.alias,
            post_url: event.post_url,
            published_at: new Date().toISOString(),
          }).catch((err) => console.warn("更新历史发布记录失败:", err));
        }
      }
      // 发布成功后刷新活跃账号
      loadAccounts();
    },
    // onError
    (event: PublishProgressEvent) => {
      isPublishing.value = false;
      publishResult.value = {
        success: false,
        error: event.error || "发布失败",
      };
    },
    // onStreamError
    (error: Error) => {
      isPublishing.value = false;
      publishResult.value = {
        success: false,
        error: error.message,
      };
    },
  );
};

// ---------------- 生命周期 ----------------

onMounted(async () => {
  initialLoading.value = true;
  try {
    const targetRecordId = String(route.query.recordId || "").trim();
    if (targetRecordId) {
      try {
        const res = await getHistory(targetRecordId);
        if (res.success && res.record) {
          store.clearPublishStatus();
          publishResult.value = null;
          store.setRecordId(res.record.id);
          store.setTopic(res.record.title);
          store.taskId = res.record.images?.task_id || null;
          if (res.record.outline?.pages) {
            store.setOutline(res.record.outline.raw || "", res.record.outline.pages);
          }
          if (res.record.content) {
            store.setContent(
              res.record.content.titles?.length ? res.record.content.titles : [res.record.title],
              res.record.content.copywriting || "",
              res.record.content.tags || []
            );
          } else {
            store.setContent([res.record.title], "", []);
          }
          if (res.record.images?.generated?.length > 0) {
            store.images = res.record.images.generated.map((fn, idx) => ({
              index: idx,
              url: fn ? getImageUrl(res.record!.images.task_id, fn) : "",
              status: fn ? "done" : "error",
              retryable: !fn,
            }));
          }
          selectedTitle.value = store.content.titles[0] || res.record.title;
          copywriting.value = store.content.copywriting || "";
          if (res.record.is_published && res.record.published_accounts?.length) {
            message.info(`该作品已发布至 @${res.record.published_accounts[0]}，可切换账号再次发布`);
          }
        }
      } catch (err) {
        console.error("加载历史记录到发布页失败:", err);
      }
    } else {
      if (store.isPublished) {
        publishResult.value = {
          success: true,
          post_url: store.publishedUrl || undefined,
        };
      }
      if (store.content.titles.length > 0) {
        selectedTitle.value = store.content.titles[0];
      }
      copywriting.value = store.content.copywriting || "";
    }

    // 1. 加载账号列表
    await loadAccounts();

    // 2. 检测发布服务状态
    await checkVibeSurf();
    if (canStartService.value) {
      await startVibeSurf();
    }

    // 3. 服务就绪时探活登录态
    if (vibeSurfStatus.value?.running) {
      await checkLogin();
    }
  } finally {
    initialLoading.value = false;
  }
});

onUnmounted(() => {
  stopAddAccountPolling();
});
</script>

<style scoped>
.publish-view {
  max-width: 1040px;
  margin: 0 auto;
  padding: 24px 0;
}

.publish-loading-card {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 48px 24px;
}

.publish-loading-text {
  font-size: 14px;
  color: var(--text-sub);
}

.card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: 24px;
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border-color);
  margin-bottom: 20px;
}

.service-status-row {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.service-status-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.service-status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.service-status-dot.is-running {
  background: var(--color-success);
}

.service-status-dot.is-stopped {
  background: var(--color-error);
}

.service-status-name {
  font-weight: 600;
  color: var(--text-main);
}

.service-status-msg {
  color: var(--text-sub);
  font-size: 14px;
}

.service-action-btn {
  margin-left: auto;
}

/* 账号卡片核心排版 */
.account-status-card {
  transition: border-color var(--transition-fast);
}

.account-card-layout {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.account-primary-info {
  display: flex;
  align-items: center;
  gap: 14px;
  flex: 1;
  min-width: 280px;
}

.status-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-dot.dot-ready {
  background: var(--color-success);
}

.status-dot.dot-warning {
  background: var(--color-warning);
}

.status-dot.dot-idle {
  background: var(--text-secondary);
}

.logged-in-profile {
  display: flex;
  align-items: center;
  gap: 12px;
}

.profile-avatar {
  border: 2px solid var(--primary-light);
  flex-shrink: 0;
}

.profile-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.profile-name-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.profile-name {
  font-weight: 600;
  font-size: 15px;
  color: var(--text-main);
}

.profile-id-line {
  font-size: 13px;
  color: var(--text-sub);
}

.logged-out-profile {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.logged-out-title {
  font-weight: 600;
  color: var(--text-main);
}

.logged-out-desc {
  color: var(--text-sub);
  font-size: 14px;
}

/* 徽章样式 */
.account-alias-badge {
  background: var(--primary-light);
  color: var(--primary);
  border: 1px solid var(--primary-light);
  border-radius: var(--radius-xs);
  font-size: 11px;
  padding: 1px 6px;
  font-weight: 500;
}

.creator-badge {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: var(--radius-xs);
  font-weight: 500;
}

.creator-badge.creator-ready {
  background: var(--color-success-bg);
  color: var(--color-success);
  border: 1px solid var(--color-success-border);
}

.creator-badge.creator-needed {
  background: var(--color-warning-bg);
  color: var(--color-warning);
  border: 1px solid var(--color-warning-border);
}

/* 动作操作区 */
.account-actions-area {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.account-switch-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  font-size: 13px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  color: var(--text-main);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.account-switch-trigger:hover {
  border-color: var(--primary);
  background: var(--primary-fade);
}

.account-count-badge {
  background: var(--primary-light);
  color: var(--primary);
  font-size: 11px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

/* 切换下拉浮层 */
.account-switcher-popover {
  width: 310px;
  padding: 6px;
  background: var(--bg-card);
}

.popover-header {
  padding: 6px 10px 10px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 6px;
}

.popover-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-main);
}

.popover-subtitle {
  font-size: 11px;
  color: var(--text-sub);
  margin-top: 2px;
}

.popover-list {
  max-height: 240px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.popover-item {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  text-align: left;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.popover-item:hover {
  background: var(--bg-elevated);
}

.popover-item.item-active {
  background: var(--primary-fade);
  border-color: var(--primary-light);
}

.popover-item-info {
  flex: 1;
  min-width: 0;
}

.popover-item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
  display: flex;
  align-items: center;
  gap: 6px;
}

.popover-item-sub {
  font-size: 11px;
  color: var(--text-sub);
  margin-top: 2px;
}

.popover-active-check {
  color: var(--primary);
  font-weight: 700;
  font-size: 15px;
}

.popover-footer {
  display: flex;
  justify-content: space-between;
  padding-top: 8px;
  margin-top: 6px;
  border-top: 1px solid var(--border-color);
}

.popover-footer-btn {
  background: transparent;
  border: none;
  color: var(--text-sub);
  font-size: 12px;
  cursor: pointer;
  padding: 6px 8px;
  border-radius: var(--radius-xs);
  transition: color var(--transition-fast);
}

.popover-footer-btn:hover {
  color: var(--primary);
}

/* 发布预览表单区块 */
.preview-card-heading {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 18px;
  color: var(--text-main);
}

.form-section {
  margin-bottom: 22px;
}

.form-section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.form-section-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-sub);
  margin: 0 0 8px 0;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.form-section-head .form-section-label {
  margin-bottom: 0;
}

.label-hint {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-secondary);
}

.title-char-counter {
  font-size: 12px;
  color: var(--text-secondary);
}

.title-char-counter.is-over-limit {
  color: var(--color-warning);
  font-weight: 600;
}

.title-quick-picks {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.quick-pick-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.title-pick-chip {
  padding: 5px 12px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
  color: var(--text-sub);
  font-size: 12px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.title-pick-chip:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.title-pick-chip.active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
  font-weight: 600;
}

.preview-images-strip {
  display: flex;
  gap: 12px;
  overflow-x: auto;
  padding-bottom: 12px;
}

.tags-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.publish-submit-area {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.publish-submit-btn {
  width: 100%;
  padding: 14px;
  font-size: 16px;
}

.publish-progress-section {
  margin-top: 24px;
  border-top: 1px solid var(--border-color);
  padding-top: 20px;
}

.progress-steps-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.progress-step-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: var(--bg-elevated);
  border-radius: var(--radius-sm);
}

.progress-step-circle {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.progress-step-circle.is-success {
  background: var(--color-success);
  color: var(--text-on-primary);
}

.progress-step-circle.is-error {
  background: var(--color-error);
  color: var(--text-on-primary);
}

.progress-step-circle.is-pending {
  background: var(--border-color);
  color: var(--text-main);
}

.progress-step-body {
  flex: 1;
}

.progress-step-title {
  font-weight: 500;
  color: var(--text-main);
}

.progress-step-msg {
  font-size: 13px;
  color: var(--text-sub);
}

/* 发布目标提示横幅 */
.publish-target-banner {
  background: var(--primary-fade);
  border: 1px solid var(--primary-light);
  border-radius: var(--radius-md);
  padding: 12px 18px;
  margin-bottom: 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.target-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.target-label {
  font-weight: 600;
  font-size: 14px;
  color: var(--text-main);
}

.target-account-name {
  font-weight: 600;
  font-size: 14px;
  color: var(--text-main);
}

.target-account-id {
  color: var(--text-sub);
  font-size: 13px;
}

.target-switch-btn {
  background: transparent;
  border: 1px solid var(--primary-light);
  color: var(--primary);
  border-radius: var(--radius-sm);
  padding: 6px 12px;
  font-size: 12px;
  cursor: pointer;
  font-weight: 500;
  transition: all var(--transition-fast);
}

.target-switch-btn:hover {
  background: var(--primary-light);
  border-color: var(--primary);
}

/* 管理弹窗列表 */
.manage-account-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
}

.manage-account-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  background: var(--bg-elevated);
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  gap: 14px;
}

.manage-account-item.item-active {
  border-color: var(--primary);
  background: var(--primary-fade);
}

.manage-account-info {
  flex: 1;
  min-width: 0;
}

.manage-account-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
}

.active-badge {
  background: var(--color-success-bg);
  color: var(--color-success);
  border: 1px solid var(--color-success-border);
  font-size: 11px;
  padding: 1px 6px;
  border-radius: var(--radius-xs);
  font-weight: 500;
}

.manage-account-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 标签与图片预览 */
.xhs-tag {
  padding: 6px 14px;
  background-color: var(--primary-fade);
  color: var(--primary);
  border: 1px solid var(--primary-light);
  border-radius: var(--radius-pill);
  font-size: 13px;
  font-weight: 500;
  transition: all var(--transition-fast);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  user-select: none;
}

.xhs-tag:hover {
  background-color: var(--primary-light);
  border-color: var(--primary);
  transform: translateY(-1px);
}

.xhs-tag:active {
  transform: scale(0.96);
}

.xhs-tag.is-copied {
  background-color: var(--color-success-bg);
  color: var(--color-success);
  border-color: var(--color-success-border);
}

.tag-copied-icon {
  font-size: 12px;
  font-weight: bold;
}

.preview-image-wrapper {
  flex-shrink: 0;
  width: 120px;
  height: 160px;
  border-radius: var(--radius-sm);
  overflow: hidden;
  border: 1px solid var(--border-color);
  transition: transform var(--transition-fast), box-shadow var(--transition-fast), border-color var(--transition-fast);
  cursor: pointer;
}

.preview-image-wrapper:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-sm);
  border-color: var(--primary);
}

:deep(.n-image) {
  width: 100%;
  height: 100%;
  display: block;
}

:deep(.n-image img) {
  width: 100%;
  height: 100%;
  object-fit: cover !important;
}

/* 规范化页面头部 */
.publish-page-header {
  margin-bottom: 24px;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-color);
}

.publish-header-main {
  flex: 1;
  min-width: 280px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

/* 发布成功全宽祝贺横幅 */
.publish-celebration-card {
  margin-bottom: 24px;
  background: var(--color-success-bg);
  border: 1px solid var(--color-success-border);
  padding: 22px 24px;
  border-radius: var(--radius-lg);
  display: flex;
  flex-direction: column;
  gap: 16px;
  animation: fadeInDown 0.3s ease-out;
}

@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.celebration-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: var(--radius-md);
  background: var(--bg-card);
  color: var(--color-success);
  border: 1px solid var(--color-success-border);
  flex-shrink: 0;
}

.celebration-content {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.celebration-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--color-success);
}

.celebration-desc {
  font-size: 14px;
  color: var(--text-sub);
  line-height: 1.6;
}

.user-highlight {
  color: var(--text-main);
  font-weight: 600;
}

.celebration-link-row {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.celebration-link {
  color: var(--primary);
  font-size: 13px;
  word-break: break-all;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.celebration-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 10px;
  border-top: 1px solid var(--color-success-border);
}

/* 发布结果面板（卡片内） */
.publish-result-panel {
  margin-top: 24px;
  border-radius: var(--radius-md);
  padding: 16px 20px;
}

.publish-result-panel.is-success {
  background: var(--color-success-bg);
  border: 1px solid var(--color-success-border);
}

.publish-result-panel.is-error {
  background: var(--color-error-bg);
  border: 1px solid var(--color-error-border);
}

.result-status-line {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.result-status-icon {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--color-success);
  color: var(--text-on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: bold;
}

.publish-result-panel.is-error .result-status-icon {
  background: var(--color-error);
}

.result-status-title {
  font-weight: 600;
  font-size: 15px;
  color: var(--text-main);
}

.result-url-box {
  margin-top: 8px;
}

.result-url-label {
  margin-bottom: 6px;
  color: var(--text-sub);
  font-size: 13px;
}

.result-link {
  display: inline-block;
  color: var(--primary);
  word-break: break-all;
  line-height: 1.5;
  font-size: 13px;
  margin-bottom: 12px;
}

.result-btn-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.result-error-box {
  font-size: 14px;
  color: var(--color-error);
  line-height: 1.5;
}

/* 空状态卡片 */
.empty-content-card {
  padding: 48px 24px;
  text-align: center;
}

.empty-state-content {
  max-width: 440px;
  margin: 0 auto;
}

.empty-state-svg {
  margin: 0 auto 16px;
  opacity: 0.5;
  color: var(--text-secondary);
}

.empty-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: 8px;
}

.empty-subtitle {
  font-size: 14px;
  color: var(--text-sub);
  line-height: 1.5;
  margin-bottom: 20px;
}

.empty-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 16px;
}

.publish-block-hint {
  font-size: 13px;
  color: var(--color-warning);
  line-height: 1.5;
  text-align: center;
}
</style>
