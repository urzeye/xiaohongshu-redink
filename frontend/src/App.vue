<template>
  <div
    id="app"
    :class="{ 'sidebar-collapsed': sidebarCollapsed }"
  >
    <n-config-provider
      :theme="isDark ? darkTheme : null"
      :theme-overrides="themeOverrides"
    >
      <n-dialog-provider>
        <n-message-provider>
          <!-- 移动端顶部顶栏 -->
          <header class="mobile-header">
            <RouterLink
              to="/"
              class="mobile-brand"
              @click="sidebarMobileOpen = false"
            >
              <img
                src="/logo.png"
                alt="RedInk"
                class="mobile-brand-logo"
              />
              <span>RedInk 红墨</span>
            </RouterLink>
            <button
              type="button"
              class="mobile-menu-btn"
              @click="sidebarMobileOpen = !sidebarMobileOpen"
              :aria-label="sidebarMobileOpen ? '关闭菜单' : '打开菜单'"
            >
              <svg
                v-if="!sidebarMobileOpen"
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <line x1="3" y1="12" x2="21" y2="12"></line>
                <line x1="3" y1="6" x2="21" y2="6"></line>
                <line x1="3" y1="18" x2="21" y2="18"></line>
              </svg>
              <svg
                v-else
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <line x1="18" y1="6" x2="6" y2="18"></line>
                <line x1="6" y1="6" x2="18" y2="18"></line>
              </svg>
            </button>
          </header>

          <!-- 移动端侧边栏遮罩 -->
          <div
            v-if="sidebarMobileOpen"
            class="mobile-backdrop"
            @click="sidebarMobileOpen = false"
          ></div>

          <!-- 侧边栏 Sidebar -->
          <aside
            class="layout-sidebar"
            :class="{
              collapsed: sidebarCollapsed,
              'mobile-open': sidebarMobileOpen,
            }"
          >
            <div class="logo-area">
              <RouterLink to="/" class="logo-link" title="RedInk 红墨首页">
                <img
                  src="/logo-banner.png"
                  alt="RedInk"
                  class="logo-icon"
                />
              </RouterLink>
            </div>

            <nav class="nav-menu" aria-label="主导航">
              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/"
                    class="nav-item"
                    active-class="active"
                    exact
                    :title="sidebarCollapsed ? '首页' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path>
                      <polyline points="9 22 9 12 15 12 15 22"></polyline>
                    </svg>
                    <span class="nav-text">首页</span>
                  </RouterLink>
                </template>
                首页
              </n-tooltip>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <a
                    href="/redbook"
                    class="nav-item"
                    :class="{ active: route.path.startsWith('/redbook') }"
                    :title="sidebarCollapsed ? '小红书图文' : undefined"
                    @click="navigateRedbook"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <rect
                        x="3"
                        y="3"
                        width="18"
                        height="18"
                        rx="2"
                        ry="2"
                      ></rect>
                      <circle cx="8.5" cy="8.5" r="1.5"></circle>
                      <polyline points="21 15 16 10 5 21"></polyline>
                    </svg>
                    <span class="nav-text">小红书图文</span>
                    <span
                      v-if="hasActiveGeneration"
                      class="nav-live-pulse-badge"
                      title="图文正在并发渲染中"
                    ></span>
                  </a>
                </template>
                小红书图文
              </n-tooltip>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/templates"
                    class="nav-item"
                    active-class="active"
                    :title="sidebarCollapsed ? '模板市集' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M20 7h-9"></path>
                      <path d="M14 17H5"></path>
                      <circle cx="17" cy="17" r="3"></circle>
                      <circle cx="7" cy="7" r="3"></circle>
                    </svg>
                    <span class="nav-text">模板市集</span>
                  </RouterLink>
                </template>
                模板市集
              </n-tooltip>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/concept"
                    class="nav-item"
                    active-class="active"
                    :title="sidebarCollapsed ? '概念可视化' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <circle cx="12" cy="12" r="3"></circle>
                      <circle cx="4" cy="6" r="2"></circle>
                      <circle cx="20" cy="6" r="2"></circle>
                      <line x1="6" y1="6" x2="9.5" y2="10"></line>
                      <line x1="18" y1="6" x2="14.5" y2="10"></line>
                    </svg>
                    <span class="nav-text">概念可视化</span>
                  </RouterLink>
                </template>
                概念可视化
              </n-tooltip>

              <div class="nav-divider"></div>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/history"
                    class="nav-item"
                    active-class="active"
                    :title="sidebarCollapsed ? '历史记录' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path
                        d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"
                      ></path>
                      <polyline points="14 2 14 8 20 8"></polyline>
                      <line x1="16" y1="13" x2="8" y2="13"></line>
                      <line x1="16" y1="17" x2="8" y2="17"></line>
                    </svg>
                    <span class="nav-text">历史记录</span>
                  </RouterLink>
                </template>
                历史记录
              </n-tooltip>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/knowledge"
                    class="nav-item"
                    active-class="active"
                    :title="sidebarCollapsed ? '知识库' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
                      <path
                        d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"
                      ></path>
                    </svg>
                    <span class="nav-text">知识库</span>
                  </RouterLink>
                </template>
                知识库
              </n-tooltip>

              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <RouterLink
                    to="/settings"
                    class="nav-item"
                    active-class="active"
                    :title="sidebarCollapsed ? '系统设置' : undefined"
                  >
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    >
                      <circle cx="12" cy="12" r="3"></circle>
                      <path
                        d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"
                      ></path>
                    </svg>
                    <span class="nav-text">系统设置</span>
                    <span
                      v-if="systemHealth.level === 'warning'"
                      class="nav-config-dot"
                      title="尚未配置模型 API Key"
                    ></span>
                  </RouterLink>
                </template>
                系统设置
              </n-tooltip>
            </nav>

            <!-- 主题切换 -->
            <div
              class="theme-switcher-container"
              :class="{ 'is-collapsed': sidebarCollapsed }"
            >
              <template v-if="!sidebarCollapsed">
                <button
                  type="button"
                  class="theme-btn"
                  :class="{ active: theme === 'system' }"
                  @click="setTheme('system')"
                  title="跟随系统设置"
                  aria-label="跟随系统主题"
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
                    <rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect>
                    <line x1="8" y1="21" x2="16" y2="21"></line>
                    <line x1="12" y1="17" x2="12" y2="21"></line>
                  </svg>
                </button>
                <button
                  type="button"
                  class="theme-btn"
                  :class="{ active: theme === 'light' }"
                  @click="setTheme('light')"
                  title="浅色模式"
                  aria-label="切换到浅色模式"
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
                    <circle cx="12" cy="12" r="5"></circle>
                    <line x1="12" y1="1" x2="12" y2="3"></line>
                    <line x1="12" y1="21" x2="12" y2="23"></line>
                    <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line>
                    <line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line>
                    <line x1="1" y1="12" x2="3" y2="12"></line>
                    <line x1="21" y1="12" x2="23" y2="12"></line>
                    <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line>
                    <line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>
                  </svg>
                </button>
                <button
                  type="button"
                  class="theme-btn"
                  :class="{ active: theme === 'dark' }"
                  @click="setTheme('dark')"
                  title="深色模式"
                  aria-label="切换到深色模式"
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
                    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
                  </svg>
                </button>
              </template>
              <template v-else>
                <n-tooltip placement="right">
                  <template #trigger>
                    <button
                      type="button"
                      class="theme-btn active current-theme"
                      @click="toggleTheme"
                      :title="
                        theme === 'dark'
                          ? '深色模式（点击切换）'
                          : theme === 'light'
                            ? '浅色模式（点击切换）'
                            : '跟随系统（点击切换）'
                      "
                      aria-label="切换主题模式"
                    >
                      <svg
                        v-if="theme === 'dark'"
                        width="18"
                        height="18"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      >
                        <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
                      </svg>
                      <svg
                        v-else-if="theme === 'light'"
                        width="18"
                        height="18"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      >
                        <circle cx="12" cy="12" r="5"></circle>
                        <line x1="12" y1="1" x2="12" y2="3"></line>
                        <line x1="12" y1="21" x2="12" y2="23"></line>
                        <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line>
                        <line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line>
                        <line x1="1" y1="12" x2="3" y2="12"></line>
                        <line x1="21" y1="12" x2="23" y2="12"></line>
                        <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line>
                        <line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>
                      </svg>
                      <svg
                        v-else
                        width="18"
                        height="18"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      >
                        <rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect>
                        <line x1="8" y1="21" x2="16" y2="21"></line>
                        <line x1="12" y1="17" x2="12" y2="21"></line>
                      </svg>
                    </button>
                  </template>
                  {{ theme === 'dark' ? '深色模式' : theme === 'light' ? '浅色模式' : '跟随系统' }}
                </n-tooltip>
              </template>
            </div>

            <!-- 折叠按钮 -->
            <button
              type="button"
              class="collapse-btn"
              @click="toggleSidebar"
              :title="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
              :aria-label="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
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
                <polyline
                  v-if="sidebarCollapsed"
                  points="9 18 15 12 9 6"
                ></polyline>
                <polyline
                  v-else
                  points="15 18 9 12 15 6"
                ></polyline>
              </svg>
            </button>

            <!-- 侧边栏底部：RedInk 版本徽章 + 后端/配置健康状态 -->
            <div class="sidebar-footer">
              <n-tooltip placement="right" :disabled="!sidebarCollapsed">
                <template #trigger>
                  <button
                    type="button"
                    class="system-status-card"
                    :class="[
                      `status-${systemHealth.level}`,
                      { 'is-collapsed': sidebarCollapsed },
                    ]"
                    :title="systemHealth.tooltip"
                    @click="handleStatusCardClick"
                  >
                    <span class="status-dot-wrap" aria-hidden="true">
                      <span class="status-dot" :class="`dot-${systemHealth.level}`"></span>
                    </span>
                    <div v-if="!sidebarCollapsed" class="status-info">
                      <div class="status-top-row">
                        <span class="status-brand">RedInk</span>
                        <span class="status-version tabular-nums">v{{ appVersion }}</span>
                      </div>
                      <div class="status-detail">
                        {{ systemHealth.label }}
                      </div>
                    </div>
                    <svg
                      v-if="!sidebarCollapsed && systemHealth.actionable"
                      class="status-chevron"
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      aria-hidden="true"
                    >
                      <polyline points="9 18 15 12 9 6"></polyline>
                    </svg>
                  </button>
                </template>
                {{ systemHealth.tooltip }}
              </n-tooltip>
            </div>
          </aside>

          <!-- 主内容区 -->
          <main class="layout-main">
            <!-- 全局并发渲染任务悬浮提示条 -->
            <transition name="task-pill-slide">
              <button
                v-if="hasActiveGeneration && !isAtResultPage"
                type="button"
                class="global-active-task-bar"
                @click="goToGeneratingResult"
                aria-label="图文并发渲染中，点击查看实时进度"
              >
                <span class="active-task-badge">
                  <span class="active-task-pulse-dot"></span>
                  <span class="active-task-tag">渲染中</span>
                </span>
                <span class="active-task-text">
                  图文后台并发生成中 · 已完成 <strong>{{ generatorStore.progress.current }} / {{ generatorStore.progress.total }}</strong> 页
                </span>
                <span class="active-task-action">
                  <span>进入面板</span>
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.5"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </span>
              </button>
            </transition>

            <RouterView v-slot="{ Component, route: currentRoute }">
              <transition name="page-fade" mode="out-in">
                <component :is="Component" :key="currentRoute.path" />
              </transition>

              <!-- 全局页脚版权信息（首页与小红书创作首页除外） -->
              <footer
                v-if="!['/', '/redbook'].includes(currentRoute.path)"
                class="global-footer"
              >
                <div class="footer-content">
                  <div class="footer-tip">RedInk (红墨) · 让传播不再需要门槛，让创作从未如此简单</div>
                  <div class="footer-text">© 2026 RedInk (xiaohongshu-redink)</div>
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
              </footer>
            </RouterView>
          </main>

          <!-- 未发布结果重置确认弹窗 -->
          <n-modal
            v-model:show="resetConfirmVisible"
            preset="dialog"
            type="warning"
            title="开启新的图文创作？"
            content="当前工作台仍有尚未发布的生成结果。开启新创作将清空当前工作区，但已生成的图片与文案已保存在历史记录中。"
            positive-text="清空并开启新创作"
            negative-text="留在当前页面"
            @positive-click="confirmResetAndNewCreation"
          />
        </n-message-provider>
      </n-dialog-provider>
    </n-config-provider>
  </div>
</template>

<script setup lang="ts">
import { RouterView, RouterLink, useRoute, useRouter } from "vue-router";
import { ref, computed, watch, onMounted, onUnmounted } from "vue";
import {
  NConfigProvider,
  NDialogProvider,
  NMessageProvider,
  NModal,
  NTooltip,
  darkTheme,
  type GlobalThemeOverrides,
} from "naive-ui";
import { setupAutoSave, useGeneratorStore } from "./stores/generator";
import { useTheme } from "./composables/useTheme";
import { getConfig, getHealth, type Config } from "./api";
import pkg from "../package.json";

const router = useRouter();
const route = useRoute();
const generatorStore = useGeneratorStore();
const appVersion = ref(pkg.version || "0.6.0");

const hasActiveGeneration = computed(() => {
  return (
    (generatorStore.progress?.status === "generating" ||
      generatorStore.stage === "generating") &&
    Boolean(generatorStore.imageJobId)
  );
});

const isAtResultPage = computed(() => {
  return (
    route.path.startsWith("/redbook/result") ||
    route.path.startsWith("/redbook/generate")
  );
});

function goToGeneratingResult() {
  router.push("/redbook/result");
}

const resetConfirmVisible = ref(false);

function confirmResetAndNewCreation() {
  resetConfirmVisible.value = false;
  generatorStore.reset();
  router.push("/redbook");
}

function navigateRedbook(e: Event) {
  e.preventDefault();

  // 1. 最高优先级：如果当前有正在生成中的任务，绝不重置，直接回到结果页查看实时进度
  if (
    generatorStore.stage === "generating" ||
    (generatorStore.progress?.status === "generating" &&
      Boolean(generatorStore.imageJobId))
  ) {
    router.push("/redbook/result");
    return;
  }

  const isInResultOrPublish =
    route.path === "/redbook/result" ||
    route.path.startsWith("/redbook/result/") ||
    route.path === "/redbook/publish";

  // 2. 如果已发布完成，用户点击菜单“小红书图文”表示开启新一轮创作
  if (generatorStore.isPublished && isInResultOrPublish) {
    generatorStore.reset();
    router.push("/redbook");
    return;
  }

  // 3. 如果已在结果页/发布页且存在未发布的生成结果，弹出确认框而非静默清空
  if (isInResultOrPublish) {
    if (generatorStore.images.length > 0 && !generatorStore.isPublished) {
      resetConfirmVisible.value = true;
      return;
    }
    generatorStore.reset();
    router.push("/redbook");
    return;
  }

  // 4. 如果大纲编辑中，从其他模块返回时恢复大纲页面
  if (
    generatorStore.stage === "outline" &&
    generatorStore.outline.pages.length > 0 &&
    !route.path.startsWith("/redbook")
  ) {
    router.push("/redbook/outline");
    return;
  }

  // 5. 如果已有未发布的生成结果且从其他模块（如历史/知识库/设置）切回，查看当前结果
  if (
    generatorStore.stage === "result" &&
    generatorStore.images.length > 0 &&
    !generatorStore.isPublished &&
    !route.path.startsWith("/redbook")
  ) {
    router.push("/redbook/result");
    return;
  }

  // 默认进入小红书图文模式灵感选题页
  router.push("/redbook");
}

const { isDark, theme, setTheme } = useTheme();

// 根据深浅主题动态生成 Naive UI 覆盖令牌，精准对齐 Quiet Canvas 明度阶梯
const themeOverrides = computed<GlobalThemeOverrides>(() => {
  const dark = isDark.value;
  return {
    common: {
      primaryColor: "#ff2442",
      primaryColorHover: "#ff4d63",
      primaryColorPressed: "#e61731",
      primaryColorSuppl: "#ff4d63",
      successColor: dark ? "#10b981" : "#059669",
      warningColor: dark ? "#f59e0b" : "#d97706",
      errorColor: dark ? "#ef4444" : "#dc2626",
      infoColor: dark ? "#3b82f6" : "#2563eb",
      borderRadius: "8px",
      borderRadiusSmall: "6px",
      fontFamily:
        'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "WenQuanYi Micro Hei", sans-serif',
      bodyColor: dark ? "#0a0a0b" : "#fafafb",
      cardColor: dark ? "#16161a" : "#ffffff",
      modalColor: dark ? "#16161a" : "#ffffff",
      popoverColor: dark ? "#1c1c21" : "#ffffff",
      tableColor: dark ? "#16161a" : "#ffffff",
      inputColor: dark ? "#0d0d0e" : "#ffffff",
      inputColorDisabled: dark ? "#16161a" : "#f4f4f5",
      actionColor: dark ? "#1c1c21" : "#f4f4f5",
      hoverColor: dark ? "rgba(255, 255, 255, 0.06)" : "rgba(0, 0, 0, 0.04)",
      borderColor: dark ? "#27272a" : "#e4e4e7",
      dividerColor: dark ? "#27272a" : "#e4e4e7",
      textColorBase: dark ? "#ffffff" : "#18181b",
      textColor1: dark ? "#ffffff" : "#18181b",
      textColor2: dark ? "#a1a1aa" : "#52525b",
      textColor3: "#71717a",
      placeholderColor: dark ? "#52525b" : "#a1a1aa",
    },
    Card: {
      color: dark ? "#16161a" : "#ffffff",
      borderColor: dark ? "#27272a" : "#e4e4e7",
      borderRadius: "16px",
    },
    Modal: {
      color: dark ? "#16161a" : "#ffffff",
      borderRadius: "16px",
    },
    Dialog: {
      color: dark ? "#16161a" : "#ffffff",
      borderRadius: "16px",
    },
    Popover: {
      color: dark ? "#1c1c21" : "#ffffff",
      borderRadius: "12px",
    },
    Tooltip: {
      color: dark ? "#1c1c21" : "#18181b",
      textColor: "#ffffff",
    },
    Input: {
      color: dark ? "#0d0d0e" : "#ffffff",
      colorFocus: dark ? "#16161a" : "#ffffff",
      border: `1px solid ${dark ? "#27272a" : "#e4e4e7"}`,
      borderHover: `1px solid ${dark ? "#3f3f46" : "#d4d4d8"}`,
      borderFocus: "1px solid #ff2442",
      boxShadowFocus: "0 0 0 3px rgba(255, 36, 66, 0.08)",
    },
    Select: {
      peers: {
        InternalSelection: {
          color: dark ? "#0d0d0e" : "#ffffff",
          colorActive: dark ? "#16161a" : "#ffffff",
          border: `1px solid ${dark ? "#27272a" : "#e4e4e7"}`,
          borderHover: `1px solid ${dark ? "#3f3f46" : "#d4d4d8"}`,
          borderFocus: "1px solid #ff2442",
          borderActive: "1px solid #ff2442",
        },
        InternalSelectMenu: {
          color: dark ? "#1c1c21" : "#ffffff",
          optionColorPending: dark
            ? "rgba(255, 255, 255, 0.06)"
            : "rgba(0, 0, 0, 0.04)",
          optionColorActive: "rgba(255, 36, 66, 0.12)",
        },
      },
    },
  };
});

const toggleTheme = () => {
  if (theme.value === "system") {
    setTheme("light");
  } else if (theme.value === "light") {
    setTheme("dark");
  } else {
    setTheme("system");
  }
};

// 后端与模型配置健康状态
const backendOnline = ref<boolean | null>(null);
const textKeyReady = ref(true);
const imageKeyReady = ref(true);

function hasValidProviderKey(
  section?: { active_provider: string; providers: Record<string, any> }
): boolean {
  if (!section || !section.providers) return false;
  const active = section.active_provider
    ? section.providers[section.active_provider]
    : null;
  const checkProvider = (p: any) => {
    if (!p || typeof p !== "object") return false;
    if (p._has_api_key === true) return true;
    const rawKey = String(p.api_key || p.api_key_masked || "").trim();
    return rawKey.length > 0 && rawKey !== "****";
  };
  if (active && checkProvider(active)) return true;
  return Object.values(section.providers).some(checkProvider);
}

async function refreshSystemHealth() {
  const health = await getHealth();
  backendOnline.value = Boolean(health.success);
  if (!health.success) return;

  const backendVersion = (health as { version?: unknown }).version;
  if (typeof backendVersion === "string" && backendVersion.trim()) {
    appVersion.value = backendVersion.trim().replace(/^v/i, "");
  }

  const res = await getConfig();
  if (res.success && res.config) {
    const cfg: Config = res.config;
    textKeyReady.value = hasValidProviderKey(cfg.text_generation);
    imageKeyReady.value = hasValidProviderKey(cfg.image_generation);
  }
}

const systemHealth = computed(() => {
  const versionLabel = `v${appVersion.value}`;
  if (backendOnline.value === null) {
    return {
      level: "checking",
      label: "检测服务状态...",
      tooltip: `RedInk ${versionLabel} · 正在连接本地后端`,
      actionable: false,
    };
  }
  if (!backendOnline.value) {
    return {
      level: "error",
      label: "后端未连接 · 点击重测",
      tooltip: `RedInk ${versionLabel} · 本地后端服务未连接，点击重新检测`,
      actionable: true,
    };
  }
  if (!textKeyReady.value || !imageKeyReady.value) {
    const missing = !textKeyReady.value && !imageKeyReady.value
      ? "文本与图像模型"
      : !textKeyReady.value
        ? "文本模型"
        : "图像模型";
    return {
      level: "warning",
      label: "去配置模型 API Key",
      tooltip: `RedInk ${versionLabel} · 尚未配置${missing} API Key，点击前往系统设置`,
      actionable: true,
    };
  }
  return {
    level: "ok",
    label: "本地服务就绪",
    tooltip: `RedInk ${versionLabel} · 后端与模型配置已就绪`,
    actionable: false,
  };
});

function handleStatusCardClick() {
  if (systemHealth.value.level === "error") {
    refreshSystemHealth();
    return;
  }
  if (systemHealth.value.level === "warning") {
    router.push("/settings");
  }
}

const handleConfigUpdated = () => {
  refreshSystemHealth();
};

// 侧边栏折叠与移动端抽屉状态
const sidebarCollapsed = ref(false);
const sidebarMobileOpen = ref(false);

// 路由变化时自动关闭移动端侧边栏抽屉
watch(
  () => route.path,
  () => {
    sidebarMobileOpen.value = false;
  }
);

// 切换侧边栏折叠状态
const toggleSidebar = () => {
  sidebarCollapsed.value = !sidebarCollapsed.value;
  localStorage.setItem("sidebarCollapsed", String(sidebarCollapsed.value));
};

onMounted(() => {
  setupAutoSave();
  const saved = localStorage.getItem("sidebarCollapsed");
  if (saved === "true") {
    sidebarCollapsed.value = true;
  }
  refreshSystemHealth();
  window.addEventListener("redink:config-updated", handleConfigUpdated);
});

onUnmounted(() => {
  window.removeEventListener("redink:config-updated", handleConfigUpdated);
});
</script>

<style scoped>
.logo-link {
  display: block;
  text-decoration: none;
}

.theme-switcher-container {
  margin-top: auto;
  margin-bottom: 16px;
  display: flex;
  gap: 8px;
  padding: 4px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  border-radius: 99px;
  justify-content: space-between;
  align-items: center;
}

.theme-switcher-container.is-collapsed {
  background: transparent;
  border-color: transparent;
  padding: 0;
  justify-content: center;
}

.theme-btn {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 32px;
  padding: 6px 0;
  border: none;
  background: transparent;
  color: var(--text-sub);
  border-radius: 99px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.theme-btn:hover {
  color: var(--text-main);
  background: var(--bg-hover);
}

.theme-btn.active {
  background: var(--bg-card);
  color: var(--primary);
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.08);
}

.theme-switcher-container.is-collapsed .theme-btn.active {
  width: 40px;
  height: 40px;
  padding: 0;
  border: 1px solid var(--border-color);
  background: var(--bg-elevated);
}

/* 覆盖全局样式解决部分布局问题 */
.layout-sidebar {
  padding-bottom: 20px;
}

.sidebar-footer {
  margin-top: 0;
  padding-top: 14px;
}

/* 侧边栏底部：RedInk 版本徽章与健康状态卡片 */
.system-status-card {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg-elevated);
  border: 1px solid var(--border-color);
  color: var(--text-main);
  text-align: left;
  cursor: default;
  transition: border-color var(--transition-fast), background-color var(--transition-fast);
}

.system-status-card.status-warning,
.system-status-card.status-error {
  cursor: pointer;
}

.system-status-card.status-warning {
  border-color: var(--color-warning-border);
  background: var(--color-warning-bg);
}

.system-status-card.status-warning:hover {
  border-color: var(--color-warning);
}

.system-status-card.status-error {
  border-color: var(--color-error-border);
  background: var(--color-error-bg);
}

.system-status-card.status-error:hover {
  border-color: var(--color-error);
}

.system-status-card.is-collapsed {
  justify-content: center;
  padding: 10px;
  width: 44px;
  height: 44px;
  margin: 0 auto;
}

.status-dot-wrap {
  width: 18px;
  height: 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.dot-ok {
  background: var(--color-success);
  box-shadow: 0 0 0 3px var(--color-success-bg);
}

.dot-warning {
  background: var(--color-warning);
  box-shadow: 0 0 0 3px var(--color-warning-bg);
}

.dot-error {
  background: var(--color-error);
  box-shadow: 0 0 0 3px var(--color-error-bg);
}

.dot-checking {
  background: var(--text-secondary);
}

.status-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.status-top-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-brand {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-main);
  letter-spacing: -0.01em;
}

.status-version {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: var(--radius-xs);
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  color: var(--text-sub);
  font-family: var(--font-mono);
}

.status-detail {
  font-size: 12px;
  color: var(--text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.system-status-card.status-warning .status-detail {
  color: var(--color-warning);
  font-weight: 500;
}

.system-status-card.status-error .status-detail {
  color: var(--color-error);
  font-weight: 500;
}

.status-chevron {
  color: var(--text-sub);
  flex-shrink: 0;
}

/* 设置导航项未配置提醒点 */
.nav-config-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-warning);
  margin-left: auto;
  flex-shrink: 0;
}

/* 侧边栏任务呼吸红点 */
.nav-live-pulse-badge {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--primary);
  margin-left: auto;
  box-shadow: 0 0 8px rgba(255, 36, 66, 0.8);
  animation: liveBadgePulse 1.6s infinite ease-in-out;
  flex-shrink: 0;
}

@keyframes liveBadgePulse {
  0%, 100% {
    transform: scale(0.9);
    opacity: 0.75;
    box-shadow: 0 0 6px rgba(255, 36, 66, 0.6);
  }
  50% {
    transform: scale(1.3);
    opacity: 1;
    box-shadow: 0 0 12px rgba(255, 36, 66, 0.95);
  }
}

/* 全局并发渲染任务通知悬浮胶囊 */
.global-active-task-bar {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 18px;
  margin-bottom: 20px;
  background: var(--bg-card);
  border: 1px solid rgba(255, 36, 66, 0.35);
  border-radius: var(--radius-pill);
  box-shadow: 0 4px 20px rgba(255, 36, 66, 0.12), var(--shadow-sm);
  cursor: pointer;
  transition: all var(--transition-fast);
  user-select: none;
  text-align: left;
  animation: taskPillEntrance 0.35s var(--ease-out);
}

.global-active-task-bar:hover {
  border-color: var(--primary);
  background: var(--bg-elevated);
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(255, 36, 66, 0.22), var(--shadow-md);
}

.global-active-task-bar:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.active-task-badge {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  background: var(--primary-light);
  border-radius: 99px;
  border: 1px solid rgba(255, 36, 66, 0.25);
}

.active-task-pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--primary);
  animation: liveBadgePulse 1.4s infinite ease-in-out;
}

.active-task-tag {
  font-size: 11px;
  font-weight: 700;
  color: var(--primary-text);
  line-height: 1;
  letter-spacing: 0.02em;
}

.active-task-text {
  font-size: 13px;
  color: var(--text-main);
  flex: 1;
  line-height: 1.4;
}

.active-task-text strong {
  font-variant-numeric: tabular-nums;
  color: var(--primary-text);
  font-weight: 700;
}

.active-task-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: var(--primary-text);
  transition: transform var(--transition-fast);
}

.global-active-task-bar:hover .active-task-action svg {
  transform: translateX(3px);
}

/* 动效过渡 */
.task-pill-slide-enter-active,
.task-pill-slide-leave-active {
  transition: all 0.28s var(--ease-out);
}

.task-pill-slide-enter-from,
.task-pill-slide-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

@keyframes taskPillEntrance {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
