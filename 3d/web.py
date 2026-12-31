# renders -> webp com sombra macia no chão: python web.py <pasta de saída>
import sys, os, json, math
from PIL import Image, ImageDraw, ImageFilter
A = os.path.dirname(os.path.abspath(__file__))
D = dict(espresso=.56, coado=.66, cappuccino=.72, gelado=.98, tonica=.98, paoqueijo=.86, bolo=.9, cookie=.8); J = {}
for n in ('espresso', 'coado', 'cappuccino', 'gelado', 'tonica', 'paoqueijo', 'bolo', 'cookie'):
    p = Image.open(f'{A}/png/{n}.png').convert('RGBA'); x0, y0, x1, y1 = p.getchannel('A').point(lambda a: 255*(a > 40)).getbbox(); h = y1-y0
    c = p.getchannel('A').point(lambda a: 255*(a > 90)).crop((0, y1-int(h*.16), p.width, y1)).getbbox(); w = c[2]-c[0]; m = (c[0]+c[2])/2; e = w*.25
    som = Image.new('L', p.size, 0); d = ImageDraw.Draw(som); d.ellipse((m-w*.5, y1-e*.95, m+w*.5, y1+e*.16), fill=150); som = som.filter(ImageFilter.GaussianBlur(w*.035)); d = ImageDraw.Draw(som)
    f = Image.new('RGBA', p.size, (43, 20, 12, 0)); f.putalpha(som); f.alpha_composite(p); b = int(w*.07); f = f.crop((max(x0-b, 0), max(y0-4, 0), x1+b, y1+b)); u = p.width*85/36/(math.hypot(8.4, 4.1)*D[n]); J[n] = [round(f.width/u, 3), round(f.height/u, 3)]; f.thumbnail((760, 760), Image.LANCZOS)
    f.save(f'{sys.argv[1]}/menu-{n}.webp', quality=88, method=6); print(n, f.size, os.path.getsize(f'{sys.argv[1]}/menu-{n}.webp')//1024, 'KB')
json.dump(J, open(f'{sys.argv[1]}/medidas.json', 'w')); print(J)
for n, w in (('cena-balcao', 1920), ('cena-esteira', 1280), ('cena-bandeja', 1200), ('cena-lamp', 520), ('sino', 420)):
    p = Image.open(f'{A}/png/{n}.png').convert('RGBA')
    if n == 'cena-balcao' or n == 'cena-esteira': bb = p.getchannel('A').getbbox(); p = p.crop((0, bb[1], p.width, bb[3]))
    else: p = p.crop(p.getchannel('A').point(lambda a: 255*(a > 8)).getbbox())
    p.thumbnail((w, 9999), Image.LANCZOS); p.save(f'{sys.argv[1]}/{n}.webp', quality=86, method=6); print(n, p.size, os.path.getsize(f'{sys.argv[1]}/{n}.webp')//1024, 'KB')
