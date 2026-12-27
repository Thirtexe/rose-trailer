"""White showroom: velvet curtain, Roman column, engine. usage: python scene.py SHOT [START END]"""
import bpy, bmesh, math, os, sys, random, time
from mathutils import Vector
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots

SHOT = sys.argv[1]
START = int(sys.argv[2]) if len(sys.argv) > 2 else 0
END = int(sys.argv[3]) if len(sys.argv) > 3 else shots.frames(SHOT)
W = int(os.environ.get('W', 1920)); SPP = int(os.environ.get('SPP', 40))
MODEL = os.environ.get('MODEL', 'r-engine.glb')
random.seed(5)

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; C = S.collection

# ================= materials =================
def mat(name, color, rough=.5, metal=0.0, **inp):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    for k, v in inp.items():
        b.inputs[k.replace('_', ' ')].default_value = v
    return m

def noisy(m, scale, bump=0.0, veins=None, rough=None, distort=0.0):
    """Adds procedural detail: vein colour, roughness variation and micro bump."""
    n, L = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']
    geo = n.new('ShaderNodeNewGeometry')
    def tex(s, d=0.0, det=10):
        t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = s; t.inputs['Detail'].default_value = det
        t.inputs['Roughness'].default_value = .65; t.inputs['Distortion'].default_value = d
        L.new(geo.outputs['Position'], t.inputs['Vector']); return t.outputs['Fac']
    def ramp(src, stops):
        r = n.new('ShaderNodeValToRGB'); L.new(src, r.inputs['Fac']); e = r.color_ramp.elements
        e[0].position, e[0].color = stops[0]; e[1].position, e[1].color = stops[-1]
        for p, c in stops[1:-1]: e.new(p).color = c
        return r.outputs['Color']
    if veins:
        base = (*b.inputs['Base Color'].default_value[:3], 1); v = (*veins, 1)
        L.new(ramp(tex(scale, distort), [(.44, base), (.497, v), (.505, v), (.56, base)]), b.inputs['Base Color'])
    if rough:
        mr = n.new('ShaderNodeMapRange'); L.new(tex(scale*2.3), mr.inputs['Value'])
        mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = rough
        L.new(mr.outputs[0], b.inputs['Roughness'])
    if bump:
        bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .01
        L.new(tex(scale*28, det=6), bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    return m

wall_m = noisy(mat('wall', (.80, .80, .795), .7), 2.0, bump=.12)
trim_m = mat('trim', (.83, .83, .825), .35)
floor_m = noisy(mat('floor', (.78, .78, .775), .12, Coat_Weight=.3), .55, veins=(.56, .56, .57), rough=(.08, .2), distort=2.2)
marble = noisy(mat('marble', (.84, .825, .80), .3, Coat_Weight=.15), 1.6, bump=.1, veins=(.66, .645, .63), rough=(.22, .4), distort=2.8)
velvet = noisy(mat('velvet', (.20, .003, .008), .82, Sheen_Weight=.55, Sheen_Tint=(1, .12, .12, 1), Sheen_Roughness=.35,
                   Specular_IOR_Level=.15), 9.0, bump=.35)
gold = noisy(mat('gold', (.83, .57, .22), .28, 1.0), 14, bump=.2, rough=(.2, .38))

# ================= geometry helpers =================
def mesh(name, verts, faces, m, smooth=True, sharp=35):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(m)
    if smooth:
        me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(name, me); C.objects.link(o); return o

def box(x, y, z, sx, sy, sz, m, bevel=.012):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, sx*.45, sy*.45, sz*.45), segments=3,
                              affect='EDGES', profile=.5)
    me = bpy.data.meshes.new('box'); bm.to_mesh(me); bm.free(); me.materials.append(m)
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(40))
    o = bpy.data.objects.new('box', me); C.objects.link(o); o.location = (x, y, z); return o

def lathe(name, profile, m, seg=192, flutes=0, depth=0.0, taper=None):
    """profile: list of (radius, z). Optional concave flutes, like a classical shaft."""
    n = flutes*16 if flutes else seg
    v, f = [], []
    for r, z in profile:
        d = depth*taper(z) if taper else 0
        for i in range(n):
            a = i/n*math.tau; rr = r
            if flutes:
                u = (i % 16)/16                               # one flute + a flat fillet
                if u < .82: rr = r - d*math.sqrt(max(0, 1-(2*u/.82-1)**2))
            v.append((rr*math.cos(a), rr*math.sin(a), z))
    for k in range(len(profile)-1):
        for i in range(n):
            a = k*n+i; b = k*n+(i+1) % n
            f.append((a, b, b+n, a+n))
    f.append(tuple(range(n-1, -1, -1))); f.append(tuple((len(profile)-1)*n+i for i in range(n)))
    return mesh(name, v, f, m)

# ================= room =================
X, Y0, Y1, H = 6.0, -8.6, 5.5, 5.6
def quad(p, m): return mesh('q', p, [(0, 1, 2, 3)], m, smooth=False)
quad([(-X, Y0, 0), (X, Y0, 0), (X, Y1, 0), (-X, Y1, 0)], floor_m)
quad([(-X, Y0, H), (-X, Y1, H), (X, Y1, H), (X, Y0, H)], wall_m)
quad([(-X, Y1, 0), (X, Y1, 0), (X, Y1, H), (-X, Y1, H)], wall_m)
quad([(-X, Y0, 0), (-X, Y1, 0), (-X, Y1, H), (-X, Y0, H)], wall_m)
quad([(X, Y1, 0), (X, Y0, 0), (X, Y0, H), (X, Y1, H)], wall_m)
quad([(X, Y0, 0), (-X, Y0, 0), (-X, Y0, H), (X, Y0, H)], wall_m)

def wall_frame(axis, at, c, z0, z1, w, face):
    """Raised classical panel moulding on a wall."""
    def put(u, z, su, sz, t, off):
        if axis == 'y': box(u, at+face*off, z, su, t, sz, trim_m)
        else: box(at+face*off, u, z, t, su, sz, trim_m)
    for inset, th, t in ((0, .085, .05), (.16, .03, .028)):
        a, b, ww = z0+inset, z1-inset, w-2*inset
        put(c, a, ww+th, th, t, t/2); put(c, b, ww+th, th, t, t/2)
        put(c-ww/2, (a+b)/2, th, b-a, t, t/2); put(c+ww/2, (a+b)/2, th, b-a, t, t/2)
for cx in (-4.2, -1.4, 1.4, 4.2):
    wall_frame('y', Y1, cx, 1.35, 4.75, 2.3, -1); wall_frame('y', Y1, cx, .38, 1.05, 2.3, -1)
for cy in (-1.3, 1.5, 4.0):
    for sx in (-1, 1):
        wall_frame('x', sx*X, cy, 1.35, 4.75, 2.2, -sx); wall_frame('x', sx*X, cy, .38, 1.05, 2.2, -sx)
for z, hh, d in ((.09, .18, .06), (.19, .03, .08), (H-.09, .18, .14), (H-.22, .06, .08), (1.18, .05, .06)):
    box(0, Y1-d/2, z, 2*X, d, hh, trim_m)
    for sx in (-1, 1): box(sx*(X-d/2), (Y0+Y1)/2, z, d, Y1-Y0, hh, trim_m)

# ================= Roman column =================
def arc(r0, z0, r1, z1, bulge, n=14):
    return [(r0+(r1-r0)*u + bulge*math.sin(math.pi*u), z0+(z1-z0)*u) for u in (i/n for i in range(n+1))]
box(0, 0, .075, 1.66, 1.66, .15, marble, .015)                                  # plinth
lathe('base', arc(.70, .15, .70, .25, .075) + [(.66, .258), (.66, .275)] + arc(.66, .275, .61, .33, -.06)
      + [(.63, .34)] + arc(.63, .34, .61, .41, .045) + [(.575, .418), (.575, .44)], marble)
def shaft_r(u): return .555 - .075*u + .014*math.sin(math.pi*u)                 # entasis
prof = [(shaft_r(i/120), .44 + .50*i/120) for i in range(121)]
lathe('shaft', prof, marble, flutes=24, depth=.048,
      taper=lambda z: max(0, min(1, (z-.445)/.035, (.935-z)/.035))**.5)
lathe('capital', [(.50, .94), (.515, .95), (.515, .975), (.49, .982), (.49, 1.0)] + arc(.50, 1.0, .72, 1.09, .045)
      + [(.70, 1.1)], marble)
box(0, 0, 1.165, 1.62, 1.50, .13, marble, .012)                                 # abacus
TOP = 1.23
for sy in (-1, 1): box(0, sy*.752, 1.165, 1.625, .006, .022, gold, .002)       # thin gold inlay
for sx in (-1, 1): box(sx*.812, 0, 1.165, .006, 1.505, .022, gold, .002)

# ================= engine (the real model, untouched geometry) =================
before = set(S.objects)
bpy.ops.import_scene.gltf(filepath=MODEL)
new = [o for o in S.objects if o not in before]
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
lo = Vector(map(min, zip(*pts))); hi = Vector(map(max, zip(*pts)))
scale = 1.9/(hi.x-lo.x)
root = bpy.data.objects.new('engine_root', None); C.objects.link(root)
for o in new:
    if o.parent is None: o.parent = root
root.scale = (scale,)*3
mid = (lo+hi)/2
root.location = (-mid.x*scale, -mid.y*scale, TOP+.004 - lo.z*scale)
EZ = TOP + .004 + (hi.z-lo.z)*scale/2                                            # engine centre height
for m in bpy.data.materials:                                                     # sharper texture sampling
    if m.use_nodes:
        for nd in m.node_tree.nodes:
            if nd.type == 'TEX_IMAGE': nd.interpolation = 'Cubic'

# display stands: cast rays upward to meet the real underside of the engine
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
steel = mat('stand', (.62, .62, .64), .22, 1.0)
for px, py in ((-.52, -.16), (-.52, .2), (.42, -.16), (.42, .2)):
    hit, loc, *_ = S.ray_cast(dg, Vector((px, py, TOP+.005)), Vector((0, 0, 1)))
    if hit and loc.z < EZ:
        h = loc.z - TOP + .006
        post = lathe('post', [(.075, TOP), (.075, TOP+.018), (.032, TOP+.026), (.032, TOP+h-.02), (.058, TOP+h-.012), (.058, TOP+h)], steel, 48)
        post.location = (px, py, 0)

# ================= velvet curtains =================
CY = -2.9
NU, NV = 520, 110
class Curtain:
    def __init__(self, side):
        self.side = side
        u = np.linspace(0, 1, NU+1); v = np.linspace(0, 1, NV+1)                 # u: 0 wall -> 1 centre
        self.u, self.v = np.meshgrid(u, v)
        faces = []
        for j in range(NV):
            for i in range(NU):
                a = j*(NU+1)+i; q = (a, a+1, a+NU+2, a+NU+1)
                faces.append(q if side < 0 else q[::-1])
        self.o = mesh('curtain', self.coords(0), faces, velvet, sharp=80)
        me = self.o.data; me.materials.append(gold)
        for p in me.polygons:
            row = p.index//NU
            if row in (3, 4, 5, 7): p.material_index = 1                          # embroidered hem
    def coords(self, t_open):
        u, v = self.u, self.v
        lag = np.clip(t_open*1.22 - .22*(1-v), 0, 1); o = lag*lag*(3-2*lag)       # hem trails the top
        width = X*1.01*(1-.83*o)
        x = self.side*(X - u*width)
        ph = u*14*math.tau
        amp = .17 + .10*o
        y = CY + amp*np.sin(ph + .7*np.sin(u*23+v*2.1)) + .032*np.sin(ph*2.3+v*3.0)*(1-.5*v) \
            + .05*np.sin(u*9 + v*7 + t_open*9)*o*(1-o)*3*(1-v) + (.001 if self.side > 0 else 0)
        z = .015 + v*(H-.03) + .012*np.sin(ph)*(1-v)
        return np.stack([x, y, z], -1).reshape(-1, 3)
    def update(self, t_open):
        me = self.o.data
        me.vertices.foreach_set('co', self.coords(t_open).astype(np.float32).ravel()); me.update()
curtains = [Curtain(-1), Curtain(1)]

# valance (scalloped pelmet) with gold rod
nu, nv = 700, 30
v, f = [], []
for j in range(nv+1):
    k = j/nv
    for i in range(nu+1):
        u = i/nu; x = -X + 2*X*u
        swag = abs(math.sin(u*math.pi*6))
        z0 = H - .55 - .38*swag
        v.append((x, CY-.30 + .075*math.sin(u*150+2*k) + .05*math.sin((1-k)*11 + swag*3)*(1-k)*swag, z0 + (H-z0)*k))
for j in range(nv):
    for i in range(nu):
        a = j*(nu+1)+i; f.append((a, a+1, a+nu+2, a+nu+1))
val = mesh('valance', v, f, velvet, sharp=80); val.data.materials.append(gold)
for p in val.data.polygons:
    if p.index//nu in (1, 2): p.material_index = 1
valance = [val]

# ================= lights =================
world = bpy.data.worlds.new('w'); S.world = world
def area(loc, target, energy, size, color=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = energy; l.color = color; l.size = size
    if size_y: l.shape = 'RECTANGLE'; l.size_y = size_y
    o = bpy.data.objects.new('a', l); C.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False
    return o
area((0, .2, 5.3), (0, .2, 0), 150, 3.2)                                        # ceiling softbox
area((-3.2, -2.2, 3.6), (0, 0, 1.6), 95, 1.4, (1, .95, .88))                    # key
area((3.6, -1.2, 2.2), (0, 0, 1.6), 30, 2.2, (.90, .94, 1))                     # fill
area((3.0, 2.6, 3.1), (0, 0, 1.8), 95, .35, (1, 1, 1), 2.4)                     # rim strips
area((-3.3, 2.2, 2.7), (0, 0, 1.8), 75, .30, (.92, .95, 1), 2.4)
area((0, 4.2, 4.9), (0, 5.5, 1.8), 55, 6.0, (1, 1, 1), .5)                      # back wall wash
for sx in (-1, 1): area((sx*4.7, 1.2, 5.0), (sx*6, 1.2, 1.5), 28, 4.5, size_y=.4)
front = area((0, -7.6, 4.4), (0, CY, 1.6), 80, 2.6, (1, .93, .86))              # lights the curtain
graze = [area((sx*5.2, CY-1.1, 3.4), (-sx*1.0, CY, 1.6), 120, .5, (1, .9, .82), 3.0) for sx in (-1, 1)]

# ================= camera moves =================
cam_d = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cam_d); C.objects.link(cam); S.camera = cam

def smooth(x): x = min(1, max(0, x)); return x*x*(3-2*x)
def ease(u): return .45*u + .55*smooth(u)
def L(a, b, u): return Vector(a).lerp(Vector(b), u)
def P(x, y, dz=0.0): return Vector((x, y, EZ+dz))                                # engine-relative point
def orbit(deg, r, dz): a = math.radians(deg); return P(math.sin(a)*r, -math.cos(a)*r, dz)   # 0 = front

def view(u):
    """returns position, target, lens, focus point, f-stop"""
    k = ease(u)
    if SHOT == '01_curtain':
        p = L((0, -7.9, 1.95), (0, -6.4, 1.95), k); t = Vector((0, 0, 1.65))
        return p, t, 38, L((0, CY, 1.8), (0, -.4, EZ), smooth((u-.35)/.4)), 3.2
    if SHOT == '02_push_in':
        p = L(P(0, -5.6, .55), P(0, -3.55, .35), k); return p, P(0, 0, -.22), 45, P(0, -.5), 3.2
    if SHOT == '03_low_orbit':
        p = orbit(24+34*k, 3.95, -.18); return p, P(0, 0, .0), 56, P(.2, -.35), 2.8
    if SHOT == '04_logo_macro':
        p = L(P(-.75, -1.75, .72), P(.45, -1.7, .66), k); t = L(P(-.12, -.22, .36), P(.10, -.22, .36), k)
        return p, t, 80, t, 2.2
    if SHOT == '05_fan':
        p = L(P(3.3, -.85, .05), P(2.45, -.15, -.12), k); return p, P(.85, -.02, -.14), 70, P(.95, -.02, -.18), 2.4
    if SHOT == '06_exhaust':
        p = L(P(-1.45, -1.75, -.30), P(.35, -1.95, -.22), k); t = L(P(-.45, -.3, -.16), P(-.05, -.3, -.16), k)
        return p, t, 72, t + Vector((0, -.15, 0)), 2.2
    if SHOT == '07_crane_up':
        p = L((0, -3.9, .75), (0, -2.55, EZ+1.9), k); t = L(P(0, 0, -.45), P(0, 0, -.05), k)
        return p, t, 48, P(0, -.4), 3.5
    if SHOT == '08_top_spin':
        a = math.radians(-35+70*k); h = 4.0-.85*k
        p = P(math.sin(a)*.22, -math.cos(a)*.22, h-.2); return p, P(0, 0, 0), 60, P(0, 0, .45), 3.5
    if SHOT == '09_air_filter':
        p = L(P(2.35, -1.05, .72), P(1.6, -1.8, .52), k); return p, P(.55, -.1, .34), 85, P(.72, -.15, .38), 2.2
    if SHOT == '10_back_orbit':
        p = orbit(128+78*k, 3.7, .75); return p, P(0, 0, -.06), 52, P(0, .2, .1), 3.2
    if SHOT == '11_column_rise':
        p = L((2.0, -3.1, .50), (2.0, -3.1, EZ+.30), k); t = L((0, 0, .50), tuple(P(0, 0, -.05)), k)
        return p, t, 52, t + Vector((.3, -.45, 0)), 2.8
    if SHOT == '12_pull_out':
        p = L(P(.55, -1.55, .18), P(1.55, -6.6, 1.35), smooth(u)); t = L(P(.2, -.3, .2), P(0, 0, -.45), smooth(u))
        return p, t, 50, L(P(.2, -.45, .2), P(0, -.3, 0), smooth(u)), 2.8
    if SHOT == '13_rack_focus':
        p = L(P(-2.15, -1.25, .80), P(-2.0, -1.45, .76), k)
        return p, P(.05, -.15, .20), 75, L(P(-.80, -.35, .25), P(.62, -.15, .40), smooth((u-.2)/.6)), 1.6
    if SHOT == '14_wide_orbit':
        p = orbit(-72+112*k, 4.45, .55); return p, P(0, 0, -.38), 45, P(0, -.3), 3.5
    if SHOT == '15_hero':
        p = L(P(0, -5.7, -.45), P(0, -4.15, -.22), k); return p, P(0, 0, -.30), 55, P(0, -.5), 3.2
    sys.exit('unknown shot '+SHOT)

def set_camera(i):
    u = i/max(1, shots.frames(SHOT)-1)
    p, t, lens, focus, fstop = view(u)
    q = (t-p).to_track_quat('-Z', 'Y')
    cam.location = p; cam.rotation_euler = q.to_euler('XYZ', cam.rotation_euler)
    cam_d.lens = lens
    cam_d.dof.focus_distance = max(.1, (focus-p).dot((t-p).normalized()))
    cam_d.dof.aperture_fstop = fstop
    cam.keyframe_insert('location', frame=i); cam.keyframe_insert('rotation_euler', frame=i)
    cam_d.keyframe_insert('lens', frame=i); cam_d.dof.keyframe_insert('focus_distance', frame=i)
    cam_d.dof.keyframe_insert('aperture_fstop', frame=i)
cam_d.dof.use_dof = True; cam_d.clip_start = .05

# ================= render settings =================
S.render.engine = 'CYCLES'; c = S.cycles
c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .035; c.adaptive_min_samples = 12
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
c.max_bounces = 5; c.diffuse_bounces = 3; c.glossy_bounces = 3; c.sample_clamp_indirect = 8
c.filter_width = 1.3
S.render.resolution_x = W; S.render.resolution_y = W*9//16
S.render.use_persistent_data = True
S.render.use_motion_blur = os.environ.get('BLUR', '1') == '1'; S.render.motion_blur_shutter = .4
S.render.fps = shots.FPS
S.view_settings.view_transform = 'Khronos PBR Neutral'; S.view_settings.look = 'None'
S.view_settings.exposure = float(os.environ.get('EXPOSURE', -0.3))
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_depth = '8'

total = shots.frames(SHOT)
for i in range(total): set_camera(i)                       # whole path keyed, so motion blur is correct

frame_list = [int(x) for x in os.environ['ONLY'].split(',')] if os.environ.get('ONLY') else range(START, END)
for i in frame_list:
    t0 = time.time()
    u = i/max(1, total-1)
    opening = smooth((u-.14)/.72) if SHOT == '01_curtain' else 1.0
    for cu in curtains: cu.update(opening)
    front.data.energy = 70 if SHOT == '01_curtain' else 80
    for g in graze: g.data.energy = 120; g.hide_render = SHOT != '01_curtain'
    S.frame_set(i)
    S.render.filepath = os.path.abspath(f'out/{SHOT}/{i:04d}.png')
    bpy.ops.render.render(write_still=True)
    print(f'::notice::{SHOT} frame {i} done in {time.time()-t0:.0f}s', flush=True)
