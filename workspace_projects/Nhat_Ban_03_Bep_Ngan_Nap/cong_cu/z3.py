from pathlib import Path
from PIL import Image
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\frames"); o=Image.new("RGB",(1800,1010))
B=[("c1_05_3",(1850,0,2560,400)),("c1_03_1",(850,300,1250,620)),("c1_02_4",(0,350,620,800)),("c1_02_2",(650,750,1300,1200)),("c1_06_1",(1400,650,1900,1050)),("c1_04_1",(700,500,2000,1300))]
for k,(n,b) in enumerate(B): o.paste(Image.open(D/f"{n}.png").convert("RGB").crop(b).resize((598,500)),(k%3*600,k//3*505))
o.save(Path(__file__).parent/"z3.jpg",quality=88)
