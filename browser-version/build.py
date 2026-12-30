import pyarrow.parquet as pq,os,shapely,json as J,math,random,numpy as np
from shapely import STRtree
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,substring,linemerge
from collections import defaultdict,Counter
random.seed(7);np.random.seed(7)
class json:
    dumps=staticmethod(lambda o,**k:J.dumps(o,default=lambda v:v.item(),**k))
    dump=staticmethod(lambda o,f,**k:J.dump(o,f,default=lambda v:v.item(),**k))
D=os.path.expanduser('~/data/');O='game/data/'
LON,LAT=-73.985,40.758;KX=math.cos(math.radians(LAT))*111320;KY=111050
def g(t,cols=None):return pq.read_table(D+t+'.pq',columns=cols).to_pylist()
def loc(w):
    return shapely.transform(shapely.from_wkb(w),lambda c:np.column_stack([(c[:,0]-LON)*KX,-(c[:,1]-LAT)*KY]))
def polys(ge):return [p for p in shapely.get_parts(ge).tolist() if p.geom_type=='Polygon'] if ge.geom_type!='Polygon' else [ge]
W=box(-4300,-14100,7200,7400)
land={}
for r in g('division_area'):
    if r['subtype']=='county' and r['class']=='land':land[r['names']['primary']]=shapely.make_valid(loc(r['geometry'])).intersection(W)
wu=[]
for r in g('water',['class','subtype','geometry']):
    if r['subtype'] in('river','ocean','canal','physical','water') and r['class'] in('river','ocean','bay','tidal_channel','water','canal','basin'):
        q=loc(r['geometry'])
        if 'Polygon' in q.geom_type and q.area>3000:wu.append(shapely.make_valid(q).intersection(W))
WU=unary_union(wu);dry=polys(W.difference(WU));MAN=next(p for p in dry if p.contains(Point(0,0)))
MAN=Polygon(MAN.exterior)
ny=[MAN]+[p for p in dry if p is not MAN and p.area>4000 and not MAN.contains(p.representative_point())]
print('NY parts',[round(p.area/1e6,2) for p in ny],[tuple(map(round,p.bounds)) for p in ny])
piers=[p for r in g('infrastructure',['class','geometry']) if r['class']=='pier' for p in polys(loc(r['geometry'])) if p.geom_type=='Polygon']
piers=[p for p in piers if p.is_valid and p.distance(MAN)<40 and p.area>150]
MANP=unary_union([MAN]+[p.buffer(.3) for p in piers]);MANB=MANP.buffer(3)
shapely.prepare(MANB);shapely.prepare(MAN)
def ring(c,tx,ty):
    o=[];px=py=0
    for x,y in c[:-1]:
        X=round((x-tx)*10);Y=round((y-ty)*10);o+= [X-px,Y-py];px,py=X,Y
    return o
T=250
tiles=defaultdict(lambda:dict(b=[],p=[],g=[]))
key=lambda x,y:(math.floor(x/T),math.floor(y/T))
names=[];nidx={}
def nm(s):
    if not s:return -1
    if s not in nidx:nidx[s]=len(names);names.append(s)
    return nidx[s]
# ---------- roads
VC=dict(motorway=0,trunk=1,primary=2,secondary=3,tertiary=4,residential=5,unclassified=5,living_street=5,service=6)
CROSS={'Brooklyn Bridge':(41,8),'Manhattan Bridge':(41,11),'Williamsburg Bridge':(41,11),'Queensboro Bridge':(40,11),'George Washington Bridge Upper Level':(64,16),'Robert F. Kennedy Bridge':(30,11),'Willis Avenue Bridge':(9,8),'Third Avenue Bridge':(9,9),'Madison Avenue Bridge':(9,8),'145th Street Bridge':(9,8),'Macombs Dam Bridge':(9,8),'Alexander Hamilton Bridge':(30,14),'Washington Bridge':(38,11),'University Heights Bridge':(9,7),'Broadway Bridge':(9,8),'Henry Hudson Bridge':(43,9)}
segs=[];cross=defaultdict(list);tun=[];paths=[]
for r in g('segment',['names','subtype','class','subclass','connectors','road_flags','access_restrictions','geometry']):
    if r['subtype']!='road':continue
    n=(r['names'] or {}).get('primary');fl=[x for q in (r['road_flags'] or []) for x in q['values']]
    ge=loc(r['geometry'])
    if n in CROSS and r['class'] not in('footway','cycleway','path','steps','service','pedestrian'):cross[n].append(ge);continue
    if n and 'George Washington Bridge' in n:continue
    if 'is_tunnel' in fl and n and 'unnel' in n and 'Park Ave' not in n and '1st Ave' not in n:tun.append((n,ge));continue
    if 'is_tunnel' in fl:continue
    c=VC.get(r['class'])
    if c is None:
        if r['class'] in('footway','path','cycleway','pedestrian','steps') and r['subclass'] not in('sidewalk','crosswalk') and 'is_indoor' not in fl and 'is_bridge' not in fl:paths.append((r['class'],ge))
        continue
    if not MANB.intersects(ge) or not MANB.contains(ge.interpolate(.5,normalized=True)):continue
    ow=0
    for a in r['access_restrictions'] or []:
        w=a['when'] or {}
        if a['access_type']=='denied' and not w.get('mode') and not w.get('vehicle') and not w.get('during'):
            if w.get('heading')=='backward':ow=1
            if w.get('heading')=='forward':ow=-1
    segs.append((n,c,ow,r['connectors'],ge,'is_bridge' in fl))
print('segs',len(segs),'cross',{k:len(v) for k,v in cross.items()},'tun',len(tun))
use=Counter()
for s in segs:
    for c in s[3]:use[c['connector_id']]+=1
    use[s[3][0]['connector_id']]+=1;use[s[3][-1]['connector_id']]+=1
nodes={};npos=[];E=[]
for n,c,ow,cs,ge,br in segs:
    L=ge.length;cs=[x for x in sorted(cs,key=lambda x:x['at']) if use[x['connector_id']]>=2 or x['at'] in(0,1)]
    for a,b in zip(cs,cs[1:]):
        if b['at']-a['at']<1e-4:continue
        p=substring(ge,a['at'],b['at'],normalized=True).simplify(.25)
        if p.geom_type!='LineString' or p.length<.8:continue
        i=[]
        for q,pt in((a,p.coords[0]),(b,p.coords[-1])):
            if q['connector_id'] not in nodes:nodes[q['connector_id']]=len(npos);npos.append(pt)
            i.append(nodes[q['connector_id']])
        E.append(dict(n=n,c=c,ow=ow,a=i[0],b=i[1],g=p,br=br))
print('edges',len(E),'nodes',len(npos))
# ---------- buildings
B=[]
cols=['id','names','height','min_height','is_underground','num_floors','subtype','class','facade_color','facade_material','roof_shape','roof_height','geometry','has_parts']
allb=g('building',cols)
far=[]
for r in allb:
    if r['is_underground'] or r['class']=='roof':continue
    ge=loc(r['geometry'])
    if not MAN.intersects(ge.centroid):
        c=ge.centroid
        d=c.distance(MAN);h=r['height'] or 0
        if d<2600 and (h>=22 or (d<700 and h>9 and ge.area>500)) and ge.area>120:far.append((ge,h))
        continue
    for p in polys(ge):
        q=p.simplify(.25)
        if q.geom_type!='Polygon' or not q.is_valid or q.area<14:continue
        B.append(dict(r=r,g=shapely.geometry.polygon.orient(q)))
ids=defaultdict(list)
for i,b in enumerate(B):ids[b['r']['id']].append(i)
parts=[]
cols2=['building_id','height','min_height','is_underground','num_floors','facade_color','facade_material','roof_shape','roof_height','geometry']
hasp=set()
for r in g('building_part',cols2):
    if r['is_underground'] or r['building_id'] not in ids:continue
    for p in polys(loc(r['geometry'])):
        q=p.simplify(.2)
        if q.geom_type=='Polygon' and q.is_valid and q.area>1:parts.append(dict(r=r,g=shapely.geometry.polygon.orient(q)));hasp.add(r['building_id'])
# keep parts only when they cover most of the outline
cov=defaultdict(float)
for p in parts:
    if (p['r']['min_height'] or 0)<8:cov[p['r']['building_id']]+=p['g'].area
hasp={i for i in hasp if cov[i]>.6*sum(B[j]['g'].area for j in ids[i])}
parts=[p for p in parts if p['r']['building_id'] in hasp]
print('buildings',len(B),'parts',len(parts),'far',len(far))
G=np.array([b['g'] for b in B]);bt=STRtree(G)
# road widths
rl=[e for e in E if e['c']<6];RG=np.array([e['g'] for e in rl]);rt=STRtree(RG)
def limit(p,ux,uy,e,L=36):
    ray=LineString([p,(p[0]+ux*L,p[1]+uy*L)]);d=L;P=Point(p)
    for j in bt.query(ray,'intersects'):
        q=ray.intersection(G[j]).distance(P);
        if q>1.5:d=min(d,q)
    m=False
    for j in rt.query(ray,'intersects'):
        o=rl[j]
        if o is e:continue
        x=RG[j].intersection(ray)
        q=x.distance(P)
        if q<2.5 or q>d:continue
        c=RG[j].coords;vx,vy=c[-1][0]-c[0][0],c[-1][1]-c[0][1];l=math.hypot(vx,vy) or 1
        if abs(vx*ux+vy*uy)/l<.35:d=q;m=True
    return (d/2-.6 if m else d-max(2.6,min(6,d*.42)))
LIM={0:(5,6.6),1:(5,8),2:(4.6,11),3:(4.6,11),4:(4.2,8),5:(3.6,5.6)}
for e in E:
    if e['c']==6:e['w']=2.3;continue
    L=e['g'].length;v=[]
    for f in(.2,.4,.6,.8):
        p=e['g'].interpolate(f,normalized=True);q=e['g'].interpolate(min(L,f*L+.5));dx,dy=q.x-p.x,q.y-p.y;l=math.hypot(dx,dy)
        if l<1e-6:continue
        dx/=l;dy/=l;v.append(min(limit((p.x,p.y),-dy,dx,e),limit((p.x,p.y),dy,-dx,e)))
    a,b=LIM[e['c']];e['w']=max(a,min(b,float(np.median(v)) if v else a))
# smooth widths by street name
byn=defaultdict(list)
for i,e in enumerate(E):
    if e['n'] and e['c']<6:byn[(e['n'],e['c'])].append(i)
for k,l in byn.items():
    cs=np.array([E[i]['g'].interpolate(.5,normalized=True).coords[0] for i in l]);ws=np.array([E[i]['w'] for i in l]);ls=np.array([E[i]['g'].length for i in l])
    for j,i in enumerate(l):
        d=np.hypot(*(cs-cs[j]).T);m=d<320;o=np.argsort(ws[m]);c=np.cumsum(ls[m][o]);E[i]['w2']=ws[m][o][np.searchsorted(c,c[-1]/2)]
for e in E:e['w']=e.get('w2',e['w'])
deg=defaultdict(list)
for i,e in enumerate(E):
    if e['c']<6:deg[e['a']].append((i,0));deg[e['b']].append((i,1))
def dr(e,end):
    c=e['g'].coords;p,q=(c[0],c[1]) if end==0 else (c[-1],c[-2]);l=math.hypot(q[0]-p[0],q[1]-p[1]) or 1
    return (q[0]-p[0])/l,(q[1]-p[1])/l
for e in E:e['t']=[0,0]
for n,l in deg.items():
    if len(l)<3:continue
    for i,s in l:
        d=dr(E[i],s);t=0
        for j,s2 in l:
            if (j,s2)==(i,s):continue
            d2=dr(E[j],s2);cr=abs(d[0]*d2[1]-d[1]*d2[0])
            if cr>.45:t=max(t,E[j]['w']/cr*.96)
        E[i]['t'][s]=min(t,E[i]['g'].length*.8)
# signals at osm nodes
infra=g('infrastructure',['class','geometry','subtype']);sig=[]
PT=dict(street_lamp=1,fire_hydrant=2,bench=3,bus_stop=4,waste_basket=5,post_box=6,subway_entrance=7,bicycle_rental=8,subway_station=7)
nx=np.array(npos);
from scipy.spatial import cKDTree
kt=cKDTree(nx);signode=set();props=[]
for r in infra:
    if r['class'] in PT or r['class']=='traffic_signals':
        p=loc(r['geometry']).centroid
        if not MAN.contains(p):continue
        if r['class']=='traffic_signals':
            for j in kt.query_ball_point((p.x,p.y),16):
                if len(deg.get(j,[]))>=3:signode.add(j)
        elif PT[r['class']]!=1:props.append((PT[r['class']],p.x,p.y))
print('signal nodes',len(signode),Counter(p[0] for p in props))
for i,e in enumerate(E):
    c=[v for p in e['g'].coords for v in p];e['pts']=c
with open(O+'roads.json','w') as f:
    f.write('[\n');f.write(json.dumps([[round(v,1) for v in p] for p in npos],separators=(',',':'))+',\n')
    f.write(json.dumps(sorted(signode),separators=(',',':')))
    for e in E:
        o=[nm(e['n']),e['c'],round(e['w'],1),e['ow'],e['a'],e['b'],round(e['t'][0],1),round(e['t'][1],1)];px=py=0
        for k in range(0,len(e['pts']),2):
            X=round(e['pts'][k]*10);Y=round(e['pts'][k+1]*10);o+=[X-px,Y-py];px,py=X,Y
        f.write(',\n'+json.dumps(o,separators=(',',':')))
    f.write('\n]')
# ---------- neighbourhoods
H=[l.split('|') for l in '''Battery Park City|40.7115|-74.0156|0
Financial District|40.7075|-74.0095|0
Tribeca|40.7180|-74.0085|1
Chinatown|40.7155|-73.9975|2
Little Italy|40.7193|-73.9973|2
Two Bridges|40.7115|-73.9945|2
Lower East Side|40.7155|-73.9850|2
SoHo|40.7235|-74.0010|1
Nolita|40.7225|-73.9950|2
Hudson Square|40.7265|-74.0080|1
West Village|40.7345|-74.0055|3
Greenwich Village|40.7325|-73.9985|3
NoHo|40.7285|-73.9930|1
East Village|40.7270|-73.9840|2
Alphabet City|40.7255|-73.9785|2
Meatpacking District|40.7405|-74.0075|1
Chelsea|40.7465|-74.0015|3
Flatiron District|40.7405|-73.9905|1
Gramercy|40.7370|-73.9845|3
Stuyvesant Town|40.7315|-73.9775|4
Kips Bay|40.7420|-73.9785|4
Murray Hill|40.7480|-73.9775|5
Koreatown|40.7477|-73.9868|0
Garment District|40.7535|-73.9905|1
Hudson Yards|40.7545|-74.0020|0
Hell's Kitchen|40.7640|-73.9925|2
Times Square|40.7580|-73.9855|0
Midtown East|40.7550|-73.9720|0
Turtle Bay|40.7535|-73.9680|5
Sutton Place|40.7580|-73.9620|5
Midtown North|40.7625|-73.9800|0
Lincoln Square|40.7740|-73.9845|5
Upper West Side|40.7870|-73.9760|5
Central Park|40.7690|-73.9750|5
Central Park|40.7820|-73.9660|5
Central Park|40.7950|-73.9560|5
Lenox Hill|40.7665|-73.9600|5
Upper East Side|40.7735|-73.9620|5
Yorkville|40.7765|-73.9510|5
Carnegie Hill|40.7845|-73.9550|5
Manhattan Valley|40.7975|-73.9670|3
Morningside Heights|40.8090|-73.9625|5
East Harlem|40.7960|-73.9400|2
Harlem|40.8100|-73.9470|3
Harlem|40.8190|-73.9430|3
Manhattanville|40.8165|-73.9555|2
Hamilton Heights|40.8245|-73.9480|3
Sugar Hill|40.8290|-73.9430|3
Washington Heights|40.8410|-73.9390|6
Washington Heights|40.8500|-73.9340|6
Hudson Heights|40.8515|-73.9385|6
Inwood|40.8670|-73.9215|6
Marble Hill|40.8760|-73.9105|6'''.split('\n')]
HX=np.array([[(float(h[2])-LON)*KX,-(float(h[1])-LAT)*KY] for h in H]);HT=[int(h[3]) for h in H];hk=cKDTree(HX)
# ---------- building use from real places
RULE=[('hospital',3),('police_station',4),('fire_station',5),('pharmacy_and_drug_store',1),('gas_station',6),('hardware_home_and_garden_store',7),('sporting_goods_store',8),('food_and_beverage_store',2),('convenience_store',2),('grocery_store',2),('hotel',9),('christian_place_of_worship',10),('jewish_place_of_worship',10),('museum',11),('bank_or_credit_union',12),('bar',13),('electronics_store',14),('fashion_and_apparel_store',15),('coffee_shop',16),('cafe',16),('fast_food_restaurant',17),('restaurant',17),('casual_eatery',17),('laundry_service',18),('gym',19),('elementary_school',20),('high_school',20),('college_university',20)]
RP={c:(i,u) for i,(c,u) in enumerate(RULE)}
best={}
pl=[];pk=[]
for r in g('place',['geometry','basic_category','confidence','operating_status']):
    if r['basic_category'] in RP and (r['confidence'] or 0)>.5 and r['operating_status']!='permanently_closed':
        pl.append(r['geometry']);pk.append(RP[r['basic_category']])
PP=loc(np.array(pl));m=shapely.contains(MANB,PP);PP=PP[m];pk=[k for k,q in zip(pk,m) if q]
a,b=bt.query_nearest(PP,max_distance=9,all_matches=False)
for i,j in zip(a,b):
    if pk[i][1]==3 and G[j].area<900:continue
    if pk[i][1]==11 and G[j].area<800:continue
    if j not in best or pk[i]<best[j]:best[j]=pk[i]
print('uses',Counter(v[1] for v in best.values()))
# ---------- edges: party walls + street fronts
ep=[];eo=[];
for i,b in enumerate(B):
    c=np.array(b['g'].exterior.coords);d=c[1:]-c[:-1];l=np.hypot(d[:,0],d[:,1]);l[l==0]=1
    n=np.column_stack([d[:,1]/l,-d[:,0]/l]) # outward for ccw in this frame
    mid=(c[1:]+c[:-1])/2;b['L']=l;b['ef']=np.zeros(len(l),int);b['mid']=mid;b['n']=n
    for k in range(len(l)):ep.append((*mid[k],*n[k],l[k]));eo.append((i,k))
ep=np.array(ep);chk=G[0].contains(Point(ep[0,0]+ep[0,2]*.3,ep[0,1]+ep[0,3]*.3));print('outward normal wrong?',chk)
pts=shapely.points(ep[:,:2]+ep[:,2:4]*.9)
q,j=bt.query(pts,'within')
for a,bb in zip(q,j):
    i,k=eo[a]
    if bb!=i:B[i]['ef'][k]=1
st=shapely.points(ep[:,:2]+ep[:,2:4]*.4)
(q,j),dist=rt.query_nearest(st,max_distance=32,all_matches=False,return_distance=True)
near=shapely.line_interpolate_point(RG[j],shapely.line_locate_point(RG[j],st[q]))
v=shapely.get_coordinates(near)-ep[q,:2];vl=np.hypot(v[:,0],v[:,1]);ok=((v*ep[q,2:4]).sum(1)/np.maximum(vl,.01)>.72)&(ep[q,4]>2.2)
q=q[ok];ln=shapely.linestrings(np.stack([shapely.get_coordinates(st[q]),shapely.get_coordinates(near[ok])],1));vl=vl[ok]
hit=set(bt.query(ln,'intersects')[0].tolist())
for z,a in enumerate(q):
    i,k=eo[a]
    if z in hit or B[i]['ef'][k]==1:continue
    B[i]['ef'][k]=2;s=ep[a,4]*(1 if ep[a,4]<30 else .9)-vl[z]*.3
    if s>B[i].get('ds',-99):B[i]['ds']=s;B[i]['dk']=k
print('with door',sum('dk' in b for b in B))
def hx(c):
    try:return int(c[1:7],16)
    except:return -1
def style(b,h,hood,area,u):
    r=b['r'];m=r.get('facade_material');t=HT[hood];x=random.random();cl=r.get('class');n=len(b['L'])
    if m=='glass':return 4
    if u==10:return 5
    if u==4 or u==20:return 7 if x<.5 else 3
    if h>75:
        return (4 if x<.62 else 5) if t==0 else (4 if x<.35 else (3 if x<.65 else 2))
    if t in(1,) and h<50:return 6 if x<.55 else 7
    if t==0:return 5 if x<.45 else(4 if x<.65 else 2)
    if t==4:return 8
    if h<16.5 and t in(3,5) and area<330:return 1
    if h<26:return 0 if x<.8 else (1 if t in(3,5) else 7)
    if area>650 and h>28 and h<65 and n>=10 and t in(2,3,6,4) and x<.7:return 8
    if h<75:return 2 if x<(.7 if t in(5,6) else .4) else 3
    return 3
use_i=lambda j:best[j][1] if j in best else 0
def put(ge,h,base,sty,u,col,fl,dk,name,ef,rs,rh):
    c=ge.representative_point();k=key(c.x,c.y);tx,ty=k[0]*T,k[1]*T
    rs_=[ring(ge.exterior.coords,tx,ty)]+[ring(i.coords,tx,ty) for i in ge.interiors if Polygon(i).area>45]
    tiles[k]['b'].append([round(h*10),round(base*10),sty,u,col,fl,dk,name,rs,round(rh*10),''.join(map(str,ef)),*rs_])
RS=dict(pyramidal=1,dome=2,onion=2,hipped=3,gabled=3,round=3,mansard=3,skillion=0)
idst={}
for i,b in enumerate(B):
    r=b['r'];ar=b['g'].area;ce=b['g'].centroid;_,hd=hk.query((ce.x,ce.y));h=r['height'] or (r['num_floors'] or 0)*3.4 or (4 if ar<60 else 12+random.random()*5)
    h=max(3,h);u=use_i(i);sty=style(b,h,hd,ar,u);b['h']=h;b['sty']=sty
    gh=r['id'] in hasp;idst[r['id']]=(sty,h)
    n=(r['names'] or {}).get('primary');ef=b['ef']
    fl=(1 if gh else 0)
    put(b['g'],h,0,sty,u,hx(r['facade_color'] or ''),fl,b.get('dk',-1),nm(n),ef,RS.get(r['roof_shape'],0),r['roof_height'] or 0)
for p in parts:
    r=p['r'];s,h0=idst[r['building_id']];h=r['height'] or (r['num_floors'] or 0)*3.6 or h0;base=r['min_height'] or 0
    if h-base<.3:continue
    m=r['facade_material'];s={'glass':4,'brick':2 if h>26 else 0,'stone':5,'concrete':5,'metal':4}.get(m,s)
    put(p['g'],h,base,s,0,hx(r['facade_color'] or ''),2,-1,-1,[0]*(len(p['g'].exterior.coords)-1),RS.get(r['roof_shape'],0),r['roof_height'] or 0)
# ---------- green, water, paths
green=[]
def addg(kind,ge):
    ge=shapely.make_valid(ge).intersection(MANP)
    if ge.is_empty:return
    x0,y0,x1,y1=ge.bounds
    for i in range(math.floor(x0/T),math.floor(x1/T)+1):
        for j in range(math.floor(y0/T),math.floor(y1/T)+1):
            c=ge.intersection(box(i*T,j*T,i*T+T,j*T+T)) if (x1-x0>T or y1-y0>T or i!=math.floor(x1/T) or j!=math.floor(y1/T)) else ge
            for p in polys(c) if c.geom_type!='LineString' else []:
                if p.geom_type!='Polygon':continue
                p=p.simplify(.4)
                if p.geom_type=='Polygon' and p.area>12:tiles[(i,j)]['g'].append([kind]+[ring(q.coords,i*T,j*T) for q in [p.exterior,*[z for z in p.interiors if Polygon(z).area>12]]])
KG=dict(park=1,grass=1,garden=1,cemetery=1,grave_yard=1,dog_park=5,recreation_ground=1,meadow=1,pitch=3,playground=4,pedestrian=2,plaza=2,golf=1,flowerbed=1,schoolyard=2,track=4)
parks=[];lu=[]
for r in g('land_use',['class','names','geometry']):
    k=KG.get(r['class'])
    if not k:continue
    ge=loc(r['geometry'])
    if 'Polygon' in ge.geom_type and MANP.intersects(ge):
        lu.append((k,ge,r['class']))
        if r['class']=='park' and ge.area>1500:parks.append(shapely.make_valid(ge))
lu.sort(key=lambda q:-q[1].area)
for k,ge,c in lu:addg(k,ge)
PK=unary_union(parks);shapely.prepare(PK);woods=[]
for r in g('land',['class','geometry']):
    if r['class'] in('wood','forest','scrub','bare_rock'):
        ge=loc(r['geometry'])
        if 'Polygon' in ge.geom_type and MAN.intersects(ge):
            ge=shapely.make_valid(ge)
            if r['class']=='bare_rock':addg(6,ge)
            else:addg(1,ge);woods.append(ge)
    elif r['class']=='tree':
        p=loc(r['geometry'])
        if MANP.contains(p):props.append((0,p.x,p.y))
wat=[]
for r in g('water',['class','subtype','geometry','names']):
    ge=loc(r['geometry'])
    if 'Polygon' in ge.geom_type and r['class'] in('water','pond','basin','reservoir','lake') and MAN.contains(ge.centroid) and ge.area<6e5:addg(7,ge);wat.append(ge)
WA=unary_union(wat)
# ---------- props supplement
RB=[ (e['g'],e['w']) for e in rl]
tp=[(x,y) for t,x,y in props if t==0];tk=cKDTree(np.array(tp));print('osm trees',len(tp))
WD=unary_union(woods);
new=[]
for w in woods:
    x0,y0,x1,y1=w.bounds;n=int((x1-x0)*(y1-y0)/75);shapely.prepare(w)
    pp=np.column_stack([np.random.uniform(x0,x1,n),np.random.uniform(y0,y1,n)]);m=shapely.contains_xy(w,pp[:,0],pp[:,1])
    for x,y in pp[m]:
        if tk.query((x,y))[0]>4:new.append((x,y))
bi=0
for e in rl:
    L=e['g'].length;s0=e['t'][0]+4;s1=L-e['t'][1]-4
    for side in(-1,1):
        s=s0+(random.random()*6 if side<0 else 16)
        while s<s1:
            p=e['g'].interpolate(s);q=e['g'].interpolate(min(L,s+.4));dx,dy=q.x-p.x,q.y-p.y;l=math.hypot(dx,dy) or 1
            x=p.x-dy/l*side*(e['w']+.75);y=p.y+dx/l*side*(e['w']+.75)
            bi+=1
            if bi%4==1:props.append((1,x,y,math.atan2(dx*side/l*-1,-dy*side/l*-1)))
            elif e['c']>=2 and random.random()<(.42 if e["c"]>=4 else .14) and tk.query((x,y))[0]>6.5:new.append((x,y))
            s+=8.5
print('added trees',len(new))
props+=[(0,x,y) for x,y in new]
P=shapely.points([(p[1],p[2]) for p in props]);bad=set(bt.query(P,'dwithin',distance=.6)[0].tolist())
(q,j)=rt.query_nearest(P,max_distance=12,all_matches=False)
rd=shapely.distance(P[q],RG[j]);rw=np.array([e['w'] for e in rl])
for a,d,k in zip(q,rd,j):
    if d<rw[k]+.35 and props[a][0]!=8:bad.add(int(a))
bad|=set(np.nonzero(shapely.contains(WA,P))[0].tolist())
for i,p in enumerate(props):
    if i in bad or not MANP.contains(P[i]):continue
    k=key(p[1],p[2]);tiles[k]['p'].append([p[0],round((p[1]-k[0]*T)*10),round((p[2]-k[1]*T)*10)]+([round(p[3]*100)] if len(p)>3 else []))
np_=0
for c,ge in paths:
    m=ge.interpolate(.5,normalized=True)
    if not PK.contains(m):continue
    for q in shapely.get_parts(ge.simplify(.5)).tolist():
        k=key(*q.interpolate(.5,normalized=True).coords[0]);cc=list(q.coords)
        tiles[k]['g'].append([8 if c!='cycleway' else 9]+[ring(cc+[cc[0]],k[0]*T,k[1]*T)]);np_+=1
print('paths',np_)
with open(O+'tiles.json','w') as f:
    f.write('[\n'+',\n'.join(json.dumps([k[0],k[1],v['b'],v['p'],v['g']],separators=(',',':')) for k,v in sorted(tiles.items()))+'\n]')
# ---------- far buildings & land
fo=[];DRY=unary_union(ny[1:]);shapely.prepare(DRY)
for ge,h in far:
    m=ge.minimum_rotated_rectangle
    if m.geom_type!='Polygon' or not DRY.contains(ge.centroid):continue
    c=list(m.exterior.coords);fo.append([round(v) for v in(*c[0],*c[1],*c[2])]+[round(h)])
def rr(p,t):
    p=p.simplify(t);return [[round(v,1) for q in r.coords[:-1] for v in q] for r in [p.exterior,*[i for i in p.interiors if Polygon(i).area>5000]]]
polyM=[rr(p,.6) for p in polys(MANP) if p.area>400]
other=[rr(p,5) for p in ny[1:]]
# ---------- crossings
cr=[]
for n,l in cross.items():
    m=unary_union(l);m=linemerge(m) if m.geom_type!="LineString" else m;ls=shapely.get_parts(m).tolist();q=max(ls,key=lambda z:z.length)
    # stitch end to end pieces roughly collinear
    allc=np.concatenate([np.array(z.coords) for z in ls]);cen=allc.mean(0);u,s,vt=np.linalg.svd(allc-cen,full_matrices=False);t=(allc-cen)@vt[0]
    a,b=allc[t.argmin()],allc[t.argmax()]
    if n!='Robert F. Kennedy Bridge' and n!='Macombs Dam Bridge':
        # centre line: average in bins
        N=max(6,int((t.max()-t.min())/60));pp=[]
        dens=np.concatenate([np.array([z.interpolate(d).coords[0] for d in np.arange(0,z.length,4)]).reshape(-1,2) for z in ls]);td=(dens-cen)@vt[0]
        for i in range(N+1):
            c=t.min()+(t.max()-t.min())*i/N;mm=abs(td-c)<40
            if mm.any():pp.append(dens[mm].mean(0).tolist())
    else:pp=[list(c) for c in q.simplify(1).coords]
    if Point(pp[0]).distance(MAN)>Point(pp[-1]).distance(MAN):pp=pp[::-1]
    ln=LineString(pp);cr.append(dict(n=n,h=CROSS[n][0],w=CROSS[n][1],p=[round(v,1) for c in pp for v in c]));print(n,round(ln.length),'first in MAN',MAN.contains(Point(pp[0])),MAN.contains(Point(pp[-1])),'spread',round(float(s[1]/len(allc)**.5),1))
tp=[]
for n,ge in tun:
    q=[c for c in(ge.coords[0],ge.coords[-1])]
    for c in q:
        if MAN.contains(Point(c)):tp.append([n,round(c[0],1),round(c[1],1)])
print(tp)
json.dump(dict(names=names,land=polyM,other=other,far=fo,cross=cr,tunnels=tp,hoods=[[h[0],round(HX[i][0]),round(HX[i][1]),HT[i]] for i,h in enumerate(H)]),open(O+'meta.json','w'),separators=(',',':'))
print('tiles',len(tiles),[(f,os.path.getsize(O+f)//1024) for f in('tiles.json','roads.json','meta.json')])
