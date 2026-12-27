# Bàn giao tập 4 (26/12/2026)

Người làm: phiên đang làm tập 3, sau khi tập 3 **xong hẳn**. Người soát: phiên viết kịch bản tập 4 ("Nhân Viên Edit").

## Đã có

- `tips.json`: lời kể đã được chủ kênh duyệt (đừng sửa lời), 64 đoạn, 8 chương, **205 clip** đã tả đủ, `check` 0 lỗi, có `spelling` cho tên Nhật.
- `tham_chieu.json`: mỗi khung đầu vẽ theo ảnh mẫu nào. `me` người mẹ, `con` con trai, `ba` bà người Nhật, `yo` cô người Nhật, `bat` năm cái bát, `g` Pip, `=id` khung đã vẽ trước của cùng chỗ.
- `voice/c1_*`: giọng chương 1, đã soát chữ khớp. `review/giong_chuong1.mp3` chờ chủ kênh nghe.
- `cong_cu/ve4.py` (vẽ bằng Flow, một luồng, profile `357e1adc`), `cong_cu/nghe4.py` (nghe soát giọng).
- Chưa có ảnh mẫu, ảnh khung đầu, clip nào.

## Thứ tự làm

1. `python cong_cu\ve4.py mau` (5 ảnh mẫu). Nhìn, rồi báo người soát.
2. `python cong_cu\ve4.py canh` kèm 22 id của chương 1. Nhìn từng ảnh, báo người soát.
3. Quay chương 1, thu giọng còn thiếu, `tip_film ... cut 1`. Báo người soát.
4. **Gửi chủ kênh chương 1 và chờ duyệt**, rồi mới làm chương 2-8.
5. Thu giọng xong chạy `nghe4.py` bằng Python của VoiceStudio; chỗ nào lệch thì thu lại. Chủ kênh nghe lại tên Nhật, nhất là chữ "kakeibo" ở đoạn `c3_02` (máy nghe không phán được).

## Phải giữ

- Flow chỉ dùng profile `357e1adc`; profile `07c08e12` đang bị cảnh báo, không đụng. Flow báo lỗi hay dừng thì **không thử lại**, chuyển sang vẽ bằng Grok qua bot Telegram và làm tiếp (chủ kênh dặn). Không mở web Grok. Vẽ bằng bot thì phải gửi kèm ảnh mẫu người và bát, vì `tip_film frames` chỉ gửi ảnh Pip.
- Video chỉ quay bằng bot. Bot từ chối thì viết cách khác, không gửi lại.
- Một lúc chỉ một Chatterbox trên card; đừng quay màn hình hay thu giọng chồng nhau.
- Khi nhìn ảnh: người đứng chỗ an toàn; tay đủ ngón; thứ ghi trong `before` thấy rõ; không có chữ giả trên sổ, lịch, phong bì, bảng hiệu; mẹ, con, hai người Nhật, năm cái bát (trắng, xanh dương, xanh lá, vàng, nâu đỏ) và cuốn sổ xanh giống nhau suốt tập; khung không có Pip thì không được mọc Pip.
- Không vẽ cảnh lịch sử, không vẽ mặt bà Hani Motoko.
- Không tải lên, không đăng gì.
