from pathlib import Path
p=Path(__file__).with_name("bep.txt"); s=p.read_text(encoding="utf-8")
for a,b in [
 ("By noon, the table is almost clear, and the shelves have empty spaces for the first time in years. It would be easy to stop here.","By noon, the crowd on the table is much smaller, and for the first time in years, there is room for everything. It would be easy to put it all away now, anywhere."),
 ("Tới trưa, cái bàn đã gần trống, và lần đầu tiên sau nhiều năm, các ngăn tủ có khoảng hở. Dừng ở đây thì dễ lắm. Nhiều người dừng ở đây.","Tới trưa, đám đông trên bàn đã vơi hẳn, và lần đầu tiên sau nhiều năm, món nào cũng có đủ chỗ. Giờ mà cất đại hết vào, chỗ nào cũng được, thì dễ lắm. Nhiều người làm vậy."),
 ("In French, professional cooks have a name for how they begin:","Professional cooks have a French name for how they begin:"),
 ("There are messy kitchens there too, or nobody would need help with six frying pans.","There are messy kitchens there too, or nobody would be trained to put them in order."),
 ("nếu không thì chẳng ai cần người giúp với sáu cái chảo.","nếu không thì đâu cần đào tạo người đi giúp sắp xếp."),
]:
    assert s.count(a)==1,a; s=s.replace(a,b)
p.write_text(s,encoding="utf-8")
d=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\dan_y.md"); t=d.read_text(encoding="utf-8")
t=t.replace("(chờ chủ kênh duyệt)","(chủ kênh đã duyệt 25/12/2026)",1)
a,b=t.index("## Còn phải làm trước khi viết lời"),t.index("## Nguồn\n")
t=t[:a]+"""## Đã đối chiếu trước khi viết lời

- Câu "cao để cao" và chuyện ông đầu bếp: hai bản dịch (Foulk; White Wind Zen Community) khớp nhau.
- Khoảng hằng ngày là **từ hông tới vai**, đồ nặng để thấp: hội đồng Reading (Anh); cơ quan cứu hỏa Nhật cũng dặn để đồ nặng ở thấp (mới đọc qua kết quả tìm kiếm).
- Dọn trong lúc chờ: Lifehacker bản Nhật, dịch từ bài tiếng Anh, nên phim không nói đây là mẹo riêng của Nhật.
- Bếp Frankfurt: Wikipedia; trang MoMA không mở được.
- Bếp chùa Vĩnh Bình: lời kể năm 2006, chưa kiểm được nếp hiện nay, nên phim nói rõ "khoảng hai mươi năm trước".

"""+t[b:]
d.write_text(t,encoding="utf-8")
l=Path(r"E:\CStudio\docs\loat_video\nhat_ban.md"); x=l.read_text(encoding="utf-8")
assert "dàn ý chờ duyệt" in x; l.write_text(x.replace("dàn ý chờ duyệt","lời kể chờ duyệt",1),encoding="utf-8")
