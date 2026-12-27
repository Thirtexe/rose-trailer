import bpy, bmesh, sys, os, math, random, json, urllib.request
from mathutils import Vector, noise as mnoise
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import timeline
# usage: python trailer/scene.py SHOT [START END]   (frame indices, END excluded)
ARGS=sys.argv[1:]; SHOT=ARGS[0]; random.seed(7)
FPS=int(os.environ.get('FPS',24))
START=int(ARGS[1]) if len(ARGS)>1 else 0
END=int(ARGS[2]) if len(ARGS)>2 else timeline.frames(SHOT,FPS)
VOLS=[]; FLAMES=[]
W=int(os.environ.get('W',1920)); SPP=int(os.environ.get('SPP',128))
MODEL=os.environ.get('MODEL','r-engine.glb')
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection

def fetch(asset, *keys, ext):
    path=f'assets/{asset}_{keys[0]}.{ext}'
    if os.path.exists(path): return os.path.abspath(path)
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

def url(u,name):
    if os.path.exists('assets/'+name): return os.path.abspath('assets/'+name)
    try:
        os.makedirs('assets',exist_ok=True); p='assets/'+name
        open(p,'wb').write(urllib.request.urlopen(u,timeout=90).read()); return os.path.abspath(p)
    except Exception as e: print(f'::warning::{name} failed: {e}'); return None
ENV=SHOT in ('meadow','distant','impact')
# sky and sun
wd=bpy.data.worlds.new('w'); S.world=wd; wd.use_nodes=True
nt=wd.node_tree; N_=nt.nodes; L_=nt.links; bg=N_['Background']
def nd(t,**kw):
    n=N_.new(t)
    for k,v in kw.items(): setattr(n,k,v)
    return n
def m_(op,a,b):
    k=nd('ShaderNodeMath',operation=op)
    for i,v in enumerate((a,b)):
        if isinstance(v,(int,float)): k.inputs[i].default_value=v
        else: L_.new(v,k.inputs[i])
    return k.outputs[0]
def rng(v,a,b):
    k=nd('ShaderNodeMapRange',interpolation_type='SMOOTHSTEP'); L_.new(v,k.inputs['Value'])
    k.inputs['From Min'].default_value=a; k.inputs['From Max'].default_value=b; return k.outputs[0]
def mixc(f,a,b):
    k=nd('ShaderNodeMix',data_type='RGBA')
    for i,v in ((0,f),(6,a),(7,b)):
        if isinstance(v,(tuple,float,int)): k.inputs[i].default_value=(*v,1) if isinstance(v,tuple) else v
        else: L_.new(v,k.inputs[i])
    return k.outputs[2]
tc=nd('ShaderNodeTexCoord'); d=tc.outputs['Generated']
sx=nd('ShaderNodeSeparateXYZ'); L_.new(d,sx.inputs[0]); z=sx.outputs['Z']
if SHOT=='space': col=(0,0,0)
else:
    col=mixc(rng(z,-.02,.09),(.55,.17,.06),(.07,.055,.11))
    col=mixc(rng(z,.07,.45),col,(.006,.011,.035))
# stars
vo=nd('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value=190; L_.new(d,vo.inputs['Vector'])
star=m_('MULTIPLY',m_('SUBTRACT',1,rng(vo.outputs['Distance'],.03,.12)),1.6)
if SHOT!='space': star=m_('MULTIPLY',star,rng(z,.08,.3))
col=mixc(1.0,col,col) if not isinstance(col,tuple) else col
add=nd('ShaderNodeMix',data_type='RGBA',blend_type='ADD'); add.inputs[0].default_value=1
if isinstance(col,tuple): add.inputs[6].default_value=(*col,1)
else: L_.new(col,add.inputs[6])
L_.new(star,add.inputs[7]); col=add.outputs[2]
if SHOT!='space':
    mp=nd('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.6,1.6,6); L_.new(d,mp.inputs['Vector'])
    nz=nd('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=1.7; nz.inputs['Detail'].default_value=12; nz.inputs['Roughness'].default_value=.65; L_.new(mp.outputs[0],nz.inputs['Vector'])
    cl=m_('MULTIPLY',rng(nz.outputs['Fac'],.5,.72),rng(z,.01,.08))
    col=mixc(cl,col,mixc(rng(z,.05,.3),(.42,.13,.08),(.035,.038,.07)))
if SHOT=='space':
    al=m_('ARCSINE',m_('MULTIPLY',z,-1),0); above=m_('SUBTRACT',math.radians(35),al); ab=m_('ABSOLUTE',above,0)
    g1=m_('MULTIPLY',m_('POWER',2.718,m_('MULTIPLY',ab,-95)),2.2); g2=m_('MULTIPLY',m_('POWER',2.718,m_('MULTIPLY',ab,-22)),.35)
    dt=nd('ShaderNodeVectorMath',operation='DOT_PRODUCT'); L_.new(d,dt.inputs[0]); dt.inputs[1].default_value=Vector((-.55,-.25,.8)).normalized()
    band=m_('POWER',2.718,m_('MULTIPLY',m_('POWER',dt.outputs['Value'],2),-90))
    nz=nd('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=9; nz.inputs['Detail'].default_value=12; nz.inputs['Roughness'].default_value=.7; L_.new(d,nz.inputs['Vector'])
    mw=m_('MULTIPLY',band,rng(nz.outputs['Fac'],.45,.75))
    vo2=nd('ShaderNodeTexVoronoi'); vo2.inputs['Scale'].default_value=420; L_.new(d,vo2.inputs['Vector'])
    st2=m_('MULTIPLY',m_('SUBTRACT',1,rng(vo2.outputs['Distance'],.05,.2)),m_('MULTIPLY',band,1.2))
    def plus(c,fac,rgb):
        k=nd('ShaderNodeMix',data_type='RGBA',blend_type='ADD'); k.clamp_factor=False; L_.new(fac,k.inputs[0]); L_.new(c,k.inputs[6]); k.inputs[7].default_value=(*rgb,1); return k.outputs[2]
    col=plus(col,mw,(.05,.055,.09)); col=plus(col,st2,(.7,.75,.9)); col=plus(col,g2,(.02,.12,.5)); col=plus(col,g1,(.22,.55,1))
L_.new(col,bg.inputs['Color'])
def sun_(e,colr,rx,rz):
    l=bpy.data.lights.new('sun','SUN'); l.energy=e; l.color=colr; l.angle=.03
    o=bpy.data.objects.new('sun',l); C.objects.link(o); o.rotation_euler=(math.radians(rx),0,math.radians(rz))
if SHOT=='space': pass
else:
    sun_(3.2,(1,.45,.2),80,-150)   # dawn rim light from behind the hills
    sun_(1.3,(.4,.52,1),48,30)     # moonlight

# ground with crater
CRATER=SHOT in ('reveal','hero')
def height(x,y):
    h=.18*math.sin(x*.21)*math.cos(y*.17)+.06*math.sin(x*.9+y*.6)
    if CRATER:
        r=math.hypot(x,y); a=math.atan2(y,x); r2=r*(1+.07*math.sin(3*a+1)+.04*math.sin(7*a))
        nz_=mnoise.fractal(Vector((x*1.3,y*1.3,0)),1,2.1,5)
        h=-.8*math.exp(-(r2/2.8)**6)+.38*math.exp(-((r2-3.25)/.55)**2)*(1+.35*math.sin(11*a)+.2*math.sin(23*a))
        h+=nz_*(.04+.09*math.exp(-((r2-3.2)/1.1)**2))
    return h
if SHOT!='space':
    N=300; SZ=60
    verts=[]; faces=[]
    for j in range(N+1):
        for i in range(N+1):
            x=(i/N-.5)*SZ; y=(j/N-.5)*SZ
            if CRATER:
                u_,w_=2*i/N-1,2*j/N-1; x=30*(.22*u_+.78*u_**3); y=30*(.22*w_+.78*w_**3)
            verts.append((x,y,height(x,y)))
    for j in range(N):
        for i in range(N):
            a=j*(N+1)+i; faces.append((a,a+1,a+N+2,a+N+1))
    gm=mat('soil',(.07,.045,.025),.95)
    ground=obj('ground',verts,faces,gm)
    uv=ground.data.uv_layers.new()
    for p in ground.data.polygons:
        for li in p.loop_indices:
            v=ground.data.vertices[ground.data.loops[li].vertex_index].co; uv.data[li].uv=(v.x/3,v.y/3)
    if CRATER:
        n=gm.node_tree.nodes; L=gm.node_tree.links; b=n['Principled BSDF']
        g_=n.new('ShaderNodeNewGeometry')
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=1.7; t.inputs['Detail'].default_value=12; t.inputs['Roughness'].default_value=.7; L.new(g_.outputs['Position'],t.inputs['Vector'])
        cr=n.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements; e[0].position=.38; e[0].color=(.022,.01,.006,1); e[1].position=.68; e[1].color=(.2,.08,.038,1)
        L.new(t.outputs['Fac'],cr.inputs['Fac']); L.new(cr.outputs[0],b.inputs['Base Color'])
        t2=n.new('ShaderNodeTexNoise'); t2.inputs['Scale'].default_value=14; t2.inputs['Detail'].default_value=8; L.new(g_.outputs['Position'],t2.inputs['Vector'])
        bp=n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.9; bp.inputs['Distance'].default_value=.12; L.new(t2.outputs['Fac'],bp.inputs['Height']); L.new(bp.outputs[0],b.inputs['Normal'])
    dif=None if CRATER else fetch('forrest_ground_01','Diffuse','2k',ext='jpg')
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
    for i in range(0 if CRATER else int(os.environ.get("GRASS",16000))):
        r=28*math.sqrt(random.random()); a=random.uniform(0,6.283); x,y=r*math.cos(a),r*math.sin(a)
        if CRATER and r<3.0+random.random()*.6: continue
        o=bpy.data.objects.new('g',random.choice(clumps)); C.objects.link(o)
        o.location=(x,y,height(x,y)-.02); o.rotation_euler=(random.uniform(-.1,.1),random.uniform(-.1,.1),random.uniform(0,6.28))
        s=random.uniform(.6,1.25); o.scale=(s,s,s)
def volume(loc,scale,density,color=(.2,.18,.17),emit=0,nscale=2.2,seed=0,ecol=(1,.23,.02),stretch=1):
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
        cr=n.new('ShaderNodeValToRGB'); L.new(d,cr.inputs['Fac'])
        e=cr.color_ramp.elements; e[0].position=.15; e[0].color=(.35,.008,0,1); e[1].position=1; e[1].color=(1,.75,.3,1)
        k=cr.color_ramp.elements.new(.6); k.color=(*ecol,1)
        L.new(cr.outputs['Color'],pv.inputs['Emission Color'])
    L.new(pv.outputs['Volume'],out.inputs['Volume']); o.data.materials.append(m)
    VOLS.append(dict(o=o,loc=o.location.copy(),scale=o.scale.copy(),mp=mp,mpl=Vector(mp.inputs['Location'].default_value),
        dn=pv.inputs['Density'].links[0].from_node,dens=density,
        en=pv.inputs['Emission Strength'].links[0].from_node if emit else None,emit=emit)); return o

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
    o=bpy.data.objects.new('p',l); C.objects.link(o); o.location=loc; return o

ember=mat('ember',(.02,.01,.0),1,(1,.25,.03),25); dirt=mat('dirt',(.045,.03,.018),1)
def scatter(center,spread,n,size,m):
    for i in range(n):
        p=[center[k]+random.gauss(0,spread[k]) for k in range(3)]
        rock(p,random.uniform(.3,1)*size,m) if m is dirt else rock(p,size*random.uniform(.4,1),m)

def flame(head,back,length,width,strength,dens,seed,R0=.34,R1=.84,off=None):
    bpy.ops.mesh.primitive_cube_add(size=2)
    o=bpy.context.object; o.location=head+back*(length*.5-(width*.8 if off is None else off)); o.scale=(width,length*.5,width)
    o.rotation_mode='QUATERNION'; o.rotation_quaternion=(-back).to_track_quat('Y','Z')
    m=bpy.data.materials.new('flame'); m.use_nodes=True; n=m.node_tree.nodes; L=m.node_tree.links; n.remove(n['Principled BSDF'])
    def op(o_,a,b=0):
        k=n.new('ShaderNodeMath'); k.operation=o_
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): k.inputs[i].default_value=v
            else: L.new(v,k.inputs[i])
        return k.outputs[0]
    clamp=lambda v: op('MINIMUM',op('MAXIMUM',v,0),1)
    tc=n.new('ShaderNodeTexCoord'); sp=n.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'],sp.inputs[0])
    x,y,z=sp.outputs
    def noise(scale,sc,detail):
        mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=sc; mp.inputs['Location'].default_value=(seed,seed*2.3,seed*.7); L.new(tc.outputs['Object'],mp.inputs['Vector'])
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=detail; t.inputs['Roughness'].default_value=.7; t.inputs['Distortion'].default_value=1.4
        L.new(mp.outputs[0],t.inputs['Vector']); FLAMES.append((mp,Vector((seed,seed*2.3,seed*.7)),sc[1])); return t.outputs['Fac']
    u=clamp(op('MULTIPLY',op('SUBTRACT',1,y),.5))
    r=op('SQRT',op('ADD',op('MULTIPLY',x,x),op('MULTIPLY',z,z)))
    R=op('ADD',R0,op('MULTIPLY',u,R1-R0))
    shape=op('SUBTRACT',1,op('DIVIDE',r,R))
    turb=op('ADD',op('MULTIPLY',op('SUBTRACT',noise(3.2,(1,1.6,1),8),.5),4.2),op('MULTIPLY',op('SUBTRACT',noise(9,(1,1.2,1),5),.5),2.2))
    d=clamp(op('ADD',shape,turb))
    d=op('MULTIPLY',d,clamp(op('MULTIPLY',op('SUBTRACT',1,r),5)))
    d=op('MULTIPLY',d,clamp(op('MULTIPLY',op('SUBTRACT',1,op('ABSOLUTE',y)),5)))
    heat=clamp(op('MULTIPLY',d,op('SUBTRACT',1.15,u)))
    cr=n.new('ShaderNodeValToRGB'); L.new(heat,cr.inputs['Fac']); e=cr.color_ramp.elements
    e[0].position=.05; e[0].color=(.12,.002,0,1); e[1].position=1; e[1].color=(1,.82,.45,1)
    for pos,c in ((.35,(.75,.04,0,1)),(.65,(1,.27,.01,1))): cr.color_ramp.elements.new(pos).color=c
    pv=n.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value=(.03,.02,.02,1)
    L.new(op('MULTIPLY',d,dens),pv.inputs['Density'])
    L.new(cr.outputs['Color'],pv.inputs['Emission Color'])
    L.new(op('MULTIPLY',op('POWER',heat,2.2),strength),pv.inputs['Emission Strength'])
    L.new(pv.outputs[0],n['Material Output'].inputs['Volume']); o.data.materials.append(m)

def inst(me,loc,sc,rz=None,tilt=0):
    o=bpy.data.objects.new('i',me); C.objects.link(o); o.location=loc; o.scale=(sc,sc,sc)
    o.rotation_euler=(random.uniform(-tilt,tilt),random.uniform(-tilt,tilt),random.uniform(0,6.28) if rz is None else rz); return o
def mesh_of(o):
    C.objects.unlink(o); return o.data
def tube(v,f,p0,p1,r0,r1,n=7):
    ax=(p1-p0).normalized(); u=ax.orthogonal().normalized(); w=ax.cross(u); b=len(v)
    for p,r in ((p0,r0),(p1,r1)):
        for k in range(n):
            a=k/n*6.283; v.append(tuple(p+(u*math.cos(a)+w*math.sin(a))*r))
    f+=[(b+k,b+(k+1)%n,b+n+(k+1)%n,b+n+k) for k in range(n)]
def leaves(v,f,c,spread,n,size):
    for i in range(n):
        p=c+Vector((random.gauss(0,spread),random.gauss(0,spread),random.gauss(0,spread*.7)))
        a=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized()*size; q=a.orthogonal().normalized()*size*.5; b=len(v)
        v+=[tuple(p-a),tuple(p+q),tuple(p+a),tuple(p-q)]; f.append((b,b+1,b+2,b+3))
def tree(k):
    v=[];f=[];lv=[];lf=[]
    def br(p,dirn,ln,r,depth):
        q=p+dirn*ln; tube(v,f,p,q,r,r*.65)
        if depth==0: leaves(lv,lf,q,.35,260,.085); return
        for i in range(3):
            nd_=(dirn*.7+Vector((random.gauss(0,.6),random.gauss(0,.6),random.uniform(.1,.7)))).normalized()
            br(p.lerp(q,random.uniform(.65,1)),nd_,ln*.72,r*.55,depth-1)
    br(Vector((0,0,0)),Vector((0,0,1)),1.7,.17,3)
    a=mesh_of(obj(f'trunk{k}',v,f,mat('bark',(.035,.022,.015),.95))); b=mesh_of(obj(f'leaf{k}',lv,lf,mat('leaf',(.025,.06,.018),.6))); return a,b
def flower(colr):
    v=[];f=[]; h=random.uniform(.38,.62); tube(v,f,Vector((0,0,0)),Vector((.03,0,h)),.006,.004,5)
    me=obj('fl',v,f,mat('stem',(.06,.13,.02),.7)).data
    me.materials.append(mat('petal',colr,.5,colr,.06)); me.materials.append(mat('eye',(.7,.4,.02),.6))
    bm=bmesh.new(); bm.from_mesh(me)
    for i in range(7):
        a=i/7*6.283; ca,sa=math.cos(a),math.sin(a)
        pts=[(.03,0,h),(.03+ca*.045-sa*.02,sa*.045+ca*.02,h+.015),(.03+ca*.085,sa*.085,h+.022),(.03+ca*.045+sa*.02,sa*.045-ca*.02,h+.015)]
        fc=bm.faces.new([bm.verts.new(p) for p in pts]); fc.material_index=1
    fc=bm.faces.new([bm.verts.new((.03+.018*math.cos(i*.785),.018*math.sin(i*.785),h+.02)) for i in range(8)]); fc.material_index=2
    bm.to_mesh(me); bm.free()
    o=C.objects['fl']; o.name='flx'; return mesh_of(o)
def emis(name,colr,st): return mat(name,(0,0,0),1,colr,st)
ember=emis('ember',(1,.25,.03),25); dirt=mat('dirt',(.045,.03,.018),1); stone=mat('stone',(.12,.11,.1),.85)
def scatter(center,spread,n,size,m):
    for i in range(n):
        rock([center[k]+random.gauss(0,spread[k]) for k in range(3)],size*random.uniform(.3,1),m)

CAMY=-14
def wedge(ymin,ymax,pw=1.0):
    y=ymin+(ymax-ymin)*random.random()**pw
    return random.uniform(-1,1)*((y-CAMY)*.75+1), y

if SHOT!='space':
    # far ground and hills
    far=mat('far',(.012,.018,.012),1)
    obj('farplane',[(-900,-900,-1.6 if CRATER else -.7),(900,-900,-1.6 if CRATER else -.7),(900,900,-1.6 if CRATER else -.7),(-900,900,-1.6 if CRATER else -.7)],[(0,1,2,3)],far)
    for k,(dist,hh,colr) in enumerate([(130,9,(.016,.022,.028)),(230,26,(.045,.038,.07))]):
        v=[];f=[];n=240
        for i in range(n+1):
            x=(i/n-.5)*600
            top=hh*(.55+.3*math.sin(x*.031+k*2)+.15*math.sin(x*.083+k)+.04*math.sin(x*.41))
            v+=[(x,dist,-1),(x,dist+8,max(1,top))]
        f=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(n)]
        obj(f'hill{k}',v,f,mat(f'hm{k}',colr,1))

if ENV or CRATER:
    cols=[(.12,.17,.035),(.25,.2,.05),(.06,.11,.025),(.3,.22,.08),(.09,.15,.06),(.18,.21,.04),(.14,.1,.04),(.05,.09,.04)]
    clumps=[clump(i,c) for i,c in enumerate(cols)]
    if CRATER: clumps=[clump(20+i,c) for i,c in enumerate([(.05,.04,.015),(.1,.065,.02),(.012,.01,.008)])]
    NG=int(os.environ.get('GRASS',14000 if ENV else 2500))
    for i in range(NG):
        if ENV: x,y=wedge(-12.5,26,1.7)
        else:
            r=13+17*random.random(); a=random.uniform(0,6.283); x,y=r*math.cos(a),r*math.sin(a)
        inst(random.choice(clumps),(x,y,height(x,y)-.02),random.uniform(.45,1.25),tilt=.13)
    for i in range(1200 if ENV else 0):
        x,y=wedge(-12.5,2,1.3) if ENV else (random.uniform(-6,6),random.uniform(-6,6))
        rock((x,y,height(x,y)),random.uniform(.008,.06)*(1 if random.random()<.96 else 3),stone if ENV else dirt)

if ENV:
    fls=[flower(c) for c in [(.8,.8,.75),(.75,.05,.08),(.8,.5,.02),(.3,.1,.6),(.8,.2,.35)]]
    for c_ in range(30):
        cx,cy=wedge(-11.8,6,1.6); fm=random.choice(fls)
        for i in range(random.randint(3,11)):
            x,y=cx+random.gauss(0,.35),cy+random.gauss(0,.35); inst(fm,(x,y,height(x,y)),random.uniform(.8,1.25),tilt=.2)
    trees=[tree(k) for k in range(3)]
    spots=[(-11,8,1.5),(13,17,1.35),(-22,34,1.2),(20,42,1.3)]+[(random.uniform(-75,75),random.uniform(55,115),random.uniform(.8,1.5)) for _ in range(55)]
    for x,y,sc in spots:
        a,b=random.choice(trees); rz=random.uniform(0,6.28)
        for me in (a,b): inst(me,(x,y,-.3),sc,rz)
    # birds
    bm_=mat('bird',(.004,.004,.006),1)
    for i in range(11):
        c=Vector((-9+i*1.1+random.gauss(0,.5),32+random.gauss(0,4),10+abs(i-5)*.5+random.gauss(0,.4))); w=random.uniform(.6,.95); up=random.uniform(-.1,.45)*w
        obj(f'bird{i}',[tuple(c+Vector(p)) for p in [(0,.12,0),(0,-.14,0),(-w*.5,0,up*.8),(-w,-.08,up),(w*.5,0,up*.8),(w,-.08,up)]],[(0,1,2),(2,1,3),(0,4,1),(4,5,1)],bm_)

if SHOT!='space' and not CRATER:
    # moon
    mm=emis('moon',(.75,.8,.95),1.6); n=mm.node_tree.nodes
    nz=n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=.45; nz.inputs['Detail'].default_value=9
    geo=n.new('ShaderNodeNewGeometry'); mm.node_tree.links.new(geo.outputs['Position'],nz.inputs['Vector'])
    mr=n.new('ShaderNodeMapRange'); mm.node_tree.links.new(nz.outputs['Fac'],mr.inputs['Value'])
    mr.inputs['From Min'].default_value=.38; mr.inputs['From Max'].default_value=.68; mr.inputs['To Min'].default_value=.45; mr.inputs['To Max'].default_value=2
    mm.node_tree.links.new(mr.outputs[0],n['Principled BSDF'].inputs['Emission Strength'])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=9,location=(-190,400,170)); bpy.context.object.data.materials.append(mm)

if SHOT=='distant':
    core=Vector((42,200,52)); rock(core,.32,emis('hot',(1,.7,.35),45))
    d=Vector((.55,.1,.83)).normalized()
    for i in range(14):
        a=core+d*(.3+i*.55); v=[];f=[]; tube(v,f,a,a+d*.55,.22*(1-i/15),.22*(1-(i+1)/15),6)
        obj(f'tail{i}',v,f,emis(f't{i}',(1,.35+.3*(1-i/14),.08),14*(1-i/14)**2+.4))
if SHOT=='impact':
    g=Vector((16,165,0))   # behind the first mountain ridge
    volume(g+Vector((0,0,13)),(17,15,14),.45,(.07,.04,.03),emit=4.5,nscale=2.6)
    volume(g+Vector((0,0,27)),(8,8,13),.4,(.09,.06,.05),emit=1.1,nscale=2.8,seed=3)
    volume(g+Vector((1,0,43)),(17,14,11),.35,(.1,.075,.065),emit=.55,nscale=2.6,seed=5)
    for i in range(7):
        x=(i-3)*9.5; volume(g+Vector((x,random.uniform(-6,6),9+random.uniform(-2,3))),(8,7,8),.3,(.13,.09,.07),emit=.35 if abs(i-3)<2 else 0,seed=i+8)
    for i in range(260):
        a=random.uniform(.15,2.99); r=random.uniform(14,36)
        rock(g+Vector((math.cos(a)*r,random.uniform(-6,6),math.sin(a)*r+6)),random.uniform(.06,.22),ember)
    light(g+Vector((0,-6,22)),260000,(1,.4,.08),6)

if CRATER:
    bpy.ops.import_scene.gltf(filepath=MODEL)
    for o in bpy.context.selected_objects:
        if o.parent is None:
            o.rotation_mode='XYZ'; o.location.z=-.36; o.rotation_euler=(math.radians(-3),math.radians(6),o.rotation_euler.z+math.radians(8))
    cm_=mat('crock',(.1,.048,.028),.92); R_=[]
    for k in range(7):
        bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
        for v in bm.verts: v.co*=random.uniform(.6,1.35)
        me=bpy.data.meshes.new('crock'); bm.to_mesh(me); bm.free(); me.materials.append(cm_); R_.append(me)
    def stone_(x,y,sz):
        o=inst(random.choice(R_),(x,y,height(x,y)+sz*.2),sz,tilt=.8); o.scale=(sz,sz*random.uniform(.7,1.2),sz*random.uniform(.5,.8))
    for i in range(5000):
        r=random.uniform(0,13); a=random.uniform(0,6.283); stone_(r*math.cos(a),r*math.sin(a),random.uniform(.008,.045))
    for i in range(800):
        r=abs(random.gauss(3.2,.75)); a=random.uniform(0,6.283)
        if r>1.5: stone_(r*math.cos(a),r*math.sin(a),random.uniform(.03,.13))
    for i in range(70):
        r=random.uniform(3.9,15); a=random.uniform(0,6.283); stone_(r*math.cos(a),r*math.sin(a),random.uniform(.16,.42))
    for i in range(70):
        a=random.uniform(0,6.283); stone_(math.cos(a)*random.uniform(.9,1.35),math.sin(a)*random.uniform(.6,.95),random.uniform(.04,.11))
    up=Vector((0,0,1))
    for k,ang in enumerate([8,48,112,140,172,214,286,335]):
        a=math.radians(ang); r=3.2+random.uniform(-.2,.2); x,y=r*math.cos(a),r*math.sin(a)
        for j in range(4):
            xx=x+random.gauss(0,.17); yy=y+random.gauss(0,.17); h=random.uniform(.25,.62)
            flame(Vector((xx,yy,height(xx,yy)-.03)),up,h,h*.33,38,2.5,k*5+j,R0=.8,R1=.12,off=0)
        light((x,y,height(x,y)+.45),28,(1,.33,.04),.25)
    hot=emis('lava',(1,.13,.005),3.5)
    for c_ in range(30):
        a=random.uniform(0,6.283); r=random.gauss(3.05,.35); p=Vector((r*math.cos(a),r*math.sin(a),0)); dr=a+1.57
        for i in range(random.randint(4,11)):
            dr+=random.gauss(0,.7); q=p+Vector((math.cos(dr),math.sin(dr),0))*.07
            v=[];f=[]; tube(v,f,Vector((p.x,p.y,height(p.x,p.y)+.012)),Vector((q.x,q.y,height(q.x,q.y)+.012)),.008,.005,4); obj('crk',v,f,hot); p=q
    for i,(x,y) in enumerate([(-3,1.5),(2.9,1.2),(.6,3.4),(-1.6,3),(2.4,-2.2),(-2.8,-1.6),(-.4,1.7)]):
        volume((x,y,1.0),(.55,.55,1.5),.5,(.3,.22,.19),nscale=3.5,seed=i)
    scatter((0,0,1.2),(2.5,2.5,.9),140,.007,ember)
    trees=[tree(k) for k in range(3)]
    for i in range(70):
        x,y=random.uniform(-90,90),random.uniform(55,120)
        if i<4: x,y=[(-17,30),(19,36),(-30,44),(9,62)][i]
        a_,b_=random.choice(trees); sc=random.uniform(.8,1.5); rz=random.uniform(0,6.28)
        for me in (a_,b_): inst(me,(x,y,-.2),sc,rz)
    def area(loc,e,colr,size):
        l=bpy.data.lights.new('a','AREA'); l.energy=e; l.color=colr; l.size=size
        o=bpy.data.objects.new('a',l); C.objects.link(o); o.location=loc; o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    area((8,-2,4.5),900,(1,.55,.3),2.5); area((-6,-5,3),110,(.45,.55,1),3); area((-1,-4,2.6),90,(1,.82,.7),1.5); area((1,4,2.5),160,(1,.35,.1),1.5)

if SHOT=='space':
    base='https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/'
    E_=url(base+'earth_atmos_2048.jpg','earth.jpg')
    R=1000.0; TH=math.radians(35); h_=R/math.cos(TH)-R; EC=Vector((0,0,-(R+h_)))
    def shader(name):
        global n,L
        m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree.nodes; L=m.node_tree.links; return m
    def op(o_,a,b_=0):
        k=n.new('ShaderNodeMath'); k.operation=o_
        for i,v in enumerate((a,b_)):
            if isinstance(v,(int,float)): k.inputs[i].default_value=v
            else: L.new(v,k.inputs[i])
        return k.outputs[0]
    def rg(v,a,c):
        k=n.new('ShaderNodeMapRange'); k.interpolation_type='SMOOTHSTEP'; L.new(v,k.inputs['Value']); k.inputs['From Min'].default_value=a; k.inputs['From Max'].default_value=c; return k.outputs[0]
    def mix(f,a,c):
        k=n.new('ShaderNodeMix'); k.data_type='RGBA'
        for i,v in ((0,f),(6,a),(7,c)):
            if isinstance(v,(int,float)): k.inputs[i].default_value=v
            elif isinstance(v,tuple): k.inputs[i].default_value=(*v,1)
            else: L.new(v,k.inputs[i])
        return k.outputs[2]
    def ns(scale,detail=14,rough=.68,dist=0):
        t=n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=detail; t.inputs['Roughness'].default_value=rough; t.inputs['Distortion'].default_value=dist
        L.new(tc.outputs['Object'],t.inputs['Vector']); return t.outputs['Fac']
    em=shader('earth'); b=n['Principled BSDF']; tc=n.new('ShaderNodeTexCoord')
    land=rg(ns(3.2,15,.62),.54,.57)
    surf=mix(land,(.003,.012,.035),mix(rg(ns(14),.35,.65),(.012,.022,.018),(.085,.06,.035)))
    if E_:
        t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(E_); surf=mix(.18,surf,t.outputs['Color'])
    cloud=op('MULTIPLY',rg(ns(5,15,.72,.9),.46,.66),rg(ns(2.1,6,.6),.34,.56))
    cloud=op('MINIMUM',op('ADD',cloud,op('MULTIPLY',rg(ns(30,8),.55,.75),.25)),1)
    L.new(mix(cloud,surf,(.68,.7,.74)),b.inputs['Base Color'])
    L.new(op('ADD',.22,op('MULTIPLY',op('MAXIMUM',land,cloud),.7)),b.inputs['Roughness'])
    bp=n.new('ShaderNodeBump'); bp.inputs['Distance'].default_value=4; L.new(cloud,bp.inputs['Height']); L.new(bp.outputs[0],b.inputs['Normal'])
    vo=n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value=260; L.new(tc.outputs['Object'],vo.inputs['Vector'])
    city=op('MULTIPLY',op('SUBTRACT',1,rg(vo.outputs['Distance'],.1,.34)),rg(ns(17,6),.55,.68))
    city=op('MULTIPLY',op('MULTIPLY',city,land),op('SUBTRACT',1,cloud))
    lw=n.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value=.5
    haze=op('POWER',lw.outputs['Facing'],6)
    L.new(mix(rg(haze,0,.5),(1,.45,.1),(.08,.3,1)),b.inputs['Emission Color'])
    L.new(op('ADD',op('MULTIPLY',city,14),op('MULTIPLY',haze,1.6)),b.inputs['Emission Strength'])
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=7,radius=1)
    for f_ in bm.faces: f_.smooth=True
    me=bpy.data.meshes.new('earth'); bm.to_mesh(me); bm.free(); me.materials.append(em)
    eo=bpy.data.objects.new('earth',me); C.objects.link(eo); eo.location=EC; eo.scale=(R,R,R); eo.rotation_euler=(math.radians(20),math.radians(35),0)
    v=Vector((0,math.cos(math.radians(39)),-math.sin(math.radians(39))))
    bq=v.dot(EC); t_=bq-math.sqrt(bq*bq-(EC.length_squared-R*R)); nn=(v*t_-EC).normalized(); sd=(v-2*v.dot(nn)*nn).normalized()
    sl=bpy.data.lights.new('s','SUN'); sl.energy=3.2; sl.color=(.95,.95,1); sl.angle=.05
    so=bpy.data.objects.new('s',sl); C.objects.link(so); so.rotation_euler=sd.to_track_quat('Z','Y').to_euler()
    a51=math.radians(52); core=Vector((0,math.cos(a51),-math.sin(a51)))*11
    c40,s40=math.cos(math.radians(40)),math.sin(math.radians(40))
    fwd=Vector((0,c40,-s40)); upc=Vector((0,s40,c40)); rt=Vector((1,0,0))
    rm=shader('meteor'); b=n['Principled BSDF']; b.inputs['Base Color'].default_value=(.035,.018,.01,1); b.inputs['Roughness'].default_value=.9
    tc=n.new('ShaderNodeTexCoord')
    vo=n.new('ShaderNodeTexVoronoi'); vo.feature='DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value=3.2; L.new(tc.outputs['Object'],vo.inputs['Vector'])
    crack=op('MULTIPLY',op('SUBTRACT',1,rg(vo.outputs['Distance'],0,.045)),rg(ns(2.3,6),.5,.68))
    b.inputs['Emission Color'].default_value=(1,.2,.01,1); L.new(op('MULTIPLY',crack,11),b.inputs['Emission Strength'])
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=6,radius=1)
    for q in bm.verts:
        c_=q.co.copy(); cell=mnoise.voronoi(c_*2.4)[0][0]
        q.co=c_*(1+.3*mnoise.fractal(c_*1.6,1,2,6)+.22*(cell-.5))
    me=bpy.data.meshes.new('met'); bm.to_mesh(me); bm.free(); me.materials.append(rm)
    mo=bpy.data.objects.new('met',me); C.objects.link(mo); mo.location=core; mo.scale=(2.1,2.1,2.1)
    back=(-fwd*.8-upc*.6).normalized()
    flame(core+fwd*1.0,back,9,3.7,15,.8,1,R0=.55,R1=.95,off=1.0)
    for k,sx_ in enumerate((-1,1)):
        flame(core+rt*sx_*1.45+upc*.1,(back+rt*sx_*.36).normalized(),7,1.0,30,1.0,4+k,R0=.25,R1=.8)
    for i in range(3):
        volume(core+back*(4+i)+rt*(i-1)*2.6,(2.4,2.4,2.4),.45,(.16,.09,.07),seed=i+20)
    mats=[emis(f'st{i}',c,e) for i,(c,e) in enumerate([((1,.42,.06),9),((1,.2,.01),5),((1,.7,.3),14)])]
    for i in range(520):
        a=random.uniform(0,6.283); rr=random.uniform(1.5,2.3) if i<340 else random.uniform(2.3,6)
        start=core+rt*math.cos(a)*rr*1.1+upc*math.sin(a)*rr*.75+back*random.uniform(-.8,7)
        dirn=(back+(rt*math.cos(a)*1.1+upc*math.sin(a)*.5)*.3).normalized()
        if start.length<4: continue
        ln=random.uniform(.15,.9); w=random.uniform(.004,.016)
        v=[];f=[]; tube(v,f,start,start+dirn*ln*.35,w*.2,w,4); tube(v,f,start+dirn*ln*.35,start+dirn*ln,w,w*.1,4); obj('streak',v,f,random.choice(mats))
    light(core+back*2.5,500,(1,.38,.06),1); light(core+fwd*2.5,900,(1,.35,.05),1)

cam_d=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cam_d); C.objects.link(cam); S.camera=cam
wide=((0,-14,.85),(0,0,3.1),24,(0,-9,.6),4.0)
views={'meadow':wide,'distant':wide,'impact':wide,
       'space':((0,0,0),(0,7.66,-6.43),17,(0,6.8,-8.7),16),
       'reveal':((-.5,-9.0,3.0),(0,0,1.15),36,(0,-.3,0),2.8),
       'hero':((2.7,-5.4,2.0),(0,0,.12),45,(.3,-.5,0),2.8)}
pos,look,lens,focus,fstop=views[SHOT]
cam.location=pos; cam.rotation_euler=(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
cam_d.lens=lens; cam_d.clip_end=10000; cam_d.dof.use_dof=True; cam_d.dof.focus_distance=(Vector(focus)-Vector(pos)).length; cam_d.dof.aperture_fstop=fstop

exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'animate.py'),encoding='utf-8').read(),'animate.py','exec'))
