<template>
  <!-- 图片网格轮播背景（纯 CSS 合成动画，零 JS 帧开销） -->
  <div
    class="showcase-background"
    :class="{ 'is-ready': isReady }"
    aria-hidden="true"
  >
    <div
      v-if="originalImages.length > 0"
      class="showcase-track"
      :style="{ '--scroll-duration': `${scrollDurationSec}s` }"
    >
      <div class="showcase-grid">
        <div
          v-for="(image, index) in originalImages"
          :key="`a-${index}`"
          class="showcase-item"
        >
          <img
            :src="`/assets/showcase/${image}`"
            alt=""
            loading="eager"
            decoding="async"
          />
        </div>
      </div>
      <div class="showcase-grid" aria-hidden="true">
        <div
          v-for="(image, index) in originalImages"
          :key="`b-${index}`"
          class="showcase-item"
        >
          <img
            :src="`/assets/showcase/${image}`"
            alt=""
            loading="lazy"
            decoding="async"
          />
        </div>
      </div>
    </div>
    <div class="showcase-overlay"></div>
  </div>
</template>

<script lang="ts">
import { defineComponent } from "vue";
export default defineComponent({ name: "ShowcaseBackground" });
</script>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";

const originalImages = ref<string[]>([]);
const isReady = ref(false);

const scrollDurationSec = computed(() => {
  const rows = Math.max(1, Math.ceil(originalImages.value.length / 11));
  return Math.max(36, rows * 9);
});

function preloadImages(images: string[]): Promise<void[]> {
  const promises = images.map((image) => {
    return new Promise<void>((resolve) => {
      const img = new Image();
      img.onload = () => resolve();
      img.onerror = () => resolve();
      img.src = `/assets/showcase/${image}`;
    });
  });
  return Promise.all(promises);
}

async function loadShowcaseImages() {
  try {
    const response = await fetch("/assets/showcase_manifest.json");
    const data = await response.json();
    const covers: string[] = Array.isArray(data.covers) ? data.covers : [];

    const preloadCount = Math.min(covers.length, 22);
    await preloadImages(covers.slice(0, preloadCount));

    originalImages.value = covers;

    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        isReady.value = true;
      });
    });
  } catch (e) {
    console.error("加载展示图片失败:", e);
    isReady.value = true;
  }
}

onMounted(() => {
  loadShowcaseImages();
});
</script>

<style scoped>
/* 背景容器 */
.showcase-background {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100vh;
  z-index: -1;
  overflow: hidden;
  opacity: 0;
  transition: opacity 0.6s ease-out;
  pointer-events: none;
}

.showcase-background.is-ready {
  opacity: 1;
}

/* 纯 CSS 无缝循环滚动轨道 */
.showcase-track {
  display: flex;
  flex-direction: column;
  animation: showcaseScroll var(--scroll-duration, 60s) linear infinite;
}

@keyframes showcaseScroll {
  from {
    transform: translate3d(0, 0, 0);
  }
  to {
    transform: translate3d(0, -50%, 0);
  }
}

/* 图片网格 */
.showcase-grid {
  display: grid;
  grid-template-columns: repeat(11, 1fr);
  gap: 16px;
  padding: 8px 20px;
  width: 100%;
}

/* 单个展示项 */
.showcase-item {
  width: 100%;
  aspect-ratio: 3 / 4;
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.showcase-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

/* 毛玻璃遮罩层 */
.showcase-overlay {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    to bottom,
    var(--color-bg-base-alpha-70, rgba(10, 10, 11, 0.85)) 0%,
    var(--color-bg-base-alpha-65, rgba(10, 10, 11, 0.75)) 30%,
    var(--color-bg-base-alpha-60, rgba(10, 10, 11, 0.65)) 100%
  );
  backdrop-filter: blur(2px);
}

@media (prefers-reduced-motion: reduce) {
  .showcase-track {
    animation: none !important;
    transform: none !important;
  }
}

/* 响应式布局 */
@media (max-width: 768px) {
  .showcase-grid {
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    padding: 6px 12px;
  }
}
</style>
