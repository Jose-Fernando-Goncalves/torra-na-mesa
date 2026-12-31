# junta os renders em uma folha: python folha.py saida.png
import sys, os
from PIL import Image
A = os.path.dirname(os.path.abspath(__file__)); N = ['espresso', 'coado', 'cappuccino', 'gelado', 'tonica', 'paoqueijo', 'bolo', 'cookie']; W = Image.new('RGB', (1840, 920)); C = ['#f5cf5f', '#93c6cb', '#ea7350', '#a9bd72', '#93c6cb', '#f5cf5f', '#a9bd72', '#ea7350']
for i, n in enumerate(N):
    t = Image.new('RGB', (460, 460), C[i]); f = f'{A}/png/{n}.png'
    if os.path.exists(f): p = Image.open(f).convert('RGBA').resize((460, 460)); t.paste(p, (0, 0), p)
    W.paste(t, (i % 4*460, i//4*460))
W.save(sys.argv[1])
