import { Button, Dialog, DialogTrigger, Popover } from 'react-aria-components'
import type { WordSpan } from '../api/types'

const SOURCE_LABEL: Record<string, string> = {
  máy: 'Máy sửa',
  'luật số': 'Luật số',
  'LLM chọn': 'LLM chọn',
  'LLM đoán': 'LLM đoán — Chờ thư ký duyệt',
  'người nói': 'Người nói xác nhận',
}

export function WordProvenancePopover({
  span,
  onSelectCandidate,
}: {
  span: WordSpan
  onSelectCandidate?: (spanId: string, candidate: string) => void
}) {
  if (!span.kind) {
    return <span>{span.text}</span>
  }

  return (
    <DialogTrigger>
      <Button
        className={`wd ${span.kind}`}
        aria-label={`${span.text} (${SOURCE_LABEL[span.source ?? ''] ?? span.kind})`}
      >
        {span.text}
        {span.kind === 'llm' && (
          <span
            style={{
              marginLeft: '4px',
              fontSize: '0.7rem',
              fontWeight: 700,
              padding: '0 4px',
              borderRadius: '3px',
              background: '#5b21b6',
              color: '#fff',
              verticalAlign: 'middle',
            }}
          >
            LLM
          </span>
        )}
      </Button>
      <Popover
        placement="bottom start"
        style={{
          background: '#ffffff',
          border: '1px solid #e1e4ea',
          borderRadius: '10px',
          boxShadow: '0 8px 28px rgba(17,20,28,0.2)',
          padding: '14px',
          maxWidth: '320px',
          zIndex: 50,
        }}
      >
        <Dialog style={{ outline: 'none' }}>
          {({ close }) => (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.9375rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                <span
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 600,
                    padding: '2px 8px',
                    borderRadius: '6px',
                    background:
                      span.kind === 'llm'
                        ? '#f3e8ff'
                        : span.kind === 'lech'
                          ? '#fdedef'
                          : span.kind === 'nghi'
                            ? '#fff5df'
                            : span.kind === 'ok'
                              ? '#eaf4ed'
                              : '#edf0fb',
                    color:
                      span.kind === 'llm'
                        ? '#5b21b6'
                        : span.kind === 'lech'
                          ? '#c4273a'
                          : span.kind === 'nghi'
                            ? '#855000'
                            : span.kind === 'ok'
                              ? '#1f7a3f'
                              : '#2f3f9e',
                  }}
                >
                  {SOURCE_LABEL[span.source ?? ''] ?? span.kind}
                </span>
                {typeof span.confidence === 'number' && (
                  <span style={{ fontSize: '0.8125rem', color: '#626977' }}>
                    Độ tin cậy: {Math.round(span.confidence * 100)}%
                  </span>
                )}
              </div>

              {span.original_asr && (
                <div style={{ color: '#474d5b' }}>
                  Âm gốc ASR: <strong>&ldquo;{span.original_asr}&rdquo;</strong>
                </div>
              )}

              {span.candidates && span.candidates.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <div style={{ fontSize: '0.8125rem', color: '#626977' }}>Ứng viên thay thế:</div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {span.candidates.map((cand) => (
                      <button
                        key={cand}
                        type="button"
                        onClick={() => {
                          onSelectCandidate?.(span.id, cand)
                          close()
                        }}
                        style={{
                          padding: '4px 10px',
                          borderRadius: '6px',
                          border: '1px solid #c6cbd5',
                          background: cand === span.text ? '#eaf4ed' : '#fff',
                          color: '#1a1d24',
                          fontWeight: 500,
                          cursor: 'pointer',
                        }}
                      >
                        {cand}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Dialog>
      </Popover>
    </DialogTrigger>
  )
}
