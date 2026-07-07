import axios from 'axios'

const api = axios.create({
    baseURL: '/api/video',
    timeout: 30000,
})

/**
 * 解析视频信息
 * @param {string} url - 视频 URL
 * @returns {Promise<{title, platform, formats, cover_url, duration}>}
 */

export async function parseVideo(url){
    const { data } = await api.post('/parse', { url })
    return data
}

/**
 * 下载视频（Fetch + ReadableStream 手动解析 SSE）
 *
 * POST 请求的 SSE 不能用 EventSource（它只支持 GET），
 * 需要用 fetch 发起 POST，然后从 response.body 的 ReadableStream 中逐行读取 SSE 事件。
 *
 * SSE 数据格式：
 *   event: progress
 *   data: {"percent": 45.2, "filename": "xxx.mp4"}
 *
 *   event: done
 *   data: {"filename": "xxx.mp4", "filesize": 52428800}
 *
 *   event: error
 *   data: {"message": "下载失败"}
 *
 * @param {string} url
 * @param {string|null} formatId
 * @param {object} callbacks - { onProgress, onDone, onError }
 */

/**
 * 下载视频（Fetch + ReadableStream 手动解析 SSE）
 *
 * POST 请求的 SSE 不能用 EventSource（它只支持 GET），
 * 需要用 fetch 发起 POST，然后从 response.body 的 ReadableStream 中逐行读取 SSE 事件。
 *
 * SSE 数据格式：
 *   event: progress
 *   data: {"percent": 45.2, "filename": "xxx.mp4"}
 *
 *   event: done
 *   data: {"filename": "xxx.mp4", "filesize": 52428800}
 *
 *   event: error
 *   data: {"message": "下载失败"}
 *
 * @param {string} url
 * @param {string|null} formatId
 * @param {string} formatLabel  - 画质标签，透传到 done 事件用于前端显示
 * @param {object} callbacks - { onProgress, onDone, onError }
 * @returns {AbortController} 调用方可通过 .abort() 取消下载
 */
let _activeController = null  // 模块级变量，确保同一时间只有一个下载

export async function downloadVideo(url, formatId, formatLabel = '', callbacks = {}){
    // 如果有正在进行的下载，先取消
    if (_activeController) {
        _activeController.abort()
    }
    const controller = new AbortController()
    _activeController = controller

    const { onProgress, onDone, onError } = callbacks
    try {
        const response = await fetch(
            '/api/video/download',
            {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url, format_id: formatId || null }),
                signal: controller.signal,  // ← 关联 AbortController
            }
        )
        if (!response.ok) {
            onError?.('请求失败: ' + response.status)
            return
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
            const { done, value } = await reader.read()
            if (done) break

            buffer += decoder.decode(value, { stream: true })

            const messages = buffer.split('\n\n')
            buffer = messages.pop() || ''

            for (const msg of messages) {
                if (!msg.trim()) continue
                let event = ''
                let data = ''
                for (const line of msg.split('\n')) {
                    if (line.startsWith('event: ')) {
                        event = line.slice(7).trim()
                    } else if (line.startsWith('data: ')) {
                        data = line.slice(6).trim()
                    }
                }
                handleEvent(event, data)
            }
        }
    } catch (e) {
        if (e.name === 'AbortError') return  // 用户主动取消，不报错
        onError?.(e.message || '网络错误')
    } finally {
        if (_activeController === controller) {
            _activeController = null
        }
    }

    function handleEvent(event, data){
        if (event === 'progress' && onProgress) {
            const parsed = JSON.parse(data)
            onProgress(parsed.percent, parsed.filename)
        } else if (event === 'done' && onDone) {
            const parsed = JSON.parse(data)
            onDone(parsed.filename, parsed.filesize, formatLabel)
        } else if (event === 'error' && onError) {
            const parsed = JSON.parse(data)
            onError(parsed.message)
        }
    }
}

/**
 * 获取支持的平台列表
 */

export async function getPlatforms() {
  const { data } = await api.get('/platforms')
  return data.platforms
}

/**
 * Cookie 管理
 */
export async function getCookieStatus() {
  const { data } = await api.get('/cookie-status')
  return data
}

export async function setCookie(cookieText) {
  const { data } = await api.post('/set-cookie', { cookie: cookieText })
  return data
}

export async function clearCookie() {
  const { data } = await api.delete('/clear-cookie')
  return data
}