import { useEffect, useState } from 'react'
import { Link } from 'wouter'
import { hoproApi } from '../api/client'
import type { MinutesDocument } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

function MinutesListContent() {
  const [minutes, setMinutes] = useState<MinutesDocument[]>([])

  useEffect(() => {
    hoproApi.listMinutes().then(setMinutes).catch(() => {})
  }, [])

  return (
      <HoproShell title="Danh sách biên bản cuộc họp">
        {minutes.length === 0 ? (
          <div style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '28px', textAlign: 'center' }}>
            Chưa có biên bản nào.
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '12px' }}>
            {minutes.map((m) => (
              <article
                key={m.id}
                style={{
                  background: '#fff',
                  border: '1px solid #e1e4ea',
                  borderRadius: '10px',
                  padding: '18px 20px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '12px',
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: '1.0625rem' }}>{m.meeting_title}</div>
                  <div style={{ color: '#474d5b', fontSize: '0.9375rem' }}>
                    {m.doc_number} · Ngày {m.meeting_date} · Trạng thái: <strong>{m.status}</strong>
                  </div>
                </div>
                <Link
                  href={`/minutes/${m.id}/review`}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    height: '44px',
                    padding: '0 18px',
                    borderRadius: '8px',
                    background: '#1f7a3f',
                    color: '#fff',
                    fontWeight: 600,
                    textDecoration: 'none',
                  }}
                >
                  Mở bàn rà soát
                </Link>
              </article>
            ))}
          </div>
        )}
      </HoproShell>
  )
}

export default function MinutesListPage() {
  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <MinutesListContent />
    </RoleGuard>
  )
}
