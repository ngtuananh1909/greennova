import { useEffect, useState, type FormEvent } from 'react'
import { useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import type { DictionaryTerm, MeasurementUnit, PendingLearnedReading } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'
import { hoproStore } from '../stores/hoproStore'

import { TERM_CATEGORY_LABELS } from '../utils/labels'

function AdminTermsContent() {
  const [location] = useLocation()
  const { currentUser } = useSnapshot(hoproStore)
  const isAdmin = currentUser?.role === 'admin'
  const [tab, setTab] = useState<'terms' | 'pending' | 'units'>(
    location.includes('/pending') ? 'pending' : 'terms'
  )
  const [terms, setTerms] = useState<DictionaryTerm[]>([])
  const [pendingReadings, setPendingReadings] = useState<PendingLearnedReading[]>([])
  const [units, setUnits] = useState<MeasurementUnit[]>([])
  const [search, setSearch] = useState('')
  const [newTerm, setNewTerm] = useState('')
  const [newCategory, setNewCategory] = useState<'letter_acronym' | 'vi_acronym' | 'english' | 'proper_noun'>('vi_acronym')
  const [deletedUndo, setDeletedUndo] = useState<DictionaryTerm | null>(null)
  const [errorBanner, setErrorBanner] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    if (!currentUser) return
    const handleErr = (err: unknown) => {
      setErrorBanner(
        err instanceof Error ? err.message : 'Không thể tải dữ liệu từ điển.'
      )
    }
    hoproApi.listDictionaryTerms().then(setTerms).catch(handleErr)
    hoproApi.listPendingReadings().then(setPendingReadings).catch(handleErr)
    hoproApi.listUnits().then(setUnits).catch(handleErr)
  }, [currentUser])

  const handleAddTerm = async (e: FormEvent) => {
    e.preventDefault()
    if (!isAdmin || !newTerm.trim()) return
    setErrorBanner(null)
    try {
      const created = await hoproApi.createDictionaryTerm({
        canonical_text: newTerm.trim(),
        category: newCategory,
      })
      setTerms((prev) => [created, ...prev])
      setNewTerm('')
      setToast(`Đã thêm thuật ngữ "${created.canonical_text}".`)
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Không thể thêm thuật ngữ.')
    }
  }

  const handleDeleteTerm = async (term: DictionaryTerm) => {
    if (!isAdmin) return
    setErrorBanner(null)
    try {
      await hoproApi.deleteDictionaryTerm(term.id)
      setTerms((prev) => prev.filter((t) => t.id !== term.id))
      setDeletedUndo(term)
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Không thể xóa thuật ngữ.')
    }
  }

  const handleUndoDelete = async () => {
    if (!deletedUndo) return
    setErrorBanner(null)
    try {
      const restored = await hoproApi.restoreDictionaryTerm(deletedUndo.id)
      setTerms((prev) => [restored, ...prev])
      setDeletedUndo(null)
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Không thể hoàn tác xóa thuật ngữ.')
    }
  }

  const handleDecideReading = async (item: PendingLearnedReading, action: 'approve' | 'reject') => {
    if (!isAdmin) return
    await hoproApi.decidePendingReading(item.id, action)
    setPendingReadings((prev) => prev.filter((r) => r.id !== item.id))
    if (action === 'approve') {
      setTerms((prev) =>
        prev.map((t) =>
          t.id === item.term_id
            ? { ...t, learned_readings: [...t.learned_readings, item.heard_syllables] }
            : t
        )
      )
      setToast(`Đã duyệt cách đọc "${item.heard_syllables}" cho ${item.canonical_text}.`)
    } else {
      setToast(`Đã từ chối cách đọc "${item.heard_syllables}".`)
    }
  }

  const filteredTerms = terms.filter((t) =>
    t.canonical_text.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <HoproShell title="Từ điển thuật ngữ &amp; Cách đọc học được">
        <div style={{ display: 'flex', gap: '8px', borderBottom: '1px solid #e1e4ea', paddingBottom: '8px', flexWrap: 'wrap' }}>
          {[
            ['terms', 'Bảng thuật ngữ'],
            ['pending', `Chờ duyệt cách đọc (${pendingReadings.length})`],
            ['units', 'Đơn vị đo'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key as typeof tab)}
              style={{
                height: '42px',
                padding: '0 16px',
                borderRadius: '8px',
                border: tab === key ? '1px solid #1f7a3f' : '1px solid transparent',
                background: tab === key ? '#eaf4ed' : 'transparent',
                color: tab === key ? '#1f7a3f' : '#474d5b',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              {label}
            </button>
          ))}
        </div>

        {errorBanner && (
          <div role="alert" style={{ padding: '10px 14px', borderRadius: '8px', background: '#fdedef', border: '1px solid #f0b4bb', color: '#a51e2f', fontWeight: 500 }}>
            {errorBanner}
          </div>
        )}

        {toast && (
          <div style={{ padding: '10px 14px', borderRadius: '8px', background: '#eaf4ed', border: '1px solid #a8d1b6', color: '#17602f', fontWeight: 500 }}>
            {toast}
          </div>
        )}

        {deletedUndo && (
          <div style={{ padding: '10px 14px', borderRadius: '8px', background: '#23262e', color: '#fff', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>Đã xóa thuật ngữ &ldquo;{deletedUndo.canonical_text}&rdquo;.</span>
            <button type="button" onClick={handleUndoDelete} style={{ border: 0, background: 'none', color: '#9ee0b4', fontWeight: 600, cursor: 'pointer' }}>
              Hoàn tác
            </button>
          </div>
        )}

        {tab === 'terms' && (
          <div style={{ display: 'grid', gap: '14px' }}>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
              <input
                type="search"
                className="hp-input"
                placeholder="Tìm thuật ngữ…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                style={{ minWidth: '220px', flex: '1 1 220px', maxWidth: '320px' }}
              />
              {isAdmin && (
                <form onSubmit={handleAddTerm} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                  <input
                    className="hp-input"
                    placeholder="Thuật ngữ mới…"
                    value={newTerm}
                    onChange={(e) => setNewTerm(e.target.value)}
                  />
                  <select
                    aria-label="Nhóm thuật ngữ"
                    className="hp-select"
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value as 'letter_acronym' | 'vi_acronym' | 'english' | 'proper_noun')}
                    style={{ minWidth: '200px' }}
                  >
                    <option value="vi_acronym">Viết tắt tiếng Việt</option>
                    <option value="letter_acronym">Viết tắt từng chữ cái</option>
                    <option value="english">Thuật ngữ tiếng Anh</option>
                    <option value="proper_noun">Tên riêng</option>
                  </select>
                  <button type="submit" className="hp-btn hp-btn-primary">
                    + Thêm
                  </button>
                </form>
              )}
            </div>

            <div className="hp-table-wrap">
              <table className="hp-table">
                <thead>
                  <tr>
                    <th>Thuật ngữ</th>
                    <th>Nhóm</th>
                    <th>Biến thể phát âm</th>
                    <th>Cách đọc học được</th>
                    {isAdmin && <th>Thao tác</th>}
                  </tr>
                </thead>
                <tbody>
                  {filteredTerms.length === 0 ? (
                    <tr>
                      <td colSpan={isAdmin ? 5 : 4} className="hp-empty">
                        Chưa có thuật ngữ nào trong từ điển. Hãy thêm thuật ngữ mới ở trên.
                      </td>
                    </tr>
                  ) : (
                    filteredTerms.map((t) => (
                      <tr key={t.id}>
                        <td style={{ fontWeight: 600 }}>{t.canonical_text}</td>
                        <td>{TERM_CATEGORY_LABELS[t.category] ?? t.category}</td>
                        <td style={{ color: 'var(--ink2)' }}>{t.phonetic_variants.join(', ') || '—'}</td>
                        <td style={{ color: 'var(--pri)' }}>{t.learned_readings.join(', ') || '—'}</td>
                        {isAdmin && (
                          <td>
                            <button type="button" className="hp-btn hp-btn-danger hp-btn-sm" onClick={() => handleDeleteTerm(t)}>
                              Xóa
                            </button>
                          </td>
                        )}
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'pending' && (
          <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '18px', display: 'grid', gap: '12px' }}>
            <h2 style={{ margin: 0 }}>Hàng đợi cách đọc tự học</h2>
            <p style={{ margin: 0, color: '#626977' }}>
              Chỉ lưu chuỗi âm tiết văn bản, tuyệt đối không lưu âm thanh cuộc họp.
            </p>
            {pendingReadings.length === 0 ? (
              <div style={{ padding: '20px', textAlign: 'center', color: '#626977' }}>
                Chưa có cách đọc học được chờ duyệt.
              </div>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ background: '#f8f9fb', borderBottom: '1px solid #e1e4ea', textAlign: 'left' }}>
                    <th style={{ padding: '10px 14px' }}>Thuật ngữ gốc</th>
                    <th style={{ padding: '10px 14px' }}>Âm tiết ASR nghe được (Chỉ văn bản)</th>
                    <th style={{ padding: '10px 14px' }}>Số lần gặp</th>
                    {isAdmin && <th style={{ padding: '10px 14px' }}>Duyệt</th>}
                  </tr>
                </thead>
                <tbody>
                  {pendingReadings.map((r) => (
                    <tr key={r.id} style={{ borderBottom: '1px solid #e1e4ea' }}>
                      <td style={{ padding: '10px 14px', fontWeight: 600 }}>{r.canonical_text}</td>
                      <td style={{ padding: '10px 14px' }}>&ldquo;{r.heard_syllables}&rdquo;</td>
                      <td style={{ padding: '10px 14px', fontWeight: 600 }}>{r.hit_count}</td>
                      {isAdmin && (
                        <td style={{ padding: '10px 14px', display: 'flex', gap: '8px' }}>
                          <button type="button" onClick={() => handleDecideReading(r, 'approve')} style={{ height: '36px', padding: '0 12px', borderRadius: '6px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}>
                            Duyệt
                          </button>
                          <button type="button" onClick={() => handleDecideReading(r, 'reject')} style={{ height: '36px', padding: '0 12px', borderRadius: '6px', border: '1px solid #f0b4bb', background: '#fff', color: '#c4273a' }}>
                            Từ chối
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}

        {tab === 'units' && (
          <section className="hp-card">
            <div className="hp-table-wrap" style={{ border: '1px solid var(--line)' }}>
              <table className="hp-table">
                <thead>
                  <tr>
                    <th>Ký hiệu</th>
                    <th>Tên tiếng Việt</th>
                    <th>Cách đọc khẩu ngữ</th>
                  </tr>
                </thead>
                <tbody>
                  {units.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="hp-empty">
                        Chưa có đơn vị đo nào được khai báo.
                      </td>
                    </tr>
                  ) : (
                    units.map((u) => (
                      <tr key={u.id}>
                        <td style={{ fontWeight: 600 }}>{u.symbol}</td>
                        <td>{u.name_vi}</td>
                        <td style={{ color: 'var(--ink2)' }}>{u.spoken_forms.join(', ')}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </HoproShell>
  )
}

export default function AdminTermsPage() {
  return (
    <RoleGuard allowedRoles={['admin', 'secretary', 'chair']}>
      <AdminTermsContent />
    </RoleGuard>
  )
}
