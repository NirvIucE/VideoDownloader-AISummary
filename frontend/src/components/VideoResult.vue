<script setup>
/**
 * VideoResult — 展示视频信息和下载进度
 * 
 * 不直接调 API，通过 emit 通知父组件(App.vue)执行操作
 */
import { ref } from 'vue'

const props = defineProps({
  data: Object,         // 视频解析结果
  loading: Boolean,
  progress: Number,     // 下载进度 0-100
  progressFile: String, // 当前正在下载的文件名
})

const emit = defineEmits(['download', 'summarize'])

const selectedFormat = ref('bestvideo+bestaudio/best')

function handleDownload() {
  emit('download', selectedFormat.value)
}

// 格式化文件大小
function formatSize(bytes) {
  if (!bytes || bytes === 0) return ''
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + 'KB'
  return (bytes / 1024 / 1024).toFixed(1) + 'MB'
}

// 格式化时长
function formatDuration(seconds) {
  if (!seconds) return ''
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return m > 0 ? `${m}分${s}秒` : `${s}秒`
}
</script>

<template>
  <div class="mt-6 p-6 rounded-2xl bg-white/80 backdrop-blur border border-[#D1C4E9] shadow-lg">
    <!-- 视频基本信息 -->
    <div class="flex gap-4">
      <!-- 封面（通过后端代理绕过 ORB 限制；无封面时显示占位图标） -->
      <div v-if="data.cover_url" class="w-40 h-24 rounded-lg overflow-hidden bg-[#E8E0F0] shrink-0">
        <img
          :src="'/api/video/proxy-image?url=' + encodeURIComponent(data.cover_url)"
          :alt="data.title"
          class="w-full h-full object-cover"
          @error="$event.target.parentElement.innerHTML='<div class=\'w-full h-full flex items-center justify-center text-3xl text-[#B8A9D6]\'>🎬</div>'"
        />
      </div>
      <div v-else class="w-40 h-24 rounded-lg bg-[#E8E0F0] flex items-center justify-center text-3xl shrink-0">
        🎬
      </div>
      <!-- 标题 + 元信息 -->
      <div class="min-w-0">
        <h2 class="text-lg font-semibold text-[#1E1E2E] truncate">{{ data.title }}</h2>
        <div class="mt-2 flex flex-wrap gap-3 text-sm text-[#666680]">
          <span class="px-2 py-0.5 rounded bg-[#E8E0F0] text-[#7B75C0]">
            {{ data.platform }}
          </span>
          <span v-if="data.duration">时长 {{ formatDuration(data.duration) }}</span>
        </div>
      </div>
    </div>

    <!-- 格式选择 -->
    <div class="mt-4">
      <label class="text-sm text-[#554a94] mb-2 block">选择清晰度</label>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="fmt in data.formats"
          :key="fmt.format_id"
          @click="selectedFormat = fmt.format_id"
          :class="[
            'px-3 py-1.5 rounded-lg text-sm transition-all',
            selectedFormat === fmt.format_id
              ? 'bg-gradient-to-r from-[#5552ba] to-[#6489d4] text-white'
              : 'bg-[#E8E0F0] text-[#6A5DA6] hover:bg-[#D1C4E9] border border-[#D1C4E9]',
          ]"
          :disabled="loading"
        >
          {{ fmt.label }}
          <span v-if="fmt.filesize" class="ml-1 text-xs opacity-60">
            {{ formatSize(fmt.filesize) }}
          </span>
        </button>
      </div>
    </div>

    <!-- 下载按钮 + 进度条 -->
    <div class="mt-4 space-y-2">
      <button
        @click="handleDownload"
        :disabled="loading"
        class="w-full py-3 rounded-xl font-medium transition-all
               bg-gradient-to-r from-[#5552ba] to-[#6489d4]
               hover:from-[#5552ba] hover:to-purple-500
               text-white disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {{ loading ? '下载中...' : '下载视频' }}
      </button>

      <!-- AI 解析按钮 -->
      <button
        v-if="!loading"
        @click="emit('summarize')"
        class="w-full py-2 rounded-xl text-sm font-medium transition-all
               bg-[#F3EEFA] text-[#7B75C0] border border-[#D1C4E9]
               hover:bg-[#E8E0F0] hover:border-[#7B75C0]"
      >
        AI 视频解析
      </button>

      <!-- 进度条 + 百分比（仅在下载中显示） -->
      <div v-if="loading && progress > 0" class="mt-3">
        <div class="flex justify-between text-sm text-[#666680] mb-1">
          <span class="truncate mr-2">{{ progressFile }}</span>
          <span>{{ progress.toFixed(1) }}%</span>
        </div>
        <div class="h-2 rounded-full bg-[#E8E0F0] overflow-hidden">
          <div
            class="h-full rounded-full bg-gradient-to-r from-[#5552ba] to-[#6489d4] transition-all duration-300"
            :style="{ width: progress + '%' }"
          />
        </div>
      </div>
    </div>
  </div>
</template>