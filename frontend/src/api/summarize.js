import axios from 'axios'

const api = axios.create({
    baseURL: '/api/summarize',
    timeout: 30000,
})

/**
 * 获取模型配置状态
 */
export async function getModelConfigStatus() {
  const { data } = await api.get('/config-status')
  return data
}

/**
 * 设置模型配置（选择预设 + API Key）
 */
export async function setModelConfig(apiKey, preset = 'deepseek', baseUrl = '', model = '') {
  const { data } = await api.post('/set-config', {
    api_key: apiKey,
    preset,
    base_url: baseUrl,
    model,
  })
  return data
}

/**
 * 清除模型配置
 */
export async function clearModelConfig() {
  const { data } = await api.delete('/clear-config')
  return data
}

// 原始 SSE 解析函数保持不变，在下方...

const BASE = ''

/**
 * 视频总结：字幕提取 → AI 流式总结 → 思维导图
 *
 * @param {string} url - 视频链接
 * @param {string} language - 字幕语言，默认 zh-CN
 * @param {object} callbacks - 回调
 * @param {function} callbacks.onSubtitleExtracting - 开始提取字幕
 * @param {function} callbacks.onSubtitleDone - 字幕提取完成 ({language, segment_count, full_text})
 * @param {function} callbacks.onSummaryChunk - 流式总结 token
 * @param {function} callbacks.onMindmapText - 思维导图 Markdown
 * @param {function} callbacks.onDone - 完成
 * @param {function} callbacks.onError - 错误
 */
export async function summarizeVideo(url, language = 'zh-CN', callbacks = {}) {
  const response = await fetch(`${BASE}/api/summarize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, language }),
  })

  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    callbacks.onError?.(err.detail || 'AI 服务请求失败')
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    let eventType = ''
    for (const line of lines) {
      if (line.startsWith('event: ')) {
        eventType = line.slice(7).trim()
      } else if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          switch (eventType) {
            case 'subtitle':
              if (data.status === 'extracting') {
                callbacks.onSubtitleExtracting?.()
              } else if (data.status === 'done') {
                callbacks.onSubtitleDone?.(data)
              }
              break
            case 'summary':
              callbacks.onSummaryChunk?.(data.text)
              break
            case 'mindmap':
              callbacks.onMindmapText?.(data.text)
              break
            case 'done':
              callbacks.onDone?.()
              break
            case 'error':
              callbacks.onError?.(data.message)
              break
          }
        } catch { /* 忽略解析错误 */ }
      }
    }
  }
}

/**
 * AI 视频问答
 *
 * @param {string} url - 视频链接
 * @param {string} question - 用户问题
 * @param {string} subtitleText - 缓存字幕（可选，避免重复提取）
 * @param {object} callbacks - 回调
 * @param {function} callbacks.onAnswerChunk
 * @param {function} callbacks.onDone
 * @param {function} callbacks.onError
 */
export async function chatWithVideo(url, question, subtitleText = '', callbacks = {}) {
  const response = await fetch(`${BASE}/api/summarize/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, question, subtitle_text: subtitleText }),
  })

  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    callbacks.onError?.(err.detail || '问答请求失败')
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    let eventType = ''
    for (const line of lines) {
      if (line.startsWith('event: ')) {
        eventType = line.slice(7).trim()
      } else if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.slice(6))
          if (eventType === 'answer') {
            callbacks.onAnswerChunk?.(data.text)
          } else if (eventType === 'done') {
            callbacks.onDone?.()
          } else if (eventType === 'error') {
            callbacks.onError?.(data.message)
          }
        } catch { /* 忽略 */ }
      }
    }
  }
}
