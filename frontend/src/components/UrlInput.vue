
<script setup>
/**
 * UrlInput — 纯展示组件，不管理任何业务状态
 * 
 * props: loading — 父组件传下来的加载状态，控制按钮禁用
 * emits: parse  — 父组件的事件处理器，告诉 App "用户点了解析"
 */
import { ref } from 'vue'

defineProps({
  loading: Boolean,
})

const emit = defineEmits(['parse'])

const url = ref('')

function handleSubmit() {
  const trimmed = url.value.trim()
  if (trimmed) {
    emit('parse', trimmed)
  }
}
</script>

<template>
  <div class="flex gap-3">
    <input
      v-model="url"
      type="text"
      placeholder="粘贴视频链接，支持 Bilibili、YouTube..."
      class="flex-1 px-4 py-3 rounded-xl bg-white border border-[#D1C4E9]
             text-[#1E1E2E] placeholder-[#9CA3AF] focus:outline-none focus:border-[#7B75C0] focus:ring-1 focus:ring-[#7B75C0]/30
             transition-colors shadow-sm"
      @keyup.enter="handleSubmit"
    />
    <button
      @click="handleSubmit"
      :disabled="loading || !url.trim()"
      class="px-6 py-3 rounded-xl font-medium transition-all
             bg-[#7162c7] hover:bg-[#6f83eb] text-white
             disabled:opacity-50 disabled:cursor-not-allowed"
    >
      {{ loading ? '解析中...' : '解析' }}
    </button>
  </div>
</template>