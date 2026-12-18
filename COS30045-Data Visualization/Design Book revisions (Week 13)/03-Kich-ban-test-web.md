# Kịch bản test web với bạn bè

*Few cases, long stays*, nhóm MienTayDuo. Kịch bản này đi cùng bộ kit tiếng Anh `02-Usability-kit.md`: các task,
câu hỏi và bảng ghi kết quả giống hệt bên đó, nên kết quả điền thẳng vào Bảng 21, 22 của Design Book (mục 4.2) và
dùng được trong bài reflection.

---

## 1. Chuẩn bị (làm trước buổi test)

**Chọn người test**
- 5 bạn (ít nhất 3), **không học COS30045**. Nên có bạn ít đọc biểu đồ, không chỉ bạn học IT.
- Ít nhất 1 bạn dùng **điện thoại**, và nếu được thì 1 bạn chỉ dùng **bàn phím** (không chuột, không trackpad).
- Mỗi bạn ghi bằng mã P1, P2, ... Không ghi tên vào tờ ghi chép.

**Phân vai**
- Huy: dẫn buổi test (đọc lời dẫn, đọc task, bấm giờ).
- Thong: ghi chép. Nếu test một mình thì Huy vừa dẫn vừa ghi, chỉ ghi kết quả C/H/F, thời gian, điểm 1-7 và câu
  nói đáng chú ý.

**In sẵn** (từ `02-Usability-kit.md`)
- Explanatory statement (B.1): 1 bản cho mỗi bạn giữ.
- Consent form (B.2): 1 bản mỗi bạn ký. **Chưa ký thì chưa test.**
- Bảng SUS (B.6): 1 bản mỗi bạn.
- Record sheets (mục C): 1 bộ cho người ghi.

**Mở web**
- Laptop: trong thư mục repo chạy `python3 -m http.server 8000 --bind 127.0.0.1`, mở http://127.0.0.1:8000.
- Điện thoại: dùng link Mercury nếu web đã upload. Nếu chưa, chạy server với `--bind 0.0.0.0`, điện thoại và laptop
  chung Wi-Fi, mở `http://<IP laptop>:8000`. Tắt server ngay sau buổi test.
- **Mỗi bạn mở một cửa sổ ẩn danh mới**, vì web lưu nhóm tuổi đã chọn và cài đặt hiển thị trong trình duyệt. Không
  làm vậy thì bạn sau sẽ thấy lựa chọn của bạn trước.
- Bắt đầu ở trang Home, cuộn lên đầu trang.

---

## 2. Trình tự một buổi (khoảng 25 phút)

| Bước | Việc | Thời gian |
|---|---|---|
| 1 | Chào, đưa explanatory statement cho bạn đọc | 2 phút |
| 2 | Bạn ký consent form | 1 phút |
| 3 | Đọc lời dẫn (mục 3) | 1 phút |
| 4 | Hỏi 5 câu thông tin (mục 4) | 2 phút |
| 5 | 8 task, sau mỗi task hỏi điểm dễ/khó (mục 5) | 12-15 phút |
| 6 | Bạn điền bảng SUS | 3 phút |
| 7 | 3 câu hỏi cuối, cảm ơn (mục 6) | 3 phút |

---

## 3. Lời dẫn (đọc to)

> "Cảm ơn bạn đã giúp tụi mình. Tụi mình đang test một trang web về tai nạn của người đi bộ ở Úc. Tụi mình test cái
> web, không phải test bạn. Nếu chỗ nào khó tìm hay khó hiểu thì đó là lỗi của web, và đó chính là điều tụi mình cần
> biết.
>
> Trong lúc làm, bạn nói to lên những gì bạn đang nghĩ: bạn đang nhìn gì, bạn nghĩ bấm vào đâu sẽ ra gì, chỗ nào làm
> bạn bất ngờ. Nói tiếng Việt thoải mái. Web viết bằng tiếng Anh, chữ nào không hiểu cứ nói.
>
> Mình sẽ đọc 8 câu hỏi ngắn, bạn dùng web để trả lời. Mình không gợi ý đáp án được, nhưng bạn có thể dừng bất cứ lúc
> nào. Sau đó có một bảng hỏi ngắn. Tổng cộng khoảng 25 phút."

---

## 4. Thông tin người test (hỏi nhanh, khoanh vào record sheet)

1. Nhóm tuổi: dưới 20 / 20-24 / 25-29 / 30 trở lên
2. Ngành học
3. Bạn có hay đọc biểu đồ, bài báo có số liệu không? Không bao giờ / Vài lần một năm / Hằng tháng / Hằng tuần
4. Thiết bị hôm nay: laptop có chuột hoặc trackpad / laptop chỉ dùng bàn phím / điện thoại
5. Bạn có dùng phóng to, chữ lớn, độ tương phản cao hay trình đọc màn hình khi lướt web không?

---

## 5. Tám task

**Cách đọc:** đọc câu tiếng Anh y như trong bảng (để kết quả khớp với kit), rồi nói lại ý bằng tiếng Việt nếu bạn
cần. **Không nói tên trang, tên nút hay tên biểu đồ.** Task sau bắt đầu ở chỗ task trước kết thúc.

**Ghi lại cho mỗi task:**
- Kết quả: **C** (tự làm được), **H** (làm được nhờ gợi ý), **F** (không làm được).
- Thời gian (giây), từ lúc đọc xong câu hỏi đến lúc bạn trả lời.
- Bạn đi đường nào: vào trang nào trước, bấm nhầm chỗ nào.
- Câu bạn nói nguyên văn nếu đáng chú ý, nhất là lúc bối rối hay bất ngờ.

**Quy tắc kẹt:** bạn loay hoay quá 2 phút thì chỉ vào phần liên quan trên trang và ghi **H**. Bạn trả lời sai rồi
chuyển sang task khác thì ghi **F**, không sửa cho bạn.

| | Đọc cho bạn (tiếng Anh) | Ý tiếng Việt | Đáp án | Thường nằm ở (chỉ người ghi xem) |
|---|---|---|---|---|
| T1 | About how many hospital beds were filled by injured pedestrians on an average day in 2021? | Năm 2021, trung bình mỗi ngày người đi bộ bị thương chiếm khoảng bao nhiêu giường bệnh? | Khoảng 62 | Home |
| T2 | Were pedestrians a larger share of hospital bed days than of admissions in every year shown? | Năm nào người đi bộ cũng chiếm tỉ lệ ngày nằm viện cao hơn tỉ lệ ca nhập viện phải không? | Đúng, mọi năm 2011-2021 | The big picture |
| T3 | If the bed days of patients who died are left out, is that gap still there? | Nếu bỏ ngày nằm viện của bệnh nhân tử vong ra thì khoảng chênh đó còn không? | Còn (dữ liệu tử vong có đến 2020) | The big picture |
| T4 | Which age group spends the most days in hospital after being hit while walking, relative to its population? About how many times the average is that? | Tính theo dân số, nhóm tuổi nào nằm viện nhiều ngày nhất khi bị tông lúc đi bộ? Gấp khoảng mấy lần mức trung bình? | 75 tuổi trở lên; khoảng 2,7 lần | Story 1 |
| T5 | For people aged 65 to 74, being hit by which kind of vehicle leads to the longest hospital stays? | Với người 65-74 tuổi, bị loại xe nào tông thì nằm viện lâu nhất? | Xe tải hoặc xe buýt | Story 2 |
| T6 | Was the pedestrian share of road-injury admissions higher in winter than in summer in every year? | Năm nào tỉ lệ người đi bộ trong các ca nhập viện do tai nạn giao thông cũng cao hơn vào mùa đông so với mùa hè phải không? | Đúng, cả 11 năm | Story 3 (chế độ year by year) |
| T7 | For which age group are pedestrians the largest share of road-injury admissions? | Ở nhóm tuổi nào, người đi bộ chiếm tỉ lệ lớn nhất trong các ca nhập viện do tai nạn giao thông? | 0-7 tuổi (khoảng 17%) | Story 4 |
| T8 | If pedestrian bed days fell by 30%, about how many hospital beds a day would that free? Name one other thing the site suggests could be done. | Nếu ngày nằm viện của người đi bộ giảm 30% thì mỗi ngày trống ra khoảng bao nhiêu giường? Kể thêm một giải pháp mà web đề xuất. | Khoảng 19 giường; bất kỳ giải pháp nào trong phần "What can be done" | What can be done |

**Sau mỗi task hỏi:** "Từ 1 đến 7, task này khó hay dễ? 1 là rất khó, 7 là rất dễ." Ghi điểm vào ô của task.

---

## 6. Sau 8 task

**Bảng SUS:** đưa bản in B.6 cho bạn tự điền, 1 là rất không đồng ý, 5 là rất đồng ý. Nếu bạn hỏi nghĩa câu nào thì
giải thích bằng tiếng Việt, đừng gợi ý nên chọn mấy.

**Ba câu hỏi cuối** (ghi nguyên văn, đây là phần đắt giá nhất cho bài reflection):
1. "Chỗ nào trên web làm bạn bối rối nhất?"
2. "Mấy tấm ảnh trước/sau ở cuối mỗi story có giúp bạn hiểu nên làm gì không? Vì sao?"
3. "Nói trong một câu: web này muốn nói điều gì?"

Rồi cảm ơn bạn và kết thúc.

---

## 7. Mấy điều cần nhớ khi dẫn

- Đừng giải thích biểu đồ, đừng gật đầu khi bạn đúng, đừng lắc đầu khi bạn sai. Chỉ nói "ừ", "bạn nói tiếp đi".
- Bạn im lặng lâu thì hỏi: "Bạn đang tìm gì vậy?" hoặc "Bạn nghĩ cái này là gì?"
- Bạn hỏi "đúng không?" thì đáp: "Bạn nghĩ sao thì trả lời vậy, lát nữa mình nói."
- Bạn dùng điện thoại: để ý chữ có nhỏ quá không, có bấm nhầm không, kéo thanh trượt ảnh trước/sau có dễ không.
- Bạn chỉ dùng bàn phím: để ý bạn có thấy mình đang ở đâu (viền focus) không, có tới được thanh trượt năm, máy tính
  giường, thanh trượt ảnh không.
- Bạn thấy chủ đề tai nạn làm bạn khó chịu thì hỏi bạn có muốn dừng không.

---

## 8. Sau tất cả các buổi

1. Tính điểm SUS từng bạn: câu lẻ lấy điểm trừ 1, câu chẵn lấy 5 trừ điểm, cộng 10 câu lại rồi nhân 2,5 (thang 0-100,
   trung bình chung là 68).
2. Điền Bảng 21 (task) và Bảng 22 (SUS và vấn đề) trong kit.
3. Gom vấn đề: một vấn đề làm bạn không làm được task là **high**; làm chậm hoặc hiểu sai là **medium**; chỉ là chi tiết
   nhỏ là **low**. Đánh dấu vấn đề nào gặp ở từ 2 bạn trở lên.
4. Tiêu chí đạt (mục 4.2 Design Book): mỗi task có ít nhất 4/5 bạn tự làm được, SUS trung bình từ 68 trở lên.
5. Gửi Claude ảnh chụp hoặc gõ lại record sheets và các câu nói nguyên văn. Claude sẽ điền mục 4.2 (Results, Problems,
   Changes), Phụ lục C của Design Book, và thêm một hai đoạn vào bài reflection.
6. Cất consent form đã ký riêng, không để chung với tờ ghi chép.
