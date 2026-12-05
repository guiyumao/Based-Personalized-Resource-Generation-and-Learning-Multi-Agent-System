import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../../stores/auth'
import { streamQaAnalysis } from '../qa'

function mockStream(frames: string[]) {
  let index = 0
  const reader = {
    read: async () => index < frames.length
      ? { value: new TextEncoder().encode(frames[index++]), done: false }
      : { value: new Uint8Array(), done: true },
    releaseLock: () => undefined,
  }
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, body: { getReader: () => reader } })))
}

const payload = {
  student_id: '6',
  subject: 'Python',
  grade: '大学',
  question: '继续解释',
  current_knowledge_points: [],
  learning_route: {},
  error_book: {},
  learning_history: {},
}

describe('streamQaAnalysis', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useAuthStore().setAuth({
      token: 'token',
      user: { userId: 6, username: 'student', role: 'student' },
    })
  })

  it('delivers stage, delta and final events in order', async () => {
    mockStream([
      'event: start\ndata: {"session_id":12,"session_title":"问答"}\n\n',
      'event: stage\ndata: {"stage":"generating","message":"正在生成回答"}\n\n',
      'event: delta\ndata: {"text":"## 结论\\n"}\n\n',
      'event: final\ndata: {"student_id":"6","student_response":"## 结论","structured_analysis":{}}\n\n',
    ])
    const events: string[] = []
    let answer = ''
    await streamQaAnalysis(payload, (event) => {
      events.push(event.event)
      if (event.event === 'delta') answer += event.data.text
    })

    expect(events).toEqual(['start', 'stage', 'delta', 'final'])
    expect(answer).toBe('## 结论\n')
  })

  it('throws when the server ends with an error frame', async () => {
    mockStream(['event: error\ndata: {"code":"AI_INFERENCE_TIMEOUT","message":"响应超时"}\n\n'])
    await expect(streamQaAnalysis(payload, () => undefined)).rejects.toThrow('响应超时')
  })

  it('throws when the stream closes without a final frame', async () => {
    mockStream(['event: delta\ndata: {"text":"半句话"}\n\n'])
    await expect(streamQaAnalysis(payload, () => undefined)).rejects.toThrow('连接中断')
  })
})
