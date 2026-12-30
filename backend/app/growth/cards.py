import io
from PIL import Image, ImageOps, ImageDraw, ImageFont

class SocialCard:
    @staticmethod
    def render(source:bytes, art:dict)->bytes:
        canvas=Image.new('RGB',(1200,630),'#111211')
        with Image.open(io.BytesIO(source)) as im:
            picture=ImageOps.contain(im.convert('RGB'),(560,560))
        canvas.paste(picture,(32+(560-picture.width)//2,35+(560-picture.height)//2))
        d=ImageDraw.Draw(canvas)
        # Pillow's built-in font; no external font or network dependency.
        def line(text,y,size,color='#eeeeee'):
            font=ImageFont.load_default(size=size)
            text=''.join(c if c.isprintable() else ' ' for c in text)
            while text and d.textlength(text,font=font)>550: text=text[:-1]
            d.text((620,y),text,font=font,fill=color)
        line('THEBORINGCANARY',45,30,'#facc15')
        line('THE MILLION CANARY WALL',110,21,'#aaaaaa')
        line(art['title'],210,44)
        line(f"{art['w']} x {art['h']} pixels",310,30,'#facc15')
        line(f"Position {art['x']}, {art['y']}",365,25)
        line(art['owner'][:8]+'…'+art['owner'][-6:],420,24,'#aaaaaa')
        line('Create publicly.',490,30)
        line('Communicate privately.',535,30,'#facc15')
        out=io.BytesIO();canvas.save(out,'JPEG',quality=88,optimize=True);return out.getvalue()
