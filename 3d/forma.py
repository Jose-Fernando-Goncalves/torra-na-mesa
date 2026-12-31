import bpy, math, random, os, sys
from mathutils import Vector, Matrix, Quaternion, noise
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'png'); os.makedirs(OUT, exist_ok=True)
PI = math.pi; TAU = 2*PI
def cl(x, a=0., b=1.): return min(b, max(a, x))
def ss(a, b, x): x = cl((x-a)/(b-a)); return x*x*(3-2*x)
def lerp(a, b, k): return a+(b-a)*k
def lin(h):
    if not isinstance(h, str): return tuple(h[:3])
    h = h.lstrip('#'); v = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in v)
def mixc(a, b, k): a, b, k = lin(a), lin(b), cl(k); return tuple(lerp(x, y, k) for x, y in zip(a, b))

_mats = {}
def reset(samples=96, w=640, h=832, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True); _mats.clear()
    s = bpy.context.scene; s.render.engine = 'CYCLES'
    pr = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA'):
        try: pr.compute_device_type = t; break
        except Exception: pass
    pr.get_devices()
    for d in pr.devices: d.use = d.type != 'CPU'
    s.cycles.device = 'GPU'; s.cycles.samples = samples; s.cycles.use_denoising = True
    s.cycles.max_bounces = 8; s.cycles.transparent_max_bounces = 16; s.cycles.sample_clamp_indirect = 6
    s.render.film_transparent = transparent; s.render.resolution_x = w; s.render.resolution_y = h; s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA'
    s.view_settings.view_transform = 'Khronos PBR Neutral'; s.view_settings.exposure = 0
    s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True
    return s
def world(col, k=1.):
    n = bpy.context.scene.world.node_tree.nodes; b = n.get('Background') or n.new('ShaderNodeBackground')
    b.inputs[0].default_value = (*lin(col), 1); b.inputs[1].default_value = k
def area(loc, tgt, size, power, col='#ffffff'):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = power; l.size = size; l.color = lin(col)
    o = bpy.data.objects.new('a', l); link(o); o.location = loc; o.rotation_euler = (Vector(tgt)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def sun(rot, power, col='#fff1d8', angle=.12):
    l = bpy.data.lights.new('s', 'SUN'); l.energy = power; l.color = lin(col); l.angle = angle
    o = bpy.data.objects.new('s', l); link(o); o.rotation_euler = [math.radians(a) for a in rot]; return o
def camera(loc, tgt, lens=70, ortho=None):
    c = bpy.data.cameras.new('c'); c.lens = lens
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    o = bpy.data.objects.new('c', c); link(o); o.location = loc; o.rotation_euler = (Vector(tgt)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.camera = o; return o
def link(o): bpy.context.scene.collection.objects.link(o); return o
def render(name):
    s = bpy.context.scene; s.render.filepath = os.path.join(OUT, name+'.png'); bpy.ops.render.render(write_still=True); print('OK', name, flush=True)

def mat(col='#ffffff', rough=.5, metal=0., coat=0., trans=0., emit=0., sss=0., bump=0., bscale=20., attr=False, sheen=0., ior=1.45, mix=0., mixcol=None, mscale=4.):
    key = (str(col), rough, metal, coat, trans, emit, sss, bump, bscale, attr, sheen, mix, str(mixcol), mscale)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new('m'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; I = b.inputs
    c = (*lin(col), 1); I['Base Color'].default_value = c; I['Roughness'].default_value = rough; I['Metallic'].default_value = metal
    I['Coat Weight'].default_value = coat; I['Coat Roughness'].default_value = .12; I['Transmission Weight'].default_value = trans; I['IOR'].default_value = ior
    if emit: I['Emission Color'].default_value = c; I['Emission Strength'].default_value = emit
    if sss: I['Subsurface Weight'].default_value = sss; I['Subsurface Radius'].default_value = (.12, .07, .04)
    if sheen: I['Sheen Weight'].default_value = sheen
    if attr:
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'Col'; nt.links.new(a.outputs['Color'], I['Base Color'])
        if attr == 'leaf':
            t = nt.nodes.new('ShaderNodeBsdfTranslucent'); nt.links.new(a.outputs['Color'], t.inputs[0]); x = nt.nodes.new('ShaderNodeMixShader'); x.inputs[0].default_value = .28
            nt.links.new(b.outputs[0], x.inputs[1]); nt.links.new(t.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], nt.nodes['Material Output'].inputs[0])
    if bump or mix:
        tc = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = bscale; n.inputs['Detail'].default_value = 5; nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
        if bump:
            bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .02; nt.links.new(n.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], I['Normal'])
        if mix:
            n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = mscale; n2.inputs['Detail'].default_value = 6; nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
            r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .5-mix*.25; r.color_ramp.elements[1].position = .5+mix*.25
            r.color_ramp.elements[0].color = c; r.color_ramp.elements[1].color = (*lin(mixcol), 1); nt.links.new(n2.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], I['Base Color'])
    _mats[key] = m; return m

def mesh(v, f, m, smooth=True, col=None, name='o', bevel=0, sub=0):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(x) for x in v], [], f); me.validate(); me.update()
    if col:
        a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', [q for c in col for q in (*c[:3], 1.)])
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    o = bpy.data.objects.new(name, me); link(o); me.materials.append(m); fin(o, bevel, sub); return o
def fin(o, bevel=0, sub=0, seg=3):
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.harden_normals = False
    if sub: s = o.modifiers.new('s', 'SUBSURF'); s.levels = s.render_levels = sub
    return o
def put(o, loc=(0, 0, 0), rot=(0, 0, 0), sc=(1, 1, 1)):
    o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]; o.scale = sc if hasattr(sc, '__len__') else (sc,)*3; return o
def box(loc, size, m, bevel=.02, rot=(0, 0, 0)):
    x, y, z = [a/2 for a in size]; v = [(i*x, j*y, k*z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return put(mesh(v, f, m, smooth=bool(bevel), bevel=min(bevel, min(size)*.45)), loc, rot)
def lathe(pts, m, seg=72, loc=(0, 0, 0), rot=(0, 0, 0), ripple=None, smooth=True, sc=1):
    v = []; f = []; n = len(pts)
    for i in range(seg):
        a = TAU*i/seg
        for j, (r, z) in enumerate(pts):
            q = r*(ripple(a, z) if ripple else 1); v.append((math.cos(a)*q, math.sin(a)*q, z))
    for i in range(seg):
        k = (i+1) % seg
        for j in range(n-1): f.append((i*n+j, k*n+j, k*n+j+1, i*n+j+1))
    o = mesh(v, f, m, smooth); put(o, loc, rot, sc)
    if smooth: e = o.modifiers.new('e', 'EDGE_SPLIT'); e.split_angle = math.radians(42)
    return o
def cyl(loc, r, h, m, r2=None, seg=48, bevel=.02, rot=(0, 0, 0)):
    r2 = r if r2 is None else r2; b = min(bevel, r*.4 or .001, h*.4)
    p = [(0, 0), (max(r-b, 0), 0), (r-b*.3, b*.3), (r, b), (r2, h-b), (max(r2-b*.3, 0), h-b*.3), (max(r2-b, 0), h), (0, h)]
    return lathe(p, m, seg, loc, rot)
def ball(loc, r, m, sc=(1, 1, 1), seg=40, rot=(0, 0, 0)):
    p = [(math.sin(PI*i/24)*r, -math.cos(PI*i/24)*r) for i in range(25)]; o = lathe(p, m, seg, loc, rot, smooth=False); o.data.polygons.foreach_set('use_smooth', [True]*len(o.data.polygons)); o.scale = sc; return o
def tube(pts, r, m, taper=1., res=8, col=None, seg=10):
    """tubo por pontos (raio pode ser lista)"""
    P = [Vector(p) for p in pts]; n = len(P); v = []; f = []; prev = None; C = []
    for i, p in enumerate(P):
        d = (P[min(i+1, n-1)]-P[max(i-1, 0)]).normalized(); 
        if prev is None: x = d.orthogonal().normalized()
        else: x = (prev-d*prev.dot(d)).normalized()
        prev = x; y = d.cross(x); q = r[i] if hasattr(r, '__len__') else r*lerp(1, taper, i/(n-1))
        for k in range(seg): a = TAU*k/seg; v.append(p+(x*math.cos(a)+y*math.sin(a))*q); C.append(lin(col) if col else (1, 1, 1))
    for i in range(n-1):
        for k in range(seg): f.append((i*seg+k, i*seg+(k+1) % seg, (i+1)*seg+(k+1) % seg, (i+1)*seg+k))
    f += [tuple(range(seg-1, -1, -1)), tuple((n-1)*seg+k for k in range(seg))]
    return mesh(v, f, m, True, C if col else None)
def bez(a, b, c, n=16): a, b, c = Vector(a), Vector(b), Vector(c); return [a*(1-t)**2+b*2*t*(1-t)+c*t*t for t in [i/n for i in range(n+1)]]
def torus(loc, R, r, m, rot=(0, 0, 0), arc=TAU, seg=64):
    p = [(math.cos(arc*i/seg)*R, math.sin(arc*i/seg)*R, 0) for i in range(seg+1)]; return put(tube(p, r, m, seg=16), loc, rot)
def prism(poly, d, m, loc=(0, 0, 0), rot=(0, 0, 0), bevel=.015, smooth=False):
    """polígono em XZ, com espessura em Y"""
    n = len(poly); v = [(x, -d/2, z) for x, z in poly]+[(x, d/2, z) for x, z in poly]; f = [tuple(range(n)), tuple(range(2*n-1, n-1, -1))]+[(i, i+n, (i+1) % n+n, (i+1) % n) for i in range(n)]
    o = mesh(v, f, m, smooth, bevel=bevel); return put(o, loc, rot)
def arch(w, h, n=14): return [(-w/2, 0), (w/2, 0)]+[(math.cos(PI*i/n)*w/2, h-w/2+math.sin(PI*i/n)*w/2) for i in range(n+1)]
