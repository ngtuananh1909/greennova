import { useState } from 'react'
import { useLocation } from 'wouter'
import { HoproShell } from '../components/HoproShell'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { hoproStore } from '../stores/hoproStore'

const SENTENCES = [
  'Hôm nay phân xưởng RFCC vận hành ổn định ở công suất định mức.',
  'Đề nghị kiểm tra lại áp suất tại bồn chứa khu vực cảng Dung Quất.',
  'Sản lượng xăng dầu xuất bán trong tuần đạt kế hoạch đề ra.',
  'Cần theo dõi chặt chẽ nồng độ khí H2S khi bảo dưỡng tổng thể.',
  'Các đơn vị phối hợp trao đổi thông tin kịp thời qua hệ thống nội bộ.',
  'Lưu lượng hơi nước cung cấp cho tháp chưng cất cần giữ ổn định.',
  'Ban an toàn môi trường rà soát quy trình phòng cháy chữa cháy.',
  'Nhiên liệu đầu vào được kiểm soát chất lượng trước khi đưa vào lò.',
  'Nhân sự ca trực lưu ý ghi nhận đầy đủ thông số máy nén khí.',
  'Hệ thống điện tự dùng đạt công suất mười hai mega-oát.',
  'Các thiết bị đo lường cần hiệu chuẩn đúng chu kỳ quy định.',
  'Tổ vận hành thực hiện kiểm tra van điều áp trước khi bàn giao ca.',
  'Báo cáo tổng kết tiêu hao năng lượng sẽ hoàn thành trong chiều nay.',
]

export default function VoiceEnrollPage() {
  const [, navigate] = useLocation()
  const [index, setIndex] = useState(0)
  const [round, setRound] = useState<1 | 2>(1)
  const [recording, setRecording] = useState(false)
  const [recorded, setRecorded] = useState(false)
  const [tooQuiet, setTooQuiet] = useState(false)
  const [confirmExit, setConfirmExit] = useState(false)
  const [completed, setCompleted] = useState(false)

  const total = round === 1 ? 13 : 20
  const currentNum = index + 1

  const handleStopRecord = () => {
    setRecording(false)
    setRecorded(true)
    setTooQuiet(false)
  }

  const handleSubmitSentence = () => {
    if (currentNum < 13) {
      setIndex((i) => i + 1)
      setRecorded(false)
      return
    }
    if (round === 1) {
      setRound(2)
      setCompleted(true)
      if (hoproStore.currentUser) {
        hoproStore.currentUser = { ...hoproStore.currentUser, voice_enrolled: true }
      }
    }
  }

  if (completed) {
    return (
      <HoproShell title="Hoàn tất ghi danh giọng nói">
        <div
          style={{
            background: '#eaf4ed',
            border: '1px solid #a8d1b6',
            borderRadius: '10px',
            padding: '24px',
            maxWidth: '640px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
          }}
        >
          <h2 style={{ color: '#17602f', margin: 0 }}>Ghi danh thành công 13/13 nhóm âm!</h2>
          <p style={{ margin: 0, color: '#1a1d24' }}>
            Hồ sơ giọng nói của bạn đã được kích hoạt để phục vụ nhận dạng trong các cuộc họp BSR.
          </p>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              type="button"
              onClick={() => navigate('/voice/profile')}
              style={{
                height: '44px',
                padding: '0 18px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
              }}
            >
              Xem hồ sơ 13 nhóm âm
            </button>
            <button
              type="button"
              onClick={() => navigate('/home')}
              style={{
                height: '44px',
                padding: '0 18px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
              }}
            >
              Về trang chủ
            </button>
          </div>
        </div>
      </HoproShell>
    )
  }

  return (
    <HoproShell
      title={`Ghi danh giọng nói (${currentNum}/${total})`}
      actions={
        <button
          type="button"
          onClick={() => setConfirmExit(true)}
          style={{
            height: '40px',
            padding: '0 14px',
            borderRadius: '8px',
            border: '1px solid #c6cbd5',
            background: '#fff',
          }}
        >
          Thoát giữa chừng
        </button>
      }
    >
      <div style={{ maxWidth: '720px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {/* Progress bar */}
        <div style={{ height: '6px', borderRadius: '3px', background: '#e4e7ec', overflow: 'hidden' }}>
          <div
            style={{
              width: `${Math.round((currentNum / 13) * 100)}%`,
              height: '100%',
              background: '#1f7a3f',
            }}
          />
        </div>

        {/* 30px enrollment sentence card (target words never highlighted) */}
        <div
          style={{
            background: '#fff',
            border: '1px solid #e1e4ea',
            borderRadius: '12px',
            padding: '28px',
            fontSize: '1.875rem',
            fontWeight: 600,
            lineHeight: 1.35,
            color: '#1a1d24',
          }}
        >
          {SENTENCES[index % SENTENCES.length]}
        </div>

        {/* Live audio level meter (.lv) */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span style={{ color: '#474d5b', fontSize: '0.9375rem' }}>Mức âm lượng:</span>
          <div className="lv" style={{ display: 'flex', gap: '4px' }}>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((bar) => (
              <span
                key={bar}
                style={{
                  width: '6px',
                  height: '20px',
                  borderRadius: '2px',
                  background: recording && bar <= 6 ? '#1f7a3f' : '#d8dce3',
                }}
              />
            ))}
          </div>
          <button
            type="button"
            onClick={() => setTooQuiet(true)}
            style={{
              marginLeft: 'auto',
              background: 'none',
              border: 0,
              color: '#626977',
              fontSize: '0.8125rem',
              textDecoration: 'underline',
              cursor: 'pointer',
            }}
          >
            Mô phỏng tiếng nhỏ
          </button>
        </div>

        {tooQuiet && (
          <div
            role="alert"
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              color: '#a51e2f',
              fontWeight: 500,
            }}
          >
            Tiếng quá nhỏ. Vui lòng đưa micro lại gần hơn và đọc lại câu này.
          </div>
        )}

        {recorded && <HoproAudioPlayer label="Nghe lại câu vừa đọc" durationLabel="00:04" />}

        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          {!recording ? (
            <button
              type="button"
              onClick={() => {
                setRecording(true)
                setTooQuiet(false)
              }}
              style={{
                height: '52px',
                padding: '0 22px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
              }}
            >
              {recorded ? 'Ghi âm lại' : 'Bắt đầu đọc'}
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStopRecord}
              style={{
                height: '52px',
                padding: '0 22px',
                borderRadius: '8px',
                border: 0,
                background: '#c4273a',
                color: '#fff',
                fontWeight: 600,
              }}
            >
              Dừng ghi âm
            </button>
          )}

          {recorded && (
            <button
              type="button"
              onClick={handleSubmitSentence}
              style={{
                height: '52px',
                padding: '0 22px',
                borderRadius: '8px',
                border: 0,
                background: '#19663a',
                color: '#fff',
                fontWeight: 600,
              }}
            >
              {currentNum < 13 ? 'Xác nhận & Câu tiếp theo' : 'Hoàn tất ghi danh'}
            </button>
          )}
        </div>

        {confirmExit && (
          <div
            role="dialog"
            style={{
              background: '#fff',
              border: '1px solid #c6cbd5',
              borderRadius: '10px',
              padding: '16px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <span>Thoát giữa chừng sẽ chưa lưu hồ sơ giọng nói. Bạn chắc chắn muốn thoát?</span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                onClick={() => navigate('/home')}
                style={{
                  height: '40px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                }}
              >
                Thoát
              </button>
              <button
                type="button"
                onClick={() => setConfirmExit(false)}
                style={{
                  height: '40px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  background: '#fff',
                }}
              >
                Ở lại đọc tiếp
              </button>
            </div>
          </div>
        )}
      </div>
    </HoproShell>
  )
}
