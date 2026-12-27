# Executed inside scene.py after the scene and camera are built (shares its globals).
# Every animated value is a pure function of time, so any frame range renders identically on any machine.
import numpy as np
T_HIT, SHOCK = timeline.T_HIT, timeline.SHOCK
DUR = dict(timeline.SHOTS)[SHOT]
R = random.Random(99)

def clamp01(x): return min(1.0, max(0.0, x))
def smooth(x): x = clamp01(x); return x*x*(3-2*x)
def lerp(a, b, u): return Vector(a).lerp(Vector(b), u)
def shake(t, amp, f=1.0):
    return Vector((math.sin(t*37*f)+.6*math.sin(t*61*f+1), math.sin(t*43*f+2)+.6*math.sin(t*71*f),
                   math.sin(t*53*f+4)+.6*math.sin(t*29*f+3))) * (amp/1.6)

def aim(pos, look, lens, focus, fstop):
    cam.location = pos; cam.rotation_euler = (Vector(look)-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = lens; cam_d.dof.focus_distance = (Vector(focus)-Vector(pos)).length; cam_d.dof.aperture_fstop = fstop

# reveal starts inside tall grass that survived the blast, outside the burnt ring
if SHOT == 'reveal':
    live = [clump(40+i, col) for i, col in enumerate([(.12, .17, .035), (.25, .2, .05), (.3, .22, .08), (.09, .14, .025)])]
    for i in range(1100):
        x, y = R.uniform(-11, 6), R.uniform(-17.5, -11.0)
        inst(R.choice(live), (x, y, height(x, y)-.02), R.uniform(.7, 1.45), tilt=.13)

# ---- collect objects built by scene.py ----
objs = list(C.objects)
def mats(o): return [m.name for m in o.data.materials] if o.type == 'MESH' else []
GRASS = [(o, o.rotation_euler.copy(), o.location.x, o.location.y) for o in objs
         if o.type == 'MESH' and o.data.name.startswith(('clump', 'fl'))]
BIRDS = [o for o in objs if o.name.startswith('bird')]
BIRDV = [[v.co.copy() for v in o.data.vertices] for o in BIRDS]
EMBERS = [(o, o.location.copy(), R.uniform(0, 6.28), R.uniform(.5, 1.5)) for o in objs if any(n.startswith('ember') for n in mats(o))]
POINTS = [(o, o.data.energy, o.location.copy()) for o in objs if o.type == 'LIGHT' and o.data.type == 'POINT']

def wind(t):
    """Traveling gusts; in 'impact' a shockwave front flattens the grass toward the camera."""
    for o, r0, x, y in GRASS:
        gust = .06 + .09*math.sin(1.7*t - x*.32 - y*.11) + .04*math.sin(3.9*t - x*.9 + y*.5)
        push = 0.0
        if SHOT == 'impact':
            front = t - (T_HIT+SHOCK) - (-14-y)/90.0      # reaches far grass first
            if front > 0: push = .75*math.exp(-front*1.8)*(1+.3*math.sin(front*18+x))
        s, c_ = math.sin(r0.z), math.cos(r0.z)            # world-space tilt -> local euler
        # gust bends toward +X, shock bends toward -Y (toward the camera)
        o.rotation_euler = (r0.x + gust*s + push*c_, r0.y + gust*c_ - push*s, r0.z)

def birds(t, scatter_from=None):
    for i, (o, base) in enumerate(zip(BIRDS, BIRDV)):
        flap = math.sin(t*9 + i*1.7)
        cz = base[0].z
        for k, v in enumerate(o.data.vertices):
            w = 1.0 if k in (3, 5) else .5 if k in (2, 4) else 0.0
            v.co = base[k] + Vector((0, 0, w*flap*.3))
        o.data.update()
        d = Vector((t*.55, 0, .08*math.sin(t*1.3+i)))
        if scatter_from is not None and t > scatter_from:
            u = t-scatter_from; d += Vector(((i-5)*.7*u, -u*1.2, u*u*.5))
        o.location = d

def fire(t, speed):
    for mp, base, sy in FLAMES:
        mp.inputs['Location'].default_value = base + Vector((0, t*speed*sy, 0))

def churn(v, t, rate=.35):
    v['mp'].inputs['Location'].default_value = v['mpl'] + Vector((t*rate*.3, t*rate*.2, -t*rate))

# ================= per-shot setup: returns update(t) =================
def meadow():
    def update(t):
        u = t/DUR
        p = lerp((0, -15.6, .80), (0, -12.8, .92), u*.6 + smooth(u)*.4)
        aim(p, (0, 0, 3.1), 24, (0, -8.5, .6), 4.0)
        wind(t); birds(t)
    return update

def meteor_in_sky():
    d = Vector((.55, .1, .83)).normalized()
    core = Vector((42, 200, 52))
    hot = [rock(core, .32, emis('hot2', (1, .7, .35), 45))]
    if SHOT == 'impact':
        for i in range(14):
            a = core + d*(.3+i*.55); v = []; f = []; tube(v, f, a, a+d*.55, .22*(1-i/15), .22*(1-(i+1)/15), 6)
            hot.append(obj(f'tail2_{i}', v, f, emis(f'u{i}', (1, .35+.3*(1-i/14), .08), 14*(1-i/14)**2+.4)))
    else:
        hot = [o for o in C.objects if o.name.startswith('tail') or (o.type == 'MESH' and 'hot' in mats(o))]
    base = [(o, o.location.copy()) for o in hot]
    def place(pos):
        for o, l in base: o.location = l + (pos-core)
    return d, core, hot, place

def distant():
    d, core, hot, place = meteor_in_sky()
    for o in [o for o in C.objects if 'hot2' in mats(o)]: o.hide_render = True
    def update(t):
        u = t/DUR
        place(lerp(core+d*24, core-d*26, u**1.25))
        aim((.25*u, -14+.5*u, .85), (0, 0, 3.1), 24, (0, -9, .6), 4.0)
        wind(t); birds(t)
    return update

def impact():
    g = Vector((16, 165, 0))
    d, core, hot, place = meteor_in_sky()
    emb = [(o, l) for o, l, _, _ in EMBERS]
    vols = list(VOLS); boom = [(o, e) for o, e, l in POINTS]
    start = core - d*26                                    # where 'distant' left it
    # soil clods and grass tufts thrown past the camera when the shockwave arrives
    soil = emis('soilchunk', (.05, .03, .015), .15)
    tufts = [o.data for o, *_ in GRASS[:40] if o.data.name.startswith('clump')]
    debris = []
    for i in range(170):
        p0 = Vector((R.uniform(-9, 9), R.uniform(-9, 7), 0))
        v0 = Vector((R.gauss(0, 1.2), R.uniform(-7, -1), R.uniform(1.5, 6.5)))
        if i % 4 == 0 and tufts: o = inst(R.choice(tufts), p0, R.uniform(.15, .35))
        else: o = rock(p0, R.uniform(.012, .06), soil)
        debris.append((o, p0, v0, R.uniform(0, .45), Vector((R.uniform(-9, 9), R.uniform(-9, 9), R.uniform(-9, 9)))))
    def update(t):
        te = t - T_HIT
        falling = te < 0
        if falling: place(lerp(start, g+Vector((0, 0, 4)), (t/T_HIT)**1.4))
        for o in hot: o.hide_render = not falling
        for k, v in enumerate(vols):
            o = v['o']; o.hide_render = falling
            delay = (0, .15, .35)[k] if k < 3 else .08
            a = max(0.0, te-delay)
            grow = 1-math.exp(-a*2.6)
            sc = .12 + .88*grow + .05*a
            o.scale = v['scale']*max(sc, .01)
            rise = v['loc'].z*(.15 + .85*grow) + a*(1.6 if k < 3 else .5)
            o.location = Vector((g.x+(v['loc'].x-g.x)*(.3+.7*grow), v['loc'].y, rise))
            v['dn'].inputs[1].default_value = v['dens']*clamp01(a*6)
            if v['en']: v['en'].inputs[1].default_value = v['emit']*(.35 + 2.2*math.exp(-a*2.2) + .55*math.exp(-((a-1.5)/1.5)**2))*math.exp(-max(0, a-2.0)*.6)
            churn(v, t, .25)
        for o, l in emb:
            o.hide_render = falling
            if not falling:
                k = 1-math.exp(-te*1.9)
                o.location = g.lerp(l, k*1.1) + Vector((0, 0, -1.6*max(0, te-1)**2))
        for o, e in boom:
            o.data.energy = 0 if falling else e*(.35 + 5*math.exp(-te*3.5) + .65*math.exp(-((te-1.5)/1.8)**2))
        for o, p0, v0, delay, spin in debris:
            a = te - SHOCK - delay
            z = p0.z + v0.z*a - 4.9*a*a
            o.hide_render = a <= 0 or z < -.1
            if a > 0: o.location = (p0.x+v0.x*a, p0.y+v0.y*a, z); o.rotation_euler = spin*a
        amp = 0.0
        if te > 0: amp += .03*math.exp(-te*3)
        if te > SHOCK: amp += .16*math.exp(-(te-SHOCK)*2.2)
        sh = shake(t, amp)
        aim(Vector((0, -14, .85))+sh, Vector((0, 0, 3.1))+sh*2.5, 24, (0, -9, .6), 4.0)
        wind(t); birds(t, T_HIT+SHOCK*.6)
    return update

def space():
    meteor = [o for o in C.objects if o.type == 'MESH' and o.name.startswith(('met', 'Cube', 'Icosphere'))]
    group = [(o, o.location.copy()) for o in meteor] + [(o, l) for o, e, l in POINTS]
    streaks = [(o, R.uniform(0, 7)) for o in C.objects if o.name.startswith('streak')]
    rock_ = C.objects['met']; earth = C.objects['earth']; er = earth.rotation_euler.copy()
    def update(t):
        u = t/DUR
        off = fwd*(-3.0 + 5.6*(u**1.15)) + upc*(.5*math.sin(u*2.6)-.3) + rt*(.45*math.sin(u*3.4+1)) + shake(t, .035, .7)
        for o, l in group: o.location = l + off
        rock_.rotation_euler = (t*.45, t*.25, t*.15)
        for o, ph in streaks:
            o.location = off + back*(((ph + t*13) % 7.0) - 3.5)
        for v in VOLS:
            v['o'].location = v['loc'] + off; churn(v, t, 2.5)
        fire(t, 7.0)
        for o, e, l in POINTS: o.data.energy = e*(1+.15*math.sin(t*23)+.1*math.sin(t*41))
        earth.rotation_euler = (er.x + math.radians(.5)*t, er.y, er.z)
        look = Vector((0, 7.66, -6.43)).lerp(rock_.location.normalized()*10, .22) + shake(t, .04)
        aim((0, 0, 0), look, 16.3 + 1.4*smooth(u), rock_.location, 16)
    return update

def crater_common(t):
    wind(t)
    fire(t, 3.2)
    for i, (o, e, l) in enumerate(POINTS):
        o.data.energy = e*(1+.22*math.sin(t*13+i*2)+.15*math.sin(t*29+i))
    for o, l, ph, sp in EMBERS:
        z = .1 + ((l.z-.1 + t*.28*sp) % 2.8)
        o.location = (l.x + .12*math.sin(t*1.7+ph), l.y + .12*math.cos(t*1.3+ph), z)

def reveal():
    plume = list(VOLS)                                     # the standing smoke columns
    n0 = len(VOLS)
    for i, (x, y, z, sx, sz) in enumerate([(0, -.2, .7, 2.3, 1.5), (-1.7, -1.2, .7, 1.7, 1.3), (1.8, -1.0, .8, 1.7, 1.4), (0, -2.6, .5, 2.0, 1.0)]):
        volume((x, y, z), (sx, sx*.8, sz), 1.5, (.33, .24, .19), nscale=2.6, seed=40+i)
    cover = VOLS[n0:]
    def update(t):
        u = t/DUR; k = smooth(u)
        p = lerp((-2.2, -17.5, 1.35), (-.5, -9.0, 3.0), k)
        aim(p, lerp((0, 0, 1.5), (0, 0, 1.15), k), 36, (0, -.3, 0), 2.8)
        clear = smooth((t-1.6)/3.8)
        for i, v in enumerate(cover):
            o = v['o']; side = (0, -1, 1, 0)[i]
            o.location = v['loc'] + Vector((side*3.0*clear, 0, 1.5*clear + .08*t))
            o.scale = v['scale']*(1+.55*clear)
            v['dn'].inputs[1].default_value = v['dens']*(1-clear)**1.5
            o.hide_render = clear >= .995
            churn(v, t, .45)
        for v in plume:
            churn(v, t, .5); v['o'].location = v['loc'] + Vector((.05*t, 0, .06*t))
        crater_common(t)
    return update

def hero():
    sweep = bpy.data.lights.new('sweep', 'AREA'); sweep.size = .5; sweep.color = (1, .85, .7)
    so = bpy.data.objects.new('sweep', sweep); C.objects.link(so); so.visible_camera = False; so.visible_volume_scatter = False
    def update(t):
        u = t/DUR; k = u*.35 + smooth(u)*.65
        ang = math.radians(-16 + 46*k)                     # 0 deg = the approved still
        rad = 1.04 - .14*k
        x, y = 2.7*rad, -5.4*rad
        p = Vector((x*math.cos(ang)-y*math.sin(ang), x*math.sin(ang)+y*math.cos(ang), 2.15-.35*k))
        aim(p, (0, 0, .12+.08*k), 45+4*k, (.3*(1-k), -.5*(1-k), .1), 2.8)
        a = math.radians(-160 + 140*smooth((t-2.0)/4.5))
        so.location = (2.2*math.cos(a), 2.2*math.sin(a), 1.7)
        so.rotation_euler = (-(so.location-Vector((0, 0, .2)))).to_track_quat('-Z', 'Y').to_euler()
        sweep.energy = 130*math.sin(math.pi*clamp01((t-2.0)/4.5))
        for v in VOLS:
            churn(v, t, .5); v['o'].location = v['loc'] + Vector((.04*t, 0, .05*t))
        crater_common(t)
    return update

update = {'meadow': meadow, 'space': space, 'distant': distant, 'impact': impact, 'reveal': reveal, 'hero': hero}[SHOT]()

# ================= render =================
S.render.engine = 'CYCLES'; c = S.cycles
c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True
c.max_bounces = 6; c.volume_bounces = 1; c.volume_biased = True; c.volume_step_rate = float(os.environ.get('STEP', 1.5))
S.render.resolution_x = W; S.render.resolution_y = W*9//16
S.render.use_persistent_data = True
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'

def glow_pass(path):                                       # soft glow around fire and bright lights
    im = bpy.data.images.load(path); w, h = im.size
    px = np.empty(w*h*4, np.float32); im.pixels.foreach_get(px); a = px.reshape(h, w, 4)
    br = np.clip(a[..., :3]-.62, 0, None)
    fy = np.fft.fftfreq(h*2)[:, None]; fx = np.fft.rfftfreq(w*2)[None, :]
    glow = np.zeros_like(br)
    for sig, k in ((w*.004, .7), (w*.018, .6)):
        G = np.exp(-2*(math.pi*sig)**2*(fx**2+fy**2))
        for c_ in range(3):
            glow[..., c_] += k*np.fft.irfft2(np.fft.rfft2(br[..., c_], s=(h*2, w*2))*G, s=(h*2, w*2))[:h, :w]
    a[..., :3] = 1-(1-a[..., :3])*(1-np.clip(glow, 0, 1))
    im.pixels.foreach_set(a.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)

import time
for i in range(START, END, int(os.environ.get('EVERY', 1))):
    t0 = time.time()
    update(i/FPS)
    path = os.path.abspath(f'out/{SHOT}/{i:04d}.png')
    S.render.filepath = path
    bpy.ops.render.render(write_still=True)
    if SHOT != 'meadow': glow_pass(path)
    print(f'::notice::{SHOT} frame {i} done in {time.time()-t0:.0f}s', flush=True)
