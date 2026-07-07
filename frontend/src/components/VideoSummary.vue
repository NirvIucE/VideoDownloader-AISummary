
<script setup>
/**
 * VideoSummary — AI 视频解析面板
 *
 * 3个标签页：总结摘要 / 字幕文本 / 思维导图
 * 暂不引入 marked/markmap 等重量依赖，使用纯文本 Markdown 渲染
 */
import { ref, nextTick, watch } from 'vue'
import { summarizeVideo } from '../api/summarize'

const props = defineProps({
  url: String,    // 视频链接
  visible: Boolean,
})

const emit = defineEmits(['close'])

// ── 状态 ──
const activeTab = ref('summary')
const loading = ref(false)
const errorMsg = ref('')

// 字幕
const subtitleInfo = ref(null)   // {language, segment_count, full_text}
const subtitleSegments = ref([])

// 总结
const summaryText = ref('')

// 导图
const mindmapText = ref('')

// ── 开始解析 ──
async function startSummarize() {
  if (!props.url) return
  loading.value = true
  errorMsg.value = ''
  summaryText.value = ''
  mindmapText.value = ''
  subtitleInfo.value = null
  subtitleSegments.value = []

  await summarizeVideo(props.url, 'zh-CN', {
    onSubtitleExtracting() { /* loading 已覆盖 */ },
    onSubtitleDone(data) {
      subtitleInfo.value = data
      if (data.full_text) {
        // 解析分段
        const lines = data.full_text.split('\n')
        subtitleSegments.value = lines.map((text, i) => ({
          index: i + 1,
          text,
        }))
      }
    },
    onSummaryChunk(text) {
      summaryText.value += text
    },
    onMindmapText(text) {
      mindmapText.value = text
    },
    onDone() {
      loading.value = false
    },
    onError(msg) {
      errorMsg.value = msg
      loading.value = false
    },
  })
}

// 父组件 visible 变化时触发
watch(() => props.visible, (v) => {
  if (v && !summaryText.value && !loading.value) {
    startSummarize()
  }
})

// ── 简单 Markdown → HTML 渲染（仅处理 ## / ### / ** / - / 换行）──
function renderMd(text) {
  if (!text) return ''
  let html = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/^### (.+)$/gm, '<h4 class="text-sm font-semibold mt-3 mb-1">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="text-base font-semibold mt-4 mb-2 text-[#5F57B0]">$1</h3>')
    .replace(/^- (.+)$/gm, '<li class="ml-4 list-disc text-sm leading-relaxed">$1</li>')
    .replace(/\n\n/g, '</p><p class="text-sm leading-relaxed mb-2">')
    .replace(/\n/g, '<br/>')
  return '<p class="text-sm leading-relaxed mb-2">' + html + '</p>'
}

// ── 字幕下载 ──
function downloadSubtitles(format) {
  if (!subtitleInfo.value?.full_text) return
  let content = ''
  const text = subtitleInfo.value.full_text

  if (format === 'srt') {
    const lines = text.split('\n')
    content = lines.map((l, i) =>
      `${i + 1}\n00:0${i}:00,000 --> 00:0${i + 1}:00,000\n${l}\n`
    ).join('\n')
  } else if (format === 'vtt') {
    content = 'WEBVTT\n\n' + text.split('\n').map((l, i) =>
      `00:0${i}:00.000 --> 00:0${i + 1}:00.000\n${l}\n`
    ).join('\n')
  } else {
    content = text
  }

  const blob = new Blob([content], { type: 'text/plain' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `subtitle.${format}`
  a.click()
}
</script>

<template>
  <div v-if="visible" class="mt-6 p-6 rounded-2xl bg-white/80 backdrop-blur border border-[#D1C4E9] shadow-lg">
    <!-- 标题栏 -->
    <div class="flex items-center justify-between mb-4">
      <h3 class="text-lg font-semibold text-[#5F57B0]">AI 视频解析</h3>
      <button @click="emit('close')" class="text-[#9CA3AF] hover:text-[#5F57B0] text-lg leading-none">&times;</button>
    </div>

    <!-- 加载 / 错误 -->
    <div v-if="loading" class="py-8 text-center text-[#9CA3AF]">
      <div class="animate-pulse">AI 正在分析视频内容...</div>
    </div>
    <div v-else-if="errorMsg" class="py-8 text-center text-red-500 text-sm">{{ errorMsg }}</div>

    <!-- 内容 -->
    <template v-else-if="summaryText || subtitleInfo">
      <!-- Tab 切换 -->
      <div class="flex gap-1 mb-4 border-b border-[#D1C4E9]">
        <button
          v-for="tab in [
            { id: 'summary', label: '总结摘要' },
            { id: 'subtitle', label: '字幕文本' },
            { id: 'mindmap', label: '思维导图' },
          ]"
          :key="tab.id"
          @click="activeTab = tab.id"
          :class="[
            'px-4 py-2 text-sm rounded-t-lg transition-colors -mb-[1px]',
            activeTab === tab.id
              ? 'bg-white border border-b-white border-[#D1C4E9] text-[#5F57B0] font-medium'
              : 'text-[#9CA3AF] hover:text-[#5F57B0]',
          ]"
        >{{ tab.label }}</button>
      </div>

      <!-- Tab: 总结摘要 -->
      <div v-if="activeTab === 'summary'" class="prose prose-sm max-w-none text-[#1E1E2E]">
        <div v-html="renderMd(summaryText)" />
      </div>

      <!-- Tab: 字幕文本 -->
      <div v-if="activeTab === 'subtitle'" class="space-y-3">
        <div class="flex items-center justify-between text-sm text-[#666680]">
          <span>
            语言: {{ subtitleInfo?.language }} &middot;
            分段: {{ subtitleInfo?.segment_count }} &middot;
            类型: {{ subtitleInfo?.subtitle_type === 'manual' ? '人工字幕' : '自动字幕' }}
          </span>
          <div class="flex gap-2">
            <button @click="downloadSubtitles('txt')"
              class="px-2 py-1 text-xs rounded bg-[#E8E0F0] text-[#5F57B0] hover:bg-[#D1C4E9]">TXT</button>
            <button @click="downloadSubtitles('srt')"
              class="px-2 py-1 text-xs rounded bg-[#E8E0F0] text-[#5F57B0] hover:bg-[#D1C4E9]">SRT</button>
            <button @click="downloadSubtitles('vtt')"
              class="px-2 py-1 text-xs rounded bg-[#E8E0F0] text-[#5F57B0] hover:bg-[#D1C4E9]">VTT</button>
          </div>
        </div>
        <div class="max-h-96 overflow-y-auto space-y-1">
          <div v-for="seg in subtitleSegments" :key="seg.index"
            class="flex gap-3 text-sm py-1 border-b border-[#F3EEFA] last:border-0">
            <span class="text-[#9CA3AF] shrink-0 w-8 text-right">{{ seg.index }}</span>
            <span class="text-[#1E1E2E]">{{ seg.text }}</span>
          </div>
        </div>
      </div>

      <!-- Tab: 思维导图 -->
      <div v-if="activeTab === 'mindmap'" class="space-y-2">
        <p class="text-xs text-[#9CA3AF] mb-2">Markdown 格式思维导图，可复制到支持 Markmap 的工具中渲染为图形</p>
        <pre class="text-sm text-[#1E1E2E] bg-[#F8F6FC] p-4 rounded-lg overflow-x-auto whitespace-pre-wrap font-mono leading-relaxed">{{ mindmapText }}</pre>
      </div>
    </template>
  </div>
</template>
