# Hồ sơ giải pháp BSR05 – Bản Quảng Ngãi, 13 nhóm âm, thuật ngữ và tiếng Anh

Dec 22, 2026 · @Huy

| Thông tin bìa | Nội dung |
| --- | --- |
| Tên dự án (tên tạm) | **HọpRõ – Ứng dụng họp nội bộ hiểu giọng Quảng Ngãi** |
| Lĩnh vực | Chuyển đổi số và trí tuệ nhân tạo |
| Bảng dự thi | Bảng B – Sản phẩm hiện hữu/Prototype |
| Bài toán của BSR | BSR05 – AI nhận dạng giọng nói và chuyển thành văn bản trong các cuộc họp |
| Nhóm thực hiện | Nhóm điền, tối đa 5 người |

**Trạng thái ngày 22/12/2026:** đã xong thiết kế và hai thử nghiệm trên chữ. Chưa có phần mềm chạy, chưa đo trên giọng thật. Phần thuật ngữ, tiếng Anh, đánh dấu và sửa sau họp mới là thiết kế. Những chỗ này ghi rõ “chưa thực hiện” ở Phần VII và cần cập nhật trước khi nộp.

## Phần I. Tóm tắt dự án

**Vấn đề.** Cuộc họp tại BSR có người từ nhiều vùng miền, trong đó giọng Quảng Ngãi rất phổ biến. Thư ký ghi tay nên khó đủ ý và mất thời gian làm biên bản. Công cụ gỡ băng có sẵn dễ viết sai giọng Quảng Ngãi, vì nhiều âm khác nhau được phát âm gần giống nhau: “cuối tháng” thành “cúi tháng”, “nghĩ” thành “nghỉ”. Họp kỹ thuật còn có từ viết tắt đọc theo nhiều kiểu, từ tiếng Anh xen giữa câu và nhiều số liệu. Máy nghe tiếng Việt dễ viết những chỗ này thành âm tiết vô nghĩa.

**Giải pháp.** HọpRõ là ứng dụng họp trên web, dùng tương tự Google Meet nhưng chạy trên máy chủ nội bộ. Thư ký hoặc chủ trì tạo cuộc họp, người được mời vào bằng tài khoản của mình. Hệ thống thu riêng tiếng của từng người, gỡ băng có gợi ý thuật ngữ, sửa lỗi giọng theo hồ sơ của đúng người đó, và đánh dấu những đoạn nghi là từ viết tắt, tiếng Anh hoặc số. Sau họp, luật cố định đổi số, ngày và đơn vị, LLM sửa các đoạn đã đánh dấu, rồi hệ thống mới soạn biên bản nháp từ bản đã sửa.

**Điểm mới.** Mỗi người đọc 13 câu một lần để hệ thống đo họ thực sự nhập những âm nào. Kết quả là một hồ sơ giọng gồm 13 xác suất, ứng với 13 nhóm âm của giọng Quảng Ngãi, đọc và kiểm tra được bằng mắt. Bảng thuật ngữ học dần: thuật ngữ nào được xác nhận thì được lưu kèm chuỗi âm tiết máy đã nghe, nên bảng học được cách chính người ở BSR đọc nó, kể cả giọng Quảng Ngãi. LLM chỉ sửa đoạn đã đánh dấu; từ nó đoán ngoài danh sách phải có người duyệt.

**Mức độ hoàn thiện.** Trên văn bản mô phỏng giọng Quảng Ngãi, bộ so âm khôi phục đúng 97,6% số từ bị nhập âm và đổi sai 0,46% số từ dễ nhầm. Con số này chưa đo trên giọng thật. Phần thuật ngữ, tiếng Anh, đánh dấu và sửa sau họp chưa thử.

**Tính khả thi.** Các thành phần chính là mã nguồn mở và chạy được trên một máy có GPU. Phần gọi họp dùng nền LiveKit có sẵn, nên nhóm tập trung vào giọng Quảng Ngãi, thuật ngữ và biên bản.

**Giá trị.** Thư ký chuyển từ ghi chép sang kiểm tra. Mọi kết luận nghe lại được đoạn ghi gốc cho đến khi âm thanh bị xóa. Âm thanh không rời máy chủ của BSR.

**Bước tiếp theo.** Làm bản chạy được trước 31/01/2027, đo trên 19 người thuộc bốn nhóm giọng, rồi họp mô phỏng để đo toàn hệ thống.

## Phần II. Lĩnh vực dự thi, vấn đề và nhu cầu thực tiễn

### 2.1. Lĩnh vực dự thi và sự gắn kết với chủ đề

Dự án thuộc lĩnh vực **Chuyển đổi số và trí tuệ nhân tạo**. Sản phẩm số hóa một việc hằng ngày của doanh nghiệp năng lượng: ghi lại, tra cứu và theo dõi quyết định trong cuộc họp. Hệ thống dùng mô hình nhỏ, chạy tại chỗ và không cần dịch vụ đám mây.

### 2.2. Vấn đề cần giải quyết

[Đề BSR05](https://greenova.tdtu.vn/bai-toan/bsr05) nêu ba khó khăn: thư ký ghi chép thủ công, khó ghi đầy đủ, và tốn thời gian hoàn thiện biên bản. Phần khó nhất về kỹ thuật là khác biệt phát âm, đặc biệt là giọng Quảng Ngãi. Đề không nhắc đến thuật ngữ hay tiếng Anh, nhưng biên bản họp kỹ thuật sai từ viết tắt hay số liệu thì khó dùng, nên nhóm xử lý cả phần này.

Có sáu nguồn lỗi cần xử lý cùng lúc:

| Nguồn lỗi | Biểu hiện | Cách HọpRõ xử lý |
| --- | --- | --- |
| Nhập âm | “cuối tháng” bị ghi thành “cúi tháng”, “nghĩ” thành “nghỉ” | Hồ sơ giọng và bộ so âm |
| Âm thanh phòng họp | Mic xa, tiếng ồn, nói chồng | Mỗi người một kênh riêng |
| Từ viết tắt, thuật ngữ, tên riêng | RFCC đọc thành “e-rờ ép xê xê” hoặc “a ép xi xi”, máy ghi đúng chuỗi âm đó | Bảng thuật ngữ có nhiều cách đọc, gợi ý khi giải mã, cách đọc theo hồ sơ giọng |
| Tiếng Anh xen giữa câu | Ví dụ “shutdown” có thể bị ghi thành âm tiết Việt như “sắt đao” | Đánh dấu đoạn lạ, LLM sửa sau họp, lưu dạng phiên âm làm một cách đọc |
| Số, ngày, đơn vị | “chín mươi lăm phần trăm” thay cho 95% | Luật cố định đổi sang chữ số, đối chiếu biên bản với đoạn gốc |
| Thiếu giọng thật để kiểm chứng | Không biết hệ thống đúng đến đâu | Thu giọng có đồng ý, đo theo bốn nhóm giọng và đo riêng thuật ngữ |

Số liệu công khai cho thấy cả giọng và chất lượng âm thanh đều quan trọng:

- Trên bộ ViMD, PhoWhisper bản base sai [15,0% với giọng Bắc, 17,9% với giọng Nam và 24,2% với giọng Trung](https://arxiv.org/html/2410.03458v1).
- Trên bộ tổng đài khó nghe, Gipformer 1.5 sai [26,24% với giọng Bắc và 33,31% với giọng Trung](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt). Giọng Bắc trên âm thanh xấu vẫn sai hơn một phần tư, nên thu từng người riêng là điều kiện cần.

### 2.3. Đối tượng sử dụng và nhu cầu

| Đối tượng | Nhu cầu |
| --- | --- |
| Thư ký cuộc họp | Bớt ghi tay, có biên bản nháp để kiểm tra |
| Chủ trì | Kết luận được ghi đúng, ký nhanh |
| Người dự họp | Lời của mình được ghi đúng, biết mình được giao việc gì |
| Bộ phận công nghệ thông tin | Chạy nội bộ, dễ quản lý, xóa dữ liệu đúng hạn |

Nhu cầu trên lấy từ đề bài. **Khảo sát người dùng: chưa thực hiện.** Nhóm dự kiến phỏng vấn ít nhất 5 thư ký hoặc nhân viên hành chính trong tháng 01/2027, và hỏi thêm cuộc họp thường dùng những từ viết tắt, từ tiếng Anh nào.

### 2.4. Giải pháp hiện có và khoảng trống

| Giải pháp | Làm tốt | Còn thiếu với BSR |
| --- | --- | --- |
| [Google Meet](https://workspaceupdates.googleblog.com/2026/12/take-notes-for-me-and-meeting-transcripts-in-Google-Meet-expand-to-25-languages.html) | Gọi họp ổn định; gỡ băng tiếng Việt từ tháng 12/2026 | Xử lý trên đám mây; phần đã đọc không nói về giọng địa phương |
| [VAIS](https://bavutex.baria-vungtau.gov.vn/tin-tuc/vais-giai-phap-go-bang-cuoc-hop-tu-dong.html) | Gỡ băng họp tiếng Việt, từng thử nghiệm tại Quốc hội | Tự công bố giọng Trung đúng 85–90%, thấp nhất trong ba miền; không tách riêng Quảng Ngãi |
| [Secure Meet AI+](https://vnexpress.net/secure-meet-ai-4913166.html) | Chạy trên máy chủ riêng | Phần đã đọc không nói về giọng địa phương |
| [MISA AMIS OneAI](https://amis.misa.vn/tinh-nang-moi-san-pham/tinh-nang-amis-oneai/) | Tạo biên bản và việc cần làm | Không nêu kết quả theo giọng |

Nhóm chưa tìm thấy sản phẩm nào vừa chạy nội bộ, vừa xử lý riêng giọng Quảng Ngãi, vừa công bố độ đúng theo từng nhóm giọng.

## Phần III. Mô tả giải pháp và cơ sở khoa học, công nghệ

### 3.1. Mô tả sản phẩm

HọpRõ là một phòng họp trên web. Đầu vào là tiếng nói của từng người và tài liệu cuộc họp. Đầu ra là biên bản Word hoặc PDF đã được duyệt, kèm danh sách kết luận.

| Vai trò | Làm được gì |
| --- | --- |
| Người dự | Đọc câu mẫu một lần, vào họp, xác nhận câu của mình, xem và xóa hồ sơ giọng |
| Thư ký | Tạo cuộc họp, bấm bắt đầu, đánh dấu kết luận, nghe lại chỗ còn nghi, duyệt từ do LLM đoán, duyệt biên bản |
| Chủ trì | Tạo cuộc họp, ký biên bản |
| Quản trị | Quản lý tài khoản, bảng thuật ngữ và các cách đọc chờ duyệt, mẫu biên bản, hạn xóa âm thanh |

Ứng dụng có hai chế độ, vì phần lớn cuộc họp diễn ra trong một phòng:

- **Cùng phòng:** mỗi người đặt điện thoại hoặc máy tính trước mặt. Mọi máy tắt loa để không bị hú. Với mỗi câu, máy chủ chỉ giữ kênh nghe rõ nhất.
- **Từ xa:** hoạt động như một cuộc gọi họp thông thường.

Phạm vi bản dự thi:

| Có trong bản dự thi | Để sau cuộc thi |
| --- | --- |
| Tạo cuộc họp, mời, vào họp, đồng ý ghi âm | Lịch họp định kỳ, nối với email và e-office |
| Tiếng, hình, chia sẻ màn hình (dùng sẵn của LiveKit) | Ứng dụng cài riêng trên iPhone và Android |
| Hồ sơ giọng, gỡ băng, sửa lỗi nhập âm theo 13 nhóm | Dạy thêm mô hình cho lỗi ngoài 13 nhóm âm và từ địa phương |
| Bảng thuật ngữ nhiều cách đọc, gợi ý khi giải mã, đánh dấu đoạn đặc biệt | Mô hình nghe tiếng Anh riêng |
| Luật đổi số, ngày, đơn vị; LLM sửa đoạn đã đánh dấu; bảng thuật ngữ học dần | Tinh chỉnh dần mô hình nghe bằng câu người nói đã xác nhận |
| Đánh dấu kết luận, xác nhận câu, biên bản Word và PDF | Nhắc hạn công việc, tìm kiếm xuyên các cuộc họp |
| Xóa âm thanh đúng hạn | Nhiều máy chủ, nhiều phòng ban |

### 3.2. Quy trình hoạt động

![Diagram: Biên bản được soạn từ bản gỡ băng đã sửa (Quy trình vận hành · 7 giai đoạn, 4 vai trò)](images/chart-09f80a18aa60f824.png)

+ Người dự · Hệ thống · Thư ký · Chủ trì
+ Một lần
  + Đọc 13 câu mẫu · đọc thêm nếu cần (Người dự)
  + Lập hồ sơ giọng · rồi xóa bản thu (Hệ thống)
+ Trước họp
  + Tạo cuộc họp · mời, nạp tài liệu (Thư ký)
  + Lấy thuật ngữ · sinh cách đọc, mời (Hệ thống)
+ Vào họp
  + Vào họp, đồng ý · rồi mic mới mở (Người dự)
  + Bấm Bắt đầu · khi đã đủ người (Thư ký)
+ Trong họp
  + Nói bình thường · mỗi người một kênh (Người dự)
  + Gỡ băng, sửa âm · đánh dấu viết tắt, số (Hệ thống)
  + Đánh dấu kết luận · chưa cần sửa chữ (Thư ký)
+ Sau họp
  + Sửa đoạn đánh dấu (highlighted) · luật số, LLM; rồi soạn (Hệ thống)
  + Xác nhận câu mình · chỉ câu vẫn còn nghi (Người dự)
+ Duyệt
  + Cập nhật · hồ sơ giọng, thuật ngữ (Hệ thống)
  + Nghe lại, duyệt · chỗ sót, từ LLM đoán (Thư ký)
  + Ký biên bản · xuất Word, PDF (Chủ trì)
+ Kết thúc
  + Xóa âm thanh · kể cả khi chưa ký (Hệ thống)
+ Đọc 13 câu mẫu → Lập hồ sơ giọng
+ Tạo cuộc họp → Lấy thuật ngữ
+ Lấy thuật ngữ → Vào họp, đồng ý
+ Vào họp, đồng ý → Bấm Bắt đầu
+ Vào họp, đồng ý → Nói bình thường
+ Bấm Bắt đầu → Đánh dấu kết luận
+ Nói bình thường → Gỡ băng, sửa âm
+ Gỡ băng, sửa âm → Đánh dấu kết luận
+ Đánh dấu kết luận → Sửa đoạn đánh dấu
+ Sửa đoạn đánh dấu → Xác nhận câu mình
+ Xác nhận câu mình → Cập nhật
+ Cập nhật → Nghe lại, duyệt
+ Nghe lại, duyệt → Ký biên bản
+ Ký biên bản → Xóa âm thanh

1. **Lập hồ sơ giọng, một lần duy nhất.** Mọi người đọc 13 câu, khoảng 65 giây. Nhóm âm nào có dấu hiệu bị nhập thì đọc thêm 2 câu. Ai chưa đọc vẫn họp được, nhưng máy không tự đổi chữ của họ.
2. **Tạo cuộc họp.** Thư ký hoặc chủ trì đặt tên, giờ, chế độ, mời người dự và nạp tài liệu. Hệ thống lấy tên riêng, thuật ngữ và từ viết tắt từ tài liệu, ghép với bảng thuật ngữ BSR, sinh cách đọc theo hồ sơ của từng người dự, và dùng tài liệu để chỉnh mô hình ngữ cảnh.
3. **Vào họp.** Người dự đọc thông báo và bấm Đồng ý ghi âm. Chưa đồng ý thì mic chưa mở. Người vào trễ cũng phải đồng ý trước.
4. **Họp.** Thư ký bấm Bắt đầu. Máy chủ thu riêng từng người, cắt đoạn tối đa 15–20 giây, gỡ băng có gợi ý thuật ngữ, sửa theo hồ sơ giọng, và đánh dấu những đoạn nghi là từ viết tắt, tiếng Anh, số hoặc thuật ngữ chưa chắc.
5. **Đánh dấu kết luận.** Thư ký theo dõi chữ và chỉ bấm đánh dấu câu kết luận. Từ **đã đổi** và từ **còn nghi** có hai ký hiệu khác nhau.
6. **Sửa bản gỡ băng sau họp.** Luật cố định đổi số, ngày và đơn vị. LLM xét các đoạn đã đánh dấu và từ còn nghi. Sau đó hệ thống mới soạn biên bản nháp từ bản đã sửa, rồi đối chiếu số, tên và thuật ngữ trong biên bản với bản gỡ băng.
7. **Xác nhận.** Từ vẫn còn nghi gửi cho chính người nói, tối đa 10 câu mỗi người; hết 24 giờ chưa trả lời thì chuyển cho thư ký. Từ mang nhãn **LLM đoán** gửi cho thư ký duyệt.
8. **Duyệt và ký.** Thư ký nghe lại chỗ còn sót, duyệt. Chủ trì ký, hệ thống xuất Word hoặc PDF. Thuật ngữ được xác nhận vào hàng chờ của bảng thuật ngữ.
9. **Xóa âm thanh.** Âm thanh bị xóa đúng hạn, kể cả khi biên bản chưa được ký.

Chi tiết từng màn hình, dữ liệu và API nằm ở tab **Thiết kế kỹ thuật**.

### 3.3. Tính mới, sáng tạo và điểm khác biệt

Điểm mới nằm ở chỗ hệ thống **đo** giọng của từng người và **học** cách người ở BSR đọc thuật ngữ, rồi dùng cả hai ở mọi bước: sửa từ thường, nhận thuật ngữ và hỏi lại đúng người.

| Điểm mới | Cái gần nhất đã có | HọpRõ khác ở đâu |
| --- | --- | --- |
| Hồ sơ giọng 13 xác suất cho từng người | [G-SPIN, 2026](https://arxiv.org/pdf/2606.24889): một đồ thị âm gần giống dùng chung | Quy luật lấy từ khảo sát giọng Quảng Ngãi, mức áp dụng đo riêng từng người |
| Sửa được cả khi mọi bản nghe giống nhau | Chấm lại nhiều bản nghe: chỉ chọn trong những gì máy đã nghe | Thêm từ có thể bị nhập âm vào danh sách |
| Thuật ngữ được gợi ý theo cách đọc của từng người | Gợi ý thuật ngữ khi giải mã: một danh sách chung cho mọi người | Mỗi người có thêm cách đọc thuật ngữ sinh từ nhóm âm họ nhập |
| Bảng thuật ngữ học cách đọc thật | Danh sách gợi ý do người nhập tay, chỉ có chữ viết | Thuật ngữ được xác nhận lưu kèm chuỗi âm tiết máy đã nghe, lần sau khớp được ngay |
| LLM chỉ sửa đoạn đã đánh dấu | LLM sửa tự do cả bản gỡ băng, có thể đưa vào từ không ai nói | Chỉ xét đoạn có tín hiệu; số do luật đổi; từ đoán ngoài danh sách phải có người duyệt |
| Người nói tự xác nhận câu của mình | Các công cụ ở mục 2.4: chưa thấy nói đến việc này | Hỏi đúng người, và câu trả lời cập nhật hồ sơ giọng |

Nhóm đã so ba cấu hình **trên chữ**, với 4.000 câu báo chí không nằm trong tập huấn luyện và ba kiểu người nói giả định. Số từ bị đổi sai tính trên cả 4.000 câu.

| Cấu hình | Nhập đủ 13 nhóm: khôi phục | Chỉ nhập thanh, âm cuối, v/d: khôi phục | Chỉ nhập thanh, âm cuối, v/d: từ bị đổi sai | Giọng Bắc: từ bị đổi sai |
| --- | --- | --- | --- | --- |
| 8 nhóm vần trong PDF | 27,8% | 0% | 25 | 16 |
| Bảng chung 13 nhóm âm | 97,6% | 83,3% | 46 | 39 |
| **Hồ sơ từng người** | **97,6%** | **98,0%** | **18** | **0** |

Với người nhập đủ 13 nhóm, bảng chung và hồ sơ cho cùng kết quả. Hồ sơ có ích khi người nói chỉ nhập một phần: bảng chung chờ dạng nhập đủ, nên khi “nhất” được nói thành “nhấc” thay vì “nhắc”, bảng chung không nhận ra. Hồ sơ cũng không đụng tới lời của người không nhập âm.

Kiểu người “chỉ nhập thanh, âm cuối, v/d” là giả định để thử; chưa có số liệu cho biết bao nhiêu người Quảng Ngãi nói như vậy. **So sánh trên giọng thật, và kết quả của phần thuật ngữ, tiếng Anh, đánh dấu và LLM: chưa thực hiện.**

### 3.4. Cơ sở khoa học, công nghệ và phương pháp

#### Vì sao giọng Quảng Ngãi bị viết sai

Ở giọng Quảng Ngãi, nhiều cặp âm khác nhau được nói gần như một, nên máy nghe đúng tiếng nhưng viết ra từ khác. Nhóm gom các hiện tượng này thành 13 nhóm âm, viết gần đúng bằng chữ quốc ngữ:

| Nhóm | Âm chuẩn → nghe gần như | Ví dụ | Tài liệu |
| --- | --- | --- | --- |
| 1 | uôi, ươi → ui, ưi | chuối → chúi; cười → cừi | [Nguyễn Thị Thanh Truyền, 2015](https://std.vnuhcmjournal.com.vn/index.php/std/article/download/1200/1568/2902) |
| 2 | iêu, ươu, iêm, iêp → iu, ưu, im, ip | chiêm → chim; hươu → hưu | Nguyễn Thị Thanh Truyền, 2015 |
| 3 | âu, ây → au, ay | sâu → sau; đây → đay | Nguyễn Thị Thanh Truyền, 2015 |
| 4 | ong, oc → ang, ac | trong → trang; học → hạc | Nguyễn Thị Thanh Truyền, 2015 |
| 5 | âm, âp, ân, ât, âng, âc → ăm, ăp, ăn, ăt, ăng, ăc | lâm → lăm; tập → tặp | Nguyễn Thị Thanh Truyền, 2015 |
| 6 | am, ap, om, op → ôm, ôp | nam → nôm; ngáp → ngốp | Nguyễn Thị Thanh Truyền, 2015 |
| 7 | ăn, ăng, ăt, ăc → en, eng, et, ec | ăn → eng; mắc → méc | Nguyễn Thị Thanh Truyền, 2015 |
| 8 | ươm, ươp, uôm → ưm, ưp, um | mướp → mứp; buồm → bùm | Nguyễn Thị Thanh Truyền, 2015 |
| 9 | thanh ngã → thanh hỏi | nghĩ → nghỉ | [Phạm Văn Hảo](https://ane.edu.vn/ngu-am-dia-phuong-cua-tieng-viet); [nghiên cứu ở Lý Sơn](https://vjol.info.vn/index.php/NNDS/article/download/20766/18146) |
| 10 | âm cuối n → ng | muốn → muống | Phạm Văn Hảo; nghiên cứu ở Lý Sơn |
| 11 | âm cuối t → c | cát → các | Phạm Văn Hảo; nghiên cứu ở Lý Sơn |
| 12 | âm đầu v → d | vui → dui | [Bài về ba vùng phương ngữ](http://ngonngu.net/pn_nguam_3vung/313); chưa có tài liệu riêng cho Quảng Ngãi |
| 13 | ăm, ăp, em, ep → êm, êp | gặp → gệp; đẹp → đệp | Nguyễn Thị Thanh Truyền, 2015 |

Tiếng Quảng Ngãi còn chia thành [ba nhóm thổ ngữ](https://jol.vn/index.php/ngonngu/en/article/download/721/656): phía Bắc (Bình Sơn, Lý Sơn), trung tâm (Sơn Tịnh, Tư Nghĩa) và phía Nam (Mộ Đức, Đức Phổ). Vì vậy không thể dùng một bảng cho mọi người, và đó là lý do HọpRõ đo từng người.

#### Cách đo hồ sơ giọng

1. Máy đã biết trước câu người dùng đọc. Với mỗi từ cần đo, máy chỉ so âm thanh khớp với cách đọc chuẩn hơn hay cách đọc nhập âm hơn.
2. Xác suất nhập âm của mỗi nhóm là **p = (số từ bị nhập + 0,5) / (số từ đã đo + 1)**.
3. Vòng đầu có 13 câu, mỗi câu đo 2 từ của hai nhóm khác nhau, nên mỗi nhóm được đo 2 từ. Nhóm nào có ít nhất 1 từ bị nhập thì đọc thêm 2 câu, tức 4 từ.
4. Mỗi lần người nói xác nhận một từ sau họp được tính như một từ đo mới.

Nếu máy so nhầm 10% số từ, cách đo này nhận ra khoảng 98% trường hợp luôn nhập âm. Với người không nhập âm nào, khoảng 1,5% bị bật nhầm ít nhất một nhóm, và họ đọc thêm trung bình 5 câu. Người nhập đủ 13 nhóm đọc tối đa 39 câu, khoảng 3 phút. Với người lúc nhập lúc không, tỷ lệ nhận ra chỉ khoảng 33%, phần còn lại dựa vào xác nhận sau họp. Đây là tính toán xác suất, chưa đo trên người thật.

#### Cách sửa từ trong cuộc họp

Với mỗi từ có thể bị nhập âm, hệ thống tính:

```latex
\Delta = \left[\ln P(S_1) - \ln P(S_0)\right] + \lambda \ln p
```

S₀ là câu máy nghe được, S₁ là câu sau khi thay từ. Phần trong ngoặc là độ hợp ngữ cảnh, p lấy từ hồ sơ của người đang nói, λ là trọng số cần chỉnh. Trước mỗi cuộc họp, mô hình ngữ cảnh được trộn thêm thống kê từ tài liệu của cuộc họp, để sát với chuyên ngành lọc dầu. Quy tắc quyết định:

| Xác suất p | Máy được làm gì |
| --- | --- |
| Dưới 0,2 | Giữ nguyên, không xét |
| Từ 0,2 đến dưới 0,6 | Chỉ được đánh dấu **còn nghi** |
| Từ 0,6 | Tự đổi nếu Δ vượt ngưỡng, đánh dấu **đã đổi** |

Ví dụ với “họp cúi tháng”, giả sử ngữ cảnh nghiêng về “cuối” 3,0 điểm, λ = 1 và ngưỡng là 2,0:

| Người nói | Từ bị nhập | p | Δ | Kết quả |
| --- | --- | --- | --- | --- |
| A, hay nhập | 6/6 | 0,93 | 2,93 | Đổi thành “cuối” |
| B, thỉnh thoảng | 2/6 | 0,36 | 1,97 | Giữ “cúi”, còn nghi |
| C, không nhập | 0/2 | 0,17 | Không tính | Giữ nguyên |

Chốt chặn: từ gốc luôn được lưu, mỗi từ có tối đa 3 từ thay thế, và hệ thống không tự sinh từ mới. Bộ so âm không xét những âm tiết đã khớp với một thuật ngữ hoặc nằm trong đoạn bị đánh dấu là tiếng Anh, vì mô hình ngữ cảnh học từ báo chí không biết các từ này. Ngưỡng 2 được chọn trên một tập câu riêng: đây là ngưỡng nhỏ nhất giữ tỷ lệ đổi sai dưới 1% ở cả khi có và không có tiếng nghe nhầm. Khi có dữ liệu giọng thật, các ngưỡng này phải chọn lại.

#### Thuật ngữ, từ viết tắt và tiếng Anh

Một từ viết tắt có thể được đọc theo nhiều kiểu, và máy nghe tiếng Việt sẽ ghi đúng chuỗi âm đã nghe. Vì vậy bảng thuật ngữ lưu chữ viết cùng mọi cách đọc đã biết:

| Loại | Chữ viết | Các cách đọc lưu trong bảng |
| --- | --- | --- |
| Từ viết tắt đọc theo chữ cái | RFCC | “e-rờ ép xê xê” (kiểu Việt), “a ép xi xi” (kiểu Anh), cụm đầy đủ nếu tài liệu có |
| Từ viết tắt tiếng Việt | PCCC | “phòng cháy chữa cháy”, “pê xê xê xê” |
| Từ tiếng Anh | shutdown | Dạng phiên âm do nhóm nhập; thêm chuỗi máy đã nghe mỗi khi có người xác nhận |

Nhóm dùng bảng này theo bốn bước, đủ ở bước nào thì dừng ở đó:

1. **Gợi ý khi giải mã.** Mọi cách đọc của thuật ngữ trong cuộc họp được cộng điểm lúc giải mã. [sherpa-onnx](https://csukuangfj.github.io/sherpa/onnx/hotwords/index.html) làm được việc này với mô hình transducer mà không cần huấn luyện lại. Gipformer 1.5 là Zipformer Transducer có bản ONNX, nhưng chạy được với sherpa-onnx hay không thì **chưa thử**.
2. **Cách đọc theo hồ sơ giọng.** Khi vào họp, hệ thống áp các nhóm âm người dự hay nhập lên mọi cách đọc trong bảng. Ví dụ “ép” trong cách đọc chữ F có thêm dạng “ếp” (nhóm 13), “phân xưởng” có thêm “phăng xưởng” (nhóm 5 và 10), “bảo dưỡng” có thêm “bảo dưởng” (nhóm 9). Mỗi người có kênh tiếng riêng, nên dạng sinh ra chỉ dùng cho kênh của chính họ.
3. **Bảng học dần.** Mỗi khi thư ký hoặc người nói xác nhận một thuật ngữ, chuỗi âm tiết máy đã nghe vào hàng chờ; quản trị duyệt thì nó thành một cách đọc mới. Theo thời gian, bảng có đủ cách đọc thật của người ở BSR, kể cả giọng Quảng Ngãi.
4. **Tinh chỉnh nhẹ, chỉ khi ba bước trên chưa đủ.** Dùng câu thuật ngữ do máy đọc giọng chuẩn, nhãn đúng, trộn với tiếng nói thường để mô hình không quên cái đã biết. [LSVSC](https://www.mdpi.com/2079-9292/13/5/977) có 100,5 giờ, gõ lại bằng tay, nhiều vùng miền. [Bản sao trên Hugging Face](https://huggingface.co/datasets/doof-ferb/LSVSC) ghi giấy phép CC BY 4.0, và còn lỗi chính tả, từ nước ngoài bị phiên âm cần lọc. Sau khi tinh chỉnh phải đo lại giọng Bắc, Trung và Nam; giọng nào kém đi quá 0,5 điểm thì không dùng bản tinh chỉnh.

Nhóm không dạy mô hình nghe bằng giọng nhập âm. Nếu làm vậy, mô hình sẽ học viết “cuối” mỗi khi nghe “cúi”, kể cả với người giọng Bắc thật sự nói “cúi”. Việc sửa nhập âm luôn nằm ở bộ so âm, theo hồ sơ từng người.

#### Đánh dấu đoạn đặc biệt

“Sắt đao” trông như hai từ tiếng Việt bình thường, nên phải có tín hiệu cho biết đoạn nào cần xét lại. Hệ thống chạy năm bộ dò trên bản gỡ băng:

| Tín hiệu | Bắt được | Ví dụ |
| --- | --- | --- |
| Cụm âm tiết khớp gần với một cách đọc trong bảng thuật ngữ | Thuật ngữ đã biết | “e-rờ ép xê xê” → RFCC |
| Chuỗi tên chữ cái kiểu Việt hoặc kiểu Anh | Từ viết tắt chưa có trong bảng | “xê đê u” |
| 8 bản nghe của máy không thống nhất ở cùng một chỗ | Đoạn máy không chắc, mọi loại | Ba bản nghe ra ba chữ khác nhau |
| Cụm âm tiết rất lạ với mô hình ngữ cảnh tiếng Việt | Từ tiếng Anh, tên riêng lạ | “sắt đao” |
| Từ chỉ số, ngày, đơn vị | Số liệu | “chín mươi lăm phần trăm” |

Mỗi đoạn được đánh dấu lưu loại, tín hiệu và vị trí. Ngưỡng của bộ dò thứ ba và thứ tư được chọn trên tập câu riêng. Đoạn không bị bộ dò nào bắt thì sẽ không được xét lại, nên nhóm đo riêng tỷ lệ thuật ngữ được đánh dấu.

#### Sau họp: sửa bản gỡ băng rồi mới soạn biên bản

Thứ tự này quan trọng: nếu soạn biên bản trước, câu gốc đã bị tóm tắt nên lỗi chìm vào biên bản và không lần lại được.

1. **Đổi số, ngày, đơn vị bằng luật.** “chín mươi lăm phần trăm” thành 95%, “mười hai phẩy năm bar” thành 12,5 bar. Phần này do luật của nhóm làm, không giao cho LLM, vì một con số sai trong biên bản nguy hiểm hơn một thuật ngữ sai.
2. **LLM sửa đoạn đã đánh dấu.** Qwen3.5-4B xét từng đoạn đã đánh dấu và từng từ còn nghi, chỉ kèm 2 câu trước và sau, danh sách thuật ngữ của cuộc họp và bảng thuật ngữ. Mỗi đoạn có một trong ba kết quả: chọn trong danh sách, giữ nguyên, hoặc đề xuất từ mới mang nhãn **LLM đoán**.
3. **Soạn biên bản nháp** từ bản gỡ băng đã sửa.
4. **Đối chiếu.** Số, ngày, tên và thuật ngữ trong biên bản phải có trong bản gỡ băng đã sửa; lệch thì tô đỏ.

Từ LLM chọn mang ký hiệu **đã đổi** để thư ký thấy. Từ LLM đoán chỉ vào biên bản khi thư ký duyệt. Lựa chọn của LLM không cập nhật hồ sơ giọng; chỉ câu trả lời của chính người nói mới được tính. Chỉ gửi đoạn đã đánh dấu thay vì cả cuộc họp để mô hình nhỏ chạy kịp. **Kết quả: chưa thực hiện.**

#### Kiến trúc và công nghệ

![Diagram: Toàn bộ âm thanh được xử lý trên máy chủ nội bộ (Kiến trúc hệ thống)](images/chart-97f5b03d4293295f.png)

+ Máy chủ BSR, không cần internet
  + LiveKit · tách từng người
  + Ghép kênh · cắt đoạn, bỏ tiếng lọt
  + Nghe · Gipformer + thuật ngữ
  + So âm, đánh dấu · theo hồ sơ; 5 bộ dò
  + Kho âm thanh · mã hóa, tự xóa
  + Dữ liệu họp · PostgreSQL
  + Sau họp · luật số, LLM, soạn
  + Hồ sơ, thuật ngữ · 13 xác suất, cách đọc
+ Người dự họp · điện thoại, máy tính
+ Màn hình web · xác nhận, duyệt, ký
+ Người dự họp → LiveKit
+ LiveKit → Ghép kênh
+ Ghép kênh → Nghe
+ Nghe → So âm, đánh dấu
+ LiveKit → Kho âm thanh
+ Hồ sơ, thuật ngữ → So âm, đánh dấu
+ So âm, đánh dấu → Sau họp
+ Sau họp → Dữ liệu họp
+ Dữ liệu họp ↔ Màn hình web

| Thành phần | Vai trò | Giấy phép |
| --- | --- | --- |
| [LiveKit](https://github.com/livekit/livekit/blob/master/README.md) | Gọi họp, thu riêng từng người | Apache 2.0 |
| Silero VAD | Cắt đoạn theo khoảng lặng | MIT |
| [Gipformer 1.5, 68 triệu tham số](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt) | Nghe tiếng Việt | MIT |
| [sherpa-onnx](https://csukuangfj.github.io/sherpa/onnx/hotwords/index.html) | Giải mã có gợi ý thuật ngữ, nếu chạy được với Gipformer | Apache 2.0, cần kiểm tra lại |
| Mô hình ba âm tiết của nhóm | Chấm độ hợp ngữ cảnh; báo cụm âm tiết lạ | Nhóm tự huấn luyện. Kho văn bản VNTC ghi giấy phép MIT, nhưng nội dung là bài báo nên cần hỏi lại trước khi dùng thương mại |
| Bộ dò và luật đổi số của nhóm | Đánh dấu đoạn đặc biệt; đổi số, ngày, đơn vị | Mã của nhóm |
| LSVSC | Tiếng nói thường để trộn khi tinh chỉnh, nếu cần | Bản sao ghi CC BY 4.0; cần kiểm tra ở nguồn gốc |
| Qwen3.5-4B | Sửa đoạn đã đánh dấu, xét từ còn nghi, soạn biên bản nháp | Apache 2.0 |
| React, FastAPI, PostgreSQL | Giao diện, máy chủ, dữ liệu | Mã nguồn mở |

Bước chấm ngữ cảnh trong lúc họp dùng mô hình ba âm tiết vì đây là mô hình đã được thử, nhẹ và giải thích được. Qwen3.5-4B chỉ chạy sau họp. Không dùng bản [Gipformer 1.5 streaming](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt-streaming) vì giấy phép không cho dùng thương mại.

#### Giới hạn đã biết

- Bộ so âm chỉ sửa lỗi nằm trong 13 nhóm âm. Lỗi khác và từ địa phương cần dạy thêm mô hình.
- Trên văn bản báo chí, nếu nhập đủ 13 nhóm thì khoảng 17% âm tiết thành một từ có thật khác. Ngoài đời có thể ít hơn, vì không phải ai cũng nhập đủ.
- Phần lớn bảng 13 nhóm lấy từ thổ ngữ Sơn Tịnh. Cần người Quảng Ngãi và tài liệu của hai nhóm thổ ngữ còn lại kiểm tra. Nhóm 12 chưa có tài liệu riêng cho Quảng Ngãi.
- Gợi ý thuật ngữ chỉ giúp với từ có trong bảng. Từ lạ chỉ được sửa khi bị đánh dấu và LLM đoán đúng.
- Máy nghe tiếng Việt không xử lý được cả câu tiếng Anh dài; việc đó cần một mô hình tiếng Anh riêng.
- LLM nhỏ có thể chọn hoặc đoán sai, nên mọi từ LLM đổi đều có ký hiệu và từ LLM đoán phải được duyệt.

## Phần IV. Tính khả thi và kế hoạch thực hiện

### 4.1. Điều kiện và nguồn lực

| Yếu tố | Cần có | Tình trạng |
| --- | --- | --- |
| Thiết bị | Một máy có GPU 8–12 GB (ước tính, cần đo); 4–5 điện thoại hoặc máy tính để thử | Nhóm điền |
| Nhân lực | Một người làm mô hình nghe và bảng thuật ngữ, một người làm máy chủ, bộ dò và LLM, một người làm giao diện, một người lo dữ liệu giọng và hồ sơ | Nhóm điền |
| Dữ liệu | 19 người đọc mẫu, mỗi người thêm 10 câu thuật ngữ và tiếng Anh; ViMD để chấm thêm, cần hỏi tác giả về quyền dùng; bảng thuật ngữ BSR từ tài liệu công khai; LSVSC nếu phải tinh chỉnh | Chưa thực hiện |
| Kinh phí | GPU, quà cho người đọc mẫu, in poster A1 | Nhóm điền báo giá |
| Pháp lý | Phiếu đồng ý thu giọng, thông báo ghi âm, hạn xóa | Đã có thiết kế, chưa soạn phiếu |
| Chuyên gia | Một người gốc Quảng Ngãi hoặc nhà ngữ âm học đọc lại bảng 13 nhóm âm; một kỹ sư lọc dầu rà bảng thuật ngữ | Chưa thực hiện |

### 4.2. Kế hoạch thực hiện

![Chart: Bản chạy được phải xong trước Tết (Kế hoạch 22/12/2026 – 01/03/2027)](images/chart-3356ecaac5b9dbde.png)

*The text below describes the image above and may be incomplete or inexact.*

+ Nghỉ Tết
+ 22/12 · 29/12 · 05/01 · 12/01 · 19/01 · 26/01 · 02/02 · 09/02 · 16/02 · 23/02
+ Chốt hướng sửa giọng (28/12)
+ Nền họp, thu từng người (22/12 – 11/01)
+ Hồ sơ giọng, bộ so âm (29/12 – 25/01)
+ Thuật ngữ, bộ dò, đổi số (22/12 – 25/01)
+ Gỡ băng, cùng phòng (05/01 – 25/01)
+ Thu giọng 19 người (12/01 – 31/01)
+ Màn hình, biên bản, LLM (12/01 – 03/02)
+ Quyết định Bảng A hay B (31/01)
+ Họp mô phỏng và đo (11/02 – 21/02)
+ Thuyết minh, video, poster (15/02 – 27/02)
+ Hạn nộp hồ sơ (01/03)

| Công việc | Kết quả đầu ra |
| --- | --- |
| Chốt hướng sửa giọng | Bảng phân loại lỗi của Gipformer 1.5 trên giọng Quảng Ngãi trong ViMD, theo 13 nhóm âm, thuật ngữ và loại khác |
| Nền họp, thu từng người | 3 máy vào chung một cuộc họp, mỗi người một file âm thanh |
| Hồ sơ giọng, bộ so âm | Đọc phiếu xong hiện 13 xác suất; từ được đổi có ký hiệu |
| Thuật ngữ, đánh dấu, đổi số | Bảng thuật ngữ nhiều cách đọc; gợi ý thuật ngữ chạy được; năm bộ dò và luật đổi số qua được các câu kiểm tra |
| Gỡ băng, cùng phòng | Chữ hiện đúng tên người nói, không lặp câu |
| Thu giọng 19 người | Bộ giọng có phiếu đồng ý và bản gõ tay, gồm cả câu thuật ngữ và tiếng Anh |
| Màn hình, biên bản, LLM | LLM sửa đoạn đã đánh dấu, xác nhận câu, duyệt từ LLM đoán, xuất Word và PDF |
| Họp mô phỏng và đo | Bảng kết quả theo bốn nhóm giọng và riêng phần thuật ngữ |
| Thuyết minh, video, poster | Bộ hồ sơ nộp |

**Điểm quyết định 31/01/2027.** Ở lại Bảng B nếu đủ hai điều kiện: ba máy họp cùng phòng ra được biên bản, và đã đo trên ít nhất 10 người Quảng Ngãi. Thiếu một điều kiện thì chuyển sang Bảng A, nơi không bắt buộc có sản phẩm.

### 4.3. Rủi ro và phương án xử lý

| Rủi ro | Mức độ | Phương án |
| --- | --- | --- |
| Lỗi thật không nằm ở 13 nhóm âm | Cao | Kiểm tra ngay tuần đầu. Nếu dưới 10% lỗi rơi vào đó, chuyển sức sang thuật ngữ và âm thanh phòng họp |
| Không kịp sản phẩm chạy được | Cao | Dùng sẵn giao diện họp của LiveKit; quyết định lại ngày 31/01 |
| Không tìm đủ 10 người Quảng Ngãi | Cao | Nhờ hội đồng hương sinh viên từ tháng 12; cho đọc từ xa qua đường dẫn |
| Bộ dò bỏ sót thuật ngữ hoặc tiếng Anh | Trung bình | Đo tỷ lệ được đánh dấu; hạ ngưỡng bộ dò cụm âm tiết lạ, chấp nhận LLM xét nhiều đoạn hơn |
| Gipformer không chạy được với sherpa-onnx, không có gợi ý thuật ngữ | Trung bình | Tự cộng điểm thuật ngữ trên 8 bản nghe trong bộ so âm; bộ dò và LLM vẫn chạy sau họp |
| Tinh chỉnh làm giọng khác kém đi | Trung bình | Đo đủ ba miền trước và sau; kém quá 0,5 điểm thì bỏ bản tinh chỉnh |
| LLM chọn sai hoặc đoán sai | Trung bình | Từ LLM chọn có ký hiệu; từ LLM đoán chỉ vào biên bản khi thư ký duyệt |
| LLM chạy chậm trên cuộc họp dài | Trung bình | Chỉ gửi đoạn đã đánh dấu kèm 2 câu xung quanh; đo thời gian với cuộc họp 60 phút |
| Luật đổi số hiểu sai cách nói tắt, như “hai tỷ tám” | Trung bình | Luật chỉ đổi khi chắc chắn; còn lại giữ chữ và đánh dấu để thư ký xem |
| Họp cùng phòng bị hú hoặc lặp câu | Trung bình | Tắt loa mọi máy; giữ kênh rõ nhất cho mỗi câu |
| Điện thoại khóa màn hình, ngừng thu | Trung bình | Giữ màn hình sáng, báo cho thư ký; thử 60 phút trên iPhone và Android ngay tuần đầu |
| Máy đổi sai từ vốn đúng | Trung bình | Nâng ngưỡng, hoặc chỉ đánh dấu mà không tự đổi |
| BSR cấm điện thoại trong phòng họp | Trung bình | Dùng máy tính hoặc mic USB cắm máy chủ, thư ký gán tên |

### 4.4. Tính khả thi tổng thể

Phần gọi họp, mô hình nghe và mô hình soạn biên bản đều có sẵn dưới dạng mã nguồn mở. Phần nhóm phải tự làm là hồ sơ giọng, bộ so âm, bảng thuật ngữ, năm bộ dò, luật đổi số, bước LLM sửa sau họp, ghép kênh cùng phòng và các màn hình.

Bốn điều chưa chắc chắn là: lỗi thật có đúng là lỗi nhập âm hay không, Gipformer có nhận gợi ý thuật ngữ hay không, chất lượng thu bằng điện thoại trong phòng họp, và các bộ dò có bắt đủ thuật ngữ và tiếng Anh không. Ba điều đầu được thử trong tuần đầu; điều thứ tư cần câu đọc thật nên đo cùng đợt thu giọng.

## Phần V. Giá trị, hiệu quả và tác động

Tất cả giá trị dưới đây là **dự kiến**, chưa đo.

| Khía cạnh | Giá trị dự kiến | Cách đo |
| --- | --- | --- |
| Thư ký | Chuyển từ ghi chép sang kiểm tra | Số phút từ lúc tan họp đến lúc duyệt xong, so với ghi tay |
| Người nói giọng Quảng Ngãi | Lời nói được ghi đúng, không phải sửa giọng, ít bị hỏi lại | Tỷ lệ lỗi từ theo từng nhóm giọng; số câu phải xác nhận mỗi cuộc họp |
| Biên bản kỹ thuật | Từ viết tắt, tiếng Anh và số liệu được ghi đúng dạng | Tỷ lệ thuật ngữ viết đúng; số câu có số liệu sai |
| Doanh nghiệp | Kết luận có đoạn ghi gốc để đối chiếu trong thời gian lưu; bảng thuật ngữ tốt dần theo thời gian | Số kết luận phải sửa sau khi ký; số cách đọc mới được duyệt mỗi tháng |
| An toàn thông tin | Âm thanh không rời máy chủ nội bộ | Kiểm tra kết nối mạng khi hệ thống chạy |
| Môi trường | Giảm in tài liệu và bản ghi tay; mức độ nhỏ | Số trang in cho mỗi cuộc họp |

Cách đo thời gian: cùng một cuộc họp mô phỏng 15 phút, một người làm biên bản bằng ghi tay, một người dùng HọpRõ. Lặp lại ba lần và đổi vai.

## Phần VI. Phát triển, nhân rộng và ứng dụng

### 6.1. Hướng phát triển tiếp theo

1. Tinh chỉnh dần mô hình nghe bằng những câu người nói đã xác nhận, chỉ với người đã đồng ý cho dùng để cải thiện mô hình. Mỗi lần tinh chỉnh đều đo lại giọng Bắc, Trung và Nam. Không dạy mô hình bằng giọng tổng hợp kiểu nhập âm.
2. Thêm mô hình nghe tiếng Anh cho những đoạn bị đánh dấu là tiếng Anh, nếu đo thấy cuộc họp dùng nhiều tiếng Anh.
3. Cho mô hình xuất âm đầu, vần và thanh trước khi viết ra chữ, theo hướng [nghiên cứu âm vị năm 2026](https://arxiv.org/html/2605.27874).
4. Thêm nhắc hạn công việc và tìm kiếm quyết định qua nhiều cuộc họp.
5. Nối với lịch họp và hệ thống văn bản của BSR.

### 6.2. Khả năng nhân rộng

- **Giọng khác:** đổi danh sách nhóm âm và câu đọc để dùng cho Quảng Nam, Bình Định. Cần tài liệu ngữ âm và người bản địa kiểm tra.
- **Ngành khác:** đổi bảng thuật ngữ và luật đơn vị là dùng được cho các đơn vị ngoài lọc dầu.
- **Nhiều phòng họp:** thêm GPU khi số cuộc họp cùng lúc tăng. Số kênh một GPU chịu được: **chưa đo**.
- **Dung lượng:** 10 người họp 1 giờ cần khoảng 144 MB âm thanh, tính theo 32 kbit/giây mỗi người. Âm thanh bị xóa định kỳ nên không tích tụ.
- **Đơn vị khác:** phù hợp với doanh nghiệp và cơ quan ở miền Trung cần gỡ băng nội bộ.

### 6.3. Chuyển giao

Mô hình dự kiến là cài trên máy chủ của đơn vị, kèm hỗ trợ và cập nhật hằng năm. BSR là nơi thử nghiệm đầu tiên phù hợp nhất: một phòng họp, một đơn vị, trong 4 tuần. **Đối tác đã tiếp cận: chưa có.**

## Phần VII. Kiểm chứng sản phẩm

Phần này phải cập nhật theo tình trạng thật trước khi nộp. Mẫu của ban tổ chức yêu cầu ghi “chưa thực hiện” với nội dung chưa thử và không suy diễn kết quả.

### 7.1. Hiện trạng sản phẩm

| Hạng mục | Mô tả |
| --- | --- |
| Tên sản phẩm | HọpRõ (tên tạm) |
| Phiên bản | Thiết kế 0.4, ngày 22/12/2026 |
| Điều kiện vận hành | Máy chủ nội bộ có GPU, mạng nội bộ, chứng chỉ HTTPS, trình duyệt trên điện thoại hoặc máy tính |
| Minh chứng sẽ nộp | Video tối đa 3 phút, đường dẫn dùng thử, ảnh màn hình, bảng kết quả đo |

| Chức năng | Trạng thái |
| --- | --- |
| Tạo cuộc họp, mời, vào họp, đồng ý ghi âm | Chưa thực hiện |
| Thu riêng tiếng từng người | Chưa thực hiện |
| Chế độ cùng phòng | Chưa thực hiện |
| Đọc câu mẫu và hồ sơ giọng | Chưa thực hiện |
| Gỡ băng và sửa lỗi nhập âm | Chưa thực hiện |
| Bảng thuật ngữ nhiều cách đọc, gợi ý khi giải mã | Chưa thực hiện |
| Năm bộ dò đánh dấu đoạn đặc biệt | Chưa thực hiện |
| Luật đổi số, ngày, đơn vị | Chưa thực hiện |
| LLM sửa đoạn đã đánh dấu, thư ký duyệt từ LLM đoán | Chưa thực hiện |
| Bảng thuật ngữ học dần từ xác nhận | Chưa thực hiện |
| Người nói xác nhận câu còn nghi | Chưa thực hiện |
| Biên bản nháp, đối chiếu, duyệt, ký, xuất Word và PDF | Chưa thực hiện |
| Xóa âm thanh đúng hạn | Chưa thực hiện |

### 7.2. Kết quả thử nghiệm

| Nội dung | Điều kiện | Kết quả hoặc mục tiêu | Trạng thái |
| --- | --- | --- | --- |
| Bộ so âm trên chữ, 8 nhóm vần (trong PDF) | 4.000 câu báo chí và 50 câu họp tự soạn, mô phỏng nhập vần | Khôi phục 96,6% trên câu báo và 94,4% (34/36) trên câu họp; đổi sai 0,13% và 1/43 từ | Đã xong |
| Bộ so âm trên chữ, 13 nhóm âm | 4.000 câu báo chí để đo, 4.000 câu khác để chọn ngưỡng; ba kiểu người nói giả định | Người nhập đủ 13 nhóm: khôi phục 97,6%, đổi sai 0,46%. Khi thêm 15% từ nghe sai: 94,0% và 1,09% | Đã xong |
| Mô hình gốc trên giọng Quảng Ngãi | ViMD, [242 người, khoảng 98 phút](https://arxiv.org/html/2410.03458v1) | Tỷ lệ lỗi từ và bảng loại lỗi theo 13 nhóm âm, thuật ngữ, từ viết tắt, tiếng Anh, số | Chưa thực hiện |
| Độ chính xác theo bốn nhóm giọng | 19 người, mỗi người 20 câu kiểm tra, so ba cấu hình | Hồ sơ từng người đổi sai ít hơn quy luật chung; nhóm giọng khác không kém đi quá 0,5 điểm | Chưa thực hiện |
| Đổi sai từ vốn đúng | Cùng bộ giọng trên và 500 câu họp soạn mới | Không quá 1% | Chưa thực hiện |
| Thuật ngữ, từ viết tắt | K14, K15, T01, T02, T06, T07 của 19 người, cùng 50 câu có thuật ngữ BSR | Hai con số riêng: tỷ lệ được đánh dấu và tỷ lệ viết đúng, tách theo đọc kiểu Việt và kiểu Anh; có và không có gợi ý | Chưa thực hiện |
| Tiếng Anh xen giữa câu | T01, T02, T08, T09, T10 của 19 người | Tỷ lệ được đánh dấu; tỷ lệ viết đúng sau LLM; số từ LLM đoán bị thư ký bác | Chưa thực hiện |
| Đổi số, ngày, đơn vị | K15, K16, K17, T03, T04, T05, T07, T10 | Mọi số đã đổi đúng giá trị; chỗ luật không chắc thì giữ chữ, không đổi sai | Chưa thực hiện |
| Tinh chỉnh nhẹ, nếu dùng | Đo trước và sau trên giọng Bắc, Trung và Nam | Không giọng nào kém đi quá 0,5 điểm | Chưa thực hiện |
| LLM sửa đoạn đã đánh dấu | Cùng bộ giọng 19 người và 3 cuộc họp mô phỏng | Số câu phải hỏi lại người nói giảm; số từ bị đổi sai không tăng | Chưa thực hiện |
| Môi trường họp | 3 cuộc họp mô phỏng 15 phút, 4–5 người cùng phòng, có nói chồng và tiếng ồn | Đúng người nói từ 95% số câu; báo cáo lỗi từ theo nhóm giọng | Chưa thực hiện |
| Thời gian xử lý | Máy có GPU của nhóm, ghi rõ cấu hình | Chữ hiện trong 5 giây sau khi hết đoạn; sửa sau họp và biên bản nháp trong 5 phút cho cuộc họp 60 phút | Chưa thực hiện |
| Khả năng mở rộng | Phát lại 5, 10 và 20 kênh cùng lúc | Số kênh tối đa vẫn đạt mức 5 giây | Chưa thực hiện |

Hai kết quả đầu chỉ kiểm tra bước đổi chữ, giả định máy nghe đúng âm. Với 8 nhóm vần, mức đổi sai 1/43 trên câu họp tương đương 2,3%, cao hơn mục tiêu 1%, nên cần đo lại trên 500 câu họp. Nhóm đã chạy lại thử nghiệm 8 nhóm trên kho VNTC: khôi phục 97,0%, đổi sai 0,52%.

Với 13 nhóm âm, khi có tiếng nghe nhầm, mức đổi sai 1,09% vẫn vượt mục tiêu 1%. Nâng ngưỡng từ 2 lên 3 thì đổi sai còn 0,66%, nhưng khôi phục giảm còn 91,9%. Bước LLM sau họp được thiết kế để bù phần này: ngưỡng cao hơn thì nhiều từ thành còn nghi hơn, và LLM xét lại chúng sau họp. Các số trên chữ cao vì câu báo chí dễ đoán hơn lời nói trong cuộc họp, không dùng chúng để nói về độ chính xác trên giọng thật.

**Người tham gia đo:** 10 người Quảng Ngãi, ít nhất 3 người cho mỗi nhóm phía Bắc, trung tâm và phía Nam; cùng 3 người giọng Bắc, 3 người giọng Nam và 3 người giọng Trung khác. Mỗi người đọc thêm 10 câu thuật ngữ và tiếng Anh, tổng cộng mất khoảng 4–7 phút. Mẫu 19 người chỉ đủ cho thử nghiệm ban đầu, nên kết quả phải kèm khoảng tin cậy.

### 7.3. Khả năng đáp ứng nhu cầu thực tế

| Đề BSR05 yêu cầu với Bảng B | HọpRõ đáp ứng bằng |
| --- | --- |
| Prototype chuyển giọng nói tiếng Việt thành văn bản | Ứng dụng họp chạy được, kèm đường dẫn dùng thử |
| Dữ liệu kiểm chứng theo từng nhóm giọng, đặc biệt Quảng Ngãi | Đo 19 người thuộc bốn nhóm giọng |
| Đánh giá trong môi trường họp | 3 cuộc họp mô phỏng cùng phòng |
| Hiệu quả và thời gian xử lý | Đo độ trễ và thời gian ra biên bản |
| Khả năng mở rộng | Đo với 5, 10 và 20 kênh |
| Tiềm năng ứng dụng tại BSR | Chạy nội bộ, ghi đúng thuật ngữ, từ viết tắt và số liệu lọc dầu, có kế hoạch thử một phòng họp trong 4 tuần |
| Dùng giọng nói hợp pháp, bảo vệ dữ liệu cá nhân | Đồng ý riêng từng mục đích, xóa đúng hạn |

Sản phẩm chưa triển khai thực tế. Nhóm không dùng ghi âm cuộc họp thật của BSR ở bất kỳ bước nào.

#### Bảo vệ dữ liệu cá nhân

Các căn cứ pháp lý lấy từ phương án PDF của nhóm; nên nhờ người có chuyên môn luật đọc lại.

| Yêu cầu | Căn cứ | Cách làm trong HọpRõ |
| --- | --- | --- |
| Đồng ý rõ ràng, riêng từng mục đích | Luật 91/2025/QH15, Điều 9 | Ba ô riêng: ghi âm cuộc họp, lưu hồ sơ giọng, dùng để cải thiện mô hình. Không ô nào chọn sẵn |
| Rút lại đồng ý | Luật 91/2025/QH15, Điều 10 | Nút xóa hồ sơ giọng trong tài khoản |
| Phản hồi yêu cầu, lưu bằng chứng | Nghị định 356/2025/NĐ-CP | Lưu thời điểm và nội dung đã đồng ý |
| Xóa khi hết mục đích | Luật 91/2025/QH15, Điều 14 | Hạn xóa đặt ngay khi tạo cuộc họp |
| Người lao động được biết | Luật 91/2025/QH15, Điều 25 | Thông báo trước họp; không dùng bản ghi để đánh giá nhân sự |
| Minh bạch về AI | Luật 134/2025/QH15 | Biên bản nháp ghi “bản gỡ tự động, chưa kiểm tra”; chỗ LLM đã chọn hoặc đoán có ký hiệu |

### 7.4. Đơn vị, cố vấn hỗ trợ

Chưa có. Nhóm nên mời một giảng viên ngôn ngữ học hoặc người gốc Quảng Ngãi làm cố vấn về bảng 13 nhóm âm, và một kỹ sư lọc dầu rà lại bảng thuật ngữ.

## Phần VIII. Cam kết về sở hữu trí tuệ và bảo mật thông tin

Dùng nguyên văn Phần VIII trong mẫu Phụ lục 2, đại diện nhóm ký và ghi rõ họ tên.

Trước khi ký, nhóm cần kiểm tra:

- [ ] Mọi mô hình, thư viện và bộ dữ liệu đã ghi nguồn và giấy phép
- [ ] Đã lưu trang giấy phép và mã phiên bản Gipformer 1.5 tại ngày tải
- [ ] Đã có trả lời của tác giả ViMD về quyền sử dụng, hoặc bỏ số liệu ViMD tự đo
- [ ] Nếu dùng LSVSC: đã kiểm tra giấy phép ở nguồn gốc, không chỉ ở bản sao
- [ ] Bảng thuật ngữ chỉ lấy từ tài liệu công khai, không có thông tin nội bộ của BSR
- [ ] Mọi người đọc mẫu đã ký phiếu đồng ý
- [ ] Số liệu trong hồ sơ khớp với bảng kết quả gốc

## Nguồn tham khảo

**Đã đọc:**

- [Đề bài BSR05](https://greenova.tdtu.vn/bai-toan/bsr05), [thể lệ](https://greenova.tdtu.vn/the-le) và [mẫu Phụ lục 2](https://drive.google.com/file/d/1Wwg9MHTDlIxhxiyvCGrcBTyt9bG1coEJ/view)
- Phương án dự thi BSR05 của nhóm (PDF, 12 trang)
- [ViMD: dữ liệu giọng 63 tỉnh](https://arxiv.org/html/2410.03458v1)
- [Mô hình âm vị cấu trúc cho tiếng Việt](https://arxiv.org/html/2605.27874)
- [Trang mô hình Gipformer 1.5](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt)
- [Nguyễn Thị Thanh Truyền, 2015: âm chính trong thổ ngữ Sơn Tịnh, Quảng Ngãi](https://std.vnuhcmjournal.com.vn/index.php/std/article/download/1200/1568)
- [Phạm Văn Hảo: ngữ âm địa phương của tiếng Việt](https://ane.edu.vn/ngu-am-dia-phuong-cua-tieng-viet)
- [Nghiên cứu về tiếng Lý Sơn](https://vjol.info.vn/index.php/NNDS/article/download/20766/18146)
- [Bài về ba vùng phương ngữ trên ngonngu.net](http://ngonngu.net/pn_nguam_3vung/313)

**Mới đọc phần trích, cần mở toàn văn trước khi nộp:** nghiên cứu về ba nhóm thổ ngữ Quảng Ngãi, G-SPIN, LiveKit, Gipformer 1.5 streaming, các trang sản phẩm ở mục 2.4, [hướng dẫn gợi ý thuật ngữ của sherpa-onnx](https://csukuangfj.github.io/sherpa/onnx/hotwords/index.html), [bài giới thiệu LSVSC](https://www.mdpi.com/2079-9292/13/5/977) và [bản sao LSVSC trên Hugging Face](https://huggingface.co/datasets/doof-ferb/LSVSC).

Kết quả trên 50 câu họp tự soạn, giấy phép Silero VAD, Qwen3.5-4B và sherpa-onnx, cùng căn cứ pháp lý lấy từ PDF của nhóm, chưa kiểm chứng lại. Mã và kết quả thử nghiệm 13 nhóm âm nằm trong file thu\_nghiem\_tren\_chu.zip của nhóm.

# Thiết kế kỹ thuật

Tab này dành cho người làm sản phẩm. Các con số về ngưỡng là giá trị khởi đầu, chọn lại khi có dữ liệu thật.

## Các màn hình

| Màn hình | Ai dùng | Có những gì |
| --- | --- | --- |
| 1. Đọc câu mẫu | Mọi người | Mỗi lần một câu, nút thu và thu lại, thanh tiến độ. Không cho biết từ nào đang được đo |
| 2. Hồ sơ giọng của tôi | Mọi người | 13 nhóm âm kèm xác suất, nút đọc lại, nút xóa |
| 3. Tạo cuộc họp | Thư ký, chủ trì | Tên, giờ, chế độ, người dự, tài liệu, hạn xóa âm thanh; danh sách thuật ngữ và từ viết tắt rút từ tài liệu để thư ký sửa |
| 4. Phòng chờ | Người dự | Thông báo ghi âm, ô Đồng ý, thử mic 5 giây |
| 5. Phòng họp | Người dự | Hình, tiếng, chia sẻ màn hình, đèn báo đang ghi, nút tắt mic |
| 6. Bàn thư ký | Thư ký | Chữ theo từng người, ký hiệu đã đổi, còn nghi và đoạn đã đánh dấu, nút đánh dấu kết luận, tình trạng mic từng người |
| 7. Câu của tôi | Người dự | Tối đa 10 câu, nghe lại, chọn một trong các chữ hoặc tự gõ |
| 8. Biên bản | Thư ký, chủ trì | Nội dung theo mẫu, bấm vào kết luận để nghe đoạn gốc, bấm vào từ đã đổi để thấy ai đổi (máy, luật số, LLM hay người nói), duyệt từ LLM đoán, duyệt, ký, xuất Word và PDF |
| 9. Bảng thuật ngữ | Quản trị | Thêm, sửa, xóa mục; mỗi mục có loại, chữ viết, các cách đọc và nguồn; hàng chờ cách đọc học được để duyệt |

## Luồng âm thanh trong lúc họp

1. Trình duyệt thu mic một kênh. Bật khử tiếng vọng, tắt tự chỉnh âm lượng để so được độ to giữa các máy.
2. LiveKit đưa tiếng từng người về máy chủ thành luồng riêng, kèm tên tài khoản.
3. Silero VAD cắt theo khoảng lặng, mỗi đoạn tối đa 15–20 giây.
4. Ở chế độ cùng phòng, hệ thống chạy bước lọc trùng bên dưới.
5. Gipformer 1.5 trả về 8 bản nghe cho mỗi đoạn. Nếu chạy được trên sherpa-onnx, bước giải mã được cộng điểm cho mọi cách đọc của thuật ngữ trong cuộc họp, gồm cả cách đọc sinh theo hồ sơ của chính người đang nói.
6. Bộ so âm thêm từ theo hồ sơ giọng, bỏ qua âm tiết đã khớp thuật ngữ, chấm điểm bằng mô hình ngữ cảnh đã trộn tài liệu cuộc họp, rồi gắn ký hiệu.
7. Năm bộ dò chạy trên chữ vừa ra và gắn nhãn đoạn đặc biệt.
8. Kết quả gửi về bàn thư ký và lưu vào cơ sở dữ liệu.

### Lọc trùng khi họp cùng phòng

1. Căn lệch giờ giữa các luồng trong khoảng ±300 mili giây.
2. Gom các đoạn chồng thời gian từ 60% trở lên.
3. Nếu chữ của hai đoạn gần giống nhau, giữ luồng có tiếng nói rõ hơn so với nền ồn, bỏ luồng kia.
4. Nếu chữ khác hẳn nhau, giữ cả hai và ghi là nói chồng.
5. Tên người nói là chủ tài khoản của luồng được giữ.

Khi có thêm người ở xa, chỉ một máy trong phòng được phát loa. Lời của người ở xa luôn lấy từ luồng gốc của họ.

## Thuật ngữ cho mỗi cuộc họp

1. Mỗi mục trong bảng thuật ngữ có loại (viết tắt đọc theo chữ cái, viết tắt tiếng Việt, từ tiếng Anh, tên riêng), chữ viết, các cách đọc kiểu Việt, kiểu Anh, cụm đầy đủ và các cách đọc học được.
2. Khi tạo cuộc họp, hệ thống rút thuật ngữ, từ viết tắt và tên riêng từ tài liệu, ghép với bảng thuật ngữ BSR. Thư ký xem và sửa danh sách.
3. Khi một người vào họp, hệ thống áp các nhóm âm có p từ 0,6 trong hồ sơ của họ lên mọi cách đọc để sinh thêm cách đọc. Ví dụ “ép” trong cách đọc chữ F có thêm dạng “ếp” nếu người đó nhập nhóm 13.
4. Danh sách gợi ý của mỗi người chỉ dùng cho luồng tiếng của người đó.
5. Tài liệu cuộc họp được đếm theo ba âm tiết rồi trộn vào mô hình ngữ cảnh. Tỷ lệ trộn chọn trên tập câu riêng.

Nếu Gipformer không chạy được với sherpa-onnx, bộ so âm tự cộng điểm cho bản nghe nào trong 8 bản có chứa một cách đọc của thuật ngữ.

## Năm bộ dò

| Bộ dò | Cách làm | Loại gắn cho đoạn |
| --- | --- | --- |
| 1. Khớp thuật ngữ | So cụm âm tiết với mọi cách đọc trong danh sách của cuộc họp, cho phép lệch một âm tiết | Thuật ngữ đã biết |
| 2. Tên chữ cái | Tìm chuỗi từ hai tên chữ cái liền nhau, kiểu Việt hoặc kiểu Anh, kể cả dạng nhập âm theo hồ sơ | Viết tắt |
| 3. Bản nghe bất đồng | Chỗ 8 bản nghe ra nhiều chữ khác nhau | Không chắc |
| 4. Cụm âm tiết lạ | Điểm của mô hình ngữ cảnh thấp bất thường so với câu xung quanh | Tiếng Anh hoặc tên riêng |
| 5. Số liệu | Từ chỉ số, “phẩy”, “phần trăm”, ngày tháng và đơn vị trong danh sách | Số |

Mỗi đoạn lưu loại, tín hiệu, vị trí và điểm. Một đoạn bị nhiều bộ dò bắt thì gộp lại, giữ mọi tín hiệu.

## Luật đổi số, ngày, đơn vị

- Chỉ đổi khi cả cụm là một số hợp lệ: số nguyên, số thập phân có “phẩy”, phần trăm, ngày tháng, hoặc số kèm đơn vị có trong danh sách.
- Cách nói tắt có thể hiểu nhiều kiểu, như “hai tỷ tám”, thì giữ chữ và đánh dấu còn nghi.
- Trong lúc họp, bàn thư ký vẫn hiện chữ gốc; số chỉ được đổi sau họp.
- Danh sách đơn vị do quản trị sửa, như bảng thuật ngữ.

## Sau họp

1. Luật đổi số, ngày và đơn vị.
2. Gom các đoạn đã đánh dấu và các từ còn nghi. Mỗi chỗ kèm danh sách chọn: từ gốc, tối đa 3 từ thay của bộ so âm, và các thuật ngữ khớp gần.
3. Gửi Qwen3.5-4B từng chỗ, kèm 2 câu trước và sau và danh sách thuật ngữ của cuộc họp. Mô hình trả về một trong ba: chọn một từ trong danh sách, giữ nguyên, hoặc đoán một từ mới.
4. Kiểm tra câu trả lời: từ “chọn” không có trong danh sách thì bỏ và giữ từ gốc; từ “đoán” mang nhãn LLM đoán và chờ thư ký duyệt.
5. Qwen3.5-4B soạn biên bản nháp từ bản đã sửa.
6. Đối chiếu số, ngày, tên và thuật ngữ trong biên bản với bản gỡ băng; lệch thì tô đỏ.
7. Từ vẫn còn nghi gửi cho người nói, tối đa 10 câu mỗi người, hạn 24 giờ.

Lựa chọn của LLM không cập nhật hồ sơ giọng và không tạo cách đọc mới. Chỉ xác nhận của người nói hoặc thư ký mới được tính, để hệ thống không học theo lỗi của máy.

## Bảng thuật ngữ học dần

1. Thư ký hoặc người nói xác nhận một thuật ngữ tại một đoạn đã đánh dấu.
2. Chuỗi âm tiết máy đã nghe tại đó vào hàng chờ, nếu chưa có trong bảng. Chỉ lưu chữ, không lưu âm thanh.
3. Mỗi lần gặp lại cùng chuỗi, số lần gặp tăng lên.
4. Quản trị duyệt thì chuỗi đó thành một cách đọc mới của thuật ngữ; từ chối thì xóa khỏi hàng chờ.

## Dữ liệu lưu trữ

| Bảng | Trường chính | Khi nào xóa |
| --- | --- | --- |
| nguoi\_dung | tên, đơn vị, vai trò | Khi tài khoản bị đóng |
| dong\_y | người, mục đích, nội dung, thời điểm, thời điểm rút | Theo yêu cầu của luật |
| ho\_so\_giong | người, nhóm âm, số từ bị nhập, số từ đã đo | Khi người đó rút đồng ý |
| cuoc\_hop | tên, chế độ, chủ trì, thư ký, hạn xóa âm thanh | Theo quy định lưu trữ |
| nguoi\_tham\_du | cuộc họp, người, đã đồng ý hay chưa | Cùng cuộc họp |
| tai\_lieu | cuộc họp, file, thuật ngữ rút ra | Cùng cuộc họp |
| am\_thanh | cuộc họp, người, file mã hóa, giờ xóa | Đúng giờ xóa, không phụ thuộc việc ký |
| doan | người, giờ bắt đầu, giờ kết thúc, 8 bản nghe, chữ cuối cùng | Cùng cuộc họp |
| doan\_dac\_biet | đoạn, vị trí, loại, tín hiệu, điểm, kết quả, ai quyết | Cùng cuộc họp |
| tu\_danh\_dau | đoạn, vị trí, từ gốc, từ thay, điểm, trạng thái, ai đổi (máy, luật số, LLM, người nói) | Cùng cuộc họp |
| ket\_luan | nội dung, người nhận, hạn, các đoạn gốc | Cùng biên bản |
| bien\_ban | phiên bản, trạng thái, người duyệt, người ký, file | Theo quy định lưu trữ |
| thuat\_ngu | loại, chữ viết, các cách đọc (kiểu Việt, kiểu Anh, cụm đầy đủ), nguồn. Cách đọc theo hồ sơ được tính lúc vào họp, không lưu | Quản trị xóa |
| cach\_doc\_hoc\_duoc | thuật ngữ, chuỗi âm tiết, số lần gặp, trạng thái chờ hay đã duyệt | Khi bị từ chối hoặc thuật ngữ bị xóa |

File âm thanh nằm trên ổ đĩa mã hóa của máy chủ. Một tác vụ chạy mỗi giờ để xóa các file đã đến hạn và ghi lại việc xóa. Nhật ký hệ thống không chứa nội dung cuộc họp.

## API chính

| Lệnh | Việc |
| --- | --- |
| `POST /enroll/sentences/{id}` | Gửi bản thu một câu mẫu, trả về từ nào bị nhập và câu tiếp theo |
| `GET /me/voice-profile` | Xem hồ sơ giọng |
| `DELETE /me/voice-profile` | Xóa hồ sơ giọng |
| `GET /terms`, `PUT /terms/{id}` | Quản trị bảng thuật ngữ |
| `GET /terms/pending`, `POST /terms/pending/{id}/approve` | Xem và duyệt cách đọc học được |
| `POST /meetings` | Tạo cuộc họp |
| `POST /meetings/{id}/terms` | Nạp tài liệu, rút thuật ngữ, lưu danh sách thư ký đã sửa |
| `POST /meetings/{id}/consent` | Ghi nhận đồng ý |
| `POST /meetings/{id}/join` | Cấp quyền vào phòng LiveKit, chỉ khi đã đồng ý; sinh cách đọc thuật ngữ cho người vào |
| `POST /meetings/{id}/start` | Bắt đầu ghi và gỡ băng |
| `WS /meetings/{id}/live` | Đẩy chữ và đoạn đã đánh dấu về bàn thư ký |
| `POST /segments/{id}/conclusion` | Đánh dấu kết luận |
| `POST /meetings/{id}/normalize` | Đổi số, ngày, đơn vị bằng luật |
| `POST /meetings/{id}/review-marked` | LLM xét đoạn đã đánh dấu và từ còn nghi |
| `GET /me/pending-words` | Lấy câu còn nghi của tôi |
| `POST /marked-words/{id}/resolve` | Xác nhận chữ đúng, cập nhật hồ sơ và hàng chờ thuật ngữ |
| `POST /meetings/{id}/minutes` | Soạn biên bản nháp từ bản đã sửa |
| `POST /minutes/{id}/approve` | Thư ký duyệt |
| `POST /minutes/{id}/sign` | Chủ trì ký |
| `GET /minutes/{id}/export` | Xuất Word hoặc PDF |

## Quy tắc soạn biên bản

- Mỗi kết luận phải gắn với ít nhất một đoạn gốc. Không có đoạn gốc thì không đưa vào biên bản.
- Số, ngày và tên trong biên bản phải trùng với bản gỡ băng sau bước đổi bằng luật. Lệch thì đánh dấu đỏ.
- Câu chứa từ còn nghi phải giữ ký hiệu cho đến khi có người xác nhận.
- Từ do LLM chọn giữ ký hiệu đã đổi cho đến khi thư ký duyệt. Từ LLM đoán không vào biên bản khi chưa được duyệt.
- Biên bản chưa duyệt luôn ghi “bản gỡ tự động, chưa kiểm tra”.

## Điều kiện nghiệm thu bản dự thi

- [ ] 4 máy họp cùng phòng trong 15 phút, không hú, không lặp câu
- [ ] Người chưa đồng ý không mở được mic
- [ ] Đọc 13 câu xong thấy hồ sơ giọng, xóa được hồ sơ
- [ ] Từ đã đổi và từ còn nghi hiện đúng ký hiệu, bấm vào thấy từ gốc
- [ ] “e-rờ ép xê xê” và “a ép xi xi” đều ra RFCC khi RFCC có trong bảng thuật ngữ
- [ ] “chín mươi lăm phần trăm” ra 95%; “hai tỷ tám” giữ chữ và có ký hiệu còn nghi
- [ ] LLM trả về từ “chọn” ngoài danh sách thì hệ thống bỏ và giữ từ gốc
- [ ] Từ LLM đoán không vào biên bản khi thư ký chưa duyệt
- [ ] Thuật ngữ được xác nhận hiện trong hàng chờ của bảng thuật ngữ
- [ ] Người nói xác nhận một câu thì biên bản và hồ sơ giọng cùng cập nhật
- [ ] Xuất được Word và PDF đúng mẫu
- [ ] Đến hạn, file âm thanh biến mất và có ghi lại việc xóa
- [ ] Rút mạng internet, hệ thống vẫn chạy trong mạng nội bộ

# Phiếu đọc câu mẫu

Phiếu có 39 câu cho 13 nhóm âm, 20 câu kiểm tra và 10 câu thuật ngữ, tiếng Anh. Mọi người đọc 13 câu vòng 1, mỗi câu đo 2 từ của hai nhóm khác nhau. Nhóm nào có ít nhất 1 từ bị nhập thì đọc thêm 2 câu vòng 2 của nhóm đó.

**Đây là bản nháp.** Cần một người gốc Quảng Ngãi đọc thử và góp ý trước khi dùng, và một kỹ sư lọc dầu xem lại câu thuật ngữ.

## Cách dùng

- Trộn thứ tự các câu, không cho người đọc biết từ nào đang được đo.
- Dặn người đọc: “Nói như lúc họp bình thường, không cần đọc chuẩn”.
- Đếm theo từ, không đếm theo câu. Mỗi từ đo chỉ thuộc một nhóm, ghi trong ngoặc.
- Nhóm 9 đo cả từ thanh hỏi lẫn từ thanh ngã. Từ đo của các nhóm khác không mang thanh hỏi hay ngã.

## Vòng 1: 13 câu, ai cũng đọc

| Mã | Câu đọc | Từ đo (nhóm) |
| --- | --- | --- |
| 1.01 | Cuối tháng này mình nghỉ hai bữa. | cuối (1), nghỉ (9) |
| 1.02 | Chiều nay đoàn mới về tới. | chiều (2), về (12) |
| 1.03 | Điều đó khó khăn lắm. | điều (2), lắm (13) |
| 1.04 | Ở đây ai muốn hỏi thêm? | đây (3), muốn (10) |
| 1.05 | Đọc rồi mới biết. | đọc (4), biết (11) |
| 1.06 | Tập hồ sơ này coi cho kỹ. | tập (5), kỹ (9) |
| 1.07 | Lên tầng hai với tôi. | tầng (5), với (12) |
| 1.08 | Giải pháp này sắp xong rồi. | pháp (6), sắp (13) |
| 1.09 | Nhà ăn luôn có canh mướp. | luôn (10), mướp (8) |
| 1.10 | Nhuộm xong còn ướt. | nhuộm (8), ướt (11) |
| 1.11 | Máy nguội rồi thì nhắc tôi. | nguội (1), nhắc (7) |
| 1.12 | Chắc dầu tới trễ. | chắc (7), dầu (3) |
| 1.13 | Ai làm ở phòng này? | làm (6), phòng (4) |

## Vòng 2: chỉ đọc nhóm có dấu hiệu

| Nhóm | Câu thứ nhất | Câu thứ hai | Từ đo |
| --- | --- | --- | --- |
| 1 | Nước muối chảy ra suối. | Mười người đã tới. | muối, suối, mười, người |
| 2 | Phiếu này ghi chỉ tiêu. | Hiếm khi phải tiếp khách. | phiếu, tiêu, hiếm, tiếp |
| 3 | Xây cầu mới tốn tiền. | Xe đậu ở cổng mấy giờ rồi? | xây, cầu, đậu, mấy |
| 4 | Lọc rồi đóng van lại. | Học xong thì về sớm. | lọc, đóng, học, xong |
| 5 | Cấp trên cần gấp. | Nước chấm hơi đậm. | cấp, gấp, chấm, đậm |
| 6 | Giám đốc tới tham quan. | Tháp này giảm áp rồi. | giám, tham, tháp, áp |
| 7 | Ống bị tắc, phải mắc lại. | Giá tăng gần bằng năm ngoái. | tắc, mắc, tăng, bằng |
| 8 | Thuyền buồm chở cá ướp. | Vườn ươm hơi luộm thuộm. | buồm, ướp, ươm, luộm |
| 9 | Máy cũ sẽ đổi sau. | Mở sổ ra coi đủ chưa. | cũ, sẽ, mở, đủ |
| 10 | Phiên này gồm ba đơn vị. | Tuyến ống mượn của đội hai. | phiên, đơn, tuyến, mượn |
| 11 | Chi tiết này bị sót. | Nước chảy suốt, sàn trơn trượt. | tiết, sót, suốt, trượt |
| 12 | Vô ca nhớ mang vé. | Việc này vui lắm. | vô, vé, việc, vui |
| 13 | Năm nay gặp khó. | Kẹp này nằm sai chỗ. | năm, gặp, kẹp, nằm |

## 20 câu kiểm tra

Những câu này chỉ dùng để chấm kết quả, không dùng lập hồ sơ giọng. Từ kiểm tra ở đây không trùng với từ đo ở trên.

| Mã | Câu đọc | Kiểm tra (nhóm) |
| --- | --- | --- |
| K01 | Máy phát đặt ở đuôi xưởng. | đuôi (1) |
| K02 | Kiểu van này ngưng sản xuất. | kiểu (2) |
| K03 | Đầu ca phải ghi sổ. | đầu (3) |
| K04 | Vòng bi bơm bị mòn. | vòng (4) |
| K05 | Vật tư tới chậm ba ngày. | chậm (5) |
| K06 | Nạp liệu xong mới khởi động lò. | nạp (6) |
| K07 | Mặt đường hơi trơn. | mặt (7) |
| K08 | Con bướm bay vào tủ điện. | bướm (8) |
| K09 | Đề nghị sửa lỗi hôm trước. | sửa, lỗi (9) |
| K10 | Chuyến hàng sau tới muộn. | chuyến, muộn (10) |
| K11 | Hai con ốc bị tuột. | tuột (11) |
| K12 | Ví dụ này dễ hiểu. | ví (12) |
| K13 | Khách ghé thăm xưởng. | thăm (13) |
| K14 | Phân xưởng RFCC dừng bảo dưỡng hai tuần. | thuật ngữ |
| K15 | Cụm CDU chạy chín mươi lăm phần trăm công suất. | thuật ngữ, số |
| K16 | Hạn nộp là ngày mười lăm tháng ba. | ngày |
| K17 | Chi phí dự kiến hai tỷ tám trăm triệu đồng. | số tiền |
| K18 | Tuần này tổ ba thiếu hai thợ hàn. | tuần, thiếu, hàn (nhiều nhóm) |
| K19 | Khu bồn chứa cần sơn lại trước mùa mưa. | cần, sơn (nhiều nhóm) |
| K20 | Anh Tâm xin dời lịch họp sang thứ sáu. | Tâm, họp (nhiều nhóm) |

## 10 câu thuật ngữ và tiếng Anh

Dặn người đọc đọc từ viết tắt và từ tiếng Anh theo cách họ quen dùng. Người thu ghi lại họ đọc từ viết tắt kiểu Việt hay kiểu Anh. Các câu này cùng K14–K17 dùng để đo bảng thuật ngữ, bộ dò, luật đổi số và bước LLM.

| Mã | Câu đọc | Kiểm tra |
| --- | --- | --- |
| T01 | Tuần sau RFCC shutdown để thay catalyst. | viết tắt, tiếng Anh |
| T02 | Báo cáo HSE gửi trước deadline thứ sáu. | viết tắt, tiếng Anh |
| T03 | Áp suất đầu ra là mười hai phẩy năm bar. | số thập phân, đơn vị |
| T04 | Nhiệt độ đầu ra lò gia nhiệt là ba trăm năm mươi độ C. | số, đơn vị |
| T05 | Hàm lượng lưu huỳnh còn mười lăm ppm. | số, đơn vị |
| T06 | Đội PCCC kiểm tra lại toàn bộ khu bồn. | viết tắt tiếng Việt |
| T07 | KPI quý này đạt chín mươi tám phần trăm. | viết tắt, số |
| T08 | Lịch turnaround đã chốt vào tháng sáu. | tiếng Anh, ngày |
| T09 | Anh check lại cái report hôm qua giúp em. | tiếng Anh |
| T10 | Ca đêm ghi nhận ba lần trip máy nén. | tiếng Anh, số |

# Việc của nhóm

Tab này dùng nội bộ, không đưa vào hồ sơ nộp.

## Việc cần làm

**Tuần 22–28/12, quyết định hướng đi**

- [ ] Chạy Gipformer 1.5 trên giọng Quảng Ngãi của ViMD, chia lỗi theo 13 nhóm âm, thuật ngữ, viết tắt, tiếng Anh, số và loại khác
- [ ] Thử Gipformer 1.5 trên sherpa-onnx, bật gợi ý thuật ngữ với RFCC và CDU đọc cả kiểu Việt lẫn kiểu Anh
- [ ] Thử thu tiếng liên tục 60 phút bằng trang web trên một iPhone và một máy Android
- [ ] Hỏi ban tổ chức: phòng họp BSR có cho dùng điện thoại không, thường họp chung phòng hay từ xa
- [ ] Hỏi tác giả ViMD về quyền sử dụng; lưu trang giấy phép Gipformer 1.5; kiểm tra giấy phép LSVSC ở nguồn gốc
- [ ] Liên hệ hội đồng hương Quảng Ngãi để tìm 10 người đọc mẫu

**29/12–11/01, dựng nền**

- [ ] Cài LiveKit trên máy của nhóm, 3 máy vào chung một cuộc họp, lưu tiếng từng người
- [ ] Lập bảng thuật ngữ BSR từ tài liệu công khai: mỗi mục có loại, chữ viết, cách đọc kiểu Việt và kiểu Anh
- [ ] Viết luật đổi số, ngày, đơn vị; thử trên K15–K17 và T03–T05 dạng chữ
- [ ] Tải toàn văn nghiên cứu về ba nhóm thổ ngữ Quảng Ngãi, kiểm tra bảng 13 nhóm âm cho từng nhóm; tìm tài liệu về v/d ở Quảng Ngãi
- [ ] Nhờ người gốc Quảng Ngãi góp ý phiếu đọc; nhờ kỹ sư lọc dầu xem câu thuật ngữ
- [ ] Soạn phiếu đồng ý thu giọng

**12–31/01, làm sản phẩm và thu giọng**

- [ ] Nối gỡ băng, hồ sơ giọng, bộ so âm và gợi ý thuật ngữ vào cuộc họp
- [ ] Viết năm bộ dò; đo tỷ lệ thuật ngữ và từ tiếng Anh được đánh dấu
- [ ] Làm chế độ cùng phòng
- [ ] Thu 19 người, mỗi người thêm 10 câu T; hai người gõ lại độc lập
- [ ] Chỉ khi gợi ý thuật ngữ chưa đủ: tinh chỉnh nhẹ, đo lại ba miền, kém quá 0,5 điểm thì bỏ
- [ ] Phỏng vấn ít nhất 5 thư ký hoặc nhân viên hành chính; hỏi cả những từ viết tắt, từ tiếng Anh hay gặp
- [ ] Ngày 31/01: quyết định ở lại Bảng B hay chuyển sang Bảng A

**01–03/02 và 11–27/02, đo và nộp**

- [ ] Nối LLM sửa đoạn đã đánh dấu và hàng chờ thuật ngữ
- [ ] Đo bước LLM: số câu phải hỏi lại, số từ đổi sai, số từ LLM đoán bị bác; đo thời gian với cuộc họp 60 phút
- [ ] Xong màn hình xác nhận câu, biên bản, xuất file
- [ ] 3 cuộc họp mô phỏng 15 phút; so ba cấu hình; đo tốc độ
- [ ] Cập nhật Phần VII bằng số liệu thật, kể cả kết quả không tốt
- [ ] Quay video, làm poster, chuyển vào mẫu, soát và nộp

## Bám tiêu chí chấm Bảng B

| Tiêu chí | Điểm | Bằng chứng cần có |
| --- | --- | --- |
| Đúng chủ đề | 15 | Mục 2.1 và bảng đối chiếu đề ở mục 7.3 |
| Tính mới và sáng tạo | 25 | Mục 3.3: hồ sơ giọng, bảng thuật ngữ học dần, LLM chỉ sửa đoạn đã đánh dấu; kết quả so ba cấu hình |
| Cơ sở khoa học và công nghệ | 10 | Mục 3.4, tài liệu ngữ âm đã đọc toàn văn |
| Mức độ hoàn thiện và kết quả thử nghiệm | 15 | Phần VII, video, đường dẫn dùng thử |
| Tính ứng dụng và khả năng triển khai | 20 | Họp cùng phòng, thuật ngữ và số liệu ghi đúng, đo tốc độ, phỏng vấn thư ký |
| Giá trị, tác động và tiềm năng | 10 | So thời gian với ghi tay |
| Trình bày và phản biện | 5 | Video, poster, trình diễn trực tiếp |

## Kịch bản video 3 phút

| Thời gian | Cảnh |
| --- | --- |
| 0:00–0:25 | Một câu giọng Quảng Ngãi có từ viết tắt bị gỡ băng sai |
| 0:25–0:50 | Đọc câu mẫu trên điện thoại, hồ sơ giọng hiện ra |
| 0:50–1:50 | Bốn người họp cùng phòng, chữ hiện đúng tên, từ được sửa có ký hiệu, đoạn lạ được đánh dấu |
| 1:50–2:20 | Sau họp: từ tiếng Anh và số được sửa, thư ký duyệt từ LLM đoán, chủ trì ký |
| 2:20–3:00 | Biên bản Word, bảng kết quả theo nhóm giọng và thuật ngữ, âm thanh bị xóa |

## Câu hỏi phản biện dễ gặp

- **Vì sao không dùng Google Meet?** Google Meet đã gỡ băng tiếng Việt từ tháng 12/2026, nhưng xử lý trên đám mây và chưa thấy công bố về giọng Quảng Ngãi. Nhóm nên tự thử và mang số liệu so sánh đi thi.
- **Đề không nhắc thuật ngữ, sao lại làm?** Biên bản họp kỹ thuật sai từ viết tắt hay số liệu thì khó dùng. Phần này phục vụ tiêu chí tiềm năng ứng dụng tại BSR.
- **Điểm mới khác gì G-SPIN?** 13 nhóm âm lấy từ khảo sát giọng Quảng Ngãi, mức áp dụng đo riêng từng người, và người nói tự xác nhận.
- **Sao không dùng một bảng chung cho mọi người Quảng Ngãi?** Trên chữ, với người nhập đủ 13 nhóm thì hai cách như nhau. Với người chỉ nhập một phần, bảng chung khôi phục 83,3% còn hồ sơ khôi phục 98,0%; bảng chung còn đổi sai 39 từ của người giọng Bắc.
- **Sao không để LLM sửa thẳng cả bản gỡ băng?** LLM sửa tự do có thể đưa vào từ không ai nói. HọpRõ chỉ cho LLM xét đoạn đã đánh dấu; từ nó đoán ngoài danh sách phải được thư ký duyệt.
- **Sao số không giao cho LLM?** Một con số sai trong biên bản nguy hiểm hơn một thuật ngữ sai, và đổi số có luật rõ ràng. Chỗ nào luật không chắc thì giữ chữ để người xem.
- **Từ không bị đánh dấu thì sao?** Thì LLM không xét tới. Vì vậy nhóm đo riêng tỷ lệ được đánh dấu và báo cáo cả số bị sót.
- **Sao không dạy Gipformer luôn giọng Quảng Ngãi?** Không có đủ giọng thật có nhãn. Dạy bằng giọng tổng hợp kiểu nhập âm thì mô hình sẽ viết “cuối” cả khi người giọng Bắc nói “cúi”. Mô hình nghe giữ nguyên; phần sửa nhập âm nằm ở hồ sơ từng người.
- **19 người có đủ không?** Chưa đủ để khẳng định cho cả tỉnh. Kết quả đi kèm khoảng tin cậy và kế hoạch thu thêm.
- **Máy đổi sai thì sao?** Từ gốc luôn được giữ, chỗ đổi luôn có ký hiệu, và con người duyệt cuối cùng.

## Hồ sơ phải nộp trước 23:59 ngày 01/03/2027

- [ ] Phiếu đăng ký (Phụ lục 1)
- [ ] Thuyết minh (Phụ lục 2): A4, Times New Roman, cỡ 13, nên dài 15–100 trang
- [ ] Cam kết có chữ ký (Phần VIII)
- [ ] Video tối đa 3 phút và 500 MB
- [ ] Poster khổ A1, PNG hoặc JPG, có mã QR dẫn tới sản phẩm (Phụ lục 3)
- [ ] Ảnh đội thi
