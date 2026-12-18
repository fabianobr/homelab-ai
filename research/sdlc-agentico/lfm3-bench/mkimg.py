from PIL import Image, ImageDraw, ImageFont
import sys
out=sys.argv[1]
im=Image.new("RGB",(900,520),"white"); d=ImageDraw.Draw(im)
def F(sz):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        try: return ImageFont.truetype(p,sz)
        except Exception: pass
    return ImageFont.load_default()
d.text((30,20),"Tabela de precos - Concessionaria Aurora",fill="black",font=F(30))
rows=[("Modelo","Preco (R$)","Motor"),("Aurora X1","89.900","1.0 flex"),("Aurora X2","119.500","1.3 turbo"),("Aurora E3","189.000","eletrico")]
y=90
for i,r in enumerate(rows):
    for j,c in enumerate(r):
        d.text((40+j*280,y),c,fill="black",font=F(28 if i else 26))
    d.line((30,y+40,870,y+40),fill="gray",width=2); y+=60
d.rectangle((40,350,200,470),fill=(200,30,30)); d.ellipse((260,350,420,470),fill=(30,60,200)); d.polygon([(560,470),(640,350),(720,470)],fill=(30,150,60))
d.text((40,480),"vermelho: quadrado | azul: circulo | verde: triangulo",fill="black",font=F(18))
im.save(out)
