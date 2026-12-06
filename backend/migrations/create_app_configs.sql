-- RedInk 应用配置存储表（当 CONFIG_STORAGE_MODE=supabase 时使用）
CREATE TABLE IF NOT EXISTS app_configs (
    config_key TEXT PRIMARY KEY,
    config_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_app_configs_updated_at ON app_configs (updated_at DESC);
