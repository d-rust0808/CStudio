from pathlib import Path
from PIL import Image
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\mau_nguoi"); o=Image.new("RGB",(1800,680))
for k,n in enumerate("w w2 j ks kb jk".split()):
    if (D/f"{n}.png").exists(): o.paste(Image.open(D/f"{n}.png").convert("RGB").resize((600,338)),(k%3*600,k//3*340))
o.save(Path(__file__).parent/"mau3.jpg",quality=90)
