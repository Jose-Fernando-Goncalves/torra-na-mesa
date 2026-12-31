# cenário da cozinha: ./run.sh cenas.py <nomes|all> <amostras>
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pecas import *
G = math.radians(26)  # mesma inclinação das peças
def luz(k=.55, sol=2.6, rot=(38, -22, 0)):
    s = bpy.context.scene; nt = s.world.node_tree; env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles', 'studiolights', 'world', 'interior.exr')); bg = nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground'); sai = nt.nodes.get('World Output') or nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(env.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], sai.inputs[0]); bg.inputs[1].default_value = k; sun(rot, sol, '#fff0d8', .5); s.view_settings.exposure = -.2
def camo(larg, y0, z0, ang=G):
    """câmera paralela: a imagem emenda nas laterais"""
    d = Vector((0, -math.cos(ang), math.sin(ang)))*12; a = Vector((0, y0, z0)); return camera(a+d, a, ortho=larg)
def madeira(cor, esc, sd):
    m = M('madeira', Roughness=.42, Coat_Weight=.25, Coat_Roughness=.25); mp = m.n('Mapping'); m.set(mp.inputs[0], m.co); mp.inputs['Scale'].default_value = (.5, 5, 5); mp.inputs['Location'].default_value = (sd*3.7, sd*1.9, sd); v = mp.outputs[0]
    f = m.ma('ADD', m.ma('MULTIPLY', m.noise(1.6, 6, .6, 1.6, v), .75), m.ma('MULTIPLY', m.noise(9., 5, .7, .4, v), .3)); m.p(Base_Color=m.ramp(f, (.3, esc), (.52, cor), (.75, mixs(cor, 1.25)))); m.bump(f, .18, .02); return m.m
def balcao():
    """azulejo artesanal e balcão de madeira; repete a cada 8 unidades"""
    random.seed(4); W = 8; reb = [mixs(c, k) for c in ('#2f7f8c', '#348a96', '#2a7482') for k in (.82, .95, 1.08)]; ms = []
    for c in reb:
        m = M('azulejo', Base_Color=c, Roughness=.13, Coat_Weight=.7, Coat_Roughness=.04); m.p(Base_Color=m.mix(m.ramp(m.noise(3., 4), (.3, 0.), (.75, .55)), c, mixs(c, 1.5))); m.bump(m.noise(2.6, 2), .4, .05); ms.append(m.m)
    box((0, 1.4, 3), (W*3, .1, 8), mat('#d9cdb4', .9), 0); tw, th = .8, .4
    for j in range(17):
        for i in range(-1, 11):
            x = -W/2+(i+(j % 2)*.5+.5)*tw; k = random.Random(j*100+(i % 10)); box((x, 1.33+k.uniform(-.008, .008), j*th+th/2), (tw-.035, .08, th-.035), ms[k.randrange(9)], .022, rot=(k.uniform(-1.1, 1.1), 0, k.uniform(-.8, .8)))
    box((0, -.2, -.1), (W*3, 2.98, .12), mat('#2a140a', .9), 0)
    for r, y in enumerate((1.0, .4, -.2, -.8, -1.4)):
        for i in range(-2, 3): x = (i+.5*(r % 2))*4; q = (i % 2)*5+r; box((x, y, -.09), (3.985, .585, .18), madeira(('#a5642f', '#b3703a', '#98592a', '#ad6a34', '#a05f2c')[(q*3) % 5], '#5a2e12', q+1), .018)
    box((0, -1.74, -.16), (W*3, .06, .34), mat('#b98a45', .3, metal=1.), .015)
    luz(.5, 2.2); s = bpy.context.scene; s.render.resolution_x = 1920; s.render.resolution_y = 1344; camo(W, 0, 1.86); render('cena-balcao')
def esteira():
    """esteira de borracha em chassi de aço; repete a cada 4 unidades"""
    W = 4; b = M('borracha', Base_Color='#1b1b1f', Roughness=.8); b.bump(b.noise(60., 3), .3, .006); aco = M('aco', Metallic=1., Base_Color='#c9c4ba', Roughness=.3); mp = aco.n('Mapping'); aco.set(mp.inputs[0], aco.co); mp.inputs['Scale'].default_value = (.4, 30, 30); aco.bump(aco.noise(4., 4, vec=mp.outputs[0]), .12, .01)
    box((0, 0, -.06), (W*4, 2.1, .1), b.m, 0)
    for i in range(-8, 9): box((i*.5, 0, -.008), (.05, 2.06, .016), b.m, .006)
    for y in (-1.14, 1.14): box((0, y, -.02), (W*4, .16, .16), aco.m, .03)
    box((0, -1.16, -.42), (W*4, .1, .62), mat('#d8552f', .32, coat=.7), .03); box((0, -1.2, -.78), (W*4, .12, .1), aco.m, .02)
    for i in range(-4, 5): put(cyl((0, 0, 0), .085, .05, aco.m, bevel=.012), (i, -1.2, -.4), (90, 0, 0)); put(cyl((0, 0, 0), .04, .06, mat('#3a3431', .5, metal=1.), bevel=.006, seg=6), (i, -1.22, -.4), (90, 0, 0))
    luz(.6, 2.4); s = bpy.context.scene; s.render.resolution_x = 1280; s.render.resolution_y = 640; camo(W, 0, -.2); render('cena-esteira')
def bandeja():
    w, d, r = 5.2, 2.1, .5; m = madeira('#c08a4c', '#7a4a22', 2)
    def anel(q, z): o = []; [o.append((cx+math.cos(a)*(r-q), cy+math.sin(a)*(r-q), z)) for cx, cy, a0 in ((w/2-r, d/2-r, 0), (-w/2+r, d/2-r, PI/2), (-w/2+r, -d/2+r, PI), (w/2-r, -d/2+r, 1.5*PI)) for a in [a0+PI/2*i/10 for i in range(11)]]; return o
    an = [anel(.12, 0), anel(.03, .03), anel(0, .2), anel(.03, .235), anel(.07, .235), anel(.1, .2), anel(.14, .07), anel(.2, .055)]; n = len(an[0]); v = [p for a in an for p in a]; f = [((j*n+i), (j*n+(i+1) % n), ((j+1)*n+(i+1) % n), ((j+1)*n+i)) for j in range(len(an)-1) for i in range(n)]+[tuple(range(n-1, -1, -1)), tuple((len(an)-1)*n+i for i in range(n))]
    mesh(v, f, m); luz(.6, 2.4); s = bpy.context.scene; s.render.resolution_x = 1400; s.render.resolution_y = 520; camo(5.6, 0, .1); render('cena-bandeja')
def sino():
    lat = M('latao', Metallic=1., Base_Color='#e0a63c', Roughness=.14); lat.bump(lat.noise(3., 2), .05, .02); pre = mat('#2b1a12', .3, coat=.6)
    solido(curva([(.62, 0), (.64, .05), (.6, .11), (.5, .13)], 8), pre); solido(curva([(.6, .16), (.61, .19), (.57, .36), (.42, .54), (.2, .63), (.06, .65)], 12), lat.m); cyl((0, 0, .63), .035, .12, lat.m); ball((0, 0, .78), .085, lat.m); foto('sino', .36, .6)
def lamp():
    e = M('esmalte', Base_Color='#cf4526', Roughness=.16, Coat_Weight=1.); den = mat('#fff3da', .5, emit=2.2); p = curva([(.98, 0), (.95, .1), (.72, .42), (.36, .6), (.16, .68), (.13, .92)], 12); liso(lathe(p+[(q-.03 if q > .05 else q, z-.015) for q, z in reversed(p)], e.m, 128, smooth=False)); solido([(.93, .05), (.9, .1), (.7, .38), (.3, .55)], den); ball((0, 0, .1), .2, mat('#fff0cc', .5, emit=9.)); torus((0, 0, .0), .97, .022, mat('#f3e3c6', .3)); cyl((0, 0, .9), .02, 4, mat('#1d120d', .6), bevel=0)
    luz(.6, 2.); s = bpy.context.scene; s.render.resolution_x = 700; s.render.resolution_y = 900; camera((0, -9, -.9), (0, 0, 1.15), 90, ortho=2.8*900/700*1.0); render('cena-lamp')
C = dict(balcao=balcao, esteira=esteira, bandeja=bandeja, sino=sino, lamp=lamp)
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]
    for n in (C if a[0] == 'all' else a[0].split(',')):
        reset(int(a[1]), 900, 900)
        try: C[n]()
        except Exception as e: import traceback; traceback.print_exc(); print('Error', n, e, flush=True)
