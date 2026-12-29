import { HoproShell } from '../components/HoproShell'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { WordProvenancePopover } from '../components/WordProvenancePopover'
import type { WordSpan } from '../api/types'

const SAMPLE_SPANS: WordSpan[] = [
  { id: 'ds-1', text: 'RFCC', kind: 'doi', original_asr: 'ép xi xi', source: 'máy', confidence: 0.94 },
  { id: 'ds-2', text: '12,5 bar', kind: 'nghi', original_asr: 'mười hai phẩy năm ba', source: 'luật số', confidence: 0.45 },
  { id: 'ds-3', text: 'PV-104', kind: 'llm', original_asr: 'bê vê một linh tư', source: 'LLM đoán', confidence: 0.58 },
  { id: 'ds-4', text: '45,2 tấn/giờ', kind: 'lech', original_asr: 'bốn lăm phẩy hai', source: 'luật số', confidence: 0.6 },
  { id: 'ds-5', text: 'Dung Quất', kind: 'ok', original_asr: 'dung quất', source: 'người nói', confidence: 1 },
]

export default function DesignSystemPage() {
  return (
    <HoproShell title="HopRo Design System (PAGE-027)">
      <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
        <h2>1. Bảng màu chuẩn hopro.css</h2>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', marginTop: '12px' }}>
          {[
            ['BSR Green (--pri)', '#1f7a3f'],
            ['Primary Hover (--pri-h)', '#19663a'],
            ['Info (--blue)', '#2f3f9e'],
            ['Danger (--red)', '#c4273a'],
            ['Warning (--amb)', '#855000'],
            ['LLM Guess (--llm)', '#5b21b6'],
            ['Focus Ring', '#7fa8f5'],
            ['Dark Room (.mt)', '#16181d'],
          ].map(([name, hex]) => (
            <div key={name} style={{ border: '1px solid #e1e4ea', borderRadius: '8px', padding: '10px', minWidth: '160px' }}>
              <div style={{ height: '36px', borderRadius: '6px', background: hex }} />
              <div style={{ fontWeight: 600, marginTop: '6px', fontSize: '0.875rem' }}>{name}</div>
              <div style={{ color: '#626977', fontSize: '0.8125rem' }}>{hex}</div>
            </div>
          ))}
        </div>
      </section>

      <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
        <h2>2. Dual-Channel Word Highlights (.wd)</h2>
        <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', marginTop: '12px', fontSize: '1.0625rem' }}>
          {SAMPLE_SPANS.map((span) => (
            <WordProvenancePopover key={span.id} span={span} />
          ))}
        </div>
      </section>

      <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
        <h2>3. Audio Player &amp; Official Serif Minutes (.doc)</h2>
        <div style={{ marginTop: '12px', maxWidth: '420px' }}>
          <HoproAudioPlayer />
        </div>
        <div className="doc" style={{ marginTop: '16px', padding: '16px', border: '1px solid #c6cbd5' }}>
          <h3>BIÊN BẢN CUỘC HỌP (Thể thức .doc — Times New Roman / Tinos)</h3>
          <p>Nội dung biên bản sử dụng phông chữ có chân, bảng kẻ viền đen #333 chuẩn văn bản hành chính Việt Nam.</p>
        </div>
      </section>
    </HoproShell>
  )
}
