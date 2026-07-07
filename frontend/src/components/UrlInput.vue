
<script setup>
/**
 * UrlInput — URL 输入 + B站 Cookie 管理
 * 
 * props: loading — 控制按钮禁用
 * emits: parse, cookieChanged — 通知父组件刷新解析结果
 */
import { ref, onMounted } from 'vue'
import { getCookieStatus, setCookie, clearCookie } from '../api/video'
import { getModelConfigStatus, setModelConfig, clearModelConfig } from '../api/summarize'

defineProps({
  loading: Boolean,
})

const emit = defineEmits(['parse', 'cookieChanged'])

const url = ref('')
const showCookiePanel = ref(false)
const cookieText = ref('')
const cookieConfigured = ref(false)
const cookieSummary = ref('')
const cookieSaving = ref(false)
const cookieMsg = ref('')
const cookieMsgType = ref('')  // 'success' | 'error'

// ── 初始化：检查 Cookie 状态 ──
onMounted(async () => {
  try {
    const status = await getCookieStatus()
    cookieConfigured.value = status.cookie_configured
    cookieSummary.value = status.summary
  } catch (e) { /* 忽略 */ }
})

function handleSubmit() {
  const trimmed = url.value.trim()
  if (trimmed) {
    emit('parse', trimmed)
  }
}

// ── Cookie 操作 ──
async function handleSaveCookie() {
  if (!cookieText.value.trim()) return
  cookieSaving.value = true
  cookieMsg.value = ''
  try {
    await setCookie(cookieText.value)
    cookieConfigured.value = true
    cookieSummary.value = '已保存'
    cookieText.value = ''
    cookieMsg.value = 'Cookie 已保存，下次解析时可看到 1080p 选项'
    cookieMsgType.value = 'success'
    emit('cookieChanged')
  } catch (e) {
    cookieMsg.value = e.response?.data?.detail || '保存失败'
    cookieMsgType.value = 'error'
  } finally {
    cookieSaving.value = false
  }
}

async function handleClearCookie() {
  cookieSaving.value = true
  cookieMsg.value = ''
  try {
    await clearCookie()
    cookieConfigured.value = false
    cookieSummary.value = ''
    cookieText.value = ''
    cookieMsg.value = 'Cookie 已清除'
    cookieMsgType.value = 'success'
    emit('cookieChanged')
  } catch (e) {
    cookieMsg.value = e.response?.data?.detail || '清除失败'
    cookieMsgType.value = 'error'
  } finally {
    cookieSaving.value = false
  }
}

// ── 模型配置 ──
const showModelPanel = ref(false)
const modelApiKey = ref('')
const modelPreset = ref('deepseek')
const modelPresets = ref([])
const modelConfigured = ref(false)
const modelConfigInfo = ref('')
const modelSaving = ref(false)
const modelMsg = ref('')
const modelMsgType = ref('')
// 自定义字段
const showCustomFields = ref(false)

// ── 初始化：检查模型配置状态 ──
async function checkModelConfig() {
  try {
    const status = await getModelConfigStatus()
    modelConfigured.value = status.configured
    modelPreset.value = status.preset || 'deepseek'
    modelPresets.value = status.presets || []
    modelConfigInfo.value = status.configured
      ? `${status.preset} / ${status.model}` : ''
    showCustomFields.value = modelPreset.value === 'custom'
  } catch (e) { /* 忽略 */ }
}

onMounted(async () => {
  // 并行检查
  try {
    const status = await getCookieStatus()
    cookieConfigured.value = status.cookie_configured
    cookieSummary.value = status.summary
  } catch (e) { /* 忽略 */ }
  checkModelConfig()
})

async function handleSaveModelConfig() {
  if (!modelApiKey.value.trim()) return
  modelSaving.value = true
  modelMsg.value = ''
  try {
    const preset = modelPreset.value
    let baseUrl = ''
    let model = ''
    if (preset === 'custom') {
      baseUrl = document.getElementById('custom-base-url')?.value || ''
      model = document.getElementById('custom-model')?.value || ''
    }
    await setModelConfig(modelApiKey.value, preset, baseUrl, model)
    modelConfigured.value = true
    modelConfigInfo.value = '已配置'
    modelApiKey.value = ''
    modelMsg.value = '模型配置已保存'
    modelMsgType.value = 'success'
    checkModelConfig()
  } catch (e) {
    modelMsg.value = e.response?.data?.detail || '保存失败'
    modelMsgType.value = 'error'
  } finally {
    modelSaving.value = false
  }
}

async function handleClearModelConfig() {
  modelSaving.value = true
  modelMsg.value = ''
  try {
    await clearModelConfig()
    modelConfigured.value = false
    modelConfigInfo.value = ''
    modelApiKey.value = ''
    modelMsg.value = '模型配置已清除'
    modelMsgType.value = 'success'
  } catch (e) {
    modelMsg.value = e.response?.data?.detail || '清除失败'
    modelMsgType.value = 'error'
  } finally {
    modelSaving.value = false
  }
}

function onPresetChange() {
  showCustomFields.value = modelPreset.value === 'custom'
}
</script>

<template>
  <div class="space-y-3">
    <!-- URL 输入行 -->
    <div class="flex gap-3">
      <input
        v-model="url"
        type="text"
        placeholder="粘贴视频链接，支持 Bilibili、抖音、YouTube..."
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

    <!-- Cookie 设置区域 -->
    <div class="text-sm">
      <button
        @click="showCookiePanel = !showCookiePanel"
        class="flex items-center gap-1.5 text-[#7B75C0] hover:text-[#5F57B0] transition-colors"
      >
        <span class="text-base">{{ showCookiePanel ? '▾' : '▸' }}</span>
        <span>设置B站Cookie</span>
        <span v-if="cookieConfigured" class="px-1.5 py-0.5 text-xs rounded-full bg-green-100 text-green-600 font-medium">
          已配置{{ cookieSummary ? ' ' + cookieSummary : '' }}
        </span>
        <span v-else class="text-[#9CA3AF] text-xs">解锁1080p</span>
      </button>

      <div v-if="showCookiePanel" class="mt-3 p-4 rounded-xl bg-white border border-[#D1C4E9] shadow-sm space-y-3">
        <p class="text-[#6A5DA6] text-xs leading-relaxed">
          打开 <b>bilibili.com</b> 并登录，最好登陆后打开某一视频界面 → <b>F12</b> → <b>Network</b> 标签 → 刷新页面
          → 点击任意请求(例如<b>web?</b>开头的请求) → 请求标头<b>Request Headers</b>下找到<b>Cookie:</b> → 右键 <b>Copy value</b> → 粘贴到下方。
          <br/>也支持浏览器插件导出的 Netscape 格式或 <code class="text-[#5F57B0] bg-[#F3EEFA] px-1 rounded">SESSDATA=xxx</code> 格式。
        </p>

        <textarea
          v-model="cookieText"
          :disabled="cookieSaving"
          placeholder="# Netscape HTTP Cookie File&#10;.bilibili.com	TRUE	/	TRUE	1769673600	SESSDATA	abc123..."
          class="w-full h-24 px-3 py-2 rounded-lg bg-[#F8F6FC] border border-[#D1C4E9]
                 text-[#1E1E2E] text-xs font-mono placeholder-[#9CA3AF]
                 focus:outline-none focus:border-[#7B75C0] resize-none
                 disabled:opacity-50"
        ></textarea>

        <div class="flex gap-3 items-center">
          <button
            @click="handleSaveCookie"
            :disabled="cookieSaving || !cookieText.trim()"
            class="px-4 py-1.5 rounded-lg text-sm font-medium transition-all
                   bg-[#7162c7] hover:bg-[#6f83eb] text-white
                   disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {{ cookieSaving ? '保存中...' : '保存' }}
          </button>
          <button
            v-if="cookieConfigured"
            @click="handleClearCookie"
            :disabled="cookieSaving"
            class="px-4 py-1.5 rounded-lg text-sm font-medium transition-all
                   bg-red-50 hover:bg-red-100 text-red-500 border border-red-200
                   disabled:opacity-50 disabled:cursor-not-allowed"
          >
            清除 Cookie
          </button>
          <span
            v-if="cookieMsg"
            :class="[
              'text-xs',
              cookieMsgType === 'success' ? 'text-green-600' : 'text-red-500'
            ]"
          >{{ cookieMsg }}</span>
        </div>
      </div>
    </div>

    <!-- 模型配置区域 -->
    <div class="text-sm">
      <button
        @click="showModelPanel = !showModelPanel"
        class="flex items-center gap-1.5 text-[#7B75C0] hover:text-[#5F57B0] transition-colors"
      >
        <span class="text-base">{{ showModelPanel ? '▾' : '▸' }}</span>
        <span>设置AI模型</span>
        <span v-if="modelConfigured" class="px-1.5 py-0.5 text-xs rounded-full bg-green-100 text-green-600 font-medium">
          已配置{{ modelConfigInfo ? ' ' + modelConfigInfo : '' }}
        </span>
        <span v-else class="text-[#9CA3AF] text-xs">启用AI解析</span>
      </button>

      <div v-if="showModelPanel" class="mt-3 p-4 rounded-xl bg-white border border-[#D1C4E9] shadow-sm space-y-3">
        <p class="text-[#6A5DA6] text-xs leading-relaxed">
          选择模型服务并填入 API Key。支持 OpenAI 兼容 API（DeepSeek / 通义千问 / OpenAI / 本地 Ollama）。
        </p>

        <!-- 模型选择 -->
        <div>
          <label class="text-xs text-[#6A5DA6] mb-1 block">模型服务</label>
          <select
            v-model="modelPreset"
            @change="onPresetChange"
            :disabled="modelSaving"
            class="w-full px-3 py-2 rounded-lg bg-[#F8F6FC] border border-[#D1C4E9]
                   text-[#1E1E2E] text-sm focus:outline-none focus:border-[#7B75C0]
                   disabled:opacity-50"
          >
            <option v-for="p in modelPresets" :key="p.id" :value="p.id">
              {{ p.name }}
            </option>
          </select>
        </div>

        <!-- 自定义模型字段 -->
        <div v-if="showCustomFields" class="space-y-2">
          <div>
            <label class="text-xs text-[#6A5DA6] mb-1 block">API Base URL</label>
            <input
              id="custom-base-url"
              :disabled="modelSaving"
              placeholder="https://api.example.com/v1"
              class="w-full px-3 py-2 rounded-lg bg-[#F8F6FC] border border-[#D1C4E9]
                     text-[#1E1E2E] text-xs placeholder-[#9CA3AF]
                     focus:outline-none focus:border-[#7B75C0]
                     disabled:opacity-50"
            />
          </div>
          <div>
            <label class="text-xs text-[#6A5DA6] mb-1 block">模型名称</label>
            <input
              id="custom-model"
              :disabled="modelSaving"
              placeholder="gpt-4o / qwen-plus / ..."
              class="w-full px-3 py-2 rounded-lg bg-[#F8F6FC] border border-[#D1C4E9]
                     text-[#1E1E2E] text-xs placeholder-[#9CA3AF]
                     focus:outline-none focus:border-[#7B75C0]
                     disabled:opacity-50"
            />
          </div>
        </div>

        <!-- API Key -->
        <div>
          <label class="text-xs text-[#6A5DA6] mb-1 block">API Key</label>
          <input
            v-model="modelApiKey"
            :disabled="modelSaving"
            type="password"
            placeholder="sk-... 或 API Key"
            class="w-full px-3 py-2 rounded-lg bg-[#F8F6FC] border border-[#D1C4E9]
                   text-[#1E1E2E] text-sm placeholder-[#9CA3AF]
                   focus:outline-none focus:border-[#7B75C0]
                   disabled:opacity-50"
          />
        </div>

        <div class="flex gap-3 items-center">
          <button
            @click="handleSaveModelConfig"
            :disabled="modelSaving || !modelApiKey.trim()"
            class="px-4 py-1.5 rounded-lg text-sm font-medium transition-all
                   bg-[#7162c7] hover:bg-[#6f83eb] text-white
                   disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {{ modelSaving ? '保存中...' : '保存' }}
          </button>
          <button
            v-if="modelConfigured"
            @click="handleClearModelConfig"
            :disabled="modelSaving"
            class="px-4 py-1.5 rounded-lg text-sm font-medium transition-all
                   bg-red-50 hover:bg-red-100 text-red-500 border border-red-200
                   disabled:opacity-50 disabled:cursor-not-allowed"
          >
            清除配置
          </button>
          <span
            v-if="modelMsg"
            :class="[
              'text-xs',
              modelMsgType === 'success' ? 'text-green-600' : 'text-red-500'
            ]"
          >{{ modelMsg }}</span>
        </div>
      </div>
    </div>
  </div>
</template>
