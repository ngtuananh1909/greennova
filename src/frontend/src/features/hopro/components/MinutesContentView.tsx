import type { MinutesContentJson } from '../api/types'

export function MinutesContentView({
  content,
}: {
  content: MinutesContentJson | string | null | undefined
}) {
  if (!content) {
    return (
      <p style={{ color: '#626977', fontStyle: 'italic' }}>
        Chưa có nội dung biên bản.
      </p>
    )
  }

  if (typeof content === 'string') {
    return (
      <div style={{ whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>{content}</div>
    )
  }

  const sections = Array.isArray(content.sections) ? content.sections : []
  const conclusions = Array.isArray(content.conclusions) ? content.conclusions : []

  return (
    <div style={{ display: 'grid', gap: '14px', lineHeight: 1.6 }}>
      {content.summary && (
        <div>
          <h3 style={{ margin: '0 0 6px' }}>Tóm tắt</h3>
          <p style={{ margin: 0 }}>{content.summary}</p>
        </div>
      )}

      {sections.map((sec, idx) => {
        const heading = sec.title ?? sec.heading
        const body = sec.body ?? sec.content ?? ''
        return (
          <div key={idx}>
            {heading && <h3 style={{ margin: '0 0 6px' }}>{heading}</h3>}
            {body && (
              <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{body}</p>
            )}
          </div>
        )
      })}

      {conclusions.length > 0 && (
        <div>
          <h3 style={{ margin: '0 0 6px' }}>Kết luận</h3>
          <ol style={{ margin: 0, paddingLeft: '20px', display: 'grid', gap: '6px' }}>
            {conclusions.map((c, idx) => (
              <li key={c.id ?? idx}>
                <span>{c.content}</span>
                {(c.assignee || c.due_date) && (
                  <span style={{ color: '#626977', fontSize: '0.875rem' }}>
                    {' '}
                    ({[c.assignee, c.due_date].filter(Boolean).join(' · ')})
                  </span>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )
}
