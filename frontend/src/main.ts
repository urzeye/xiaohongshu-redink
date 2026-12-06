import { createApp, defineComponent, h, ref } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import {
  getHealth,
  getAccessToken,
  setAccessToken,
  clearAccessToken,
  verifyAccessToken,
} from "./api";
import {
  createDiscreteApi,
  darkTheme,
  NInput,
  type GlobalThemeOverrides,
} from "naive-ui";
import { useTheme } from "./composables/useTheme";

// Styles
import "./assets/css/variables.css";
import "./assets/css/base.css";
import "./assets/css/components.css";
import "./assets/css/home.css";
import "./assets/css/history.css";

// 启动时同步初始化主题，确保鉴权弹窗与恢复界面贴合当前主题
const { isDark } = useTheme();

function buildBootstrapThemeOverrides(dark: boolean): GlobalThemeOverrides {
  return {
    common: {
      primaryColor: "#ff2442",
      primaryColorHover: "#ff4d63",
      primaryColorPressed: "#e61731",
      primaryColorSuppl: "#ff4d63",
      borderRadius: "8px",
      borderRadiusSmall: "6px",
      bodyColor: dark ? "#0a0a0b" : "#fafafb",
      cardColor: dark ? "#16161a" : "#ffffff",
      modalColor: dark ? "#16161a" : "#ffffff",
      popoverColor: dark ? "#1c1c21" : "#ffffff",
      inputColor: dark ? "#0d0d0e" : "#ffffff",
      borderColor: dark ? "#27272a" : "#e4e4e7",
      textColorBase: dark ? "#ffffff" : "#18181b",
      textColor1: dark ? "#ffffff" : "#18181b",
      textColor2: dark ? "#a1a1aa" : "#52525b",
      textColor3: "#71717a",
      placeholderColor: dark ? "#52525b" : "#a1a1aa",
    },
  };
}

function getDiscreteApi() {
  return createDiscreteApi(["message", "dialog"], {
    configProviderProps: {
      theme: isDark.value ? darkTheme : null,
      themeOverrides: buildBootstrapThemeOverrides(isDark.value),
    },
  });
}

function requestAccessToken(
  message: ReturnType<typeof getDiscreteApi>["message"],
  dialog: ReturnType<typeof getDiscreteApi>["dialog"]
): Promise<string | null> {
  return new Promise((resolve) => {
    const tokenValue = ref("");
    let settled = false;

    const finish = (value: string | null) => {
      if (settled) return;
      settled = true;
      resolve(value);
      modal.destroy();
    };

    const modal = dialog.create({
      title: "访问令牌认证",
      content: () =>
        h("div", { style: "display:flex;flex-direction:column;gap:12px;" }, [
          h(
            "div",
            { style: "font-size:14px;color:var(--text-sub);line-height:1.6;" },
            "后端已启用访问令牌保护，请输入 REDINK_AUTH_TOKEN 以继续使用 RedInk。"
          ),
          h(NInput, {
            type: "password",
            value: tokenValue.value,
            placeholder: "输入访问令牌 (REDINK_AUTH_TOKEN)",
            showPasswordOn: "mousedown",
            autofocus: true,
            onUpdateValue: (value: string) => {
              tokenValue.value = value;
            },
            onKeydown: (event: KeyboardEvent) => {
              if (event.key !== "Enter") return;
              event.preventDefault();
              const nextToken = tokenValue.value.trim();
              if (!nextToken) {
                message.warning("请输入访问令牌。");
                return;
              }
              finish(nextToken);
            },
          }),
        ]),
      positiveText: "验证并进入",
      negativeText: "取消",
      closable: false,
      closeOnEsc: false,
      maskClosable: false,
      onPositiveClick: () => {
        const nextToken = tokenValue.value.trim();
        if (!nextToken) {
          message.warning("请输入访问令牌。");
          return false;
        }
        finish(nextToken);
        return true;
      },
      onNegativeClick: () => {
        finish(null);
        return true;
      },
      onClose: () => {
        finish(null);
      },
    });
  });
}

async function ensureApiAccess(): Promise<{ ok: boolean; reason?: string }> {
  const health = await getHealth();
  if (!health.success || !health.auth_required) {
    return { ok: true };
  }

  const { message, dialog } = getDiscreteApi();
  let token = getAccessToken();

  for (let i = 0; i < 3; i++) {
    if (!token) {
      token = ((await requestAccessToken(message, dialog)) || "").trim();
    }

    if (!token) {
      return { ok: false, reason: "已取消访问令牌认证，需要有效令牌才能进入系统。" };
    }

    setAccessToken(token);
    const ok = await verifyAccessToken();
    if (ok) {
      return { ok: true };
    }

    clearAccessToken();
    token = "";
    message.error(`访问令牌无效（第 ${i + 1}/3 次），请核对后重试。`);
  }

  return {
    ok: false,
    reason: "连续 3 次访问令牌验证失败，请核对后端环境变量 REDINK_AUTH_TOKEN 配置后重试。",
  };
}

let activeRecoveryApp: ReturnType<typeof createApp> | null = null;

function mountAuthRecoveryScreen(reason: string) {
  if (activeRecoveryApp) {
    activeRecoveryApp.unmount();
    activeRecoveryApp = null;
  }

  const RecoveryScreen = defineComponent({
    name: "AuthRecoveryScreen",
    setup() {
      const checking = ref(false);
      const statusHint = ref("");

      const handleRetry = async () => {
        if (checking.value) return;
        checking.value = true;
        statusHint.value = "";
        try {
          await bootstrap();
        } finally {
          checking.value = false;
        }
      };

      const handleCheckBackend = async () => {
        if (checking.value) return;
        checking.value = true;
        statusHint.value = "正在检测后端服务连通性...";
        try {
          const health = await getHealth();
          if (health.success) {
            statusHint.value = health.auth_required
              ? "后端服务在线（已启用访问令牌认证），请点击「重新验证进入」。"
              : "后端服务在线且无需认证，正在进入系统...";
            if (!health.auth_required) {
              await bootstrap();
            }
          } else {
            statusHint.value = `无法连接后端服务（${health.message || "网络错误"}），请确认后端已启动（默认端口 12398）。`;
          }
        } finally {
          checking.value = false;
        }
      };

      return () =>
        h(
          "div",
          {
            style:
              "min-height:100vh;width:100%;display:flex;align-items:center;justify-content:center;padding:24px;background:var(--bg-body);color:var(--text-main);",
          },
          [
            h(
              "div",
              {
                role: "alert",
                style:
                  "width:100%;max-width:460px;background:var(--bg-card);border:1px solid var(--border-color);border-radius:var(--radius-lg);padding:32px;box-shadow:var(--shadow-md);display:flex;flex-direction:column;gap:18px;",
              },
              [
                h(
                  "div",
                  { style: "display:flex;align-items:center;gap:12px;" },
                  [
                    h("img", {
                      src: "/logo.png",
                      alt: "RedInk",
                      style: "width:32px;height:32px;object-fit:contain;",
                    }),
                    h(
                      "div",
                      { style: "display:flex;flex-direction:column;gap:2px;" },
                      [
                        h(
                          "h1",
                          {
                            style:
                              "font-size:20px;font-weight:700;margin:0;color:var(--text-main);line-height:1.3;",
                          },
                          "访问认证未通过"
                        ),
                        h(
                          "span",
                          {
                            style:
                              "font-size:12px;color:var(--text-secondary);",
                          },
                          "RedInk 本地创作工坊安全校验"
                        ),
                      ]
                    ),
                  ]
                ),
                h(
                  "p",
                  {
                    style:
                      "margin:0;font-size:14px;line-height:1.65;color:var(--text-sub);",
                  },
                  reason
                ),
                h(
                  "div",
                  {
                    style:
                      "padding:12px 14px;border-radius:var(--radius-sm);background:var(--bg-elevated);border:1px solid var(--border-color);font-size:13px;color:var(--text-sub);line-height:1.6;",
                  },
                  [
                    h("div", { style: "font-weight:600;color:var(--text-main);margin-bottom:4px;" }, "排查建议"),
                    h("div", "1. 核对本地 .env 或启动环境变量中的 REDINK_AUTH_TOKEN。"),
                    h("div", "2. 若本地运行，确认后端服务已在端口 12398 正常启动。"),
                  ]
                ),
                statusHint.value
                  ? h(
                      "div",
                      {
                        style:
                          "font-size:13px;padding:10px 12px;border-radius:var(--radius-sm);background:var(--color-info-bg);border:1px solid var(--color-info-border);color:var(--color-info);line-height:1.5;",
                      },
                      statusHint.value
                    )
                  : null,
                h(
                  "div",
                  {
                    style:
                      "display:flex;gap:12px;flex-wrap:wrap;margin-top:4px;",
                  },
                  [
                    h(
                      "button",
                      {
                        type: "button",
                        class: "btn btn-primary",
                        disabled: checking.value,
                        style: "flex:1;padding:10px 18px;font-size:14px;",
                        onClick: handleRetry,
                      },
                      checking.value ? "处理中..." : "重新验证进入"
                    ),
                    h(
                      "button",
                      {
                        type: "button",
                        class: "btn btn-secondary",
                        disabled: checking.value,
                        style: "flex:1;padding:10px 18px;font-size:14px;",
                        onClick: handleCheckBackend,
                      },
                      "检查后端连接"
                    ),
                  ]
                ),
              ]
            ),
          ]
        );
    },
  });

  activeRecoveryApp = createApp(RecoveryScreen);
  activeRecoveryApp.mount("#app");
}

async function bootstrap() {
  const access = await ensureApiAccess();
  if (!access.ok) {
    mountAuthRecoveryScreen(
      access.reason || "访问认证失败，无法进入系统，请检查访问令牌后重试。"
    );
    return;
  }

  if (activeRecoveryApp) {
    activeRecoveryApp.unmount();
    activeRecoveryApp = null;
  }

  const app = createApp(App);
  app.use(createPinia());
  app.use(router);
  app.mount("#app");
}

bootstrap();
