import { useEffect, useState } from 'react'
import { Link, useParams } from 'wouter'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

const PIPELINE_STEPS = [
  'Chuẩn hóa số liệu & đơn vị đo (luật số)',
  'Rà soát ngữ cảnh & gán từ chuyên ngành (LLM)',
  'Tổng hợp dự thảo biên bản hành chính (.doc)',
  'Đối chiếu chéo lời nói – biên bản (Cross-check)',
]

export default function MeetingProcessingPage() {
  const { id } = useParams<{ id: string }>()
  const [completedSteps, setCompletedSteps] = useState(4)

  useEffect(() => {
    const t = setTimeout(() => setCompletedSteps(4), 300)
    return () => clearTimeout(t)
  }, [])

  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <HoproShell title="Xử lý sau cuộc họp">
        <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '24px', maxWidth: '680px', display: 'grid', gap: '14px' }}>
          <h2>Tiến trình AI ({completedSteps}/{PIPELINE_STEPS.length})</h2>
          <ol style={{ display: 'grid', gap: '10px', paddingLeft: '20px', listStyle: 'decimal' }}>
            {PIPELINE_STEPS.map((label, idx) => (
              <li key={label} style={{ color: idx < completedSteps ? '#1f7a3f' : '#626977', fontWeight: idx < completedSteps ? 600 : 400 }}>
                {label} {idx < completedSteps ? '✓' : '…'}
              </li>
            ))}
          </ol>

          {completedSteps === PIPELINE_STEPS.length && (
            <div style={{ background: '#eaf4ed', border: '1px solid #a8d1b6', borderRadius: '10px', padding: '16px', display: 'grid', gap: '8px' }}>
              <strong style={{ color: '#17602f' }}>Dự thảo biên bản đã sẵn sàng!</strong>
              <p style={{ margin: 0, color: '#1a1d24' }}>
                Phát hiện: <strong>1 từ LLM đoán</strong> cần thư ký duyệt, <strong>1 điểm lệch lời nói</strong>, <strong>1 chuyển đổi luật số</strong>.
              </p>
              <div style={{ display: 'flex', gap: '10px', marginTop: '4px' }}>
                <Link
                  href="/minutes/min-001/review"
                  style={{ display: 'inline-flex', alignItems: 'center', height: '44px', padding: '0 18px', borderRadius: '8px', background: '#1f7a3f', color: '#fff', fontWeight: 600, textDecoration: 'none' }}
                >
                  Mở bàn rà soát biên bản
                </Link>
                <Link
                  href={`/meetings/${id ?? 'mtg-bsr-001'}`}
                  style={{ display: 'inline-flex', alignItems: 'center', height: '44px', padding: '0 18px', borderRadius: '8px', border: '1px solid #c6cbd5', color: '#1a1d24', textDecoration: 'none' }}
                >
                  Về chi tiết cuộc họp
                </Link>
              </div>
            </div>
          )}
        </section>
      </HoproShell>
    </RoleGuard>
  )
}
