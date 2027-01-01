interface ConsentTransparencyCardProps {
  compact?: boolean
  retentionDays?: number
}

/**
 * First-run Vietnamese privacy & consent transparency notice per Luật 91/2025 Điều 9 & 25.
 * Reusable in voice enrollment consent and create-meeting flows.
 */
export function ConsentTransparencyCard({
  compact = false,
  retentionDays,
}: ConsentTransparencyCardProps) {
  return (
    <aside
      className={`hp-consent-card${compact ? ' is-compact' : ''}`}
      aria-label="Thông báo bảo mật và quyền riêng tư dữ liệu"
    >
      <div className="hp-consent-card-title">
        Bảo vệ dữ liệu cá nhân &amp; Minh bạch AI (Luật 91/2025 Điều 9 &amp; 25)
      </div>
      <ul className="hp-consent-card-list">
        <li>
          Dữ liệu âm thanh và đặc trưng giọng nói được xử lý, lưu trữ hoàn toàn
          trong hạ tầng nội bộ BSR — không gửi ra dịch vụ đám mây bên ngoài.
        </li>
        <li>
          {retentionDays
            ? `Bản ghi âm cuộc họp này sẽ tự động xóa vĩnh viễn sau ${retentionDays} ngày.`
            : 'Bản ghi âm cuộc họp tự động xóa theo chính sách lưu trữ (3, 7 hoặc 14 ngày).'}
        </li>
        <li>
          Thành viên có quyền xem, từ chối ghi âm hoặc xóa hồ sơ giọng nói cá
          nhân bất kỳ lúc nào trong mục <strong>Hồ sơ giọng</strong>.
        </li>
      </ul>
    </aside>
  )
}
