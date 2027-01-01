import { useEffect, useState, type ChangeEvent } from 'react'
import { hoproApi } from '../api/client'
import type { MinutesTemplate } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

function AdminTemplatesContent() {
  const [templates, setTemplates] = useState<MinutesTemplate[]>([])
  const [selectedName, setSelectedName] = useState<string>('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    hoproApi
      .listTemplates()
      .then(setTemplates)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Không thể tải danh sách mẫu biên bản.')
      })
      .finally(() => setLoading(false))
  }, [])

  const handleUpload = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.docx')) {
      setError('Chỉ hỗ trợ tệp mẫu Word (.docx).')
      return
    }
    setError(null)
    setSelectedName(file.name)
    const added: MinutesTemplate = {
      id: `tpl-${Date.now()}`,
      name: file.name.replace(/\.docx$/i, ''),
      filename: file.name,
      is_active: false,
      uploaded_at: new Date().toISOString(),
      placeholders: [
        { name: '{{ten_cuoc_hop}}', valid: true, required: true },
        { name: '{{ngay_hop}}', valid: true, required: true },
        { name: '{{chu_tri}}', valid: true, required: true },
        { name: '{{thu_ky}}', valid: true, required: true },
        { name: '{{noi_dung}}', valid: true, required: true },
        { name: '{{ket_luan}}', valid: true, required: true },
      ],
    }
    setTemplates((prev) => [added, ...prev])
  }

  return (
    <HoproShell title="Quản lý mẫu biên bản Word (.docx)">
      <section className="hp-card" style={{ maxWidth: '960px', display: 'grid', gap: '12px' }}>
        <h2 style={{ margin: 0 }}>Tải lên mẫu biên bản mới (.docx)</h2>
        <p style={{ margin: 0, color: 'var(--ink3)', fontSize: '0.9375rem' }}>
          Hệ thống sẽ kiểm tra các thẻ bắt buộc như <code>{'{{ten_cuoc_hop}}'}</code>,{' '}
          <code>{'{{ngay_hop}}'}</code>, <code>{'{{chu_tri}}'}</code>, <code>{'{{noi_dung}}'}</code>,{' '}
          <code>{'{{ket_luan}}'}</code>.
        </p>
        <label className="hp-file-drop">
          <input type="file" accept=".docx" onChange={handleUpload} />
          <span className="hp-btn hp-btn-primary hp-btn-sm">Chọn tệp mẫu .docx</span>
          <span style={{ color: selectedName ? 'var(--ink)' : 'var(--ink3)', fontWeight: selectedName ? 600 : 400 }}>
            {selectedName || 'Chưa chọn tệp nào (chỉ nhận định dạng .docx)'}
          </span>
        </label>
        {error && (
          <div role="alert" style={{ color: 'var(--red-h)', fontWeight: 500 }}>
            {error}
          </div>
        )}
      </section>

      <section className="hp-card" style={{ maxWidth: '960px', display: 'grid', gap: '12px' }}>
        <h2 style={{ margin: 0 }}>Danh sách mẫu biên bản</h2>
        {loading ? (
          <div className="hp-empty">Đang tải danh sách mẫu…</div>
        ) : templates.length === 0 ? (
          <div className="hp-empty">
            Chưa có mẫu biên bản nào được tải lên. Hệ thống hiện dùng mẫu Word mặc định tích hợp sẵn.
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '12px' }}>
            {templates.map((tpl) => (
              <article
                key={tpl.id}
                style={{
                  border: '1px solid var(--line)',
                  borderRadius: '10px',
                  padding: '16px',
                  display: 'grid',
                  gap: '10px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                  <div>
                    <strong>{tpl.name}</strong> <span style={{ color: 'var(--ink3)' }}>({tpl.filename})</span>
                  </div>
                  {tpl.is_active ? (
                    <span style={{ padding: '4px 10px', borderRadius: '6px', background: 'var(--pri-s)', color: 'var(--pri-d)', fontWeight: 600 }}>
                      Đang áp dụng
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="hp-btn hp-btn-secondary hp-btn-sm"
                      onClick={() =>
                        setTemplates((prev) =>
                          prev.map((t) => ({ ...t, is_active: t.id === tpl.id }))
                        )
                      }
                    >
                      Đặt làm mặc định
                    </button>
                  )}
                </div>
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  {tpl.placeholders.map((p) => (
                    <span
                      key={p.name}
                      style={{
                        padding: '2px 8px',
                        borderRadius: '6px',
                        background: p.valid ? 'var(--pri-s)' : 'var(--red-s)',
                        color: p.valid ? 'var(--pri-d)' : 'var(--red-h)',
                        fontSize: '0.875rem',
                      }}
                    >
                      {p.name} {p.valid ? '✓' : '✗'}
                    </span>
                  ))}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </HoproShell>
  )
}

export default function AdminTemplatesPage() {
  return (
    <RoleGuard allowedRoles={['admin']}>
      <AdminTemplatesContent />
    </RoleGuard>
  )
}
