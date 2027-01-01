import { useEffect, useState } from 'react'
import { hoproApi } from '../api/client'
import type { PendingWordItem } from '../api/types'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

export default function PendingWordsPage() {
  const [items, setItems] = useState<PendingWordItem[]>([])
  const [selectedChoice, setSelectedChoice] = useState<Record<string, string>>({})
  const [customText, setCustomText] = useState<Record<string, string>>({})

  useEffect(() => {
    hoproApi.listPendingWords().then(setItems)
  }, [])

  const unresolved = items.filter((i) => !i.resolved)

  const handleConfirm = async (item: PendingWordItem) => {
    const chosen = customText[item.id]?.trim() || selectedChoice[item.id] || item.candidates[0]
    if (!chosen) return
    await hoproApi.resolvePendingWord(item.id, chosen)
    setItems((prev) =>
      prev.map((w) => (w.id === item.id ? { ...w, resolved: true, resolved_value: chosen } : w))
    )
  }

  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <HoproShell title="Việc của tôi — Xác nhận từ còn nghi">
        {unresolved.length === 0 ? (
          <div style={{ background: '#eaf4ed', border: '1px solid #a8d1b6', borderRadius: '10px', padding: '24px', maxWidth: '600px' }}>
            <h2 style={{ color: '#17602f', marginTop: 0 }}>Không còn từ nào chờ xác nhận</h2>
            <p style={{ margin: 0, color: '#474d5b' }}>
              Tất cả các từ còn nghi trong phần phát biểu của bạn đã được xử lý (tối đa 10 từ/cuộc họp, hạn 24 giờ).
            </p>
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '16px', maxWidth: '680px' }}>
            {unresolved.map((item) => (
              <article
                key={item.id}
                style={{
                  background: '#fff',
                  border: '1px solid #e1e4ea',
                  borderRadius: '10px',
                  padding: '20px',
                  display: 'grid',
                  gap: '12px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                  <strong>{item.meeting_title}</strong>
                  <span style={{ color: '#855000', fontWeight: 600, fontSize: '0.875rem' }}>
                    {item.expired ? 'Đã hết hạn 24h (410)' : 'Còn hạn xác nhận (24h)'}
                  </span>
                </div>

                <p style={{ margin: 0, fontSize: '1.0625rem', lineHeight: 1.5 }}>{item.sentence_context}</p>
                <div style={{ color: '#626977', fontSize: '0.9375rem' }}>
                  Âm nghe được: <strong>&ldquo;{item.target_word}&rdquo;</strong>
                </div>

                <HoproAudioPlayer disabled={item.expired} label="Nghe lại đoạn nói của bạn" durationLabel="00:06" />

                {!item.expired && (
                  <>
                    <div style={{ display: 'grid', gap: '8px' }}>
                      {item.candidates.map((cand) => (
                        <label
                          key={cand}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '10px 12px',
                            borderRadius: '8px',
                            border: (selectedChoice[item.id] ?? item.candidates[0]) === cand ? '1px solid #1f7a3f' : '1px solid #c6cbd5',
                            background: (selectedChoice[item.id] ?? item.candidates[0]) === cand ? '#f6fbf7' : '#fff',
                            cursor: 'pointer',
                          }}
                        >
                          <input
                            type="radio"
                            name={`pw-${item.id}`}
                            checked={(selectedChoice[item.id] ?? item.candidates[0]) === cand}
                            onChange={() => setSelectedChoice((p) => ({ ...p, [item.id]: cand }))}
                          />
                          <span style={{ fontWeight: 600 }}>{cand}</span>
                        </label>
                      ))}
                    </div>

                    <input
                      placeholder="Hoặc nhập từ đúng khác…"
                      value={customText[item.id] ?? ''}
                      onChange={(e) => setCustomText((p) => ({ ...p, [item.id]: e.target.value }))}
                      style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b' }}
                    />

                    <button
                      type="button"
                      onClick={() => handleConfirm(item)}
                      style={{ height: '48px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600, cursor: 'pointer' }}
                    >
                      Xác nhận từ này
                    </button>
                  </>
                )}
              </article>
            ))}
          </div>
        )}
      </HoproShell>
    </RoleGuard>
  )
}
