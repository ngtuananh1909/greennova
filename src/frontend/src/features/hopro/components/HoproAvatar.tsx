interface HoproAvatarProps {
  name?: string | null
  avatarUrl?: string | null
  size?: number
}

function getInitial(name: string | null | undefined): string {
  const parts = (name ?? '').trim().split(/\s+/).filter(Boolean)
  const last = parts[parts.length - 1]
  return last ? last[0].toUpperCase() : 'H'
}

/** Circular user avatar rendering cropped DB image when present, else green initial badge. */
export function HoproAvatar({
  name,
  avatarUrl,
  size = 28,
}: HoproAvatarProps) {
  if (avatarUrl) {
    return (
      <img
        src={avatarUrl}
        alt={name ? `Ảnh đại diện ${name}` : 'Ảnh đại diện'}
        width={size}
        height={size}
        style={{
          width: `${size}px`,
          height: `${size}px`,
          borderRadius: '9999px',
          objectFit: 'cover',
          border: '1px solid #a8d1b6',
          flexShrink: 0,
          display: 'block',
        }}
      />
    )
  }

  return (
    <span
      aria-hidden="true"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: `${size}px`,
        height: `${size}px`,
        borderRadius: '9999px',
        backgroundColor: '#eaf4ed',
        color: '#1f7a3f',
        fontWeight: 700,
        fontSize: `${Math.max(12, Math.round(size * 0.45))}px`,
        flexShrink: 0,
        border: '1px solid #a8d1b6',
        lineHeight: 1,
      }}
    >
      {getInitial(name)}
    </span>
  )
}
