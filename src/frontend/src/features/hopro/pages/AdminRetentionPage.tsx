import { useEffect, useState } from 'react'
import { hoproApi } from '../api/client'
import type { AudioDeletionLog, RetentionPolicy } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

function AdminRetentionContent() {
  const [policy, setPolicy] = useState<RetentionPolicy>({
    default_days: 7,
    allow_secretary_override: true,
  })
  const [logs, setLogs] = useState<AudioDeletionLog[]>([])
  const [savedBanner, setSavedBanner] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    hoproApi
      .getRetentionPolicy()
      .then((res) => {
        setPolicy(res.policy)
        setLogs(res.logs)
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Không thể tải chính sách lưu trữ.')
      })
      .finally(() => setLoading(false))
  }, [])

  return (
    <HoproShell title="Chính sách lưu trữ &amp; Xóa ghi âm">
      {error && (
        <div role="alert" style={{ padding: '12px 16px', borderRadius: '8px', background: 'var(--red-s)', border: '1px solid var(--red-l)', color: 'var(--red-h)' }}>
          {error}
        </div>
      )}

      {savedBanner && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'var(--pri-s)', border: '1px solid var(--pri-l)', color: 'var(--pri-d)', fontWeight: 600 }}>
          Đã lưu chính sách lưu trữ âm thanh.
        </div>
      )}

      <section className="hp-card" style={{ maxWidth: '960px', display: 'grid', gap: '14px' }}>
        <h2 style={{ margin: 0 }}>Thời hạn lưu trữ mặc định</h2>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          {([3, 7, 14] as const).map((days) => (
            <label
              key={days}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                padding: '12px 18px',
                borderRadius: '8px',
                border: policy.default_days === days ? '2px solid var(--pri)' : '1px solid var(--line2)',
                background: policy.default_days === days ? 'var(--pri-s)' : '#fff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <input
                type="radio"
                className="hp-radio"
                name="retention_days"
                checked={policy.default_days === days}
                onChange={() => setPolicy((p) => ({ ...p, default_days: days }))}
              />
              {days} ngày
            </label>
          ))}
        </div>

        <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={policy.allow_secretary_override}
            onChange={(e) =>
              setPolicy((p) => ({ ...p, allow_secretary_override: e.target.checked }))
            }
            style={{ width: '20px', height: '20px', accentColor: 'var(--pri)' }}
          />
          <span>Cho thư ký chọn hạn khác khi tạo cuộc họp</span>
        </label>

        <button
          type="button"
          className="hp-btn hp-btn-primary"
          style={{ width: 'fit-content' }}
          onClick={() => setSavedBanner(true)}
        >
          Lưu chính sách
        </button>
      </section>

      <section className="hp-card" style={{ maxWidth: '960px', display: 'grid', gap: '12px' }}>
        <h2 style={{ margin: 0 }}>Nhật ký xóa âm thanh tự động (Chỉ metadata)</h2>
        <div className="hp-table-wrap" style={{ border: '1px solid var(--line)' }}>
          <table className="hp-table">
            <thead>
              <tr>
                <th>Cuộc họp</th>
                <th>Mã âm thanh</th>
                <th>Thời điểm xóa</th>
                <th>Kết quả</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={4} className="hp-empty">Đang tải nhật ký…</td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={4} className="hp-empty">Chưa có lịch sử xóa tệp ghi âm nào.</td>
                </tr>
              ) : (
                logs.map((l) => (
                  <tr key={l.id}>
                    <td style={{ fontWeight: 600 }}>{l.meeting_title}</td>
                    <td>{l.audio_id}</td>
                    <td>{l.executed_at ? new Date(l.executed_at).toLocaleString('vi-VN') : '—'}</td>
                    <td style={{ color: 'var(--pri)', fontWeight: 600 }}>{l.outcome}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </HoproShell>
  )
}

export default function AdminRetentionPage() {
  return (
    <RoleGuard allowedRoles={['admin']}>
      <AdminRetentionContent />
    </RoleGuard>
  )
}
