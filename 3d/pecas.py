# peças do cardápio com acabamento realista: ./run.sh pecas.py <nomes|all> <amostras> [lado]
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forma
from forma import *
import numpy as np

# ---------- materiais por nós ----------
class M:
    def __init__(s, nome, **p):
        s.m = bpy.data.materials.new(nome); s.m.use_nodes = True; s.nt = s.m.node_tree; s.b = s.nt.nodes['Principled BSDF']; s.out = s.nt.nodes['Material Output']
        s.tc = s.nt.nodes.new('ShaderNodeTexCoord'); s.co = s.tc.outputs['Object']; s.p(**p)
    def n(s, t, **k):
        x = s.nt.nodes.new('ShaderNode'+t)
        for a, v in k.items(): setattr(x, a, v)
        return x
    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.nt.links.new(v, sock)
        elif isinstance(v, str): sock.default_value = (*lin(v), 1)
        else: sock.default_value = v
    def p(s, **k):
        for a, v in k.items(): s.set(s.b.inputs[a.replace('_', ' ')], v)
        return s
    def noise(s, sc, det=4, ro=.55, dist=0., vec=None):
        x = s.n('TexNoise'); s.set(x.inputs['Vector'], vec or s.co)
        for a, v in (('Scale', sc), ('Detail', det), ('Roughness', ro), ('Distortion', dist)): x.inputs[a].default_value = v
        return x.outputs[0]
    def warp(s, sc, k):
        x = s.n('TexNoise'); s.set(x.inputs['Vector'], s.co); x.inputs['Scale'].default_value = sc; x.inputs['Detail'].default_value = 4
        a = s.n('VectorMath', operation='MULTIPLY_ADD'); s.set(a.inputs[0], x.outputs[1]); a.inputs[1].default_value = (k,)*3; s.set(a.inputs[2], s.co); return a.outputs[0]
    def voro(s, sc, feat='F1', vec=None, rnd=1.):
        x = s.n('TexVoronoi', feature=feat); s.set(x.inputs['Vector'], vec or s.co); x.inputs['Scale'].default_value = sc; x.inputs['Randomness'].default_value = rnd; return x.outputs[0]
    def ramp(s, f, *st, smooth=False):
        r = s.n('ValToRGB'); e = r.color_ramp.elements; s.set(r.inputs[0], f)
        if smooth: r.color_ramp.interpolation = 'EASE'
        while len(e) < len(st): e.new(.5)
        for q, (pos, c) in zip(e, st): q.position = pos; q.color = (*(lin(c) if isinstance(c, str) else (c,)*3), 1)
        return r.outputs[0]
    def ma(s, op, a, b=0.):
        x = s.n('Math', operation=op); s.set(x.inputs[0], a); s.set(x.inputs[1], b); return x.outputs[0]
    def mix(s, f, a, b, modo='MIX'):
        x = s.n('Mix', data_type='RGBA', blend_type=modo); s.set(x.inputs[0], f); s.set(x.inputs[6], a); s.set(x.inputs[7], b); return x.outputs[2]
    def z(s): x = s.n('SeparateXYZ'); s.set(x.inputs[0], s.co); return x.outputs[2]
    def bump(s, h, k=.3, d=.02):
        x = s.n('Bump'); x.inputs['Strength'].default_value = k; x.inputs['Distance'].default_value = d; s.set(x.inputs['Height'], h); s.set(s.b.inputs['Normal'], x.outputs[0]); return s
    def disp(s, h, k=.05, mid=.5):
        x = s.n('Displacement'); x.inputs['Midlevel'].default_value = mid; x.inputs['Scale'].default_value = k; s.set(x.inputs['Height'], h); s.nt.links.new(x.outputs[0], s.out.inputs['Displacement']); s.m.displacement_method = 'BOTH'; return s
    def img(s, arr, r, nome):
        h, w = arr.shape[:2]; im = bpy.data.images.new(nome, w, h, float_buffer=True); px = np.ones((h, w, 4), np.float32); px[..., :3] = arr; im.pixels.foreach_set(px.ravel()); im.pack()
        mp = s.n('Mapping'); s.set(mp.inputs[0], s.co); mp.inputs['Scale'].default_value = (.5/r, .5/r, 1); mp.inputs['Location'].default_value = (.5, .5, 0)
        t = s.n('TexImage'); t.image = im; t.extension = 'EXTEND'; s.set(t.inputs[0], mp.outputs[0]); return t.outputs[0]
    def luzpassa(s):
        """a luz direta atravessa o vidro, sem sombra preta"""
        lp = s.n('LightPath'); tr = s.n('BsdfTransparent'); mx = s.n('MixShader'); s.set(mx.inputs[0], lp.outputs['Is Shadow Ray']); s.nt.links.new(s.b.outputs[0], mx.inputs[1]); s.nt.links.new(tr.outputs[0], mx.inputs[2]); s.nt.links.new(mx.outputs[0], s.out.inputs[0]); return s

def ceramica(cor, borda='#7a4a2c', zb=None, pinta=.5):
    """esmalte com pintinhas, tom que varia e a borda queimada do forno"""
    m = M('ceramica', Roughness=.24, Coat_Weight=.6, Coat_Roughness=.06); base = m.mix(m.ramp(m.noise(2.2, 5), (.35, 0.), (.7, 1.)), cor, mixs(cor, .86))
    pt = m.ramp(m.voro(34.), (.05, 1.), (.11, 0.)); pt = m.ma('MULTIPLY', pt, m.ma('MULTIPLY', m.ramp(m.noise(9., 2), (.5, 0.), (.6, 1.)), pinta)); c = m.mix(pt, base, '#4a2c1a')
    if zb: c = m.mix(m.ramp(m.ma('ADD', m.ma('MULTIPLY', m.ma('SUBTRACT', m.z(), zb), 1/.03), m.ma('MULTIPLY', m.noise(14., 3), .9)), (.1, 0.), (.95, 1.)), c, borda)
    m.p(Base_Color=c); m.bump(m.noise(5., 3), .12, .03); return m.m
def mixs(h, k): c = lin(h); q = [min(1, x*k) for x in c]; return '#'+''.join('%02x' % round(255*(12.92*v if v <= .0031308 else 1.055*v**(1/2.4)-.055)) for v in q)
def vidro(): return M('vidro', Base_Color='#ffffff', Roughness=0., Transmission_Weight=1., IOR=1.46).luzpassa().m
def liquido(cor, dens, ior=1.33):
    m = M('liq', Base_Color='#ffffff', Roughness=0., Transmission_Weight=1., IOR=ior).luzpassa(); v = m.n('VolumeAbsorption'); m.set(v.inputs[0], cor); m.set(v.inputs[1], dens); m.nt.links.new(v.outputs[0], m.out.inputs['Volume']); return m
def cafe():
    m = M('cafe', Roughness=.12); w = m.n('LayerWeight'); w.inputs[0].default_value = .35; m.p(Base_Color=m.ramp(w.outputs[1], (.25, '#120502'), (.62, '#3a1406'), (.95, '#a04c14'))); return m.m
def chocolate(r=.22):
    m = M('choco', Base_Color='#2a1108', Roughness=r, Coat_Weight=.5, Coat_Roughness=.1, Subsurface_Weight=.08, Subsurface_Radius=(.05, .02, .01)); m.bump(m.noise(4., 3), .15, .04); return m.m

# ---------- formas ----------
def curva(P, n=10):
    """passa macio pelos pontos (Catmull-Rom)"""
    P = [Vector((*p, 0)) for p in P]; Q = [P[0]*2-P[1]]+P+[P[-1]*2-P[-2]]; o = []
    for i in range(1, len(Q)-2):
        a, b, c, d = Q[i-1:i+3]
        for j in range(n): t = j/n; o.append((.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)))
    return [(max(v.x, 0), v.y) for v in o+[P[-1]]]
def casca(p, e, m, fundo=None, seg=160):
    """parede com espessura e, borda redonda"""
    fundo = e*1.5 if fundo is None else fundo; r, zt = p[-1]; z0 = p[0][1]; arco = [(r-e/2+math.cos(PI*i/10)*e/2, zt+math.sin(PI*i/10)*e/2) for i in range(1, 10)]
    dn = [(max(q-e, 0), max(z, z0+fundo)) for q, z in reversed(p)]; o = lathe([(0, z0)]+p+arco+dn+[(0, z0+fundo)], m, seg, smooth=False); liso(o); return o
def liso(o): o.data.polygons.foreach_set('use_smooth', [True]*len(o.data.polygons)); return o
def solido(p, m, seg=128): return liso(lathe([(0, p[0][1])]+p+[(0, p[-1][1])], m, seg, smooth=False))
def raio(p, z):
    for (a, za), (b, zb) in zip(p, p[1:]):
        if za <= z <= zb: return lerp(a, b, (z-za)/max(zb-za, 1e-6))
    return p[-1][0]
def recheio(p, e, z0, z1, m, menisco=True):
    pts = [(max(raio(p, lerp(z0, z1, i/24))-e+.004, 0), lerp(z0, z1, i/24)) for i in range(25)]; r = pts[-1][0]
    if menisco: pts[-1] = (r, z1+.018); pts += [(r-.012, z1+.008), (r-.03, z1+.001), (r-.06, z1)]
    return liso(lathe([(0, z0)]+pts+[(r*k, z1) for k in (.75, .5, .25)]+[(0, z1)], m, 128, smooth=False))
def prato(r, m, fundo=.62):
    p = curva([(r*.45, 0), (r*fundo, .012), (r*(fundo+.1), .05), (r*.93, .125), (r, .15)], 8); d = curva([(r*.985, .172), (r*.9, .155), (r*(fundo+.07), .085), (r*fundo*.93, .062), (r*.3, .058)], 8)
    return liso(lathe([(0, 0)]+p+[(r*1.004, .163)]+d+[(0, .058)], m, 180, smooth=False))
def alca(r, z0, z1, m, t, sai=.62):
    h = z1-z0; pts = curva3([(r*.93, 0, z1-h*.05), (r+h*sai*.55, 0, z1+h*.03), (r+h*sai, 0, z1-h*.28), (r+h*sai*.72, 0, z0+h*.32), (r*.82, 0, z0)], 12); n = len(pts)
    o = tube(pts, [t*(1+.7*abs(2*i/(n-1)-1)**5) for i in range(n)], m, seg=24); o.scale = (1, 1.35, 1); return o
def curva3(P, n):
    P = [Vector(p) for p in P]; Q = [P[0]*2-P[1]]+P+[P[-1]*2-P[-2]]; o = []
    for i in range(1, len(Q)-2):
        a, b, c, d = Q[i-1:i+3]; o += [.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3) for t in [j/n for j in range(n)]]
    return o+[P[-1]]
def esfera(r, m, sub=6): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r); o = bpy.context.object; liso(o); o.data.materials.append(m); return o
def junta(obs, vox, suave=8, m=None):
    """funde peças em uma só, como massa ou calda"""
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.convert(target='MESH'); bpy.ops.object.join(); o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = vox; r.use_smooth_shade = True; s = o.modifiers.new('s', 'SMOOTH'); s.factor = .5; s.iterations = suave
    if m: o.data.materials.clear(); o.data.materials.append(m)
    return o
def espalha(dado, pos):
    for loc, rot, sc in pos: o = bpy.data.objects.new('i', dado); link(o); put(o, loc, rot, sc)
def ruido2(n, sc, seed):
    """ruído suave em grade n x n"""
    g = np.random.default_rng(seed); out = np.zeros((n, n))
    for o in range(4):
        k = int(sc*2**o)+2; a = g.random((k, k)); x = np.linspace(0, k-1.001, n); i = x.astype(int); f = x-i; f = f*f*(3-2*f)
        A = a[np.ix_(i, i)]*(1-f)+a[np.ix_(i, i+1)]*f; B = a[np.ix_(i+1, i)]*(1-f)+a[np.ix_(i+1, i+1)]*f; out += (A*(1-f[:, None])+B*f[:, None]-.5)/2**o
    return out
def cor3(t, *st):
    P = [s[0] for s in st]; C = np.array([lin(s[1]) for s in st]); return np.stack([np.interp(t, P, C[:, i]) for i in range(3)], -1)
def sst(a, b, x): x = np.clip((x-a)/(b-a), 0, 1); return x*x*(3-2*x)

# ---------- estúdio ----------
def foto(n, alvo=.5, dist=1.):
    s = bpy.context.scene; o = box((0, 0, -.012), (14, 14, .02), mat('#cfc4b2'), 0); o.visible_camera = o.visible_transmission = False  # a sombra é feita em web.py
    nt = s.world.node_tree; env = nt.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles', 'studiolights', 'world', 'interior.exr')); bg = nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground'); nt.links.new(env.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .6
    sai = nt.nodes.get('World Output') or nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], sai.inputs[0])
    area((-2.4, -1.2, 5.2), (0, 0, alvo), 2.8, 330, '#fff0dc'); area((3.8, -2.6, 2.6), (0, 0, alvo), 2.6, 60, '#eaf0ff'); r = area((2.2, 3.2, 2.6), (0, 0, alvo), 1.6, 110, '#ffe2bd'); r.data.use_shadow = False
    s.cycles.film_transparent_glass = True; s.cycles.film_transparent_roughness = .1; s.cycles.max_bounces = 20; s.cycles.transmission_bounces = 18; s.cycles.transparent_max_bounces = 24; s.cycles.blur_glossy = .5
    s.view_settings.view_transform = 'Khronos PBR Neutral'; s.view_settings.exposure = -.25
    c = camera((0, -8.4*dist, 4.1*dist+alvo), (0, 0, alvo), 85); c.data.dof.use_dof = False; render(n)

def borbulhas(r, z, n, m, seed, larg=.05):
    random.seed(seed); b = ball((0, 0, -50), 1, m, seg=14).data
    espalha(b, [((math.cos(a)*q, math.sin(a)*q, z), (0, 0, 0), (t, t, t*.55)) for a, q, t in [(random.gauss(random.choice((.6, 2.4, 4.2)), .5), r-abs(random.gauss(0, larg)), random.uniform(.004, .013)) for _ in range(n)]])

def espresso():
    m = ceramica('#c9492b', '#5c2414', .56); prato(.8, ceramica('#c9492b', pinta=.5))
    p = curva([(.2, .075), (.25, .085), (.35, .19), (.42, .36), (.445, .57)], 10); casca(p, .05, m, .07); alca(.43, .2, .49, m, .036)
    n = 900; y, x = np.mgrid[-1:1:n*1j, -1:1:n*1j]; r = np.hypot(x, y); w1, w2 = ruido2(n, 5, 1), ruido2(n, 14, 2); a = np.arctan2(y, x)
    t = .55+w1*.55+.16*np.sin(a*2+r*7+w1*9)+w2*.22-.42*sst(.78, 1., r)+.12*sst(.5, 0, r); C = M('crema', Roughness=.3, Coat_Weight=.35, Coat_Roughness=.12, Subsurface_Weight=.15, Subsurface_Radius=(.04, .02, .01))
    C.p(Base_Color=C.img(cor3(np.clip(t, 0, 1), (0, '#3f1a09'), (.35, '#7a3d16'), (.62, '#ae6a2c'), (1, '#d9a561')), .4, 'crema')); C.bump(C.voro(90.), .1, .004); recheio(p, .05, .3, .49, C.m)
    borbulhas(.375, .492, 70, M('bolha', Base_Color='#c98f4c', Roughness=.08, Coat_Weight=1.).m, 5); foto('espresso', .3, .56)

def cappuccino():
    cor = '#8fa25a'; m = ceramica(cor, '#5a4020', .66); prato(1.0, ceramica(cor))
    p = curva([(.27, .075), (.34, .085), (.52, .2), (.62, .4), (.65, .67)], 10); casca(p, .055, m, .07); alca(.63, .24, .58, m, .044)
    n = 1200; y, x = np.mgrid[-1:1:n*1j, -1:1:n*1j]; w = ruido2(n, 5, 7)*.05; X = x*1.12+w; Y = y*1.12+ruido2(n, 5, 8)*.05; r = np.hypot(x, y)
    # rosetta: folhas em V, puxadas pelo meio, com um coração no alto
    env = np.clip(.62*np.sin(np.clip((Y+.86)/1.42, 0, 1)*PI)**.62, .001, None); f = Y-.62*np.abs(X)**.8+.16*np.exp(-(X/.05)**2)
    folha = sst(.1, -.1, np.abs(X)-env)*sst(-.55, .0, np.sin(f*25))*sst(.34, .26, Y); hx, hy = X/.36, (Y-.45)/.33; cora = sst(.1, -.06, (hx*hx+hy*hy-1)**3*.7-hx*hx*hy**3*1.6+.0); haste = sst(.03, .012, np.abs(X))*sst(-.95, -.85, Y)*sst(.4, .3, Y)
    leite = np.clip(folha+cora+haste, 0, 1)*sst(.93, .84, r); base = cor3(np.clip(.5+ruido2(n, 7, 9)*.7-.45*sst(.8, 1, r), 0, 1), (0, '#5a2a10'), (.5, '#9c5a26'), (1, '#bf8042'))
    C = M('leite', Roughness=.34, Coat_Weight=.25, Coat_Roughness=.15, Subsurface_Weight=.25, Subsurface_Radius=(.05, .03, .02)); C.p(Base_Color=C.img(base*(1-leite[..., None])+np.array(lin('#f6e8d0'))*leite[..., None], .595, 'latte')); C.bump(C.voro(110.), .08, .004)
    recheio(p, .055, .4, .6, C.m); borbulhas(.585, .602, 50, M('bolha', Base_Color='#b87a40', Roughness=.08, Coat_Weight=1.).m, 3); foto('cappuccino', .34, .72)

def caneca():
    p = curva([(.4, 0), (.455, .02), (.475, .12), (.485, .6), (.49, 1.0)], 10); casca(p, .042, vidro(), .09); return p
def coado():
    p = caneca(); alca(.48, .2, .85, vidro(), .045, .55); recheio(p, .042, .092, .8, cafe())
    borbulhas(.438, .803, 46, M('bolha', Base_Color='#8a4a1c', Roughness=.05, Transmission_Weight=.6, Coat_Weight=1.).m, 8, .03); foto('coado', .47, .66)

def gelo(pos, s=.27):
    m = M('gelo', Base_Color='#ffffff', Transmission_Weight=1., IOR=1.31).luzpassa(); m.p(Roughness=m.ramp(m.noise(3., 3), (.45, .0), (.75, .22))); m.bump(m.noise(6., 3), .35, .05)
    for i, (x, y, z, a, b, c) in enumerate(pos): o = box((x, y, z), (s, s, s*.92), m.m, .05, rot=(a, b, c)); fin(o, sub=1)
def gotas(p, z0, z1, n, seed=1):
    random.seed(seed); b = ball((0, 0, -50), 1, M('gota', Base_Color='#ffffff', Roughness=0., Transmission_Weight=1., IOR=1.33).luzpassa().m, seg=16).data; q = []
    for _ in range(n):
        a = random.uniform(PI*.95, TAU*1.03); z = random.uniform(z0, z1); r = raio(p, z); t = min(.028, abs(random.gauss(0, .009))+.004); q.append(((math.cos(a)*r, math.sin(a)*r, z), (0, 0, math.degrees(a)), (t*.45, t, t*random.uniform(1, 1.4))))
    espalha(b, q)
def alto(): p = curva([(.33, 0), (.375, .02), (.39, .12), (.43, .8), (.465, 1.5)], 10); casca(p, .032, vidro(), .1); return p
def gelado():
    p = alto(); L = M('camadas', Roughness=.12, Subsurface_Weight=.35, Subsurface_Radius=(.06, .035, .02), Coat_Weight=.3)
    v = L.warp(2.6, .55); sp = L.n('SeparateXYZ'); L.set(sp.inputs[0], v); h = L.ma('ADD', L.ma('MULTIPLY', sp.outputs[2], .78), L.ma('MULTIPLY', L.ma('SUBTRACT', L.noise(7., 5, .6, 1.2), .5), .22))
    L.p(Base_Color=L.ramp(h, (.12, '#f7ead6'), (.55, '#ecd3ae'), (.78, '#c08a55'), (.93, '#7d441f'), (1., '#4c220e'))); recheio(p, .032, .1, 1.24, L.m)
    gelo([(-.17, -.17, 1.27, 12, 20, 15), (.16, -.12, 1.25, -14, 8, 50), (.02, .19, 1.29, 25, -12, 30), (-.2, .16, 1.2, 5, 30, 70), (.05, -.05, 1.41, 28, 24, 10)]); gotas(p, .15, 1.2, 230, 4)
    c = M('canudo', Roughness=.55); w = c.n('TexWave'); c.set(w.inputs['Vector'], c.co); w.inputs['Scale'].default_value = 2.4; w.bands_direction = 'DIAGONAL'; c.p(Base_Color=c.ramp(w.outputs[0], (.49, '#fbf1df'), (.51, '#cf4526'))); tube([(.1, .12, .9), (.33, .2, 2.02)], .042, c.m, seg=24); foto('gelado', .86, .98)
def tonica():
    p = alto(); m = liquido('#ffffff', 1.); sp = m.n('SeparateXYZ'); m.set(sp.inputs[0], m.warp(3.2, .5)); h = m.ma('ADD', m.ma('MULTIPLY', sp.outputs[2], .7), m.ma('MULTIPLY', m.ma('SUBTRACT', m.noise(6., 5, .6, 1.5), .5), .2)); [m.nt.links.remove(q) for q in list(m.out.inputs['Volume'].links)]
    m.p(Transmission_Weight=m.ramp(h, (.46, 1.), (.72, 0.), smooth=True), Base_Color=m.ramp(h, (.4, '#ffffff'), (.52, '#e2a35c'), (.64, '#8a4218'), (.8, '#2c0e05'))); recheio(p, .032, .1, 1.24, m.m)
    gelo([(-.14, -.12, .3, 14, 30, 20), (.15, .02, .52, 40, 10, 50), (-.1, .06, .78, 20, 50, 5), (.13, -.13, 1.0, 10, 24, 66), (-.17, -.13, 1.24, 16, 12, 30), (.14, .14, 1.27, 30, 5, 10), (.12, -.16, 1.3, 8, 22, 40)], .26); gotas(p, .15, 1.2, 200, 9)
    random.seed(2); b = ball((0, 0, -50), 1, M('gas', Base_Color='#ffffff', Roughness=0., Transmission_Weight=1., IOR=.75).luzpassa().m, seg=10).data; espalha(b, [((math.cos(a)*q, math.sin(a)*q, z), (0, 0, 0), t) for a, q, z, t in [(random.uniform(PI, TAU), random.uniform(.25, .345), random.uniform(.15, .85), random.uniform(.005, .012)) for _ in range(110)]])
    n = 700; y, x = np.mgrid[-1:1:n*1j, -1:1:n*1j]; r = np.hypot(x, y); a = np.arctan2(y, x); g = np.abs((a/TAU*9) % 1-.5)*2; memb = np.clip(sst(.84, .98, g*(.55+.45*r)+.06)+sst(.16, .08, r), 0, 1); fio = ruido2(n, 8, 5)*.6+.22*np.sin(a*70+r*9); pol = cor3(np.clip(.55+fio, 0, 1), (0, '#8fae2e'), (1, '#d5e27a')); br = np.array(lin('#eef0cf'))
    k = memb[..., None]; C = pol*(1-k)+br*k; k = sst(.8, .84, r)[..., None]; C = C*(1-k)+br*k; k = sst(.89, .93, r)[..., None]; C = C*(1-k)+np.array(lin('#4f7a1c'))*k
    l = M('limao', Roughness=.25, Coat_Weight=.6, Subsurface_Weight=.4, Subsurface_Radius=(.05, .06, .02)); l.p(Base_Color=l.img(C, .3, 'limao')); l.bump(l.noise(30., 3), .25, .01); put(cyl((0, 0, 0), .3, .05, l.m, bevel=.012, seg=96), (.42, -.2, 1.52), (72, 0, 28)); foto('tonica', .84, .98)

def paoqueijo():
    prato(1.16, ceramica('#c9492b', '#5c2414', .15)); random.seed(5)
    def massa(sd):
        m = M('pao', Roughness=.62, Subsurface_Weight=.25, Subsurface_Radius=(.08, .05, .02)); o = m.n('VectorMath', operation='ADD'); m.set(o.inputs[0], m.co); o.inputs[1].default_value = (sd*7.3, sd*3.1, sd*1.7); m.co0 = m.co; m.co = o.outputs[0]
        rac = m.ramp(m.voro(4.2, 'DISTANCE_TO_EDGE', m.warp(5., .35)), (0., 0.), (.09, 1.), smooth=True); on = m.ramp(m.noise(2.2, 2), (.46, 1.), (.6, 0.)); rac = m.ma('MAXIMUM', rac, on); poro = m.ramp(m.voro(15.), (.08, 0.), (.3, 1.), smooth=True)
        h = m.ma('ADD', m.ma('ADD', m.ma('MULTIPLY', m.noise(2.6, 4), .9), m.ma('MULTIPLY', rac, .16)), m.ma('ADD', m.ma('MULTIPLY', poro, .1), m.ma('MULTIPLY', m.noise(22., 4), .16))); m.disp(h, .1, .75)
        s = m.n('SeparateXYZ'); m.set(s.inputs[0], m.co0); t = m.ma('ADD', m.ma('MULTIPLY', s.outputs[2], .75), m.ma('MULTIPLY', m.noise(4.5, 6, .65), .95)); c = m.ramp(t, (.3, '#f2cd7c'), (.5, '#e6a63e'), (.68, '#c97a22'), (.88, '#8c4511')); c = m.mix(m.ramp(m.noise(13., 3), (.62, 0.), (.72, .7)), c, '#8c4713'); m.p(Base_Color=m.mix(m.ma('ADD', m.ma('MULTIPLY', rac, .5), .5), '#f6d78e', c)); return m.m
    for i, (x, y, z, r) in enumerate(((-.44, -.16, .36, .37), (.37, -.27, .35, .355), (.12, .43, .37, .38), (-.03, -.02, .83, .345))): put(esfera(r, massa(i+1), 7), (x, y, z), (random.uniform(-12, 12), random.uniform(-12, 12), random.uniform(0, 360)), (1, 1, .84))
    foto('paoqueijo', .46, .86)

def farelo(m, n, r0, r1, z, seed):
    random.seed(seed); b = esfera(1, m, 2); d = b.data; b.location = (0, 0, -50)
    espalha(d, [((math.cos(a)*q, math.sin(a)*q, z), [random.uniform(0, 360)]*3, [random.uniform(.008, .026) for _ in range(3)]) for a, q in [(random.uniform(PI, TAU), random.uniform(r0, r1)) for _ in range(n)]])
def bolo():
    prato(1.22, ceramica('#f3e3c6', '#8a5a34', .16)); H = 1.0; z0 = .06
    P = [(-.82, -.42), (.62, -.6), (.8, -.2), (.82, .22), (.7, .62)]  # ponta à esquerda, corte virado para a câmera
    def fatia(P, z, h, m, vox, bv): n = len(P); v = [(x, y, z) for x, y in P]+[(x, y, z+h) for x, y in P]; f = [tuple(range(n-1, -1, -1)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]; return mesh(v, f, m, False, bevel=bv)
    m = M('miolo', Roughness=.8, Subsurface_Weight=.2, Subsurface_Radius=(.07, .035, .012)); v = m.warp(9., .12); poro = m.ramp(m.voro(13., vec=v), (.12, 0.), (.42, 1.), smooth=True); mini = m.ramp(m.voro(34., vec=v), (.12, 0.), (.45, 1.), smooth=True); fun = m.ramp(m.noise(5., 2), (.4, 0.), (.62, 1.)); poro = m.ma('MAXIMUM', poro, fun)
    h = m.ma('ADD', m.ma('ADD', m.ma('MULTIPLY', poro, .55), m.ma('MULTIPLY', mini, .32)), m.ma('ADD', m.ma('MULTIPLY', m.noise(40., 4), .2), m.ma('MULTIPLY', m.noise(3., 3), .35))); m.disp(h, .05, 1.)
    c = m.mix(m.ramp(m.noise(18., 5), (.3, 0.), (.7, 1.)), '#d9791c', '#f3a93f'); c = m.mix(poro, '#b9590f', c); c = m.mix(m.ramp(m.ma('ADD', m.z(), m.ma('MULTIPLY', m.noise(12., 3), .06)), (.1, 1.), (.17, 0.)), c, '#8a4413'); m.p(Base_Color=c)
    junta([fatia(P, z0, H, m.m, .012, .03)], .011, 3); ch = chocolate(.16); T = z0+H; Q = [(x*1.045, y*1.06-.01) for x, y in P]; obs = [fatia(Q, T-.03, .13, ch, .012, .05)]; random.seed(14)
    # calda que escorre em larguras e alturas diferentes
    a, b = Vector((*Q[0], 0)), Vector((*Q[1], 0)); d = (b-a).normalized(); nrm = Vector((d.y, -d.x, 0))
    for t, L, w in ((.06, .2, .055), (.17, .46, .075), (.27, .13, .06), (.4, .3, .085), (.5, .62, .07), (.6, .2, .075), (.74, .4, .09), (.86, .16, .06), (.95, .5, .065)):
        q = a.lerp(b, t)-nrm*.02; pts = [q+Vector((0, 0, T+.05)), q+nrm*.012+Vector((0, 0, T-.02)), q+nrm*.016+Vector((0, 0, T-L*.55)), q+nrm*.016+Vector((0, 0, T-L))]
        obs.append(tube(curva3(pts, 6), [w*k for k in np.interp(np.linspace(0, 1, 19), [0, .3, .75, 1], [1.9, 1.25, .95, 1.05])], ch, seg=16)); obs.append(ball(tuple(pts[-1]), w*1.12, ch, (1, .85, 1.3), seg=20))
    for y, L in ((-.42, .3), (-.2, .16)): obs.append(tube([(.77, y, T+.03), (.795, y, T-L)], .06, ch, seg=16)); obs.append(ball((.795, y, T-L), .063, ch, seg=20))
    junta(obs, .012, 14, ch); farelo(m.m, 26, .8, 1.02, .1, 3); foto('bolo', .5, .9)

def cookie():
    prato(1.12, ceramica('#f1e2c8', '#8a5a34', .16)); ch = chocolate(.5); random.seed(11)
    def massa(sd):
        m = M('cookie', Roughness=.7, Subsurface_Weight=.12, Subsurface_Radius=(.06, .03, .01)); m.co0 = m.co; o = m.n('VectorMath', operation='ADD'); m.set(o.inputs[0], m.co); o.inputs[1].default_value = (sd*5.1, sd*2.3, 0); m.co = o.outputs[0]
        rac = m.ramp(m.voro(3.6, 'DISTANCE_TO_EDGE', m.warp(4.5, .4)), (.0, 0.), (.11, 1.), smooth=True); on = m.ramp(m.noise(2.4, 2), (.58, 1.), (.68, 0.)); rac = m.ma('MAXIMUM', rac, on)
        h = m.ma('ADD', m.ma('ADD', m.ma('MULTIPLY', m.noise(4., 4), .7), m.ma('MULTIPLY', rac, .85)), m.ma('ADD', m.ma('MULTIPLY', m.noise(17., 5, .65), .5), m.ma('MULTIPLY', m.voro(38.), .12))); m.disp(h, .075, .85)
        l = m.n('VectorMath', operation='LENGTH'); m.set(l.inputs[0], m.co0); t = m.ma('ADD', m.ma('MULTIPLY', l.outputs[1], .85), m.ma('MULTIPLY', m.ma('SUBTRACT', m.noise(7., 5), .5), .55)); c = m.ramp(t, (.14, '#dba455'), (.4, '#c58239'), (.52, '#96521c'), (.64, '#64300f')); m.p(Base_Color=m.mix(rac, '#eac383', c)); return m.m
    def um(loc, rot, sd, R=.62):
        g = curva([(0, .0), (R*.7, .0), (R*.97, .035), (R, .09), (R*.93, .155), (R*.7, .19), (R*.35, .185), (0, .18)], 22); o = liso(lathe(g, massa(sd), 420, ripple=lambda a, z: 1+.018*math.sin(a*3+sd)+.012*math.sin(a*7+sd*2), smooth=False)); put(o, loc, rot); e = bpy.data.objects.new('e', None); link(e); put(e, loc, rot); pos = []
        for i in range(300):
            a = random.uniform(0, TAU); q = R*.84*math.sqrt(random.random()); x, y = math.cos(a)*q, math.sin(a)*q
            if all((x-u)**2+(y-w)**2 > .034 for u, w in pos): pos.append((x, y))
            if len(pos) == 14: break
        for x, y in pos:
            s = random.uniform(.11, .2); b = box((x, y, .212), (s, s*random.uniform(.65, 1),   .1), ch, .035, rot=(random.uniform(-14, 14), random.uniform(-14, 14), random.uniform(0, 180))); fin(b, sub=1); b.parent = e
        sal = M('sal', Base_Color='#ffffff', Roughness=.15, Transmission_Weight=.5).m
        for i in range(16): a = random.uniform(0, TAU); q = R*.8*math.sqrt(random.random()); s = random.uniform(.014, .028); b = box((math.cos(a)*q, math.sin(a)*q, .25), (s, s, s*.6), sal, .002, rot=[random.uniform(0, 90) for _ in range(3)]); b.parent = e
    um((.3, .2, .075), (0, 0, 20), 1); um((-.3, -.1, .19), (4, 9, 130), 2); farelo(massa(3), 18, .75, .95, .1, 6); foto('cookie', .24, .8)

TAREFAS = dict(espresso=espresso, coado=coado, cappuccino=cappuccino, gelado=gelado, tonica=tonica, paoqueijo=paoqueijo, bolo=bolo, cookie=cookie)
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; L = int(a[2]) if len(a) > 2 else 900
    for n in (TAREFAS if a[0] == 'all' else a[0].split(',')):
        reset(int(a[1]), L, L)
        try: TAREFAS[n]()
        except Exception as e: import traceback; traceback.print_exc(); print('Error', n, e, flush=True)
