import bpy, bmesh, sys, os, math, random, json, urllib.request
from mathutils import Vector
SHOT=sys.argv[-1]; random.seed(7)
W=int(os.environ.get('W',1920)); SPP=int(os.environ.get('SPP',128))
MODEL=os.environ.get('MODEL','r-engine.glb')
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection

def fetch(asset, *keys, ext):
    path=f'assets/{asset}_{keys[0]}.{ext}'
    try:
        os.makedirs('assets',exist_ok=True)
        def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'rose-engine-trailer'}),timeout=90).read()
        d=json.loads(get(f'https://api.polyhaven.com/files/{asset}'))
        for k in keys: d=d[k]
        open(path,'wb').write(get(d[ext]['url']))
        return os.path.abspath(path)
    except Exception as e:
        print(f'::warning::asset {asset} {keys} failed: {e}'); return None

def mat(name,color,rough=.8,emit=None,strength=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*color,1); b.inputs['Roughness'].default_value=rough
    if emit:
        b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=strength
    return m

def obj(name,verts,faces,m=None):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    if m: me.materials.append(m)
    o=bpy.data.objects.new(name,me); C.objects.link(o); return o

# sky and sun
wd=bpy.data.worlds.new('w'); S.world=wd; wd.use_nodes=True
nt=wd.node_tree; bg=nt.nodes['Background']
hdr=fetch('kiara_1_dawn','hdri','4k',ext='hdr')
if hdr:
    t=nt.nodes.new('ShaderNodeTexEnvironment'); t.image=bpy.data.images.load(hdr)
    nt.links.new(t.outputs['Color'],bg.inputs['Color'])
else: bg.inputs['Color'].default_value=(.35,.28,.3,1)
sl=bpy.data.lights.new('sun','SUN'); sl.energy=4; sl.color=(1,.62,.36); sl.angle=.03
sun=bpy.data.objects.new('sun',sl); C.objects.link(sun); sun.rotation_euler=(math.radians(76),0,math.radians(125))

# ground with crater
CRATER=SHOT in ('reveal','hero')
def height(x,y):
    h=.18*math.sin(x*.21)*math.cos(y*.17)+.06*math.sin(x*.9+y*.6)
    if CRATER:
        r=math.hypot(x,y)
        h+=-.55*math.exp(-(r/1.9)**4)+.22*math.exp(-((r-2.8)//.6)**2)*(1+.3*math.sin(9*math.atan2(y,x)))
    return h
N=300; SZ=60
verts=[]; faces=[]
for j in range(N+1):
    for i in range(N+1):
        x=(i/N-.5)*SZ; y=(j/N-.5)*SZ; verts.append((x,y,height(x,y)))
for j in range(N):
    for i in range(N):
        a=j*(N+1)+i; faces.append((a,a+1,a+N+2,a+N+1))
gm=mat('soil',(.07,.045,.025),.95)
ground=obj('ground',verts,faces,gm)
uv=ground.data.uv_layers.new()
for p in ground.data.polygons:
    for li in p.loop_indices:
        v=ground.data.vertices[ground.data.loops[li].vertex_index].co; uv.data[li].uv=(v.x/3,v.y/3)
dif=fetch('forrest_ground_01','Diffuse','2k',ext='jpg')
if dif:
    t=gm.node_tree.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(dif)
    gm.node_tree.links.new(t.outputs['Color'],gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'])

# grass: instanced clumps
def clump(idx,col):
    v=[]; f=[]
    for b in range(45):
        bx,by=random.gauss(0,.09),random.gauss(0,.09); h=random.uniform(.25,.75); a=random.uniform(0,6.28)
        lean=random.uniform(.05,.5); w=random.uniform(.004,.008); base=len(v)
        for s in range(6):
            u=s/5; off=lean*h*u*u; ww=w*(1-u*.92)
            cx=bx+math.cos(a)*off; cy=by+math.sin(a)*off; z=h*(u-.25*lean*u*u)
            v+=[(cx-math.sin(a)*ww,cy+math.cos(a)*ww,z),(cx+math.sin(a)*ww,cy-math.cos(a)*ww,z)]
        f+=[(base+2*s,base+2*s+1,base+2*s+3,base+2*s+2) for s in range(5)]
    m=mat(f'grass{idx}',col,.6)
    p=m.node_tree.nodes['Principled BSDF']
    p.inputs['Subsurface Weight'].default_value=.3; p.inputs['Subsurface Scale'].default_value=.02
    o=obj(f'clump{idx}',v,f,m); C.objects.unlink(o); return o.data
clumps=[clump(i,c) for i,c in enumerate([(.16,.2,.035),(.33,.24,.06),(.09,.14,.025),(.42,.3,.1)])]
for i in range(int(os.environ.get("GRASS",16000))):
    r=28*math.sqrt(random.random()); a=random.uniform(0,6.283); x,y=r*math.cos(a),r*math.sin(a)
    if CRATER and r<3.0+random.random()*.6: continue
    o=bpy.data.objects.new('g',random.choice(clumps)); C.objects.link(o)
    o.location=(x,y,height(x,y)-.02); o.rotation_euler=(random.uniform(-.1,.1),random.uniform(-.1,.1),random.uniform(0,6.28))
    s=random.uniform(.6,1.25); o.scale=(s,s,s)

def volume(loc,scale,density,color=(.2,.18,.17),emit=0,nscale=2.2,seed=0):
    if os.environ.get("NOVOL"): return
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,location=loc)
    o=bpy.context.object; o.scale=scale
    m=bpy.data.materials.new('vol'); m.use_nodes=True; n=m.node_tree.nodes; L=m.node_tree.links
    n.remove(n['Principled BSDF'])
    out=n['Material Output']; pv=n.new('ShaderNodeVolumePrincipled')
    tc=n.new('ShaderNodeTexCoord'); mp=n.new('ShaderNodeMapping'); mp.inputs['Location'].default_value=(seed*3.1,seed*1.7,seed)
    L.new(tc.outputs['Object'],mp.inputs['Vector'])
    nz=n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=nscale; nz.inputs['Detail'].default_value=9; nz.inputs['Roughness'].default_value=.68
    L.new(mp.outputs['Vector'],nz.inputs['Vector'])
    ln=n.new('ShaderNodeVectorMath'); ln.operation='LENGTH'; L.new(tc.outputs['Object'],ln.inputs[0])
    def math_(op,a,b):
        k=n.new('ShaderNodeMath'); k.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): k.inputs[i].default_value=v
            else: L.new(v,k.inputs[i])
        return k.outputs[0]
    fall=math_('SUBTRACT',1,ln.outputs['Value'])
    d=math_('ADD',fall,math_('MULTIPLY',math_('SUBTRACT',nz.outputs['Fac'],.5),3.2))
    d=math_('MINIMUM',math_('MAXIMUM',math_('MULTIPLY',d,3),0),1)
    d=math_('MULTIPLY',d,math_('MINIMUM',math_('MAXIMUM',math_('MULTIPLY',fall,5),0),1))
    L.new(math_('MULTIPLY',d,density),pv.inputs['Density'])
    pv.inputs['Color'].default_value=(*color,1)
    if emit:
        L.new(math_('MULTIPLY',math_('POWER',d,2),emit),pv.inputs['Emission Strength'])
        pv.inputs['Emission Color'].default_value=(1,.23,.02,1)
    L.new(pv.outputs['Volume'],out.inputs['Volume']); o.data.materials.append(m); return o

ROCKS={}
def rock(loc,size,m):
    if m.name not in ROCKS:
        ROCKS[m.name]=[]
        for k in range(5):
            bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=3,radius=1)
            for v in bm.verts: v.co*=random.uniform(.65,1.3)
            me=bpy.data.meshes.new('rock'); bm.to_mesh(me); bm.free(); me.materials.append(m); ROCKS[m.name].append(me)
    o=bpy.data.objects.new('r',random.choice(ROCKS[m.name])); C.objects.link(o)
    o.location=loc; o.scale=(size,size,size*random.uniform(.6,1)); o.rotation_euler=[random.uniform(0,6.28) for _ in range(3)]
    return o

def light(loc,energy,color,radius=.5):
    l=bpy.data.lights.new('p','POINT'); l.energy=energy; l.color=color; l.shadow_soft_size=radius
    o=bpy.data.objects.new('p',l); C.objects.link(o); o.location=loc

ember=mat('ember',(.02,.01,.0),1,(1,.25,.03),25); dirt=mat('dirt',(.045,.03,.018),1)
def scatter(center,spread,n,size,m):
    for i in range(n):
        p=[center[k]+random.gauss(0,spread[k]) for k in range(3)]
        rock(p,random.uniform(.3,1)*size,m) if m is dirt else rock(p,size*random.uniform(.4,1),m)

if CRATER:
    bpy.ops.import_scene.gltf(filepath=MODEL)
    for o in bpy.context.selected_objects:
        if o.parent is None: o.location.z+=.3
    for i in range(350):
        r=random.uniform(1.4,4.2); a=random.uniform(0,6.28)
        rock((r*math.cos(a),r*math.sin(a),height(r*math.cos(a),r*math.sin(a))),random.uniform(.02,.14),dirt)
    for i,(x,y) in enumerate([(-3.2,2.5),(2.8,3.4),(0,4.5),(-4.5,0)]):
        volume((x,y,1.2),(2,2,2.2),.7 if SHOT=='reveal' else .45,seed=i)
    if SHOT=='reveal': volume((.6,-1.6,.5),(1.8,1.4,1.2),.9,seed=9)
    scatter((0,0,1),(1.8,1.8,.8),70,.008,ember)
    light((-2,2,1),250,(1,.35,.08)); light((3,-3,2.5),180,(1,.8,.65),1.5); light((-3,-1,2.5),90,(.55,.65,1),1)
if SHOT=='falling':
    core=Vector((0,0,9)); rock(core,.55,mat('meteor',(.012,.008,.006),.9,(1,.18,.01),.6))
    d=Vector((.6,.25,.75)).normalized()
    for i in range(7):
        r=.75+i*.3
        volume(core+d*(i*.95+.15),(r,r,r),2.2 if i<3 else 1.1,(.09,.07,.065),emit=max(0,26-i*9),seed=i)
    scatter(tuple(core+d*2),(1,.8,1),120,.025,ember); light(core+d*.8,900,(1,.4,.08))
if SHOT=='impact':
    volume((0,0,1.4),(2.6,2.6,2.3),4,(.08,.05,.035),emit=30,nscale=2.6)
    for i in range(9):
        a=i*.7; volume((math.cos(a)*2.3,math.sin(a)*2.3,1+(i%3)*.8),(1.7,1.7,1.6),1.6,(.16,.12,.09),seed=i+2)
    scatter((0,0,2),(2,2,1.3),450,.11,dirt); scatter((0,0,2),(2.5,2.5,1.6),250,.015,ember)
    light((0,0,1.5),3500,(1,.45,.1),1)

cam_d=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cam_d); C.objects.link(cam); S.camera=cam
views={'meadow':((0,-14,1.15),(0,4,1.3),28,(0,-9,.6),2.8),
       'falling':((-6,-12,1.0),(.8,0,9.4),40,(0,0,9),4),
       'impact':((-2,-15,1.3),(0,0,2.2),35,(0,0,1.5),4),
       'reveal':((-.8,-6.8,1.6),(0,0,.4),55,(0,-.4,.6),2.0),
       'hero':((3.1,-4.3,1.7),(0,0,.3),60,(.3,-.4,.7),2.2)}
pos,look,lens,focus,fstop=views[SHOT]
cam.location=pos; cam.rotation_euler=(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
cam_d.lens=lens; cam_d.dof.use_dof=True; cam_d.dof.focus_distance=(Vector(focus)-Vector(pos)).length; cam_d.dof.aperture_fstop=fstop

S.render.engine='CYCLES'; c=S.cycles
c.samples=SPP; c.use_adaptive_sampling=True; c.adaptive_threshold=.02; c.use_denoising=True
c.max_bounces=6; c.volume_bounces=1; c.volume_biased=True; c.volume_step_rate=float(os.environ.get("STEP",1.5))
S.render.resolution_x=W; S.render.resolution_y=W*9//16
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
S.render.filepath=os.path.abspath(f'out/{SHOT}.png')
bpy.ops.render.render(write_still=True)
