import numpy as np,trimesh
from shapely.geometry import Point,box
from shapely.affinity import rotate
from shapely.ops import unary_union
U=lambda L:trimesh.boolean.union(L,engine='manifold'); D_=lambda a,b:trimesh.boolean.difference([a]+b,engine='manifold')
D=15.0; w=.186*D+.2; OD=88.0; SEAT=14.0; NOSE=19.0
sock=Point(0,0).buffer(.76*D/2,128)
for k in range(3): sock=sock.union(rotate(box(-D,-w/2,D,w/2),60*k,origin=(0,0)).intersection(Point(0,0).buffer(D/2,128)))
def ex(p,z0,z1):
    if hasattr(p,'geoms'): return trimesh.util.concatenate([ex(q,z0,z1) for q in p.geoms])
    m=trimesh.creation.extrude_polygon(p,z1-z0);m.apply_translation([0,0,z0]);return m
cut=[ex(sock,-1,40),ex(sock.buffer(.35),-1,.6)]
c=lambda r:Point(0,0).buffer(r,180)
# ---- fit gauge
ring=lambda z0,z1:D_(ex(c(OD/2),z0,z1),[ex(c(OD/2-5),z0-1,z1+1)])
R3=lambda p:[ex(rotate(p,120*k,origin=(0,0)),0,0+h) for k in range(3) for h in (H3,)]
H3=3.; sp=R3(box(-4,0,4,OD/2-2)); H3=19.; tb=R3(box(-5,OD/2-7,5,OD/2+5))
tabs=[trimesh.boolean.intersection([t,ring(-.0,19)],engine='manifold') for t in tb]
g=D_(U([ring(0,3),ex(c(22),0,3),ex(c(13),0,SEAT)]+sp+tabs),cut)
# ---- draft fan
H=35.; n=96
prof=[(0,0),(22,0),(21.6,17)]+[(21.5-(21.5-12)*(1-np.cos(a)),17+(H-17)*np.sin(a)) for a in np.linspace(0,np.pi/2,24)[1:]]+[(0,H)]
hub=trimesh.creation.revolve(np.array(prof),sections=180)
def blade(phi,N=40,M=24):
    rs=np.linspace(20,OD/2+1.5,M); rows=[]
    for r in rs:
        s=np.clip((r-22)/(OD/2-22),0,1)
        z0=0.0; z1=19.0-1.5*s
        b1=np.radians(np.interp(s,[0,1],[48,66])); b0=np.radians(np.interp(s,[0,1],[18,56]))
        z=np.linspace(z0,z1,N); t=(z-z0)/(z1-z0); b=b0+(b1-b0)*t
        dth=np.tan(b)/max(r,22); th=np.concatenate([[0],np.cumsum((dth[1:]+dth[:-1])/2*np.diff(z))]); th-=th.mean()
        T=np.interp(s,[0,.15,1],[3.4,2.6,1.8])*np.clip(np.minimum((t+.12)/.3,(1-t+.12)/.3),.4,1)
        hw=T/2/np.cos(b)/r
        rows.append((z,th+phi,hw,r))
    V=[];
    for z,th,hw,r in rows:
        for sg in(1,-1): V.append(np.c_[r*np.cos(th+sg*hw),r*np.sin(th+sg*hw),z])
    V=np.array(V).reshape(M,2,N,3); idx=np.arange(M*2*N).reshape(M,2,N); F=[]
    def q(a,b,c_,d): F.extend([(a,b,c_),(a,c_,d)])
    for i in range(M-1):
        for j in range(N-1):
            q(idx[i,0,j],idx[i+1,0,j],idx[i+1,0,j+1],idx[i,0,j+1]); q(idx[i,1,j],idx[i,1,j+1],idx[i+1,1,j+1],idx[i+1,1,j])
        q(idx[i,0,0],idx[i,1,0],idx[i+1,1,0],idx[i+1,0,0]); q(idx[i,0,N-1],idx[i+1,0,N-1],idx[i+1,1,N-1],idx[i,1,N-1])
    for j in range(N-1):
        q(idx[0,0,j],idx[0,0,j+1],idx[0,1,j+1],idx[0,1,j]); q(idx[M-1,0,j],idx[M-1,1,j],idx[M-1,1,j+1],idx[M-1,0,j+1])
    m=trimesh.Trimesh(V.reshape(-1,3),F,process=True); trimesh.repair.fix_normals(m); assert m.is_watertight and m.volume>0; return m
bl=[blade(2*np.pi*k/9) for k in range(9)]
env=ex(c(OD/2),0,H+5)
f=trimesh.boolean.intersection([U([hub]+bl),env],engine='manifold')
f=D_(f,cut+[ex(c(NOSE/2),SEAT,H+5)])
for n_,m in(('BLB479-Fit-Gauge-v1',g),('BLB479-Fan-v1',f)):
    com=m.center_mass
    print(n_,m.is_watertight,m.body_count,m.extents.round(2),'cm3',round(m.volume/1000,1),'offcentre mm',np.hypot(*com[:2]).round(4))
    m.export(f'stl/{n_}.stl')
