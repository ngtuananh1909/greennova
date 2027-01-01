import { Link } from 'wouter'
import { HoproShell } from '../components/HoproShell'

const LANES = [
  {
    role: 'Người dự',
    steps: [
      { label: 'Đăng nhập', to: '/login' },
      { label: 'Trang chủ', to: '/home' },
      { label: 'Đồng ý thu giọng', to: '/voice/consent' },
      { label: 'Ghi âm 13 câu giọng nói', to: '/voice/enroll' },
      { label: 'Hồ sơ giọng nói cá nhân', to: '/voice/profile' },
      { label: 'Việc của tôi (xác nhận từ nghi ngờ)', to: '/pending-words' },
      { label: 'Tài khoản & Cỡ chữ', to: '/account' },
    ],
  },
  {
    role: 'Thư ký',
    steps: [
      { label: 'Danh sách cuộc họp', to: '/meetings' },
      { label: 'Tạo cuộc họp 3 bước', to: '/meetings/new' },
      { label: 'Danh sách biên bản', to: '/minutes' },
      { label: 'Từ điển thuật ngữ', to: '/admin/terms' },
    ],
  },
  {
    role: 'Chủ trì & Quản trị viên',
    steps: [
      { label: 'Ký duyệt biên bản', to: '/signing' },
      { label: 'Quản lý từ điển & đơn vị đo', to: '/admin/terms' },
      { label: 'Chờ duyệt cách đọc tự học', to: '/admin/terms/pending' },
      { label: 'Quản lý tài khoản', to: '/admin/accounts' },
      { label: 'Mẫu biên bản Word', to: '/admin/templates' },
      { label: 'Chính sách lưu trữ ghi âm', to: '/admin/retention' },
    ],
  },
]

export default function DocsFlowsPage() {
  return (
    <HoproShell
      title="Sơ đồ luồng sử dụng HopRo"
      actions={
        <span
          style={{
            padding: '4px 10px',
            borderRadius: '6px',
            background: 'var(--amb-s)',
            color: 'var(--amb)',
            fontSize: '0.8125rem',
            fontWeight: 600,
          }}
        >
          Tài liệu nội bộ
        </span>
      }
    >
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '16px' }}>
        {LANES.map((lane) => (
          <section key={lane.role} className="hp-card">
            <h2 style={{ color: 'var(--pri)', marginTop: 0, marginBottom: '12px' }}>{lane.role}</h2>
            <ol style={{ display: 'flex', flexDirection: 'column', gap: '8px', paddingLeft: '18px', listStyle: 'decimal', margin: 0 }}>
              {lane.steps.map((s) => (
                <li key={`${lane.role}-${s.to}`}>
                  <Link href={s.to} className="hp-link">
                    {s.label}
                  </Link>
                </li>
              ))}
            </ol>
          </section>
        ))}
      </div>
      <section className="hp-card" style={{ maxWidth: '720px' }}>
        <p style={{ margin: 0, color: 'var(--ink2)' }}>
          Các màn hình theo từng cuộc họp (<strong>Phòng chờ</strong>, <strong>Phòng họp trực tiếp</strong>,{' '}
          <strong>Bảng điều khiển Thư ký</strong>, <strong>Tiến trình xử lý</strong> và{' '}
          <strong>Rà soát biên bản</strong>) được mở trực tiếp từ trang{' '}
          <Link href="/meetings" className="hp-link">
            Danh sách cuộc họp
          </Link>{' '}
          hoặc{' '}
          <Link href="/minutes" className="hp-link">
            Danh sách biên bản
          </Link>
          .
        </p>
      </section>
    </HoproShell>
  )
}
