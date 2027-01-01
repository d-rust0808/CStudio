# CStudio – hướng dẫn cho mọi AI (Gemini/Antigravity, Grok, Claude, Codex...)

Đọc hết file này trước khi làm một tập cho kênh. Trả lời chủ kênh bằng tiếng Việt, ngắn gọn, dễ hiểu.

## Kênh này là gì

- **MỚI NHẤT, thắng mọi dòng khác trong file này (chủ kênh, 24/12/2026): kênh làm về mẹo vặt cuộc sống, đừng lún vào lịch sử.** Mỗi tập là một cách sống của nước đó mà người xem làm được ở nhà mình; lịch sử chỉ một hai câu để giải thích. **Tập 4 và 5 vẫn là Nhật để giữ tệp người xem, sau tập 5 mới tạm chuyển sang nước khác** (chủ kênh, 26/12/2026: nhiều Nhật quá cũng chán; thay cho lệnh cũ làm trọn loạt Nhật trước). Nước sau đó đang đề nghị ở `docs/nghien_cuu_nuoc_tiep_theo.md`, chờ chủ kênh chọn. Kịch bản Nhật 1945 đã bị bác vì "người ta làm quá nhiều rồi": phải tìm trên YouTube xem ai đã làm trước khi đề nghị một ý. **Cũng đừng lún vào kỹ năng chuyên môn** (chủ kênh, 25/12/2026, bác ý rửa ảnh dính bùn): mẹo phải là chuyện người xem gặp hằng ngày hay hằng tuần, làm được ngay mà không cần học nghề.
- Kênh YouTube tiếng Anh về **văn hóa và nếp sống các nước**, người dẫn là **Pip, quả địa cầu bằng nỉ** (khăn vàng, ủng vàng, ba lô nâu) đi vào cảnh thật.
- **Mỗi nước là một loạt nhiều video, mỗi video một chủ đề**: ví dụ Nhật Bản có video 1 vì sao người già vẫn khỏe, video 2 vì sao nhà gọn, rồi các chủ đề khác. Quả địa cầu cứ thế đi khắp trái đất. Không gộp nhiều nước vào một video. Danh sách chủ đề của mỗi nước ở `docs/loat_video/<nước>.md`.
- **Tên kênh: Pip Meets the World. Linh vật: Pip.** Chủ kênh chốt ngày 24/12/2026.
- **ĐỊNH HƯỚNG ĐÃ KHÓA: cùng nhau khám phá văn hóa các quốc gia; mỗi tập một điều dân tộc đó làm được khiến thế giới nể phục, họ làm bằng cách nào, và bài học người xem vận dụng được.** Ý mới nào cũng đem so với câu này; không đổi hướng theo từng tập. Đã bị bác vì lệch: chuyện hóa học, danh sách thói quen, kênh sức khỏe người già, chỉ kể một tỉnh hay một nhóm nhỏ.
- **Không có khuôn chung cho nội dung.** Chủ kênh chê bản theo khuôn: "máy móc quá, nghe cứ như AI, thiếu sự liên tưởng và mở rộng, 100 tập chả lẽ format cũng vậy". Chỉ giữ cố định: Pip, lời chào đọc nguyên văn (`GREETING` trong `tip_check.py`, đặt sau đoạn mở màn), giọng kể, chuyện có thật, người xem có thứ mang về, và nói thật cả mặt khó.
- **Mỗi tập chọn một kiểu kể theo câu chuyện** (ghi vào `shape`), hai tập liền nhau không trùng: *đồ vật* (đi theo một món đồ), *bí ẩn* (nêu điều vô lý, lần từng manh mối), *một ngày* (sống thử từ sáng tới tối), *hai nước* (cùng một chuyện, hai cách xử lý), *đi ngược* (từ thói quen hôm nay lần về gốc).
- **Phải có liên tưởng**: cứ một hai đoạn lại nối chuyện nước đó với thứ người xem từng sống qua (quên mật khẩu, người rửa chén ở đám tang, món ăn thời nhà khó, một bộ phim ai cũng biết), và mở rộng ra chuyện khác cùng ý.
- **Không giảng bài**: không lặp "Vậy mình học được gì?", không đánh số bài học, không chốt đoạn nào cũng bằng câu châm ngôn. Bài học nằm trong chuyện; vài chương có việc làm theo là đủ. Mỗi chương kết một kiểu khác nhau.
- **Câu dài câu ngắn xen nhau** như người ta nói chuyện; không viết toàn câu cụt đều nhau.
- **Giọng văn** (chủ kênh tự viết mẫu ngày 24/12/2026, thay cho giọng tán gẫu cũ): trang trọng, giàu cảm xúc, như người kể một thiên sử, mà câu chữ vẫn đơn giản, nghe một lần là hiểu. Để mất mát hay chiến công chồng lên từng lớp rồi mới gọi tên ("Một đất nước duy nhất... Đất nước đó là Nhật Bản"). Đoạn sau nối thẳng từ đoạn trước. Không đùa, không ví von lạ, không chen lời bình lém lỉnh.
- **Kể theo nhân quả, dựng bối cảnh trước.** Chủ kênh chê bản mở chương bằng người dân nghe radio: chưa ai biết tình hình ra sao. Vào chuyện là nói ngay bối cảnh: kinh tế, chính trị, người dân. Rồi mỗi đoạn, mỗi chương trả lời câu "rồi sao nữa?" của đoạn trước. Không chen hình ảnh cho đẹp mà không giải thích gì.
- **Lời chào riêng**: phim trang trọng thì ghi `greeting` trong tips.json, là câu mời có tên kênh "Pip Meets the World", đọc trong 5 đoạn đầu, thay cho `GREETING`.
- **Phim lấy cả dân tộc làm chính**; tên phim và câu hỏi lớn là của cả nước. Một người có thật thì được làm sợi chỉ dẫn từ đầu tới cuối để người xem có người mà thương, nhưng chỉ kể đúng điều người đó đã kể công khai.
- **Đừng nhồi nhiều chuyện rời.** Bản 8 trạm 8 chuyện của tập 1 bị chê "chưa có hay". Chọn một mạch chính, nêu câu hỏi ở đầu mà gần cuối mới trả lời; chuyện nào không đẩy mạch đó đi tới thì bỏ, dù hay.
- **Lịch sử và khoa học chỉ để giải thích người ta đã sống và làm thế nào**, không phải bài giảng.
- Người xem ở lại vì tự hỏi: *mình học được gì, hiểu thêm gì, có thêm gì?*
- **Mỗi video dài 12-22 phút, tùy câu chuyện cần bao nhiêu.** Đây là quy tắc chủ kênh chốt ngày 24/12/2026.
- Mẫu giọng văn, cách quay và chọn góc máy: `docs/mau_tap/tips_mau.json` (bản thử ngắn 2 phút: học cách kể, đừng học độ dài). Ảnh mẫu chủ nhà từng nước để ở `workspace_projects/_mascot/chu_nha/`. Kịch bản cũ đã bị bác nằm ở `docs/kich_ban_cu/`, đừng dùng làm mẫu.

## Quy tắc chủ kênh đã đặt ra (không được bỏ)

1. **Mỗi đoạn phải dạy được một điều có thật.** Chủ kênh nói: "đừng nói những lời sáo rỗng, không có kiến thức thì không ai coi". Kể nguồn gốc (từ nước nào, năm nào, ai làm), người ở đây đã đổi nó ra sao, vì sao nó hiệu quả, làm ở nhà thế nào với lượng và phút cụ thể. Ví dụ đúng kiểu: "Trà đến từ Trung Quốc. Nhưng năm 1738, một nông dân ở Uji..." Câu nào bỏ đi mà người xem không mất kiến thức gì thì bỏ. Tránh các câu kiểu "nó sâu hơn thế", "hãy nhìn khác đi".
   **Chân lý của kênh: "Xem video này, người ta được cái gì?"** Trả lời câu đó cho từng đoạn trong trường `gain`. Không trả lời được thì bỏ đoạn.
   **Phải liên kết các nước**: cùng một thứ, ít nhất 2 nước khác làm giống gì, khác gì, vì sao. Mỗi chương nhiều nhất một đoạn về nước khác.
   **Một video một câu hỏi lớn, đào tới đáy trong 12-22 phút.** Chia 5-12 chương, thường là 8. Phim kể một biến cố có thật của cả một dân tộc; mỗi chương là một chặng của câu chuyện, có người, có nơi chốn, có việc tay làm, có trắc trở, rồi mở ra câu hỏi kéo sang chương sau. Bí ẩn nêu ở chương 1 tới chương cuối mới giải hết. Các chương cùng trả lời một câu hỏi, không phải tám chuyện rời nhau.
   **Dài vì có nhiều chuyện thật, không dài vì nói vòng.** Không lặp câu, không tóm tắt lại điều vừa kể, không kéo dài câu cho đủ phút. Tra không đủ chuyện để kể 12 phút thì đổi chủ đề. Cứ 2-3 phút phải có một điều bất ngờ.
   **Gửi chủ kênh dàn ý các chương trước**, được đồng ý rồi mới viết lời kể.
   **Đưa trọn kịch bản cho chủ kênh đọc và chờ duyệt** trước khi vẽ ảnh hay quay.
   **Kể chuyện, không báo cáo.** Chủ kênh đã chê bản đầy năm và số là "nhạt nhẽo". Pip kể với người xem như bạn bè, xưng "we", lúc nói suy nghĩ riêng thì "I". Câu đầu phải gây sốc và chạm tới đời người xem, không mở bằng ngày tháng. Ngay sau đó là lời chào kênh. Mỗi chương chỉ giữ một hai con số đắt nhất, mỗi đoạn tối đa một số; tên và năm còn lại để trong nguồn. Mỗi đoạn kết bằng một điều khiến người ta muốn nghe tiếp. Kiến thức khó thì ví bằng hình ảnh quen thuộc.
   **Phải khác các kênh khác.** Chủ kênh nói: "sẽ có rất nhiều nội dung làm như thế này, tư duy vậy là thua rồi". Trước khi viết, tìm các video cùng chủ đề, ghi họ nói gì vào `rivals`, rồi ghi vào `fresh` chuyện có thật mà họ chưa kể. Không có `fresh` thì đổi chuyện. Cấm lấy ikigai, hara hachi bu, blue zone, kintsugi, wabi-sabi, kaizen, thể dục theo đài làm ý chính.
   **Tên phim là một lời mời, không phải một thông tin.** Người xem là người Mỹ và người nói tiếng Anh. Tên phim, ảnh bìa và 30 giây đầu phải nói về đời họ: họ được gì, tránh được gì (ghi vào `offer`). Tên nước thì được, tên tỉnh hay làng để dành cho bên trong phim. Ví dụ hỏng: "Japan Used to Die Young" (chuyện của người khác). Ví dụ chủ kênh chốt: "Before Your Parents Have a Stroke, Watch What Japan Did". Lời mời phải có thật trong phim; chuyện sức khỏe thì không hứa chữa bệnh và phải nhắc đừng tự bỏ thuốc.
   **Đừng lấy ý đầu tiên.** Tìm ít nhất 3 câu chuyện có thật, ghi vào `angles` kèm lý do chọn hay bỏ. Chấm từng chuyện: nghe một câu có muốn biết tiếp không, có điều gì đang mất không, đã có kênh nào kể chưa, quay được thành hình không, người xem làm theo được không. Ý nghĩ ra ngay thường là ý ai cũng nghĩ ra.
   **Mỗi chương phải giữ được người xem**: ghi vào `keeps` câu hỏi khiến họ phải coi chương sau. Không nghĩ ra câu hỏi thì gộp hoặc bỏ chương đó.
   **Kể một biến cố, không liệt kê thói quen.** "5 thói quen của người Nhật" ai cũng làm được. Phim phải có một điều lớn đã mất hay đang thiếu, trắc trở, và cú xoay chuyển. Thói quen và mẹo hiện ra từ trong câu chuyện đó.
   Thứ tự: theo kiểu kể (`shape`) đã chọn, xem phần đầu file.
   **Không khen một chiều, không nói "người nước này ai cũng thế".** Phải có mặt khó, có người không sống như vậy, có chỗ giới khoa học chưa chắc. Chủ nhà trong phim là nhân vật tượng trưng: không bịa tên thật, tuổi thật, lời nói hay tiểu sử rồi kể như người có thật.
   **Máy chặn lạc đề**: ít nhất 60% số đoạn là nếp sống và việc làm theo (`life`, `do`), nhiều nhất 25% là lịch sử và khoa học (`past`, `science`), chương nào cũng phải có `life`. Ghi `kind` cho thật; đừng ghi sai để qua máy.
2. **Mọi điều kể phải đúng.** Tra trên mạng từng chi tiết trước khi viết, ghi link vào `sources`. Không chắc thì bỏ. Không bịa số liệu, không nói quá.
3. **Không để tiêu đề hay chữ gì trên hình**, ngoài phụ đề.
   **Ảnh bìa YouTube thì khác, phải có chữ**: nhìn một cái là biết phim nói về chuyện gì của người xem (ví dụ "ALWAYS FORGET? / TRY JAPAN'S 3-SECOND TRICK"), và **phải có cờ của nước trong phim** (chủ kênh, 25/12/2026). **Phải có Pip**, to và rõ mặt (chủ kênh, 27/12/2026, chê ảnh bìa tập 2: "Pip đâu"). Cờ vẽ đúng tỉ lệ, đúng màu, không che mặt, tay hay Pip, không bị nhãn thời lượng ở góc dưới bên phải che. Làm đủ mọi thứ tiếng.
4. **Phụ đề hiện từng từ một**, đọc tới đâu hiện tới đó (code đã làm sẵn).
5. **Hình đổi nhanh, giọng kể thong thả.** Mỗi góc máy 2-4 giây. Giọng khoảng 165-180 từ/phút tính cả nhịp nghỉ, nghỉ nửa giây sau mỗi câu; chủ kênh đã chê 207 từ/phút là hơi nhanh. Tập 12-22 phút là khoảng 2.060-3.780 từ, chia thành chừng 55-95 đoạn, mỗi đoạn tối đa 45 từ.
   **Mỗi clip một hành động, đi dứt khoát từ A tới B rồi thôi** (chủ kênh, 25/12/2026: "video cứ lặp đi lặp lại 1 hành động"). Chọn `seconds` vừa bằng việc đó: 4 giây cho một cái gật đầu hay quay đầu, 6 giây cho một động tác tay, 8-10 giây cho đi một quãng. Đừng quay 15 giây rồi nhồi nhiều động tác. Một đoạn kể 15 giây là 2-4 clip ngắn (`takes`), mỗi clip một góc máy, một ảnh khung đầu. Ảnh khung đầu phải là lúc **trước** khi hành động xảy ra, và **mọi thứ hành động cần đã nằm đúng chỗ**: xoay chìa thì ảnh phải thấy chìa cắm hẳn trong ổ, clip chỉ xoay, không cắm hay rút (chủ kênh, 25/12/2026: "chưa cắm khóa vào ổ sao nó lại xoay cái gì"). Việc nhỏ ở bàn tay thì quay cận. Cảnh Pip quay lưng suốt thì ghi `"cast": []` để không gửi ảnh mặt Pip: đã có clip ba lô tan ra thành khuôn mặt. Máy chặn các mốc giây trong prompt và chữ "again", "twice", "back and forth".
   **Mỗi hình phải nói được một điều, đúng lúc lời đọc nói điều đó** (chủ kênh, 26/12/2026: "nhiều cái vô nghĩa, cái này thể hiện cái gì nhỉ"; tập 2 và 3 cũng dính, chủ yếu là hình lệch chữ). Trước khi tả ảnh, viết cho từng clip:
   - `shows`: **tắt tiếng đi, người xem nhìn hình này hiểu được gì**. Viết điều người xem hiểu ("lương vừa về đã hết"), không viết động tác ("cô ấy cầm tờ giấy"). Không trả lời được thì bỏ hình đó. Hai hình trong một đoạn không được nói cùng một ý.
   - `on`: **chép đúng mấy chữ trong lời kể mà hình đi cùng**. Máy đổi hình đúng lúc giọng đọc tới chữ đó; đừng tự xếp clip theo số giây.
   - **Giấy trắng, sổ trắng, màn hình trắng là hình vô nghĩa.** Không được viết chữ giả thì vẽ hình nhỏ lên đó: ly cà phê, ngôi nhà, cái điện thoại, vạch đếm, dấu tick.
   - Không quay cho có không khí: người đứng cầm ly bên cửa sổ, đôi giày trống, phòng trống. Vật đứng im chỉ dùng khi chính nó là điều câu đó đang nói.
   - Mặt người hợp với lời: hết tiền thì không cười. Người đang có cảm xúc thì phải thấy mặt.
6. **Phong cách hình của kênh là mặc định, không phải khuôn cứng: Pip là người dẫn kiểu KOL, đi cùng người thật trong cảnh thật** (chủ kênh chốt ngày 25/12/2026: "sẽ là hình ảnh chủ đạo của kênh"). Chủ kênh dặn thêm: "đừng có hardcode, đó là phong cách kênh thôi, sau này muốn như nào thì có thể thay đổi tùy theo video". Nhân vật, bối cảnh, cách quay, tỉ lệ người và Pip do từng tập tự chọn, ghi trong `frame_end`, `prompt_end`, `cast`, `host` của tập đó. Mặc định cho tập mới nằm ở `docs/mau_tap/kieu_hinh.json`. **Không viết kiểu hình vào code.** Đổi khác hẳn mặc định thì gửi chủ kênh vài ảnh thử trước. Kiểu mặc định gồm:
   - Pip mở đầu bằng cách nhìn thẳng ống kính, giới thiệu, mời đi cùng; rồi theo một hai nhân vật người thật suốt tập (người ở nước đó, và người xem ở nhà), có lúc quay lại nói với ống kính.
   - **Tập mẹo vặt thì hình là đời sống năm nay**: nhà, bếp, xe, tàu, điện thoại, quần áo của bây giờ, sáng sủa, sạch, màu tươi. Chỉ tập hay đoạn kể lịch sử mới tả đồ cũ. Chủ kênh đã bác bản tập 1 nhìn như năm 1990 vì câu "màu trầm, đồ cũ mòn, ảnh hơi hạt" gắn sẵn vào mọi cảnh.
   - **Không có câu tả kiểu hình gắn sẵn.** Ánh sáng, màu, ống kính, cách máy chuyển động do từng tập tự viết; bối cảnh do từng đoạn tự chọn theo lời kể (`place`), một nơi nhiều nhất 4 đoạn. Phần chung chỉ giữ hình dáng Pip, một cú máy liền và không có chữ.
   - **Pip là linh vật, không được vắng dần** (chủ kênh, 26/12/2026: "Pip đang xuất hiện ít dần, linh vật mà vậy là không được"). Đếm lại thì đúng: Pip có mặt 64% thời lượng ở tập 1, rồi 21%, 14%, 7%, vì cứ hình nào khó vẽ là người tả bỏ Pip ra. Nay **mỗi chương Pip phải có mặt ít nhất nửa thời lượng, không vắng quá 20 giây liền** (`globe_share`, `globe_gap` trong tips.json, mặc định ở `docs/mau_tap/kieu_hinh.json`; máy chặn). Pip **có việc để làm**: đo, chỉ, kéo rèm, run lên vì lạnh, nhìn thẳng ống kính, chứ không đứng làm cảnh. Khó vẽ thì đổi cỡ cảnh (Pip gần máy, người ở xa; hay cận riêng Pip), đừng bỏ Pip.
   - Người và nơi chốn như thật: da thật, đồ vật thật. Chỉ Pip là con rối nỉ, cao khoảng 45 cm, tới đầu gối người lớn.
   - Người là nhân vật tưởng tượng, không giống ai nổi tiếng. Người có thật trong chuyện (nhà nghiên cứu, tác giả) thì không vẽ mặt họ.
   - Một nhân vật, một con tàu, một căn nhà phải giống nhau suốt tập: lưu ảnh mẫu ở `<tập>/mau_nguoi/` rồi vẽ mọi cảnh từ ảnh mẫu đó.
   - **Đã bác:** nhà búp bê thu nhỏ chỉ có mỗi Pip ("vầy đâu được"), phim toàn tư liệu ("thật quá nhìn nhàm chán"), và ảnh AI giả làm cảnh lịch sử ("nhìn cái biết AI luôn").
   - Không chuyển cảnh mờ chồng hình, không chữ giả, không biển hiệu giả.
7. **Tắt tiếng gốc của clip**, chỉ có giọng kể (và nhạc nền nhỏ nếu chủ kênh đã chọn bài).
8. **Giọng chính của kênh là `chatterbox:default`, `emotion` 0.5** ("Kể chuyện ấm", chủ kênh đã chốt). Tập nào cũng dùng giọng này. **Chỉ được dùng giọng của VoiceStudio** trên máy chủ kênh (`Documents/software/VoiceStudio`), kể cả khi lồng tiếng nước khác; không dùng dịch vụ giọng nào bên ngoài (chủ kênh, 25/12/2026).
9. **Đúng phong tục.** Ví dụ lỗi từng gặp ở tập Nhật: mang dép và ủng trên chiếu, lò sưởi gạch kiểu Tây, cốc có quai, áo khoác có cúc.
10. **Bài học từ các kênh cùng ngách** (chủ kênh bảo ghi lại cho Pip, 26/12/2026; số và link ở `docs/nghien_cuu_ngach.md`):
   - Tên phim gọi đúng một rắc rối người xem gặp ở nhà (mùi nhà cũ, ẩm mốc, lau mãi không sạch). Đúng rắc rối cũng chưa chắc đông, nhưng "văn hóa Nhật" chung chung thì không ai thấy chuyện của mình.
   - Không đặt tên kiểu danh sách ("11 thứ nhà Nhật không bao giờ giữ"): kênh đã bác danh sách, và kiểu này đang bị làm hàng loạt. Máy chặn.
   - Không ra dồn dập một khuôn. Một kênh ra gần mỗi ngày một video đã tụt từ khoảng 114 nghìn xuống 4 nghìn lượt mỗi video.
   - Không lan sang chuyện ngoài loạt để hứng trào lưu.
   - Giữ chỗ khác người ta: Pip đi trong cảnh thật, mỗi tập một câu chuyện.
   - Không kể "tôi thử 30 ngày" khi không ai thử thật.
   - Xem kênh khác thì so lượt xem video mới với video cũ, đừng tin số người đăng ký.

## Làm một tập

Chạy từ thư mục gốc dự án. Trên PowerShell đặt `$env:PYTHONIOENCODING='utf-8'` trước.

```
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung new Peru "vì sao cả làng cùng làm chung"   # 1. tạo tips.json mẫu, 8 chương
#                                                       2. tra tư liệu, gửi chủ kênh dàn ý các chương, chờ đồng ý
#                                                       3. viết hết chỗ TODO
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung check      # 4. soát quy tắc: hết LỖI mới quay được, NÊN SỬA thì nên sửa
#                                                       5. gửi chủ kênh trọn lời kể, chờ đồng ý
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung frames 1   # 6. LÀM THỬ CHƯƠNG 1: vẽ ảnh khung đầu, khoảng 35 giây một ảnh
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung look       # 7. mở review/frames_*.jpg và NHÌN từng ảnh
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung clips 1    # 8. quay chương 1, khoảng 100 giây một cảnh
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung look       # 9. mở review/clip_*.jpg, chọn đoạn, ghi vào shots
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung cut 1      # 10. ra exports/Peru_01_Cung_Lam_Chung_chuong1.mp4, gửi chủ kênh xem, chờ đồng ý
#                                                       11. làm frames, look, clips, look không kèm số: phần còn lại của phim
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung cut        # 12. thu giọng, dựng, xuất cả phim
python -u -m backend.core.tip_film Peru_01_Cung_Lam_Chung look       # 13. mở review/film_*.jpg (từng cảnh kèm chữ đang đọc) xem lại rồi mới gửi
```

- **Tên tập: `<Nước>_<số tập>_<Chủ_Đề>`**, không dấu, số tập 2 chữ số đếm riêng từng nước, chủ đề tối đa 7 từ, ví dụ `Nhat_Ban_01_Khoa_Cua_Chua`. Mọi file xuất ra đều mang tên này. Tên các tập đã định sẵn ở `docs/loat_video/<nước>.md`. Tạo tập trên app thì máy tự đặt; sai kiểu hay trùng số là LỖI.
- Thời gian cả phim: bot vẽ và quay 2-4 giờ, thu giọng khoảng 40-70 phút, dựng 5-10 phút. Phải làm chương 1 trước để chủ kênh xem, đừng quay cả phim rồi mới hỏi.
- Đứt giữa chừng thì chạy lại đúng lệnh đó: ảnh, clip, giọng đã xong được giữ, cảnh không đổi không phải dựng lại. Ba cảnh liền nhau bị lỗi thì máy tự dừng, xem lại bot rồi mới chạy tiếp.
- Lệnh `frames` và `clips` chạy nhiều phút: chạy nền và chờ, đừng chạy hai lệnh cùng lúc.
- Thứ gì đã có thì không làm lại. Muốn làm lại một ảnh, clip hay giọng: chuyển file đó đi chỗ khác. Sửa lời kể thì phải chuyển cả `voice/<id>.mp3` và `voice/<id>.json`.
- Bước 6 rẻ hơn bước 7 rất nhiều. Phải bắt hết lỗi ngay ở ảnh khung đầu.
- Kết quả nằm trong `exports/`: video, phụ đề tiếng Việt `.vi.srt`, và `.mo_ta.txt` (tiêu đề, nguồn, ghi công nhạc) để dán vào YouTube.

### Khi nhìn ảnh và clip, tự hỏi

- **Câu đầu tiên, trước cả tay chân và mặt mũi: tắt tiếng đi, mình có hiểu hình này nói gì không?** Dưới mỗi ảnh trên bảng `look` có chữ nó đi cùng và dòng PHẢI HIỂU. Nhìn ảnh, tự nói ra mình hiểu gì, rồi mới đọc dòng đó; khác nhau là vẽ lại. Tốt nhất đưa riêng ảnh cho một AI khác chưa đọc kịch bản và hỏi nó thấy chuyện gì.
- Trên bảng `film_*.jpg`, dưới mỗi cảnh là đúng những chữ đang đọc lúc đó. Hình có nói cùng chuyện với chữ không? Lời nói ngăn kéo thì hình có phải ngăn kéo không?
- Pip có mặt đủ không, và đang làm gì? Một trang ảnh mà chỉ thấy người là hỏng.
- Đúng một chủ nhà và một quả địa cầu? Mặt, quần áo, khăn, ba lô có giống ảnh mẫu?
- Nhìn vào có đúng thời của phim (`era`) không? Mẹo vặt mà nhà cửa, máy móc trông như thập niên 90 là hỏng. Có nơi nào lặp đi lặp lại không?
- Đồ vật, nhà cửa, quần áo, giày dép có đúng nước đó không? Có chữ giả không?
- **Người thật có đứng, đi như vậy không? Có ai tự đặt mình vào chỗ chết không?** Chủ kênh đã chê: người đứng giữa đường ray trước mũi tàu, cô bé đứng sát mép cửa tàu mở. Prompt phải ghi rõ chỗ đứng an toàn: cách đường ray vài mét, lùi sâu vào trong cửa, tay nắm cột; tàu dừng hẳn mới lên xuống. Áp dụng cho cả xe, lửa, mái nhà, bờ nước, máy móc.
- Cùng một đồ vật (tàu, nhà, xe) ở nhiều cảnh có giống nhau không? Vẽ ảnh mẫu của nó vào `<tập>/mau/` rồi ghi vào `cast`.
- Phóng to chỗ bàn tay và đồ vật: có đúng câu `before` in trên ảnh không? Cửa đang khóa có đóng khít, không thấy chốt không? Vẽ lại hai lần vẫn sai thì đừng vẽ mới: sửa trên một ảnh đã duyệt (cùng góc máy, chỉ đổi một thứ).
- Tay đủ năm ngón, đồ vật không tự biến mất, hành động đúng với lời kể?
- Clip có đoạn mờ chồng hình không? Có thì dùng `shots` để cắt bỏ đoạn đó.
- Lỗi nhỏ ở rìa hình thì phóng to trong `shots` để cắt ra ngoài, không cần quay lại.

## Các trường trong tips.json

| Trường | Ý nghĩa |
|---|---|
| `title`, `country`, `topic`, `sources` | tên video, nước, chủ đề trong loạt, ít nhất 3 link nguồn, phim dài nên có 8 trở lên |
| `offer`, `habit`, `wish`, `rivals`, `fresh`, `try_this` | sáu câu trả lời bắt buộc bằng tiếng Việt: lời mời người xem không từ chối nổi, nếp sống nào, vì sao người xem muốn được như vậy, người khác đã kể gì, mình kể gì mới, làm theo được gì trong tuần |
| `shape` | kiểu kể: bắt đầu bằng `đồ vật`, `bí ẩn`, `một ngày`, `hai nước` hoặc `đi ngược`, rồi ghi rõ thêm |
| `angles` | ít nhất 3 câu chuyện đã cân nhắc, vì sao chọn hay bỏ |
| `voice`, `emotion` | `chatterbox:default`, `0.5`: giọng giống người nhất, thu khoảng 1 phút cho 55 từ, máy tự nghe lại và thu lại nếu sót chữ. `emotion` tới `0.75` thì kịch tính hơn. `chatterbox:<tên>` dùng mẫu `workspace_projects/_voice/<tên>.wav` (chỉ dùng mẫu có quyền). `kokoro:af_heart` với `speed` 1.12 chỉ để nghe nháp cho nhanh |
| `follow` | giọng Chatterbox thong thả tới đâu: `0.3` là chậm và êm. Dùng cùng `"voice": "chatterbox:pip_thong_tha"` (mẫu nói chậm của chính giọng kênh), `"tempo": 1.0`, `"rest": 0.75` thì ra khoảng 170 từ/phút mà không phải kéo giãn; kéo giãn nhiều nghe méo |
| `tempo` | giọng Chatterbox chạy nhanh hay chậm lại, mặc định `0.87`; số nhỏ hơn là chậm hơn |
| `rest` | nghỉ bao lâu sau mỗi câu, mặc định `0.5` giây. Dựng xong máy báo số từ/phút; tập 1 để mặc định ra 204 (quá nhanh), phải dùng `tempo` `0.8` và `rest` `0.9` mới còn 178 |
| `spelling` | cách viết để giọng Chatterbox đọc đúng từ nước ngoài, ví dụ `"mottainai": "moat-tie-nigh"`; phụ đề vẫn giữ chữ gốc, hiện màu vàng |
| `pace` | hình được chạy nhanh tối đa bao nhiêu lần (`1.5`) |
| `clip_sound` | `false`: tắt tiếng gốc của clip |
| `frame_end`, `prompt_end` | phần cuối chung cho mọi `frame` và `prompt`, máy tự nối vào; một đoạn cần khác thì ghi `frame_end`, `prompt_end` riêng trong đoạn đó |
| `globe_share`, `globe_gap` | Pip có mặt ít nhất bao nhiêu phần thời lượng mỗi chương (`0.5`), vắng nhiều nhất mấy giây liền (`20`); `0` là tắt, chỉ khi chủ kênh muốn |
| `host`, `cast` | mô tả chủ nhà (bot vẽ thành `host.png`), ảnh mẫu nhân vật |
| `sounds` | chỉ cho giọng Kokoro: cách đọc từ nước ngoài bằng ký hiệu âm, ví dụ `"mottainai": "mˌOttˈInˌI"`; từ này hiện màu vàng |
| `music` | bỏ trống: dùng nhạc chung của kênh; `false`: tập này không có nhạc |

Mỗi đoạn trong `tips`:

| Trường | Ý nghĩa |
|---|---|
| `id` | tên ngắn, cũng là tên file |
| `chapter` | chỉ ghi ở đoạn mở đầu mỗi chương: tên chương bằng tiếng Anh, gợi tò mò. Không hiện trên hình; máy tự ghi mốc thời gian vào mô tả YouTube |
| `narration`, `narration_vi` | lời kể tiếng Anh, khoảng 25-45 từ, câu ngắn; bản dịch tiếng Việt |
| `era` (cả tập) | phim diễn ra năm nào. Có năm nay hay chữ "hiện đại" thì máy chặn mọi câu tả đồ cũ kỹ, trừ đoạn `past` |
| `place` | bối cảnh của đoạn, vài chữ, ví dụ `thang máy chung cư`; máy đếm để nhắc khi lặp quá 4 đoạn |
| `keeps` | ghi cùng `chapter`: câu hỏi khiến người xem coi tiếp chương sau (không đọc lên) |
| `kind` | đoạn nói về gì: `life` nếp sống, `do` việc làm theo, `past` lịch sử, `science` khoa học, `world` nước khác, `globe` quả địa cầu chào |
| `gain` | một câu tiếng Việt: người xem được gì sau đoạn này (chỉ để soát, không đọc lên) |
| `frame` | mô tả ảnh khung đầu, tối đa 1024 ký tự tính cả `frame_end` |
| `cast` (trong đoạn) | ảnh mẫu riêng cho cảnh ở thời khác, nước khác, ví dụ chỉ `["_mascot/A_globe.png"]`, để chủ nhà không lạc vào cảnh |
| `takes` | các clip ngắn của đoạn, theo thứ tự chiếu: mỗi clip có `frame`, `prompt`, `seconds` riêng (và `place`, `cast` nếu khác). Tên file là `<id>_1`, `<id>_2`... Không ghi `shots` thì mỗi clip chiếu trọn một lần, và có `on` ở mọi clip thì đổi hình theo chữ |
| `shows` | **tắt tiếng đi, người xem nhìn hình hiểu được gì**, tiếng Việt, ít nhất 4 chữ. Thiếu là LỖI (các tập 1-4 của Nhật vẽ trước luật này nên chỉ bị nhắc) |
| `on` | chép đúng mấy chữ trong `narration` mà clip này đi cùng; clip đầu là chữ đầu đoạn, các clip theo thứ tự lời đọc. Đoạn có từ 2 clip mà thiếu là LỖI. `cut` báo clip nào vẫn lệch quá 1 giây |
| `close` | tùy chọn, `[phóng to, x, y]` cho nửa sau của hình đứng quá 4,5 giây |
| `before` | thứ phải **thấy được ngay trong ảnh khung đầu** để việc trong `prompt` làm được ngoài đời: chìa đã cắm trong ổ và cửa đóng khít, vòi bình ngay trên miệng cốc, ngón tay ngay trên nút. Máy tự nối vào lời vẽ và in lên bảng ảnh `look`. Tay đụng tới đồ vật mà thiếu là LỖI. **Phóng to ảnh, không khớp `before` thì không quay** |
| `seconds` | clip dài bao nhiêu: `4`, `6`, `8`, `10` hoặc `15`, máy tự bấm chọn trên bot. Từ 31/12/2026 bot đổi sang Google Omni 1.2 Flash, không còn 4 giây: ghi 4 thì máy quay 5 giây rồi cắt bớt |
| `prompt` | một hành động từ đầu tới cuối, kết thúc ra sao; tối đa 1024 ký tự tính cả `prompt_end`; `prompt_end` giữ câu "ONE single continuous shot" |
| `shots` | các đoạn lấy từ clip: `[clip, từ giây, đến giây, phóng to, x, y]`. Phóng to 1 là nguyên hình; x, y từ 0 (trái, trên) đến 1 (phải, dưới). Bỏ trống thì máy tự đổi góc mỗi 3 giây |
| `shots` với phim thật | thay tên clip bằng `real:<thư mục>/<file>` trong `workspace_projects/_phim_that/`, ví dụ `["real:USAF_1946/11078_tau_chay.mp4", 0, 5]`. Đoạn chỉ dùng phim thật thì không ghi `frame`, `prompt`. Ghi nguồn và ngày quay vào `sources` |
| `pace` (trong đoạn) | tốc độ hình riêng cho đoạn này; phim thật để `1.0` |
| `pause` | khoảng nghỉ cuối đoạn, giây |

Tổng các `shots` của một đoạn phải đủ dài bằng lời kể. **Không chiếu lại giây nào đã chiếu**, kể cả phóng to lên: động tác lặp, chủ kênh đã chê; máy chặn thành LỖI. Một đoạn có thể mượn clip của đoạn khác, nhưng một clip đừng dùng ở quá 2 đoạn.

## Nhạc nền

Cả kênh dùng **một bài nhạc chung**, không chọn riêng theo từng tập hay từng nước. Bài đó ghi ở `workspace_projects/_music/kenh.json`:
`{"file": "_music/ten.mp3", "credit": "dòng ghi công và giấy phép", "loudness": -23}` (đường dẫn tính từ `workspace_projects`). Chỉ chủ kênh được đổi bài.
Dòng ghi công tự vào `.mo_ta.txt` và **bắt buộc dán vào phần mô tả trên YouTube**: nhạc này có trong Content ID, thiếu dòng đó là video bị báo bản quyền. Code tự hạ nhạc khoảng 20 dB dưới giọng khi đang nói và nâng nhẹ ở chỗ nghỉ.

## Trên app

Mục **Tập kênh** trong app CStudio (http://127.0.0.1:3099) hiện mọi tập, video, từng cảnh, và có nút tạo tập, vẽ ảnh, quay, dựng. API ở `backend/tip_api.py`, giao diện ở `frontend/src/components/TipWorkspace.tsx`.

## Giới hạn

- **Ảnh vẽ bằng Google Flow** qua đúng hai profile GPM chủ kênh đã chỉ định (`backend/gpm_cluster/flow_automator.py`): không đổi sang tài khoản khác, không tự bấm đồng ý điều khoản, gặp captcha, bị báo "hoạt động bất thường" hay hết lượt thì thôi dùng profile đó và không thử lại. **Flow không vẽ được nữa thì chuyển sang vẽ bằng Grok qua bot Telegram và làm tiếp, đừng nghỉ chờ** (chủ kênh, 26/12/2026; vẫn không mở web Grok). **Video chỉ quay bằng bot Telegram** (`backend/providers/bot_studio.py`): mỗi tài khoản Telegram một đơn một lúc, đăng nhập mấy tài khoản thì quay bấy nhiêu luồng (chủ kênh tự chạy `python -m backend.providers.telegram_bot login 2` để thêm tài khoản thứ hai). **Tài khoản số 2 (macmac) đang nghỉ, chủ kênh dùng việc khác (28/12/2026)**: chỉ quay bằng tài khoản số 1; danh sách nghỉ ở `workspace_projects/_kenh/telegram_nghi.json`, chỉ chủ kênh bảo mới bật lại. Không trộn ảnh hai nơi trong một tập vì nhìn khác nhau.
- Bot từ chối nội dung nào thì **không gửi lại nội dung đó**, viết cách khác. Gửi lại sẽ bị khóa.
- Không đọc, in ra hay nhập hộ khóa API, mật khẩu, mã đăng nhập, `.env` hay thư mục `.telegram`. Chủ kênh tự làm.
- Nhạc, ảnh, video lấy ngoài phải có giấy phép dùng thương mại và ghi công. Hỏi chủ kênh trước khi tải.
- Hỏi trước khi xóa thứ không do mình tạo ra, và trước khi đăng bất cứ thứ gì lên mạng.
- Nói thật về kết quả: chỗ nào chưa kiểm tra hay còn lỗi thì nói rõ.

## Code nằm ở đâu

- `backend/core/tip_film.py`: quay, thu giọng, dựng.
- `backend/core/pip_scene.py`: cảnh Pip bên khung ảnh chiếu phim hoặc ảnh thật, ghép từ các tư thế có sẵn, không cần bot.
- `backend/core/paper_scene.py`: chỗ không có phim thật thì dùng đồ vật nhỏ trên nền giấy (nhẫn, đường ray, thùng, cờ) và máy quay lướt chậm trên ảnh thật (`photo`). Lưu vào `<tập>/clips/` rồi gọi tên trong `shots`.
- Trước khi dựng phim tư liệu, xem khung đầu, giữa, cuối của **từng** đoạn cắt: mốc giờ hay lệch vài giây, và phim chiến tranh có cảnh thi thể.
- `backend/core/on_word.py`: đổi hình đúng lúc giọng đọc tới chữ của hình đó, và chỉ ra hình nào lệch.
- `backend/core/tip_check.py`: quy tắc của kênh, mẫu tập mới, bảng ảnh để xem lại. Chủ kênh đổi quy tắc thì sửa ở đây **và** trong file này.
- `backend/core/chatter_say.py`: giọng kể chính. `backend/core/kokoro_say.py`: giọng nháp. `backend/core/mascot.py`: 105 động tác quả địa cầu trong `workspace_projects/_mascot/poses`.
- **Chỉnh âm lượng chỉ qua `loudnorm()` trong `backend/core/loudness.py`**, không gọi thẳng bộ lọc `loudnorm` của ffmpeg: nó ghi mốc giờ cuối đoạn muộn khoảng 0,1 giây, cắt ghép theo giờ là mất tiếng và giọng chạy trước hình (ba tập đã bị, 26/12/2026). Cắt hình thì đếm khung (`trim=end_frame`), đừng cắt bằng `-t` với số giây làm tròn.
- Sửa code xong chạy `python -m pytest -q backend/tests` (khoảng 70 giây).
