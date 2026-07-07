
<script setup>
/**
 * App.vue — 根组件，集中管理所有状态
 *
 * 为什么不引入 Pinia？
 *   Phase 1 只有 3 个组件，状态简单：
 *     videoData  → 传给 VideoResult 展示
 *     loading    → 显示加载动画
 *     error      → 显示错误提示
 *   用 ref/reactive 集中管理比引入 Pinia 更轻量。
 *
 * 数据流：
 *   UrlInput 触发 parse → App 调 API → 得到数据 → 传给 VideoResult
 *   VideoResult 触发 download → App 调 SSE → 回调更新进度 → 传给 VideoResult
 */
import { ref } from 'vue'
import { parseVideo, downloadVideo } from './api/video'
import UrlInput from './components/UrlInput.vue'
import VideoResult from './components/VideoResult.vue'
import VideoSummary from './components/VideoSummary.vue'

// ── 状态定义 ──
const videoData = ref(null)
const isLoading = ref(false)
const errorMsg = ref('')
const progress = ref(0)
const progressFile = ref('')
const downloadCount = ref(0)     // 下载计数，强制进度条刷新
const completedMsg = ref('')     // 下载完成提示（含画质信息）
const showAIPanel = ref(false)   // AI 面板显隐

// ── 解析视频 ──
async function handleParse(url) {
  errorMsg.value = ''
  isLoading.value = true
  try {
    const data = await parseVideo(url)
    videoData.value = data
    progress.value = 0
    progressFile.value = ''
    completedMsg.value = ''
    downloadCount.value = 0
  } catch (e) {
    errorMsg.value = e.response?.data?.detail || '解析失败，请检查链接'
    videoData.value = null
  } finally {
    isLoading.value = false
  }
}

// ── 下载视频 ──
async function handleDownload(formatId) {
  if (!videoData.value) return
  errorMsg.value = ''
  isLoading.value = true
  progress.value = 0
  completedMsg.value = ''

  // 找到当前选中的画质标签
  const fmt = videoData.value.formats?.find(f => f.format_id === formatId)
  const label = fmt?.label || formatId

  downloadCount.value++
  await downloadVideo(videoData.value.url, formatId, label, {
    onProgress(pct, filename) {
      progress.value = pct
      progressFile.value = filename
    },
    onDone(filename, filesize, qualityLabel) {
      progress.value = 100
      progressFile.value = filename
      isLoading.value = false
      completedMsg.value = `下载完成 [${qualityLabel}] — ${filename}`
    },
    onError(msg) {
      errorMsg.value = msg
      isLoading.value = false
    },
  })
}

// ── Cookie 变更后重新解析当前视频（刷新画质选项）──
function handleCookieChanged() {
  if (videoData.value?.url) {
    handleParse(videoData.value.url)
  }
}

// ── AI 解析 ──
function handleSummarize() {
  showAIPanel.value = true
}
</script>

<template>
    <div class="min-h-screen bg-gradient-to-b from-[#FFF1F1] to-[#F3EEFA]">
        <!-- 顶部标题栏 -->
        <header class="py-8 text-center">
            <h1 class="text-3xl font-bold bg-gradient-to-r from-[#7B75C0] to-[#6A5DA6] bg-clip-text text-transparent">
                视频下载器
            </h1>
            <p class="mt-2 text-[#6A5DA6]">粘贴链接，选择清晰度，一键下载</p>
        </header>
        <main class="max-w-2xl mx-auto px-4 pb-20">
            <!-- 1. URL 输入区 -->
            <UrlInput 
                :loading="isLoading"
                @parse="handleParse"
                @cookie-changed="handleCookieChanged"
            />
            <!-- 2. 错误提示 -->
        <div v-if="errorMsg"
             class="mt-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-600 text-sm">
          {{ errorMsg }}
        </div>

        <!-- 2.5 下载完成提示 -->
        <div v-if="completedMsg && !isLoading"
             class="mt-4 p-3 rounded-lg bg-green-50 border border-green-200 text-green-600 text-sm">
          {{ completedMsg }}
        </div>

        <!-- 3. 视频信息 + 下载 -->
        <VideoResult
            v-if="videoData"
            :data="videoData"
            :loading="isLoading"
            :progress="progress"
            :progress-file="progressFile"
            :key="'result-' + downloadCount"
            @download="handleDownload"
            @summarize="handleSummarize"
        />

        <!-- 4. AI 视频解析面板 -->
        <VideoSummary
            v-if="videoData"
            :url="videoData.url"
            :visible="showAIPanel"
            @close="showAIPanel = false"
        />
        </main>
    </div>
</template>
