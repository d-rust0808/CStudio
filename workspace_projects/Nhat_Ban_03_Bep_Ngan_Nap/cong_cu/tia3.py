from pathlib import Path
p=Path(__file__).with_name("viet2.py"); t=p.read_text(encoding="utf-8")
for a,b in [
("Nobody answers. But this time you smile, and put the phone down for a while. She got up this morning. She is in the garden.","Nobody answers. But this time you know she got up this morning, and you wait. A few minutes later, your phone rings. She was in the garden."),
("Nhưng lần này bạn mỉm cười, và đặt điện thoại xuống một lát. Sáng nay mẹ đã dậy rồi. Mẹ đang ngoài vườn.","Nhưng lần này bạn biết sáng nay mẹ đã dậy, và bạn chờ. Vài phút sau, điện thoại của bạn reo. Mẹ vừa ở ngoài vườn vào."),
("a woman of ninety who lives alone does exactly that. She goes out for the newspaper, and she hangs the flag on the way. She told a reporter that it gives her the comfort","a woman of ninety who lived alone did exactly that. She went out for the newspaper, and hung the flag on the way. She told a reporter that it gave her the comfort"),
("There, the flag stays out even when you go shopping. It never says that you are home, or that you are away. It only says","There, the flag stayed out even when people went shopping. It never said that they were home, or that they were away. It only said"),
("Ở đó, bạn đi chợ thì lá cờ vẫn để ngoài. Nó không hề nói bạn đang ở nhà hay đi vắng.","Ở đó, người ta đi chợ thì lá cờ vẫn để ngoài. Nó không hề nói chủ nhà đang ở nhà hay đi vắng."),
("They all hang the same yellow cloth, and now it tells a thief nothing at all.","They would all hang the same yellow cloth, and it would tell a thief nothing at all."),
("More than four hundred of them were living here,","More than four hundred of them were living there,")]:
    assert t.count(a)==1,a; t=t.replace(a,b)
p.write_text(t,encoding="utf-8")
