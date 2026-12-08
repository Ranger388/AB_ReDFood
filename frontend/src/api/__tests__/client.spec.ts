import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiClientError,
  parseSseFrame,
  streamChat,
  type SseEvent,
} from '@/api/client'

function sseResponse(chunks: string[]): Response {
  const encoder = new TextEncoder()
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
  return new Response(stream, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('parseSseFrame', () => {
  it('parses LF frames', () => {
    const frame = 'event: session\ndata: {"session_id":"s-1"}'
    expect(parseSseFrame(frame)).toEqual({
      event: 'session',
      data: { session_id: 's-1' },
    })
  })

  it('parses CRLF frames', () => {
    const frame = 'event: intent\r\ndata: {"intent":"both"}\r\n'
    expect(parseSseFrame(frame)).toEqual({
      event: 'intent',
      data: { intent: 'both' },
    })
  })

  it('joins multiple data lines', () => {
    const frame = 'event: note\ndata: {"a":1,\ndata: "b":2}'
    expect(parseSseFrame(frame)).toEqual({
      event: 'note',
      data: { a: 1, b: 2 },
    })
  })

  it('ignores comments and frames without data', () => {
    expect(parseSseFrame(': keep-alive')).toBeNull()
    expect(parseSseFrame('event: ping')).toBeNull()
  })

  it('rejects invalid JSON payloads', () => {
    expect(() => parseSseFrame('event: bad\ndata: {oops')).toThrow(ApiClientError)
  })
})

describe('streamChat', () => {
  it('keeps event order while frames are split across chunks', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      sseResponse([
        'event: session\ndata: {"session_id":"s-1"}\n\nevent: agent_status\ndata: {"agent":"chef",',
        '"label":"Chef","status":"running"}\n\n',
        'event: agent_status\ndata: {"agent":"chef","label":"Chef","status":"done","duration_ms":12}\n\n',
        'event: done\ndata: {"status":"completed"}\n\n',
      ]),
    )
    vi.stubGlobal('fetch', fetchMock)

    const events: SseEvent[] = []
    await streamChat({ query: '今晚吃什么' }, { onEvent: (event) => events.push(event) })

    expect(events.map((event) => event.event)).toEqual([
      'session',
      'agent_status',
      'agent_status',
      'done',
    ])
    expect(events[1]?.data.status).toBe('running')
    expect(events[2]?.data.status).toBe('done')

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/v1/chat/stream')
    expect(init.method).toBe('POST')
    expect((init.headers as Record<string, string>)['X-Demo-User']).toBe('frontend-dev')
  })

  it('times out when the first event never arrives', async () => {
    vi.useFakeTimers()
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_input: RequestInfo | URL, init?: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener('abort', () => {
              reject(new DOMException('Aborted', 'AbortError'))
            })
          }),
      ),
    )

    const pending = streamChat(
      { query: '今晚吃什么' },
      { firstEventTimeoutMs: 30_000, onEvent: () => undefined },
    )
    const assertion = expect(pending).rejects.toMatchObject({ code: 'STREAM_TIMEOUT' })
    await vi.advanceTimersByTimeAsync(30_000)
    await assertion
  })
})
