import { serviceEndpoints } from './http'
import { useAuthStore } from '../stores/auth'
import type { QARequestPayload, QAResponsePayload } from './types'

export type QAStreamEvent =
  | { event: 'start'; data: { session_id: number | null; session_title: string } }
  | { event: 'stage'; data: { stage: string; message: string } }
  | { event: 'delta'; data: { text: string } }
  | { event: 'final'; data: QAResponsePayload & { message_id?: number | null; model_used?: string } }
  | { event: 'error'; data: { code: string; message: string } }

export async function streamQaAnalysis(
  payload: QARequestPayload,
  onEvent: (event: QAStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const token = useAuthStore().token
  const response = await fetch(`${serviceEndpoints.agent}/qa/analyze/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify(payload),
    signal,
  })
  if (!response.ok || !response.body) {
    let detail = '流式问答暂时不可用，请稍后重试。'
    try {
      const body = await response.json()
      detail = body?.detail?.message || body?.detail || detail
    } catch { /* Keep the fallback message. */ }
    throw Object.assign(new Error(detail), { status: response.status })
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finished = false
  let streamedError: string | null = null
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done }).replace(/\r\n/g, '\n')
      let separator = buffer.indexOf('\n\n')
      while (separator >= 0) {
        const frame = buffer.slice(0, separator)
        buffer = buffer.slice(separator + 2)
        const event = frame.split('\n').find((line) => line.startsWith('event: '))?.slice(7)
        const data = frame.split('\n').find((line) => line.startsWith('data: '))?.slice(6)
        if (event && data) {
          const parsed = { event, data: JSON.parse(data) } as QAStreamEvent
          onEvent(parsed)
          if (parsed.event === 'error') streamedError = parsed.data.message
          if (parsed.event === 'final') finished = true
        }
        separator = buffer.indexOf('\n\n')
      }
      if (done) break
    }
  } finally {
    reader.releaseLock()
  }
  if (streamedError) throw new Error(streamedError)
  if (!finished) throw new Error('连接中断，回答是否保存尚未确认。请刷新历史或重试。')
}
