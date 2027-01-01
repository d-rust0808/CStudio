"""The narration of the first Swedish film. Writes tips.json (no pictures described yet) and kich_ban.md for the owner to read."""
import json
from pathlib import Path

D = Path(__file__).parents[1]
SIX = json.loads((D.parent / "Nhat_Ban_06_Toi_Nay_An_Gi" / "tips.json").read_text(encoding="utf-8"))
GREET = SIX["greeting"]

# (chapter, question that pulls the viewer on, [(kind, place, gain, English, Vietnamese)])
C = [
 [
  "Clear the Chair",
  "Cái máy làm hết việc nặng, sao đồ giặt vẫn không bao giờ xong?",
  [
   [
    "life",
    "phòng ngủ nhà Mỹ",
    "Thấy đúng cái ghế nhà mình",
    "There is a chair in your bedroom that nobody can sit on. Clean shirts, one sock, a sweater that is no longer clean and not quite dirty. You will fold it all tonight. You said the same on Sunday.",
    "Trong phòng ngủ nhà bạn có một cái ghế mà không ai ngồi được. Áo sạch, một chiếc vớ, một cái áo len không còn sạch mà cũng chưa hẳn dơ. Tối nay bạn sẽ gấp hết. Chủ nhật bạn cũng nói y vậy."
   ],
   [
    "do",
    "tờ lịch trên tường bếp",
    "Có ngay cách làm ở giây đầu",
    "Here is the fix, before anything else. Give your laundry an appointment. Choose one evening, with a time to begin and a time to stop. Wash only what you can dry, fold and put away before you stop. Then leave the machine alone.",
    "Cách gỡ đây, nói luôn cho bạn. Cho việc giặt đồ một giờ hẹn. Chọn một buổi tối, có giờ bắt đầu và giờ dừng. Chỉ giặt số đồ bạn kịp sấy, gấp và cất trước giờ dừng. Rồi để yên cái máy."
   ],
   [
    "globe",
    "Pip trước một phòng giặt sáng đèn",
    "Lời chào và lời mời đi cùng",
    GREET + " Today we go to Sweden, where people have done this for a hundred years.",
    "Chào mừng bạn đến với Pip Meets the World. Mình là Pip. Chúng ta cùng đi khắp thế giới để tìm những cách sống hay, rồi mang về nhà mình. Hôm nay chúng ta sang Thụy Điển, nơi người ta làm vậy cả trăm năm rồi."
   ],
   [
    "life",
    "nhìn từ ngoài một chung cư Stockholm",
    "Có người giặt xong thật, mà không có máy giặt trong nhà",
    "In Stockholm lives a woman who washes and dries a whole week of clothes in a few hours. Then it is over. She has no washing machine in her apartment, and she says she cannot imagine getting one.",
    "Ở Stockholm có một người phụ nữ giặt và sấy đồ cả tuần chỉ trong vài giờ. Rồi thôi, xong. Trong căn hộ của bà không có máy giặt, và bà nói không hình dung nổi mình lại đi mua một cái."
   ],
   [
    "do",
    "phòng ngủ, cái ghế và giỏ đồ",
    "Làm được ngay tối nay: bớt đồ phải giặt",
    "And tonight, before you wash anything, empty the chair. What is dirty goes in the basket. What you wore for an hour goes on a hook. The rest goes back in the drawer. There may be far less washing than you feared.",
    "Tối nay, trước khi giặt món nào, hãy dọn trống cái ghế. Đồ dơ thì vào giỏ. Đồ mới mặc một tiếng thì treo lên móc. Còn lại cất vào ngăn kéo. Có khi đồ phải giặt ít hơn bạn sợ nhiều."
   ],
   [
    "life",
    "nhà Mỹ, giỏ đồ đầy",
    "Hiểu câu hỏi phim sẽ trả lời",
    "It sounds too simple. Yet it undoes the one thing that keeps your washing alive all week. To see what that is, stay with your own washing machine for a minute.",
    "Nghe đơn giản quá. Vậy mà nó gỡ đúng cái thứ khiến đống đồ giặt sống dai suốt cả tuần. Muốn thấy đó là gì, hãy ở lại với cái máy giặt nhà bạn một phút."
   ]
  ]
 ],
 [
  "Why It Never Ends",
  "Người Thụy Điển giữ giờ hẹn bằng cách nào?",
  [
   [
    "life",
    "góc máy giặt nhà Mỹ",
    "Mẻ giặt bỏ quên là chuyện nhà nào cũng có",
    "Down the hall, the washer has gone quiet. The load inside has been wet since this morning, and you remember it suddenly, in the middle of supper. If it smells sour, it will have to go around once more.",
    "Cuối hành lang, máy giặt đã im tiếng. Mẻ đồ trong đó ướt từ sáng, và bạn sực nhớ ra giữa bữa tối. Nếu nó có mùi chua thì phải giặt lại lần nữa."
   ],
   [
    "life",
    "nhà Mỹ, nhiều phòng",
    "Có máy giặt mà việc giặt không bao giờ xong",
    "We own a machine that does the hard part for us. Yet when did you last stand in your own house and know that the laundry was finished? The whole of it, folded and put away.",
    "Mình có cái máy làm giúp phần nặng nhọc. Vậy mà lần gần nhất bạn đứng trong nhà mình và biết chắc đồ giặt đã xong là khi nào? Xong hết, gấp rồi, cất rồi."
   ],
   [
    "life",
    "hành lang nhà Mỹ ban đêm, máy giặt sáng đèn",
    "Hiểu vì sao máy luôn rảnh lại làm việc giặt không bao giờ xong",
    "Think of a store that never closes. You need not go now, since you can always go later, so you are never quite done. The machine at home is like that. Nothing tells us to begin, and nothing says that we may stop.",
    "Hãy nghĩ tới một cửa hàng không bao giờ đóng cửa. Bạn không cần đi ngay, vì lúc nào đi cũng được, và thế là bạn chẳng bao giờ xong hẳn. Cái máy ở nhà cũng vậy. Không có gì bảo mình bắt đầu, cũng không có gì nói rằng mình được nghỉ."
   ],
   [
    "science",
    "người đọc sách, đầu nghĩ tới giỏ đồ",
    "Biết việc dở dang cứ chen vào đầu mình là chuyện có thật",
    "Two American psychologists looked at what unfinished business does to a mind. When people had something left undone, thoughts of it kept breaking in while they were trying to read. You may know this from your own sofa, with a basket standing in the corner.",
    "Hai nhà tâm lý học người Mỹ tìm hiểu xem việc dở dang làm gì với đầu óc người ta. Khi còn việc chưa làm, ý nghĩ về nó cứ chen vào lúc họ đang cố đọc sách. Có lẽ bạn biết cảm giác này, ngay trên ghế sofa nhà mình, với giỏ đồ nằm ở góc phòng."
   ],
   [
    "science",
    "người viết giờ lên lịch rồi thảnh thơi đọc",
    "Chỉ cần hẹn rõ ràng là đầu nhẹ bớt, dù việc chưa làm",
    "Then some of them were allowed to make a definite plan for it. The task was still not done. Yet for those who were serious about it, the thoughts stopped breaking in. Nobody I know of tested this on towels. I would.",
    "Rồi một số người được lập một kế hoạch rõ ràng cho việc ấy. Việc thì vẫn chưa làm. Vậy mà ý nghĩ kia thôi chen vào, với những ai thật lòng định làm. Mình chưa thấy ai thử điều này với một đống khăn tắm. Mình thì muốn thử xem."
   ],
   [
    "do",
    "tay ghi giờ lên tờ lịch",
    "Ghi giờ ra chỗ cả nhà thấy",
    "So do not keep the appointment in your head. Write it where the whole house can see it, with both hours. In Stockholm they go one step further, and hold their time with a very small lock.",
    "Vậy nên đừng giữ giờ hẹn trong đầu. Ghi nó ra chỗ cả nhà nhìn thấy, đủ cả giờ bắt đầu lẫn giờ dừng. Ở Stockholm người ta đi xa hơn một bước, họ giữ giờ của mình bằng một ổ khóa rất nhỏ."
   ]
  ]
 ],
 [
  "A Very Small Lock",
  "Đang tiện thế, sao có người bỏ máy riêng mà vẫn nhớ tầng hầm?",
  [
   [
    "life",
    "tầng hầm chung cư, bảng đặt giờ",
    "Biết bảng đặt giờ giặt trông ra sao",
    "Beside the laundry room door hangs a board. The days run across it, the hours run down, and at every hour there is a hole. In some sits a lock no longer than your thumb, with the number of an apartment on it.",
    "Cạnh cửa phòng giặt treo một tấm bảng. Các ngày xếp theo hàng ngang, các giờ xếp theo hàng dọc, và ở mỗi giờ có một cái lỗ. Trong vài lỗ có một ổ khóa không dài hơn ngón tay cái, mang số của một căn hộ."
   ],
   [
    "life",
    "tầng hầm, tay đặt khóa lên bảng",
    "Hiểu cách giữ một giờ giặt",
    "You bring yours down, push it into Thursday evening, and turn the key. It cannot be moved now by anyone but you. From this moment, in a house with perhaps forty families, Thursday evening belongs to you.",
    "Bạn mang ổ khóa của mình xuống, cắm vào ô tối thứ Năm rồi xoay chìa. Giờ thì ngoài bạn ra không ai dời nó được. Từ lúc này, trong một tòa nhà có khi bốn mươi gia đình, tối thứ Năm là của bạn."
   ],
   [
    "life",
    "cửa phòng giặt",
    "Cùng một ổ khóa vừa giữ giờ vừa mở cửa",
    "In some buildings, when Thursday comes, you take that same lock off the board and put it into the door. What kept your time now lets you in. Newer houses use a screen or an app, and the meaning is the same.",
    "Ở một số tòa nhà, tới thứ Năm, bạn lấy chính ổ khóa ấy khỏi bảng rồi lắp vào cánh cửa. Thứ đã giữ giờ cho bạn cũng là thứ cho bạn vào. Nhà mới hơn thì dùng màn hình hay ứng dụng, nhưng ý nghĩa vẫn vậy."
   ],
   [
    "life",
    "bên trong phòng giặt",
    "Biết phòng giặt chung có những gì",
    "Inside, there are often two or three big washers, and all of them are yours. There may be a tall cabinet that blows warm air through wet shirts. There may be a mangle, two heavy rollers that press a sheet flat as paper.",
    "Bên trong thường có hai ba máy giặt lớn, và tất cả là của bạn. Có thể có một cái tủ cao thổi hơi ấm qua những chiếc áo ướt. Có thể có một máy cán, hai trục nặng ép tấm ga phẳng như tờ giấy."
   ],
   [
    "life",
    "cầu thang, hai tay ôm giỏ đồ",
    "Đi giặt một lần cho hết, không ai xuống với một cái áo",
    "So nobody walks down here with a single shirt. You gather everything from every room, you carry it down, and the machines run side by side. While the last load dries, the first one is already being folded.",
    "Vậy nên chẳng ai xuống đây chỉ với một cái áo. Bạn gom đồ từ mọi phòng, bê hết xuống, và các máy chạy cạnh nhau. Khi mẻ cuối còn đang sấy thì mẻ đầu đã được gấp."
   ],
   [
    "life",
    "phòng giặt, đồng hồ trên tường",
    "Giờ hẹn có lúc hết, và hết là hết",
    "And then it ends. A woman who had moved from America was told that a turn lasts about four hours. She soon learned that there is no about. It is four hours. Your neighbor is already on the stairs, with a basket on one hip.",
    "Rồi nó kết thúc. Một phụ nữ từ Mỹ dọn sang được bảo rằng mỗi lượt dài khoảng bốn tiếng. Cô sớm hiểu ra là không có chữ khoảng nào cả. Bốn tiếng là bốn tiếng. Người hàng xóm đã đứng trên cầu thang, giỏ đồ tựa bên hông."
   ],
   [
    "life",
    "nhìn các chung cư từ trên cao",
    "Đây là nếp sống của cả nước, không phải của một tòa nhà lạ",
    "This is not one odd building. Sweden still has more than a hundred thousand of these rooms, under apartment houses all over the country. Most nations gave each home a machine. Here, people were given a turn. Somebody must have had a reason.",
    "Đây không phải một tòa nhà kỳ lạ. Thụy Điển vẫn còn hơn một trăm nghìn căn phòng như vậy, bên dưới những khu chung cư khắp đất nước. Phần lớn các nước cho mỗi nhà một cái máy. Ở đây, người ta được chia một lượt. Hẳn phải có lý do."
   ]
  ]
 ],
 [
  "The Woman Who Misses Her Basement",
  "Cách của một tầng hầm có dùng được cho nhà chỉ có một máy?",
  [
   [
    "life",
    "căn hộ Stockholm thập niên 30, hiện nay",
    "Biết người phụ nữ ở đầu phim là ai",
    "The woman from the beginning is called Kristina Lund. Her work is to study how people live, and she has written a whole book about the laundry room. Every week she goes down and washes for the family, while her husband cooks and cleans.",
    "Người phụ nữ ở đầu phim tên là Kristina Lund. Công việc của bà là tìm hiểu người ta sống ra sao, và bà đã viết trọn một cuốn sách về phòng giặt. Mỗi tuần bà xuống giặt đồ cho cả nhà, còn chồng bà nấu ăn và dọn dẹp."
   ],
   [
    "life",
    "phòng giặt, bàn gấp đồ",
    "Có người thương cái việc mình vẫn ngán",
    "She says that she loves the place. To her it is efficient, and close to meditation. There is nothing else to do down there but this one thing, and the sheets come out of the mangle smooth, like the sheets in a hotel.",
    "Bà nói bà yêu nơi đó. Với bà, nó hiệu quả và gần như một lúc tĩnh tâm. Ở dưới đó chẳng có gì khác để làm ngoài đúng một việc này, và những tấm ga ra khỏi máy cán phẳng phiu như ga khách sạn."
   ],
   [
    "life",
    "căn bếp nhỏ ở Tây Ban Nha",
    "Bà đã thử cả hai cách sống",
    "Then her family lived in Spain for a while, and like most people there they had a small washing machine in the kitchen. No board, no lock, no neighbor on the stairs. She could wash whenever she pleased. She missed the basement.",
    "Rồi gia đình bà sang Tây Ban Nha sống một thời gian, và như phần lớn người ở đó, họ có một cái máy giặt nhỏ trong bếp. Không bảng, không ổ khóa, không hàng xóm đứng chờ. Bà muốn giặt lúc nào cũng được. Vậy mà bà nhớ cái tầng hầm."
   ],
   [
    "world",
    "máy giặt chạy trong bếp Tây Ban Nha",
    "Người đi chiều ngược lại cũng kể y như vậy",
    "Others have made that journey the opposite way. A Swedish writer has Spanish friends who moved to Stockholm. At home, the machine had turned whenever somebody needed something. In Sweden they had to plan, and the rules were very hard to get used to.",
    "Có người đi chuyến ấy theo chiều ngược lại. Một cây bút Thụy Điển có những người bạn Tây Ban Nha dọn tới Stockholm. Ở quê nhà, hễ ai cần gì là máy lại chạy. Ở Thụy Điển, họ phải tính trước, và mấy quy định ấy rất khó quen."
   ],
   [
    "life",
    "phòng giặt, ba máy chạy cùng lúc",
    "Được giờ rảnh, đổi lại phải mua thêm đồ lót",
    "Now they do two weeks of washing in a few hours, and the rest of the time is free. There is a price, one of them admits, laughing. She has bought a good deal of new underwear, for the weeks when she missed her turn.",
    "Giờ thì họ giặt đồ của hai tuần trong vài giờ, thời gian còn lại được rảnh. Cũng có cái giá của nó, một người vừa cười vừa thú nhận. Cô đã mua khá nhiều đồ lót mới, cho những tuần lỡ mất lượt của mình."
   ],
   [
    "past",
    "phòng giặt chung thời đầu",
    "Biết phòng giặt chung ra đời từ đâu",
    "How did a whole country come to take turns? A hundred years ago few families could buy a washing machine. So a housing cooperative in Stockholm put a washer, a mangle and a spinner into one room, and everybody upstairs shared it.",
    "Sao cả một nước lại đi thay phiên nhau giặt? Một trăm năm trước, ít gia đình mua nổi máy giặt. Vậy nên một hợp tác xã nhà ở tại Stockholm đặt một máy giặt, một máy cán và một máy vắt vào một phòng, cho cả nhà trên dùng chung."
   ],
   [
    "past",
    "người mẹ xưa ngồi nghỉ bên cửa sổ",
    "Phòng giặt chung trả lại thời gian cho người ta",
    "It was a promise. A decent home was for everyone, also for those who had never had hot water. With the machines, washing that had filled several days could be done in half of one. And the woman of the house had an afternoon.",
    "Đó là một lời hứa. Một căn nhà tử tế là cho tất cả mọi người, kể cả những ai chưa từng có nước nóng. Có máy, chỗ đồ từng ngốn mấy ngày nay giặt xong trong nửa ngày. Và người phụ nữ trong nhà có được một buổi chiều."
   ],
   [
    "past",
    "bảng đặt giờ, nhiều gia đình",
    "Giờ hẹn sinh ra để chia máy, chứ không phải mẹo dọn nhà",
    "So the appointment was never meant to make anybody tidy. There were many families and few machines, and people had to take turns. That the washing now had a beginning and an end was, as far as I can tell, an accident.",
    "Vậy là giờ hẹn vốn không nhằm làm ai gọn gàng hơn. Nhiều gia đình mà ít máy, nên người ta phải thay phiên nhau. Còn chuyện việc giặt từ đó có lúc bắt đầu và lúc kết thúc thì, theo mình hiểu, chỉ là tình cờ."
   ]
  ]
 ],
 [
  "Sunday Goes Wrong",
  "Vậy nhà một máy phải làm khác đi thế nào?",
  [
   [
    "life",
    "nhà ở Pennsylvania, phòng ngủ",
    "Gặp gia đình sẽ làm thử giúp mình",
    "Imagine a house in Pennsylvania. A father, a mother, a daughter of fifteen who plays soccer, and the chair. It is he who does the washing here, a load whenever he passes the machine. He cannot remember a day without one.",
    "Hãy hình dung một căn nhà ở Pennsylvania. Một người cha, một người mẹ, cô con gái mười lăm tuổi chơi bóng đá, và cái ghế. Ở nhà này người cha lo giặt đồ, cứ đi ngang máy là bỏ vào một mẻ. Anh không nhớ nổi ngày nào mà không phải giặt."
   ],
   [
    "life",
    "góc máy giặt, đống đồ cao",
    "Thấy sai lầm ai cũng sẽ mắc lúc đầu",
    "He likes the idea of the lock. So on Sunday, at two in the afternoon, he gathers everything they own, and promises to be finished by six. It makes a hill as high as his belt. He puts in the first load, whistling.",
    "Anh thích ý tưởng cái ổ khóa. Vậy là hai giờ chiều Chủ nhật, anh gom mọi thứ cả nhà có, và hứa sáu giờ là xong. Đống đồ cao tới thắt lưng. Anh bỏ mẻ đầu tiên vào máy, vừa làm vừa huýt sáo."
   ],
   [
    "life",
    "phòng khách lúc khuya, đồ phủ kín sofa",
    "Biết cảm giác khi tham quá",
    "At six, the third load is still turning. At eleven, warm clothes cover the sofa, and nobody has the heart to fold them. On Monday everyone takes what they need from the heap. He has only moved the chair into the living room.",
    "Sáu giờ, mẻ thứ ba còn đang quay. Mười một giờ đêm, đồ còn ấm phủ kín sofa mà không ai còn lòng dạ nào để gấp. Sáng thứ Hai, ai cần gì thì moi trong đống ấy ra. Rốt cuộc anh chỉ dời cái ghế ra phòng khách mà thôi."
   ],
   [
    "life",
    "bàn bếp, tách cà phê",
    "Hiểu chỗ hỏng: nhà mình chỉ có một máy",
    "What went wrong is easy to see from the basement in Stockholm. They have several machines down there. He has one. In four hours, a single washer and a single dryer can finish perhaps three loads, and that is without the folding.",
    "Hỏng ở đâu thì nhìn từ tầng hầm ở Stockholm là thấy ngay. Dưới đó họ có mấy cái máy. Anh chỉ có một. Trong bốn tiếng, một máy giặt và một máy sấy may ra xong được ba mẻ, mà đó là chưa kể gấp đồ."
   ],
   [
    "do",
    "bàn bếp, que tính vẽ giỏ đồ",
    "Đổi câu hỏi: kịp làm xong bao nhiêu, thay vì còn bao nhiêu đồ dơ",
    "So he turns the question around. He had been asking how much was dirty. Now he asks how much they can finish before the end, all the way into the drawer. The answer is two loads. It looks like very little, next to that hill.",
    "Vậy là anh đổi ngược câu hỏi. Lâu nay anh hỏi còn bao nhiêu đồ dơ. Giờ anh hỏi cả nhà kịp làm xong bao nhiêu trước giờ kết thúc, xong tới tận trong ngăn kéo. Câu trả lời là hai mẻ. Trông ít ỏi quá, bên cạnh đống đồ kia."
   ],
   [
    "do",
    "phòng ngủ, cái ghế và móc treo",
    "Bớt đồ phải giặt trước khi giặt",
    "Then his wife empties the chair onto the bed, and they look at each thing. The jeans were worn for an hour. The sweater needs air. They put up hooks behind the door, and much of the hill is gone without a drop of water.",
    "Rồi vợ anh trút cái ghế lên giường, và họ xem lại từng món. Cái quần jean mới mặc một lần, chừng một tiếng. Cái áo len chỉ cần hong gió. Họ gắn một hàng móc sau cánh cửa, và phần lớn đống đồ được treo gọn mà không tốn giọt nước nào."
   ]
  ]
 ],
 [
  "Two Loads",
  "Cách này có chỗ nào khó chịu không?",
  [
   [
    "do",
    "tờ lịch bếp, ổ khóa nhỏ",
    "Đặt hai buổi ngắn thay vì một buổi dài",
    "They choose two evenings, Wednesday and Sunday, from seven until ten. The daughter finds the little padlock from an old suitcase and hangs it on the calendar. Whoever has the lock has the laundry. This week it is her mother.",
    "Họ chọn hai buổi tối, thứ Tư và Chủ nhật, từ bảy giờ tới mười giờ. Cô con gái tìm được ổ khóa nhỏ của một cái va li cũ rồi treo lên tờ lịch. Ổ khóa ở tay ai thì người đó lo giặt. Tuần này là mẹ cô."
   ],
   [
    "do",
    "góc máy giặt, chuyền mẻ",
    "Biết cách xếp hai mẻ gối nhau",
    "At seven, the first load goes in. When it moves to the dryer, the second takes its place in the washer. When the first is dry, they fold it at once, while the second is drying. Nobody carries a warm basket to the sofa.",
    "Bảy giờ, mẻ đầu vào máy. Khi nó chuyển qua máy sấy thì mẻ thứ hai vào thế chỗ trong máy giặt. Mẻ đầu khô thì gấp luôn, ngay tại đó, trong lúc mẻ thứ hai đang sấy. Không ai bưng giỏ đồ còn ấm ra sofa nữa."
   ],
   [
    "life",
    "bàn gấp đồ, cả nhà",
    "Việc chán cũng thành một lúc ở bên nhau",
    "Folding is still folding. It is slow, and the socks still arrive in odd numbers. But they stand around one table, and somewhere among the pillowcases the girl begins to talk about a friend who has stopped calling. They fold more slowly after that.",
    "Gấp đồ thì vẫn là gấp đồ. Vẫn chậm, và vớ vẫn cứ lẻ chiếc. Nhưng cả nhà đứng quanh một cái bàn, và đâu đó giữa mấy cái áo gối, cô bé bắt đầu kể về một người bạn không còn gọi cho mình nữa. Từ lúc đó họ gấp chậm hơn."
   ],
   [
    "do",
    "ngăn kéo tủ quần áo",
    "Chốt giờ kết thúc bằng một dấu hiệu rõ ràng",
    "The rule about the end is the strict one. It counts when the drawer closes, and no sooner. At five to ten the last drawer slides shut. The mother hands the lock to her husband, and the washer stays dark until Sunday.",
    "Quy định về lúc kết thúc mới là cái nghiêm. Ngăn kéo đóng lại thì mới tính là xong, sớm hơn thì chưa. Mười giờ kém năm, ngăn kéo cuối cùng khép lại, người mẹ trao ổ khóa cho chồng, và cái máy giặt tắt đèn cho tới Chủ nhật."
   ],
   [
    "life",
    "hành lang, chiều thứ Sáu",
    "Khó nhất là để yên cái máy",
    "On Friday he walks past with a shirt in his hand. It would take one minute. His daughter looks up from her homework and says, it isn't your turn. He laughs, and drops the shirt into the basket. That was harder than the folding.",
    "Thứ Sáu, anh đi ngang, tay cầm cái áo. Bỏ vào chỉ mất một phút. Cô con gái ngẩng lên khỏi bài tập và nói, chưa tới lượt ba. Anh cười, thả cái áo vào giỏ. Việc đó còn khó hơn mọi lần gấp đồ."
   ],
   [
    "life",
    "hành lang tối thứ Tư, giày bóng đá",
    "Lỡ buổi thì chờ buổi sau, không giặt bù lúc nửa đêm",
    "The next Wednesday there is a game, and they come home late, soaked and hungry. In Stockholm, a missed turn is gone. So there is no washing at midnight. For two days she wears socks that do not match, and nobody says a word.",
    "Thứ Tư tuần sau có trận bóng, cả nhà về trễ, ướt sũng và đói. Ở Stockholm, lỡ lượt là mất lượt. Vậy nên không có chuyện giặt lúc nửa đêm. Hai ngày liền cô bé mang vớ cọc cạch, và chẳng ai nói gì."
   ],
   [
    "do",
    "giường trẻ em ban đêm, ga ướt",
    "Biết cái gì không cần chờ",
    "Some things never wait, of course. Wet sheets, a sick child in the night, the only uniform. Those go in at once. A family with a baby may need a short appointment every day. Choose your own hours, as long as they end.",
    "Dĩ nhiên có những thứ không bao giờ chờ. Tấm ga ướt, đứa trẻ bị ốm giữa đêm, bộ đồng phục duy nhất. Mấy thứ đó giặt ngay. Nhà có em bé thì có khi cần một buổi hẹn ngắn mỗi ngày. Giờ giấc là do bạn chọn, miễn là nó có lúc kết thúc."
   ]
  ]
 ],
 [
  "The Angry Note",
  "Bỏ hàng xóm đi thì giờ hẹn còn giữ được không?",
  [
   [
    "life",
    "khe thư trên cửa căn hộ",
    "Phòng giặt chung không phải thiên đường",
    "There is another side to this. That newcomer from America once forgot to take the lint out of the dryer. It came back to her. Somebody had pushed it through the mail slot in her door, together with a nasty note.",
    "Chuyện này còn một mặt khác. Người phụ nữ mới từ Mỹ sang ấy có lần quên lấy xơ vải trong máy sấy. Nó quay lại với cô. Ai đó đã nhét nó qua khe thư trên cửa nhà cô, kèm một mẩu giấy nặng lời."
   ],
   [
    "life",
    "tường phòng giặt dán giấy vẽ hình",
    "Mẩu giấy giận dữ là chuyện cả nước biết",
    "Such notes are so common that they have a name, the angry note, and a museum in Stockholm once covered a wall with them. Swedish television told of one that asked whether somebody had failed to clean up, and then added, God is watching you.",
    "Những mẩu giấy như vậy nhiều tới mức có hẳn tên gọi, mẩu giấy giận dữ, và một bảo tàng ở Stockholm từng dán kín cả một bức tường. Truyền hình Thụy Điển từng kể về một mẩu hỏi có phải ai đó đã không dọn dẹp, rồi viết thêm: Chúa đang nhìn bạn đấy."
   ],
   [
    "life",
    "tầng hầm tối và phòng giặt mới có cửa sổ",
    "Có mặt tối thật, và người ta đã sửa ra sao",
    "Some of it was worse than notes. Kristina Lund heard of quarrels that ended in blows. And a lonely basement was not always a safe place. Many landlords have since put the machines at street level, behind windows that let people see in.",
    "Có chuyện còn tệ hơn mấy mẩu giấy. Bà Kristina Lund từng nghe về những vụ cãi nhau rồi đánh nhau. Và một tầng hầm vắng vẻ không phải lúc nào cũng an toàn. Nhiều chủ nhà sau đó đã đặt máy ở tầng ngang mặt đường, sau những khung cửa sổ để người ngoài nhìn vào được."
   ],
   [
    "world",
    "chung cư Thụy Sĩ",
    "Nước khác cũng chia lượt, và cũng cãi nhau",
    "Switzerland shares its machines too, and there you may not even choose. Many tenants are simply given a day, such as every other Wednesday, and people arrange their dinners around it. The neighbors there argue about exactly the same things.",
    "Thụy Sĩ cũng dùng máy chung, và ở đó có khi bạn còn chẳng được chọn. Nhiều người thuê nhà được chỉ định luôn một ngày, chẳng hạn cứ cách một thứ Tư, và họ sắp bữa tối với bạn bè theo ngày đó. Hàng xóm bên ấy cũng cãi nhau vì đúng những chuyện này."
   ],
   [
    "life",
    "ban công chung cư thị trấn nhỏ",
    "Cũng nơi đó, có người tìm được nhau",
    "And yet. In a small Swedish town, a man named Richard had just moved in, and he asked a neighbor how strict they were about cleaning the laundry room. Eva answered him so well that he became interested. What she said, they keep to themselves.",
    "Vậy mà. Ở một thị trấn nhỏ của Thụy Điển, một người đàn ông tên Richard vừa dọn tới, và ông hỏi người hàng xóm xem ở đây dọn phòng giặt kỹ tới mức nào. Bà Eva trả lời hay tới nỗi ông đâm ra để ý. Bà đã nói gì thì hai người giữ riêng cho mình."
   ],
   [
    "life",
    "hai ban công, chú mèo con",
    "Một kết thúc ấm lòng",
    "Her kitten did the rest. It kept slipping under the wall between their balconies to stare at his two birds, and she kept coming to call it back. In the end there was coffee, and later a wedding. They have their own laundry room now.",
    "Phần còn lại là nhờ chú mèo con của bà. Nó cứ chui qua khe dưới vách ngăn hai ban công để ngồi nhìn chằm chằm hai con chim của ông, và bà cứ phải ra gọi nó về. Rốt cuộc là một tách cà phê, rồi sau đó là một đám cưới. Giờ họ có phòng giặt của riêng mình."
   ],
   [
    "life",
    "phòng tắm căn hộ mới có máy giặt",
    "Người Thụy Điển cũng đang bỏ dần phòng chung",
    "Many Swedes want the same. New buildings often have a small machine in each bathroom instead. Once it was freedom to share, Lund says, and now it is freedom not to have to. So the neighbors may go. The appointment is worth keeping.",
    "Nhiều người Thụy Điển cũng muốn vậy. Nhà mới thường đặt luôn một cái máy nhỏ trong mỗi phòng tắm, thay cho phòng chung. Ngày trước, được dùng chung là tự do, bà Lund nói, còn bây giờ, không phải dùng chung mới là tự do. Vậy hàng xóm thì bỏ cũng được. Còn giờ hẹn thì nên giữ."
   ]
  ]
 ],
 [
  "Somebody Sits Down",
  "Hết phim: nhà bạn thử buổi nào?",
  [
   [
    "science",
    "tay lấy xơ vải khỏi lưới lọc",
    "Dùng máy sấy cho an toàn",
    "The Swedes are right to be angry about lint. Clean the filter with every load, because lint can catch fire. And never leave a dryer running when you go to bed or leave the house. An appointment helps, since somebody is there.",
    "Người Thụy Điển giận vì xơ vải là đúng. Mẻ nào cũng phải lấy xơ khỏi lưới lọc, vì xơ vải bắt lửa được. Và đừng bao giờ để máy sấy chạy khi bạn đi ngủ hay ra khỏi nhà. Giờ hẹn cũng giúp được chuyện này, vì luôn có người ở đó."
   ],
   [
    "life",
    "góc máy giặt, giỏ đồ mới",
    "Nói thật: cách này không làm việc giặt nhanh hơn",
    "I should be honest. I found no study which says that an appointment makes washing faster. There are just as many shirts, and somebody still has to press the button. By Monday, the basket has begun to fill, as it always will.",
    "Mình phải nói thật. Mình không tìm thấy nghiên cứu nào nói rằng đặt giờ hẹn thì giặt nhanh hơn. Vẫn từng ấy cái áo, và vẫn phải có người bấm nút. Tới thứ Hai, cái giỏ lại bắt đầu đầy lên, và lúc nào cũng sẽ vậy."
   ],
   [
    "life",
    "phòng khách, giỏ đồ có nắp",
    "Hiểu cái được thật sự: biết khi nào mình được nghỉ",
    "But the shirt in the basket has stopped asking you for anything. It has a time. You can walk past it with a cup of tea and sit down with your book, and it will wait there quietly, because you both know about Wednesday.",
    "Nhưng cái áo nằm trong giỏ không còn đòi hỏi bạn điều gì nữa. Nó có giờ của nó rồi. Bạn có thể cầm tách trà đi ngang qua, ngồi xuống với cuốn sách, và nó sẽ nằm yên đó chờ, vì cả hai đều biết đã có thứ Tư."
   ],
   [
    "life",
    "phòng giặt của bà Lund",
    "Quay lại căn phòng đã cho mình ý này",
    "In Kristina Lund's own basement, there are no angry notes. A journalist who went down with her saw only one worn sheet with the rules. She still puts her bed linen through the mangle. Then she goes upstairs, and it is done.",
    "Trong tầng hầm nhà bà Kristina Lund không có mẩu giấy giận dữ nào. Một nhà báo theo bà xuống đó chỉ thấy trên tường một tờ giấy đã sờn, ghi nội quy. Bà vẫn cán những tấm ga của mình. Rồi bà lên nhà, và thế là xong."
   ],
   [
    "life",
    "phòng ngủ Pennsylvania, cái ghế trống",
    "Thấy kết quả bằng mắt",
    "In Pennsylvania it is Sunday, almost ten. The last drawer closes. The father comes into the bedroom and stops at the door, because something is missing. Then he sees it. He walks over to the chair, and he sits down on it.",
    "Ở Pennsylvania, tối Chủ nhật, gần mười giờ. Ngăn kéo cuối cùng khép lại. Người cha bước vào phòng ngủ rồi dừng ở cửa, vì thấy thiếu thiếu cái gì. Rồi anh nhận ra. Anh đi tới cái ghế, và ngồi xuống."
   ],
   [
    "do",
    "Pip bên tờ lịch, nhìn ống kính",
    "Việc làm ngay, và câu hỏi để trả lời",
    "So pick your evening. Two loads, a time to begin, a time to stop, and everything in the drawer. Then tell me, down below, what is lying on your chair right now. I promise not to leave an angry note.",
    "Vậy hãy chọn buổi tối của bạn. Hai mẻ, một giờ bắt đầu, một giờ dừng, và mọi thứ nằm trong ngăn kéo. Rồi kể mình nghe ở phía dưới, ngay lúc này trên cái ghế nhà bạn đang có gì. Mình hứa sẽ không để lại mẩu giấy giận dữ nào."
   ]
  ]
 ]
]

HEAD = dict(
    title="Why Your Laundry Never Ends (and the Swedish Fix)",
    country="Sweden",
    topic="đống đồ giặt không bao giờ xong: cho việc giặt một giờ hẹn có lúc kết thúc",
    shape="đồ vật: đi theo một ổ khóa nhỏ trên bảng đặt giờ giặt, từ tầng hầm ở Stockholm tới tờ lịch trong bếp nhà Mỹ",
    offer="Đồ giặt có lúc xong thật: hai buổi tối một tuần, gấp xong cất xong, những ngày còn lại không phải nghĩ tới",
    habit="Người ở chung cư Thụy Điển dùng chung phòng giặt suốt một trăm năm: tới lượt thì giặt cho hết, hết giờ là xong",
    wish="Nhà hết cái ghế chất đồ, tối ngồi xuống mà không thấy còn việc dở",
    rivals="KC Davis (TEDx, 2 triệu), The Minimal Mom (617 nghìn), Clean That Up (566 nghìn): mẹo giặt ở nhà Mỹ. Video về tvättstuga chỉ hướng dẫn người mới tới ở, cao nhất 146 nghìn, đều 8 năm trước. Đo ngày 28/12/2026",
    fresh="Bà Kristina Lund từng có máy riêng ở Tây Ban Nha mà vẫn nhớ phòng giặt chung; ổ khóa giữ giờ cũng là ổ khóa mở cửa; ông Richard và bà Eva; giờ hẹn vốn chỉ để chia máy. Chưa thấy video tiếng Anh nào lấy chuyện này để gỡ đống đồ giặt ở nhà người xem",
    try_this="Chọn một buổi tối có giờ kết thúc, giặt đúng hai mẻ, gấp và cất xong mới tính là xong",
    angles=["Giờ hẹn giặt đồ (chọn): rắc rối hằng tuần, có người thật, làm được ngay", "Dọn đồ trước khi mất, döstädning (để dành): đông người xem nhất nhưng cũng đông người làm nhất",
            "Kẹo thứ Bảy (để dành): BBC đã có video 940 nghìn, gốc là một thí nghiệm nặng nề", "Buổi tối mùa đông Na Uy (bỏ): ít người xem khi đo ngày 27/12"],
    era="năm 2026, đời sống hiện đại; riêng đoạn past là thời xưa",
)
SOURCES = [
    "https://www.fokus.se/motet/kristina-lund-jag-alskar-tvattstugan-den-ar-effektiv-och-meditativ/",
    "https://www.hemtrevligt.se/icakuriren/artiklar/kultur/20250804/tvattstugan-pa-vag-bort/",
    "https://stockholmia.se/faq-items/hur-bokar-jag-tvattstugan/",
    "https://nordstjernan.com/news/style/6853",
    "https://www.sydkusten.es/sk/161/a/12634/smutsig-byk/",
    "https://lagen.nu/sou/1955:8",
    "https://sv.wikipedia.org/wiki/Tv%C3%A4ttstugor_i_Sverige",
    "https://www.hemhyra.se/tips-rad/tvattstugan-kalla-till-vanskap-och-konflikt/",
    "https://www.sverigesradio.se/artikel/3226112",
    "https://footnotepress.com/2023/03/29/laundry-wars/",
    "https://www.ut.se/slakt-vanner/richard-och-eva-traffades-i-tvattstugan/",
    "https://www.newlyswissed.com/a-primer-on-share-laundry-rooms-in-switzerland/",
    "https://pubmed.ncbi.nlm.nih.gov/21688924/",
    "https://www.energy.gov/sites/prod/files/2016/06/f32/NFPA_DryerWasherSafetyTips.pdf",
    "https://www.seattle.gov/documents/Departments/Fire/Business/CAM6000_ClothesDryerExhaustCleaning.pdf",
    "https://www.argalappen.se/nyheter/865/utstallning-med-arga-tvattstugelappar-hos-hsb/",
]

tips, md = [], []
for n, (chapter, keeps, passages) in enumerate(C, 1):
    md.append(f"## Chương {n}: {chapter}\n")
    for k, (kind, place, gain, en, vi) in enumerate(passages, 1):
        tips.append({"id": f"c{n}_{k:02d}", **({"chapter": chapter, "keeps": keeps} if k == 1 else {}), "kind": kind, "gain": gain, "narration": en, "narration_vi": vi, "place": place, "pause": 0.12, "pace": 1.0})
        md.append(f"{vi}\n\n*{en}*\n")
keep = ("voice", "emotion", "pace", "clip_sound", "cast", "host", "frame_end", "prompt_end", "greeting", "follow", "tempo", "rest", "globe_share", "globe_gap", "music")
film = {**HEAD, **{k: SIX[k] for k in keep}, "spelling": {}, "sources": SOURCES, "tips": tips}
(D / "tips.json").write_text(json.dumps(film, ensure_ascii=False, indent=1), encoding="utf-8")
words = sum(len(t["narration"].split()) for t in tips)
early = 0
for t in tips:
    early += len(t["narration"].split())
    if t["id"] == "c1_02":
        break
(D / "kich_ban.md").write_text(
    f"# Kịch bản tập 7: {HEAD['title']}\n\n{len(tips)} đoạn, {len(C)} chương, {words} từ, khoảng {words / 172:.0f} phút. Mẹo đầu tiên nói xong ở khoảng {early / 172 * 60:.0f} giây. Chờ chủ kênh duyệt, chưa vẽ ảnh hay quay.\n\n"
    "Gia đình ở Pennsylvania là nhân vật tưởng tượng. Bà Kristina Lund, ông Richard và bà Eva là người có thật, kể theo báo Thụy Điển; phim không vẽ mặt họ.\n\n" + "\n".join(md), encoding="utf-8")
print(len(tips), "đoạn", words, "từ", f"{words / 172:.1f} phút; mẹo xong ở giây {early / 172 * 60:.0f}")
print("dài quá 45:", [(t["id"], len(t["narration"].split())) for t in tips if len(t["narration"].split()) > 45])
