import { describe, expect, it, vi, beforeEach } from 'vitest'

const createFromOptionsMock = vi.fn()
const forVisionTasksMock = vi.fn()

vi.mock('@mediapipe/tasks-vision', () => ({
  FilesetResolver: {
    forVisionTasks: (...args: unknown[]) => forVisionTasksMock(...args),
  },
  FaceLandmarker: {
    createFromOptions: (...args: unknown[]) => createFromOptionsMock(...args),
  },
}))

vi.mock('.', () => ({
  MEDIAPIPE_PATH_WASM: '/assets/mediapipe/wasm/0.10.14',
  FACE_LANDMARKS_MODEL_PATH: '/assets/face_landmarker.task',
  ProcessorType: {
    BLUR: 'blur',
    VIRTUAL: 'virtual',
    FACE_LANDMARKS: 'faceLandmarks',
  },
}))

vi.mock('@/features/analytics/telemetry', () => ({
  captureEvent: vi.fn(),
}))

vi.mock('./timerWorker', () => ({
  CLEAR_TIMEOUT: 'CLEAR',
  SET_TIMEOUT: 'SET',
  TIMEOUT_TICK: 'TICK',
  timerWorkerScript: 'blob:mock-worker',
}))

import { FaceLandmarksProcessor } from './FaceLandmarksProcessor'

describe('FaceLandmarksProcessor GPU->CPU fallback and cleanup', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // Stub global Image in Node/jsdom test env
    vi.stubGlobal(
      'Image',
      class {
        src = ''
        crossOrigin = ''
      }
    )
  })

  it('falls back to CPU delegate when GPU initialization fails', async () => {
    const closeMock = vi.fn()
    forVisionTasksMock.mockResolvedValue({ wasm: 'ok' })
    createFromOptionsMock
      .mockRejectedValueOnce(new Error('WebGL2 GPU unavailable'))
      .mockResolvedValueOnce({ close: closeMock })

    const processor = new FaceLandmarksProcessor({ effect: 'glasses' })
    await processor.initFaceLandmarker()

    expect(createFromOptionsMock).toHaveBeenCalledTimes(2)
    expect(createFromOptionsMock.mock.calls[0][1].baseOptions.delegate).toBe(
      'GPU'
    )
    expect(createFromOptionsMock.mock.calls[1][1].baseOptions.delegate).toBe(
      'CPU'
    )

    await processor.destroy()
    expect(closeMock).toHaveBeenCalledTimes(1)
  })
})
