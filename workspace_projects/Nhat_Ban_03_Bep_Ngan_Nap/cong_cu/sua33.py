from pathlib import Path
p=Path(__file__).with_name("canh3.py"); s=p.read_text(encoding="utf-8")
for a,b in [("He holds a pale wooden ladle, its bowl already inside the pot.","He holds a pale wooden ladle right above the open pot, his other hand on the pot's handle."),
 ("He stirs the soup slowly one time around with the ladle and then holds it still. Soft steam rises.","He lowers the bowl of the ladle down into the soup in the pot and holds it still there. Soft steam rises."),
 ("the bowl of the ladle is already inside the pot; the handle is already in his hand.","the ladle is already in his hand, its bowl right above the open pot.")]:
    assert s.count(a)==1,a; s=s.replace(a,b)
p.write_text(s,encoding="utf-8")
