# Danh Sách Cần Sửa & Nâng Cấp Cho CStudio

> Tài liệu này lọc gọn từ quá trình phân tích RED-ON TV, **chỉ giữ lại các hạng mục thực sự cần sửa và nâng cấp cho `E:\CStudio`**, bỏ toàn bộ phần mô tả dài dòng và các tính năng thừa không phục vụ dây chuyền làm phim của CStudio.

---

## P0 — Cần sửa ngay (Gỡ điểm nghẽn sống còn)

### 1. Gỡ khóa cứng Google Flow + GPMLogin → Thêm tầng Multi-Provider & Failover
- **Vấn đề hiện tại:** Toàn bộ khâu tạo ảnh/video của CStudio nằm chết trong `backend/gpm_cluster/flow_automator.py` + `profile_pool.py` (chỉ chạy Google Flow qua GPMLogin CDP). Khi hết quota, Flow đổi DOM hoặc GPMLogin nghẽn là đứng toàn bộ dây chuyền.
- **Cần sửa cho CStudio:**
  - Tách interface `VideoProvider` / `ImageProvider` + `ModelRouter` (hỗ trợ `priority`, `weight`, `concurrency_limit`, tự động failover sang kênh dự phòng khi kênh chính báo lỗi/hết quota).
  - Thêm ít nhất 2 kênh chạy song song với Google Flow:
    1. **Chrome Extension cục bộ (`ws://127.0.0.1`)** dùng `chrome.debugger` chạy thẳng trên Chrome thật đã đăng nhập (bắt mạng thay vì cào DOM, chống gửi đúp bằng `submittedJobs`, hỗ trợ cả **Google Flow** lẫn **Grok Imagine 6/10/15s**).
    2. **API trực tiếp** cho 2–3 nhà cung cấp chủ lực (Seedance/Jimeng, Kling hoặc Hailuo/Wan) để chạy dự phòng hoặc render hàng loạt không cần mở trình duyệt.
  - Bổ sung bảng log gọi kênh chuẩn (mã lỗi, thời gian poll, lần thử, kênh được chọn) để soi điểm nghẽn thật.
- **Tệp tác động:** `backend/gpm_cluster/flow_automator.py`, `backend/gpm_cluster/profile_pool.py`, thêm `backend/providers/` (`router.py`, `flow_provider.py`, `grok_provider.py`, `api_providers.py`).

### 2. Chuyển lưu trữ từ `episode_bible.json` phẳng → SQLite có phiên bản & chọn Take A/B
- **Vấn đề hiện tại:** Mỗi tập phim lưu dồn trong 1 file JSON (`episode_bible.json`), không có lịch sử sửa từng shot, khó dùng lại nhân vật/giọng nói xuyên tập, không lưu được nhiều take song song để người dùng chọn trên giao diện (dù `backend/core/studio_producer.py` đã có logic multi-take nhưng chưa có UI/DB quản lý take).
- **Cần sửa cho CStudio:**
  - Dùng SQLite WAL cục bộ (`workspace_projects/cstudio.db`) với bộ bảng gọn, đúng trọng tâm:
    - `assets`, `asset_versions`, `asset_representations` (nhân vật, bối cảnh, đạo cụ có nhiều phiên bản & nhiều góc ảnh, tái sử dụng xuyên tập thay cho `_shared_character_anchors` rời rạc).
    - `voice_profiles`, `character_voice_bindings` (gắn cố định giọng OmniVoice/Kokoro/Flow vào từng nhân vật).
    - `style_profiles` (preset ánh sáng/màu sắc dùng chung cho cả series).
    - `shots`, `shot_revisions`, `shot_artifacts` (lưu nhiều take đã render + cờ `selected` để đổi take ngay trên UI).
  - Giữ cơ chế xuất `episode_bible.json` / `.fountain` để tương thích ngược với các tập cũ.
- **Tệp tác động:** Thêm `backend/db/` (`schema.py`, `repository.py`), cập nhật `backend/core/continuity_engine.py`, `backend/core/character_casting_engine.py`, `backend/main.py`, `frontend/src/components/StudioWorkbench.tsx`.

### 3. Sửa quy trình chạy 1 lèo mù → Thêm duyệt theo chặng & chọn Take ngay trên UI
- **Vấn đề hiện tại:** `POST /api/v1/autonomous/produce` chạy một mạch từ đầu tới cuối; nếu sai tạo hình nhân vật hoặc kịch bản chưa đạt ở bước đầu, hệ thống vẫn đốt hết toàn bộ lượt render 160–200 shot rồi mới phát hiện.
- **Cần sửa cho CStudio:**
  - Chia sản xuất thành 4 chặng có chốt xác nhận rõ ràng (hoặc tùy chọn chạy tự động nếu người dùng bật):
    1. **Kịch bản & Dàn ý** (duyệt/sửa trước khi sinh shot).
    2. **Assets (Nhân vật + Bối cảnh + Đạo cụ)** (chốt anchor sạch 100% rồi mới sang khung hình).
    3. **Keyframes (Khung hình đầu từng shot)** (duyệt hoặc render lại riêng các shot xấu).
    4. **Videos & Master** (chọn Take A/B cho từng shot trước khi ghép NVENC + CapCut Draft).
  - Thêm nút **Render lại 1 shot / 1 anchor** và **Đổi Take** ngay trên màn hình `Phòng chiếu` và `Kiểm định file`.
- **Tệp tác động:** `backend/core/agy_director.py`, `backend/main.py`, `frontend/src/components/ProductionWorkspace.tsx`, `frontend/src/components/ForensicsWorkspace.tsx`.

---

## P1 — Nâng mạnh chất lượng phim & tiết kiệm chi phí

### 4. Tách `Shot` (cảnh đơn) và `Segment` (nhịp video 10–15s gộp 2–3 shot)
- **Vấn đề hiện tại:** CStudio đang gắn cứng 1 shot = 1 clip video riêng lẻ. Với phim 160–200 shot, vừa tốn gấp 2–3 lần lượt render vừa hay bị đứt mạch diễn xuất ở điểm cắt.
- **Cần sửa cho CStudio:**
  - Thêm thực thể `Segment` (gom 2–3 shot liền kề cùng bối cảnh thành 1 nhịp video 10–15s chạy bằng đa ảnh tham chiếu / Ingredients).
  - Tách riêng `segment_prompt` (gọi tên nhân vật thật + thoại trong ngoặc kép) với `shot.image_prompt` / `shot.video_prompt`.
  - Cập nhật `backend/nle_editor/timeline_composer.py` và `nvenc_renderer.py` để cắt/nối linh hoạt cả clip theo Shot lẫn clip theo Segment.
- **Tệp tác động:** `backend/core/continuity_engine.py`, `backend/core/agy_director.py`, `backend/nle_editor/timeline_composer.py`, `backend/nle_editor/nvenc_renderer.py`.

### 5. Bổ sung bộ kiểm tra kịch bản & prompt deterministic sau mỗi lần sửa
- **Vấn đề hiện tại:** Prompt gửi vào Google Flow hay quá dài, bị rò tên nhân vật dẫn đến loạn mặt, hoặc thiếu bản dịch tiếng Việt khi biên tập lại — chỉ phát hiện muộn lúc render hoặc lúc chạy `media_auditor.py`.
- **Cần sửa cho CStudio:**
  - Viết hàm `check_project_script_integrity(project)` chạy ngay sau mỗi lần sinh/sửa kịch bản hoặc shot:
    - Kiểm tra giới hạn độ dài cứng cho từng trường (`image_prompt`, `video_prompt`, `dialogue`).
    - Kiểm tra ép dùng mã tài sản (`C1/L1/P1`) đúng bảng cast, bắt lỗi rò tên nhân vật/từ nhạy cảm gây chặn kiểm duyệt Flow.
    - Kiểm tra đủ bản dịch tiếng Việt và không trùng thoại giữa các shot liền kề.
  - Trả biên nhận kiểm tra rõ số lượng lỗi + danh sách đúng số shot lỗi ngay cho cả UI lẫn AI Director.
- **Tệp tác động:** `backend/core/continuity_engine.py`, `backend/core/media_auditor.py`, `backend/core/agy_director.py`.

### 6. Cho AI Director xem đoạn MP4 & nghe WAV gốc khi cần (thay vì chỉ ảnh tĩnh)
- **Vấn đề hiện tại:** Khi kiểm tra chất lượng bằng AI (`agy_vision_qc`), CStudio mới chỉ gửi ảnh contact sheet JPEG tĩnh, nên AI không đánh giá được chuyển động máy, lỗi khựng/méo giữa clip, lỗi khớp môi hay câu thoại bị cắt cụt chữ cuối.
- **Cần sửa cho CStudio:**
  - Giữ nguyên OpenCV/YuNet/SFace/Whisper làm vòng lọc cục bộ miễn phí đầu tiên (0 token).
  - Chỉ với các shot nghi lỗi hoặc khi người dùng bấm kiểm tra sâu trên UI: cắt đoạn MP4/WAV ngắn (≤15 giây) gửi trực tiếp cho Gemini đa phương thức (`video_url` / `input_audio`) để kiểm chứng chuyển động và nghe lại đúng đoạn đã cắt trước khi chốt điểm trim trong `ai_film_editor.py`.
- **Tệp tác động:** `backend/core/vision_qc_gates.py`, `backend/core/agy_director.py`, `backend/nle_editor/ai_film_editor.py`.

### 7. Nâng cấp AI Director thành Durable + Idempotent + Nén Context + Bẻ lái (`/steer`)
- **Vấn đề hiện tại:** Phiên `run_antigravity_director_session` trong `backend/core/agy_director.py` chạy thuần trong RAM: mất kết nối là mất phiên, gửi lặp lệnh có nguy cơ chạy đúp, không đổi ý giữa chừng được, và ngữ cảnh phình to nhanh khi đọc phim dài 180 shot.
- **Cần sửa cho CStudio:**
  - Lưu trạng thái phiên & lịch sử lệnh ghi theo `operation_id` trong SQLite để khôi phục đúng điểm dừng và chống chạy trùng lệnh render.
  - Thêm cơ chế **nén kết quả đọc của các lượt trước** (`trimEarlierTurnReads`: thay JSON đọc shot cũ thành 1 dòng tóm tắt khi gửi model, giữ log đầy đủ trên đĩa) để giảm 70–90% token.
  - Thêm cơ chế **Revision + Undo** khi AI sửa kịch bản/shot và endpoint `POST /api/v1/director/steer` cho phép hủy/đổi chỉ thị giữa chừng.
- **Tệp tác động:** `backend/core/agy_director.py`, `backend/main.py`, `frontend/src/components/DirectorConsole.tsx`.

---

## P2 — Mở rộng tính năng sinh giá trị cao

### 8. Thêm tính năng **Reference Video Breakdown** (Học khung ngữ pháp từ video mẫu)
- **Vấn đề hiện tại:** CStudio chưa thể lấy 1 video viral có sẵn để phân tích nhịp dựng, cỡ cảnh, góc máy rồi áp sang câu chuyện/nhân vật mới.
- **Cần sửa cho CStudio:**
  - Tạo pipeline: nạp video mẫu → FFmpeg tách cảnh theo cut-point + đo thời lượng từng shot → dùng Gemini đọc cỡ cảnh, góc máy, chuyển động máy, nhịp kịch → đối chiếu chéo để gắn cờ các shot không chắc chắn (`suspect`) cho người dùng xác nhận → sinh kịch bản mới giữ nguyên bộ khung ngữ pháp shot đó.
- **Tệp tác động:** Thêm `backend/core/reference_breakdown.py`, endpoint mới trong `backend/main.py`, tab/modal nhập video mẫu ở `ProductionWorkspace.tsx`.

### 9. Thêm chế độ **Truyện Audio (`Audio Story`)** tận dụng kho shot có sẵn
- **Vấn đề hiện tại:** Hàng trăm shot/cảnh đẹp đã render ở các tập cũ chỉ nằm yên trong `workspace_projects/`, chưa tận dụng để sản xuất thêm định dạng video kể chuyện/audiobook dài.
- **Cần sửa cho CStudio:**
  - Nạp file audio kể chuyện → dùng Whisper cục bộ (đã có sẵn trong CStudio) lấy mốc câu → lọc & tự ghép clip/ảnh từ kho shot các tập đã làm lên timeline audio (3–8 giây/clip) → xem trước và xuất MP4 bằng `nvenc_renderer.py`.
- **Tệp tác động:** Thêm `backend/core/audio_story.py`, endpoint trong `backend/main.py`, tab phụ hoặc chế độ mới trên UI.

### 10. Đóng gói/Di chuyển dự án (`Pack / Unpack`) & Proxy phát mượt trên Phòng chiếu
- **Vấn đề hiện tại:** `episode_bible.json` lưu nhiều đường dẫn tuyệt đối Windows (chuyển ổ/chuyển máy là gãy link media); file master MP4 350–450 MB load trực tiếp trên trình duyệt đôi khi tua chậm.
- **Cần sửa cho CStudio:**
  - Lưu đường dẫn tương đối theo thư mục dự án + thêm công cụ `pack/unpack` gom dự án kèm media khi cần backup/chuyển máy.
  - Tự sinh bản proxy 720p nhẹ cho trình phát web trong `LiveCinemaStage.tsx` (khi xuất bản vẫn giữ bản gốc 1080p).
- **Tệp tác động:** `backend/core/continuity_engine.py`, `backend/nle_editor/nvenc_renderer.py`, `backend/main.py`.

---

## Các thứ của RED-ON TV cố ý **KHÔNG** mang sang CStudio
- Không xây 89 plugin rời rạc ngay từ đầu (chỉ tích hợp đúng 3–4 nguồn tạo video/ảnh thực chiến nhất mà mình dùng).
- Không xây Infinite Node Canvas phức tạp hay bảng vẽ tay nếu mục tiêu chính của CStudio là dây chuyền sản xuất phim dài tập tự động tốc độ cao.
- Không mang 33 skill quảng cáo TikTok/Xiaohongshu/bán trang sức, tích hợp Eagle DAM, hệ thống skin giao diện hay hạ tầng license/bán SaaS gây cồng kềnh mã nguồn.
