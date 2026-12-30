// Every surface in the city. Brick, glass, rooms behind windows, asphalt and grass are all drawn by these shaders, so there are no texture downloads.
import * as THREE from 'three';

export const U = {
  uTime: { value: 0 }, uNight: { value: 0 }, uPower: { value: 1 }, uCollapse: { value: 0 }, uActive: { value: -1 }, uDoor: { value: new THREE.Vector4(1e6, 1e6, 0, 1) }, uDoorOpen: { value: 0 }, uWet: { value: 0 },
};
const NOISE = `
float h11(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
float h21(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return vn(p)*.5+vn(p*2.13+7.)*.27+vn(p*4.7+3.)*.15+vn(p*9.8)*.08;}
uniform float uTime,uNight,uPower,uCollapse,uActive,uDoorOpen,uWet;uniform vec4 uDoor;
`;
function patch(mat, { vHead = '', vMain = '', fHead = '', fColor = '', fRough = '', fNormal = '', fEmis = '', uniforms = {} }) {
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, U, uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;' + vHead)
      .replace('#include <project_vertex>', '#include <project_vertex>\nvec4 wq=vec4(transformed,1.);\n#ifdef USE_INSTANCING\nwq=instanceMatrix*wq;\n#endif\nvW=(modelMatrix*wq).xyz;' + vMain);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;' + NOISE + fHead)
      .replace('#include <color_fragment>', '#include <color_fragment>\nfloat xR=roughness,xM=metalness;vec3 xE=vec3(0.),xN=vec3(0.);' + fColor)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=xR;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=xM;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal=normalize(normal+mat3(viewMatrix)*xN);' + fNormal)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance+=xE;' + fEmis);
  };
  mat.customProgramCacheKey = () => vHead.length + '|' + vMain.length + '|' + fHead.length + '|' + fColor.length + '|' + fEmis.length + '|' + fNormal.length;
  return mat;
}

// ---------------------------------------------------------------- building walls
export const facade = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .88, metalness: 0 }), {
  vHead: `attribute vec4 aF;attribute vec4 aG;flat varying vec4 vG;varying vec4 vF;varying vec3 vWN;`,
  vMain: `vF=aF;vG=aG;vWN=normal;`,
  fHead: `flat varying vec4 vG;varying vec4 vF;varying vec3 vWN;
bool isRetail(float u){return u>.5&&u!=3.&&u!=4.&&u!=5.&&u!=9.&&u!=10.&&u!=11.&&u!=20.;}
float brick(vec2 p,out float id){p/=vec2(.215,.075);float r=floor(p.y);p.x+=.5*mod(r,2.);vec2 c=floor(p),f=fract(p);id=h21(c);vec2 w=fwidth(p);
 float m=smoothstep(0.,.06+w.x,f.x)*smoothstep(0.,.14+w.y,f.y);return mix(m,.86,clamp(max(w.x,w.y)*1.3-.25,0.,1.));}
// A room drawn behind each window: walls, ceiling, floor, furniture and light, found by tracing the view ray into a box.
vec3 room(vec2 p,vec2 hs,vec3 rd,float dep,float sd,float lit,float shop){
 vec3 ir=1./rd;float tx=(sign(rd.x)*hs.x-p.x)*ir.x,ty=(sign(rd.y)*hs.y-p.y)*ir.y,tz=dep*ir.z;float t=min(tx,min(ty,tz));vec3 q=vec3(p,0.)+rd*t;
 vec3 wall=mix(vec3(.62,.56,.47),vec3(.5,.56,.6),h11(sd*7.3));wall=mix(wall,vec3(.55,.32,.25),step(.85,h11(sd*3.1)));vec3 c;
 if(t==tz){c=wall*.8;float f=step(q.y,-hs.y*(.1+.5*h21(vec2(floor(q.x*1.6+sd*9.),sd))));c=mix(c,vec3(.17,.12,.09)*(.7+h11(sd)),f);
  c=mix(c,vec3(.2,.3,.42),step(abs(q.x-hs.x*.3),.35)*step(abs(q.y-.35),.28)*step(.5,h11(sd*5.7)));
  if(shop>.5){float sh=fract(q.y*2.6);vec2 g=vec2(floor(q.x*7.),floor(q.y*2.6));c=mix(vec3(.75,.7,.62),mix(vec3(.45,.4,.35),vec3(h21(g),h21(g+3.),h21(g+9.)),.45)*.7,step(.16,sh)*step(sh,.8)*step(q.y,hs.y*.55));}}
 else if(t==ty)c=rd.y>0.?vec3(.85):mix(vec3(.3,.2,.12),vec3(.3),h11(sd*2.));else c=wall*.62;
 float fall=1./(1.+.09*t*t);vec3 lc=mix(vec3(1.,.72,.42),vec3(.86,.93,1.),step(.72,h11(sd*11.)));
 if(rd.y>0.&&t==ty&&length(q.xz-vec2(0.,dep*.5))<.45)c=mix(c,vec3(5.),lit);
 return c*(lit*lc*1.25+(1.-uNight)*.2*fall+.006);}
`,
  fColor: `
 float sty=vG.x,id=vG.y,use=vG.z,ef=vG.w,L=vF.y,H=vF.z,B=vF.w,u=vF.x,y=vW.y;float sd=h11(id*.317+1.);
 vec3 n=normalize(vWN),T=vec3(-n.z,0.,n.x);vec3 V=normalize(vW-cameraPosition);vec3 rd=vec3(dot(V,T),V.y,max(.04,-dot(V,n)));
 vec3 wall=diffuseColor.rgb;float dist=length(vW-cameraPosition);bool ret=isRetail(use)&&ef>1.5;bool act=abs(uActive-id)<.5;
 float gone=step(h11(id*1.7),uCollapse*.10);
 // opening used when the player stands at this door
 vec2 dd=vW.xz-uDoor.xy;float along=dot(dd,vec2(-uDoor.w,uDoor.z)),off=dot(dd,uDoor.zw);
 if(act&&ef>2.5&&abs(along)<.62&&y<2.35)discard;
 float fh=3.1,bw=2.15,wx=.26,wy=.29,yo=0.,sill=1.;
 if(sty<.5){}else if(sty<1.5){fh=3.5;bw=1.95;wx=.27;wy=.31;}else if(sty<2.5){fh=3.25;bw=2.3;wx=.27;wy=.28;}else if(sty<3.5){fh=2.95;bw=3.3;wx=.36;wy=.27;}
 else if(sty<4.5){fh=3.9;bw=1.55;wx=.475;wy=.44;sill=0.;}else if(sty<5.5){fh=3.7;bw=1.75;wx=.31;wy=.36;sill=0.;}else if(sty<6.5){fh=4.1;bw=2.05;wx=.37;wy=.37;}
 else if(sty<7.5){fh=3.9;bw=2.9;wx=.39;wy=.33;}else{fh=2.75;bw=2.9;wx=.3;wy=.27;}
 float gh=(H>9.&&B<.5)?4.3:B+.4;float par=(H-B>9.)?1.3:.35;
 float nb=max(1.,floor(L/bw)),cw=L/nb,nf=max(1.,floor((H-par-gh)/fh)),ch=(H-par-gh)/nf;
 float fu=u/cw,iu=floor(fu),x=(fract(fu)-.5)*cw,fy=(y-gh)/ch,iv=floor(fy),yv=(fract(fy)-.5)*ch;
 vec2 hs=vec2(cw*wx,ch*wy);if(sty<2.5&&sty>1.5)hs.x*=mod(iu+floor(sd*3.),3.)<.5?1.25:.92;
 bool win=y>gh&&y<H-par&&L>1.1&&ef!=1.;if(ef<.5&&sty<2.5&&h21(vec2(iu,id))<.18)win=false;
 float wsd=h31(vec3(iu,iv,id));
 // ---- wall material
 float bid=.5,mort=1.;vec2 bp=vec2(u,y);float detail=1.-smoothstep(25.,70.,dist);
 if(sty<.5||(sty>6.5)||(sty>2.5&&sty<3.5)||(sty>1.5&&sty<2.5&&sd>.45)){mort=brick(bp,bid);wall*=mix(1.,(.84+.3*bid),detail)*mix(.95,mix(1.25,1.,mort),detail*.6);xN+=T*(bid-.5)*.05*detail;}
 else if(sty<1.5||sty<2.5||(sty>4.5&&sty<5.5)){vec2 b=vec2(u/1.1+.5*mod(floor(y/.55),2.),y/.55);vec2 f=fract(b),w=fwidth(b);float m=smoothstep(0.,.02+w.x,f.x)*smoothstep(0.,.035+w.y,f.y);wall*=mix(.72,1.,mix(m,1.,clamp(w.y*3.,0.,1.)))*(.93+.12*h21(floor(b)));}
 float gr=fbm(vec2(u*.35+id,y*.12));float streak=vn(vec2(u*2.4+id*3.,y*.16));wall*=.74+.38*gr;wall*=1.-.22*streak*smoothstep(.45,.9,vn(vec2(u*.7,id)));
 float ao=mix(.62,1.,smoothstep(0.,26.,y));
 xR=.9;float spec=0.;
 // ---- cornice and floor lines
 float top=H-y;if(B<.5&&H>9.&&ef!=1.&&sty!=4.){
  if(top<.95){wall=mix(wall,vec3(.52,.48,.42)*(.7+.6*sd),.75);float dt=step(.5,fract(u*2.2));wall*=top>.45&&top<.8?mix(.45,1.05,dt):1.05;xN.y+=top<.2?.6:0.;}
  if(sty>.5&&sty<2.5){float e=abs(y-gh-ch*2.);if(nf>4.&&e<.14)wall*=1.3;}
  if(abs(y-gh+.12)<.16)wall*=1.25;
 }
 // ---- windows
 float px=fwidth(u)/cw+fwidth(y)/ch;float wf=1.-smoothstep(.45,1.1,px);float glass=0.;
 if(win){
  vec2 p=vec2(x,yv);float dp=sty==4.?.04:.17;vec2 a=abs(p)-hs;
  if(sill>.5&&abs(x)<hs.x+.12&&yv<-hs.y&&yv>-hs.y-.13)wall*=1.35;
  if(sill>.5&&sty<2.5&&abs(x)<hs.x+.16&&yv>hs.y&&yv<hs.y+.22)wall*=mix(1.3,.85,step(.5,sd));
  if(sty<.5&&yv<-hs.y-.1)wall*=1.-.18*smoothstep(.4,.0,abs(abs(x)-hs.x))*wf;
  if(a.x<0.&&a.y<0.){
   vec2 q=p+rd.xy/rd.z*dp;vec2 b=abs(q)-hs;
   if(b.x>0.||b.y>0.){wall*=q.y>hs.y?.3:(q.y<-hs.y?1.15:.55);}
   else{glass=1.;float fr=.055;
    float mul=min(-b.x,-b.y);if(sty<2.5||sty>7.5)mul=min(mul,abs(q.y));else if(sty<3.5)mul=min(mul,abs(q.x-hs.x*.3));else if(sty>5.5&&sty<7.5){mul=min(mul,abs(fract(q.y/hs.y*1.5)-.5)*hs.y/1.5);mul=min(mul,abs(fract(q.x/hs.x)-.5)*hs.x);fr=.035;}
    float af=smoothstep(fr-px*.4,fr+px*.4+.004,mul);
    float lit=step(wsd,.42*uPower)*uNight;if(uPower<.3)lit=step(wsd,.012)*uNight*.7;
    vec3 rm=room(q,vec2(cw*.49,ch*.48),rd,4.2,wsd*91.+id,lit,0.);
    float cur=h11(wsd*57.);if(cur>.35&&sty!=5.){float cl=hs.y*(1.-2.*fract(cur*7.));if(q.y>cl)rm=mix(vec3(.62,.6,.55),vec3(.5,.42,.36),step(.7,cur))*(lit*vec3(1.,.75,.48)*.8+(1.-uNight)*.32+.01)*(.85+.15*sin(q.y*70.));}
    if(sty==4.){rm*=.55;}
    float brk=step(wsd,uCollapse*.22);float boarded=step(h11(wsd*13.),uCollapse*.12);
    if(brk>.5){float s=vn(q*5.+wsd*30.);if(s>.42)glass=.0,rm*=.35;}
    vec3 gcol=vec3(.02,.025,.03);
    if(boarded>.5){glass=0.;gcol=vec3(.36,.26,.15)*(.8+.3*vn(vec2(q.x*2.,q.y*30.)));rm*=0.;af=1.;}
    if(gone>.5){rm=vec3(.004);gcol=vec3(.01);glass*=.2;}
    vec3 fcol=sty==4.?vec3(.09,.1,.11):(sd<.5?vec3(.62,.6,.56):vec3(.08,.09,.09));if(sty==6.||sty==7.)fcol=vec3(.1,.12,.11);
    float useG=glass*af;wall=mix(fcol,gcol,af);xE+=rm*af*(boarded>.5?0.:1.);glass=useG;
    if(sty<.5||sty>7.5||sty<3.5&&sty>2.5){if(h11(wsd*23.)>.72&&q.y<-hs.y*.35&&abs(q.x)<.36&&dist<140.){glass=0.;xE*=0.;wall=vec3(.6,.6,.57)*(.6+.4*step(.4,fract(q.y*26.)));}}
   }
  }
  // soot over burned windows
  if(gone>.5)wall*=mix(1.,.16,smoothstep(ch*.7,0.,abs(yv-hs.y))*smoothstep(cw*.6,0.,abs(x)));
  if(wf<1.){float cov=4.*wx*wy;vec3 avg=mix(diffuseColor.rgb*.88,vec3(.05,.06,.07),cov);wall=mix(avg,wall,wf);glass=mix(cov*.75,glass,wf);xE=mix(vec3(1.,.72,.42)*cov*.13*uNight*uPower*step(.3,uPower)*(.4+.9*vn(vec2(iu*.5,iv*.6)+id)),xE,wf);}
 }
 // ---- street level
 if(ef>1.5&&B<.5&&y<gh){
  float uc=u-L*.5;bool dz=ef>2.5&&abs(uc)<.62;
  if(ret){
   float bays=max(1.,floor(L/2.6)),bwd=L/bays,bx=(fract(u/bwd)-.5)*bwd;vec3 tr=mix(vec3(.05,.06,.06),vec3(h11(id*3.),h11(id*5.),h11(id*9.))*.4,.6);
   float shut=step(h11(id*2.3),max(uCollapse*1.15,uNight*.35));float bo=step(h11(id*4.1),uCollapse*.6);
   if(y>3.05){wall=tr*(.8+.2*step(.1,fract(y*3.)));}
   else if(y<.55&&!dz){wall=mix(tr,vec3(.25),.5);}
   else if((abs(bx)>bwd*.5-.07&&!dz)||y>2.95||(dz&&abs(uc)>.54)||(dz&&y>2.35&&y<2.45)){wall=vec3(.3,.31,.32);xM=.7;xR=.4;}
   else{
    if(act&&abs(uc)<uDoorOpen&&!(dz&&y<2.4)&&bo<.5)discard;
    vec2 q=vec2(bx,y-1.8);float lit=uNight*uPower*(1.-shut)*step(h11(id*9.1),.8);vec3 rm=room(vec2(uc,y-1.8),vec2(L*.5,1.7),rd,6.5,id,lit+(1.-uNight)*.12*step(.3,uPower),(use<2.5||(use>5.5&&use<8.5)||use==14.||use==15.)?1.:0.);
    wall=vec3(.02);glass=1.;xE+=rm*1.1;
    if(dz){float bar=step(abs(y-1.05),.03);wall=mix(wall,vec3(.6),bar);}
    if(bo>.5){glass=0.;xE*=0.;vec2 g=vec2(uc/1.22,y/2.44);wall=mix(vec3(.45,.33,.19),vec3(.36,.25,.14),vn(vec2(uc*1.5,y*26.)))*(.8+.35*h21(floor(g)));if(fract(g.x)<.012)wall*=.4;}
    else if(shut>.5&&!dz){glass=0.;xE*=0.;wall=vec3(.42,.43,.44)*(.55+.45*smoothstep(.0,.5,abs(fract(y*11.)-.5)));xM=.5;xR=.5;}
    if((bo>.5||shut>.5)&&uCollapse>.05||h11(id*8.)<.15&&shut>.5){float t=fbm(vec2(uc*1.3+id,y*1.7));float tag=smoothstep(.035,.0,abs(t-.47));vec3 tc=vec3(h11(id*6.),h11(id*7.),h11(id*13.));if(!dz)wall=mix(wall,tc,tag*step(.45,h11(id*6.6)));}
   }
  }else{
   wall*=.86;float rs=fract(y/.62);wall*=mix(.7,1.,smoothstep(0.,.05,rs));
   if(ef>2.5&&abs(uc)<.95&&y<2.75){wall=vec3(.5,.47,.42);if(abs(uc)<.62&&y<2.4){wall=mix(vec3(.12,.05,.04),vec3(.04,.1,.09),step(.5,sd));if(y>1.2&&y<2.1&&abs(uc)<.4){wall=vec3(.02);glass=1.;xE+=vec3(1.,.75,.45)*.35*uNight*uPower+.02;}}}
   else{float w2=max(1.,floor(L/2.2)),c2=L/w2,x2=(fract(u/c2)-.5)*c2,y2=y-2.;if(abs(x2)<c2*.27&&abs(y2)<.85&&(ef<2.5||abs(uc)>1.4)){vec2 q=vec2(x2,y2)+rd.xy/rd.z*.15;if(abs(q.x)<c2*.27&&abs(q.y)<.85){glass=1.;wall=vec3(.02);float s2=h21(vec2(floor(u/c2),id));xE+=room(q,vec2(c2*.5,1.3),rd,4.,s2*77.,step(s2,.5*uPower)*uNight,0.);if(abs(q.y)<.03||fract(x2*7.)<.12){glass=0.;wall=vec3(.07);xE*=.3;}}else wall*=.5;}}
  }
 }
 if(uCollapse>.0&&y<2.6&&ef!=0.&&glass<.5&&!ret){float t=fbm(vec2(u*.9+id*2.,y*1.4));float g=smoothstep(.03,.0,abs(t-.5))*step(h21(vec2(floor(u/6.),id)),uCollapse*.55);wall=mix(wall,vec3(h11(id),h11(id+1.),h11(id+2.)),g*.85);}
 if(gone>.5)wall*=.42;
 diffuseColor.rgb=wall*ao;xR=mix(xR,.06,glass);xM=mix(xM,sty==4.?.55:.15,glass);if(glass>.5){xN+=T*(h21(vec2(iu,iv)+id)-.5)*.03+vec3(0.,h21(vec2(iv,iu)+id)-.5,0.)*.03;diffuseColor.rgb=mix(diffuseColor.rgb,sty==4.?diffuseColor.rgb+vec3(.12,.16,.2)*(.7+.6*sd):vec3(.05),glass*.8);}
 `,
});
// ---------------------------------------------------------------- roofs and plain coloured things
export const roofMat = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .95 }), {
  fColor: `float g=fbm(vW.xz*.4),g2=vn(vW.xz*9.);diffuseColor.rgb*=.65+.5*g+.12*g2;float sm=smoothstep(.03,.0,abs(fract(vW.x*.25+vW.z*.13)-.5)-.48);diffuseColor.rgb*=1.-.2*sm;float pud=smoothstep(.62,.66,fbm(vW.xz*.13+9.));diffuseColor.rgb*=1.-.3*pud;xR=mix(.95,.35,pud*.6);`,
});
export const propMat = patch(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .7 }), {
  vHead: `attribute float aM;varying float vM;`, vMain: `vM=aM;`,
  fHead: `varying float vM;`,
  // aM: 0 plain, 1 metal, 2 glows at night, 3 always glows, 4 glass, 5 wood grain, 6 fabric, 7 small packages on a shelf
  fColor: `if(vM>.5&&vM<1.5){xR=.38;xM=.75;}else if(vM>1.5&&vM<2.5){xE=diffuseColor.rgb*uNight*uPower*6.;}else if(vM>2.5&&vM<3.5){xE=diffuseColor.rgb*(uPower>.3?2.2:.05);}else if(vM>3.5&&vM<4.5){xR=.05;xM=.6;}else if(vM>4.5&&vM<5.5){diffuseColor.rgb*=.72+.45*vn(vec2(vW.x*3.+vW.z*3.,vW.y*4.)*vec2(1.,9.));}else if(vM>5.5&&vM<6.5){xR=1.;diffuseColor.rgb*=.85+.25*vn(vW.xz*40.+vW.y*40.);}
  else if(vM>6.5&&vM<7.5){vec2 q=vec2((vW.x+vW.z)*5.5,vW.y*3.4);vec2 i=floor(q),f=fract(q);float o=h21(i);vec3 c=.5+.5*cos(6.28*(o+vec3(0.,.33,.67)));c=mix(c*c,vec3(.55,.5,.42),.45)*.6;float g=step(.08,f.x)*step(f.y,.55+.35*h21(i+5.));if(h21(i+9.)<.08+uCollapse*.7)g=0.;diffuseColor.rgb=mix(vec3(.12),c*(f.y>.2&&f.y<.42?1.2:.75),g);}
  else if(vM>7.5&&vM<8.5){vec2 q=vW.xz/.46;q=vec2(q.x*.8746+q.y*.4848,-q.x*.4848+q.y*.8746);vec2 f=fract(q),w=fwidth(q);float j=smoothstep(0.,.02+w.x,f.x)*smoothstep(0.,.02+w.y,f.y);j=mix(j,.97,clamp(max(w.x,w.y)*2.,0.,1.));diffuseColor.rgb*=(.84+.16*h21(floor(q)))*mix(.55,1.,j)*(.8+.3*fbm(vW.xz*.7));xR=.42;}
  else if(vM>8.5&&vM<9.5){vec2 q=vW.xz/.62;q=vec2(q.x*.8746+q.y*.4848,-q.x*.4848+q.y*.8746);vec2 f=fract(q),w=fwidth(q);float j=smoothstep(0.,.03+w.x,f.x)*smoothstep(0.,.03+w.y,f.y);diffuseColor.rgb*=mix(.7,1.,mix(j,.97,clamp(max(w.x,w.y)*2.,0.,1.)))*(.9+.15*vn(vW.xz*30.));diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.3,.22,.12),smoothstep(.66,.8,fbm(vW.xz*.5+3.))*.4);xR=1.;}
  else{diffuseColor.rgb*=.86+.2*vn(vW.xz*2.+vW.y*1.7);}`,
});
// ---------------------------------------------------------------- ground (flat layers painted in order, no depth fighting)
const flat = { depthTest: false, depthWrite: false };
export const landMat = patch(new THREE.MeshStandardMaterial({ color: 0x7c7973, roughness: .93, ...flat }), {
  fColor: `vec2 p=vW.xz;float c=.8746,s=.4848;vec2 g=vec2(p.x*c+p.y*s,-p.x*s+p.y*c)/1.52;vec2 i=floor(g),f=fract(g),w=fwidth(g);float j=smoothstep(0.,.012+w.x,f.x)*smoothstep(0.,.012+w.y,f.y);j=mix(j,.985,clamp(max(w.x,w.y)*2.,0.,1.));
 float n=fbm(p*.6),d=length(vW-cameraPosition),dt=1.-smoothstep(20.,60.,d);diffuseColor.rgb*=(.7+.42*n)*(.93+.12*h21(i))*mix(.6,1.,j);
 float gum=smoothstep(.09,.05,length(fract(p*1.3)-.5+(h21(floor(p*1.3))-.5)*.8))*step(.55,h21(floor(p*1.3)+4.));diffuseColor.rgb*=1.-.35*gum*dt;diffuseColor.rgb*=1.+(vn(p*38.)-.5)*.16*dt;
 float tr=step(1.-uCollapse*.3,h21(floor(p*1.7)))*step(length(fract(p*1.7)-.5),.1*h21(floor(p*1.7)+2.)+.03);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(h21(floor(p*1.7)+7.)*.4+.06),tr*dt);`,
});
export const greenMat = patch(new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .95, ...flat }), {
  vHead: `attribute float aK;flat varying float vK;`, vMain: `vK=aK;`, fHead: `flat varying float vK;`,
  fColor: `vec2 p=vW.xz;float n=fbm(p*.22),m=vn(p*5.),k=vK,d=length(vW-cameraPosition),dt=1.-smoothstep(15.,60.,d);vec3 c=vec3(.5);
 if(k<1.5){c=mix(vec3(.13,.19,.055),vec3(.26,.27,.09),n)*(.75+.5*m);c*=1.+(vn(p*vec2(43.,31.))-.5)*.9*dt;c=mix(c,vec3(.27,.2,.12),smoothstep(.55,.8,fbm(p*.5+4.))*.6);vec2 q=floor(p*3.1);float lf=step(.9,h21(q))*step(length(fract(p*3.1)-.5),.22);c=mix(c,mix(vec3(.5,.22,.05),vec3(.55,.4,.08),h21(q+3.)),lf*dt);}
 else if(k<2.5){vec2 g=fract(p/.6);c=vec3(.42,.4,.38)*(.8+.3*h21(floor(p/.6)))*(.8+.2*step(.04,g.x)*step(.04,g.y));}
 else if(k<3.5){c=mix(vec3(.2,.32,.12),vec3(.24,.36,.13),step(.5,fract(p.x*.1)));c*=.85+.3*m;}
 else if(k<4.5){c=vec3(.16,.17,.18)*(.8+.4*n);}else if(k<5.5){c=vec3(.4,.33,.24)*(.7+.5*n);}else if(k<6.5){c=vec3(.36,.35,.33)*(.5+.8*fbm(p*1.2));}
 else if(k<7.5){c=vec3(.03,.07,.07);xR=.06;xN=vec3(vn(p*2.+uTime*.6)-.5,0.,vn(p*2.3-uTime*.5)-.5)*.12;}
 else if(k<8.5){c=vec3(.3,.29,.27)*(.75+.4*n)*(.95+.1*m);}else{c=vec3(.12,.24,.15)*(.8+.3*n);}
 diffuseColor.rgb=c;`,
});
export const roadMat = patch(new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .9, ...flat }), {
  vHead: `attribute vec4 aR;attribute vec4 aS;varying vec4 vR;flat varying vec4 vS;`, vMain: `vR=aR;vS=aS;`,
  // aR: offset from centre, distance along, half width, length. aS: marking start, marking end, one-way, class (-1 curb, -2 node)
  fHead: `varying vec4 vR;flat varying vec4 vS;`,
  fColor: `vec2 p=vW.xz;float o=vR.x,s=vR.y,w=vR.z,L=vR.w,k=vS.w,d=length(vW-cameraPosition),dt=1.-smoothstep(18.,55.,d);vec3 c;
 if(k<-.5&&k>-1.5){c=vec3(.44,.43,.42)*(.8+.3*vn(p*2.));c*=step(.02,fract(s*.5))*.25+.75;}
 else{
 float n=fbm(p*.35),big=fbm(p*.06+3.);c=vec3(.2,.2,.203)*(.75+.5*n)*(.85+.4*big);c*=1.+(vn(p*46.)-.5)*.55*dt;
 vec2 pc=floor(p/vec2(5.5,3.7));float pa=step(.8,h21(pc));vec2 pf=fract(p/vec2(5.5,3.7));c*=1.-pa*.28*step(.1,pf.x)*step(pf.x,.75)*step(.15,pf.y)*step(pf.y,.8);
 float cr=smoothstep(.012,.0,abs(fbm(p*.55+11.)-.5));c*=1.-.5*cr*dt;
 if(k>-.5){
  float e0=s-vS.x,e1=(L-vS.y)-s;bool mk=e0>0.&&e1>0.;float a=fwidth(o)+.01,b=fwidth(s)+.01;float wear=.55+.45*smoothstep(.3,.62,fbm(p*1.7));vec3 wh=vec3(.62),ye=vec3(.62,.42,.06);
  float lanes=max(1.,floor((w*2.-3.6)/3.2));
  #define LN(x,h) smoothstep(h+a,h-a*.2,abs(x))
  c*=1.-.16*smoothstep(.9,.2,abs(abs(fract((o+w)/3.2)-.5)-.24)*3.2);
  if(k<5.5&&mk){
   float z0=e0-1.,z1=e1-1.,z=min(vS.x>.5?z0:9e9,vS.y>.5?z1:9e9);
   if(z>0.&&z<3.1){c=mix(c,wh,wear*smoothstep(-a,a,abs(fract(o/1.25)-.5)*1.25-.32)*step(abs(o),w-.4));}
   else if(z>4.2&&z<4.65&&(vS.z!=0.||(z==z0?o<0.:o>0.))&&abs(o)<w-.3)c=mix(c,wh,wear);
   else if(z>5.2||z<-8e8){
    float pk=w-2.35;
    if(vS.z==0.){c=mix(c,ye,wear*max(LN(o-.14,.055),LN(o+.14,.055)));if(w>7.){c=mix(c,wh,wear*LN(abs(o)-pk*.5,.06)*step(.62,fract(s/12.)));}}
    else for(float i=1.;i<lanes;i++){float q=-pk+2.*pk*i/lanes;c=mix(c,wh,wear*LN(o-q,.06)*step(.7,fract(s/12.)));}
    if(w>5.&&k>1.5)c=mix(c,wh,wear*.8*LN(abs(o)-pk,.05));
    if(k<4.5&&w>8.&&vS.z!=0.){float bl=smoothstep(.0,a,o+w-2.4)*smoothstep(.0,a,-o-w+4.);c=mix(c,vec3(.08,.2,.12),bl*.75*wear);}
   }
  }
  vec2 mh=vec2(o-w*.3,mod(s,37.)-18.);float r=length(mh);if(r<.42&&k<5.5){c=vec3(.13,.12,.11)*(.7+.5*step(.5,fract(r*14.)));xM=.5;xR=.5;}
  float gut=smoothstep(w-.5,w,abs(o));c*=1.-.35*gut;vec2 lq=floor(p*11.);c=mix(c,vec3(.4,.24,.08)*(.5+h21(lq)),gut*step(.9-uCollapse*.25,h21(lq))*dt);
  float oil=smoothstep(.62,.75,fbm(p*.9+20.));c*=1.-.3*oil;
 }}
 float pud=smoothstep(.6,.7,fbm(p*.17+31.))*uWet;c*=1.-.4*uWet*.6;xR=mix(.9,.12,pud)-.25*uWet*(1.-pud);diffuseColor.rgb=c;`,
});
export const waterMat = patch(new THREE.MeshStandardMaterial({ color: 0x0b1c22, roughness: .12, metalness: .1, ...flat }), {
  fColor: `vec2 p=vW.xz;float d=length(vW-cameraPosition),a=1./(1.+d*.004);float t=uTime;vec2 q=p*.11;
 float e=.35;float h0=fbm(q+t*.09)+.5*vn(p*.8-t*.7),hx=fbm(q+vec2(e*.11,0.)+t*.09)+.5*vn((p+vec2(e,0.))*.8-t*.7),hz=fbm(q+vec2(0.,e*.11)+t*.09)+.5*vn((p+vec2(0.,e))*.8-t*.7);
 xN=vec3(h0-hx,0.,h0-hz)*.9*a;diffuseColor.rgb*=.7+.6*fbm(p*.01);xR=.1+.2*(1.-a);`,
});
// ---------------------------------------------------------------- cars
export const carMat = patch(new THREE.MeshStandardMaterial({ roughness: .3, metalness: .3 }), {
  vHead: `attribute vec4 aC;attribute vec2 aX;varying vec4 vC;varying vec2 vX;varying vec3 vI;varying vec3 vL;`,
  vMain: `vC=aC;vX=aX;vL=position;vI=vec3(.6);
#ifdef USE_INSTANCING_COLOR
vI=instanceColor.rgb;
#endif`,
  fHead: `varying vec4 vC;varying vec2 vX;varying vec3 vI;varying vec3 vL;`,
  // aC: colour + kind (0 paint,1 glass,2 rubber,3 chrome,4 headlight,5 taillight,6 plain). aX.x wreck, aX.y brake
  fColor: `float k=vC.w;vec3 c=vC.rgb;float dirt=vn(vL.xz*3.+vL.y*4.);
 if(k<.5){c*=vI;xR=.22+.3*dirt*.5;xM=.35;float gl=smoothstep(.35,.1,vL.y);c=mix(c,vec3(.12,.11,.1),gl*.5*dirt);}else if(k<1.5){c=vec3(.015,.02,.024);xR=.04;xM=.5;}else if(k<2.5){c=vec3(.02);xR=.9;xM=0.;}else if(k<3.5){c=vec3(.5);xR=.2;xM=.9;}
 else if(k<4.5){c=vec3(.8);xE=vec3(1.,.93,.8)*(.15+3.5*uNight)*step(vX.x,.05)*step(-.5,vX.y);}else if(k<5.5){c=vec3(.35,.01,.01);xE=vec3(1.,.03,.01)*(.05+uNight*.8+2.5*max(vX.y,0.))*step(vX.x,.05)*step(-.5,vX.y);}else{xR=.6;xM=.1;}
 if(vX.x>.05){float b=fbm(vL.xz*2.+vL.y*3.);c=mix(c,mix(vec3(.2,.085,.035),vec3(.03),smoothstep(.35,.6,b)),vX.x);xR=mix(xR,.95,vX.x);xM*=1.-vX.x;}
 diffuseColor.rgb=c;`,
});
// ---------------------------------------------------------------- people: one mesh, limbs moved in the vertex shader
export function peopleMaterial(depth) {
  const m = depth ? new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }) : new THREE.MeshStandardMaterial({ roughness: .85 });
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aP;attribute vec4 iA;attribute vec3 iS;attribute vec3 iT;attribute vec3 iK;attribute vec3 iH;varying vec3 vCol;varying float vPart;varying vec3 vL2;
mat3 rx(float a){float c=cos(a),s=sin(a);return mat3(1,0,0,0,c,s,0,-s,c);}mat3 rz(float a){float c=cos(a),s=sin(a);return mat3(c,s,0,-s,c,0,0,0,1);}
// aP: limb (0 torso,1 head,2 L arm,3 L forearm,4 R arm,5 R forearm,6 L leg,7 L shin,8 R leg,9 R shin,10 gun,11 bat), material, _, _. iA: phase, swing, pose, scale
void bend(inout vec3 p,inout vec3 n){float l=aP.x,ph=iA.x,am=iA.y,po=iA.z;float s=sin(ph)*am;bool L=l==2.||l==3.||l==6.||l==7.;float sg=L?1.:-1.;
 if(l>5.5&&l<9.5){float a=s*sg*.62,k=max(0.,-cos(ph)*sg)*am*1.0+.04;if(po==4.){a=-1.45;k=1.45;}if(po==3.){a=-1.2;k=2.;}
  if(l==7.||l==9.){vec3 q=vec3(0.,.48,0.);p-=q;p=rx(k)*p;n=rx(k)*n;p+=q;}vec3 q=vec3(0.,.92,0.);p-=q;p=rx(a)*p;n=rx(a)*n;p+=q;}
 if((l>1.5&&l<5.5)||l>9.5){float a=-s*sg*.55,k=-.25-.25*am,b=sg*.06;if(l>9.5){sg=-1.;a=s*.55;b=-.06;}
  if(po==1.||po==5.){a=(L&&l<9.)?-1.15:-1.45;k=(L&&l<9.)?-.55:-.05;b=(L&&l<9.)?-.38:.0;if(po==5.&&!(L&&l<9.)){a=-1.9+1.5*sin(ph);k=-.5;}}
  if(po==3.){a=-2.5;k=-.9;b=sg*.2;}if(po==4.){a=-.75;k=-.7;}if(po==6.){a=-2.8;k=-.2;b=sg*.35;}
  if(l==3.||l==5.||l>9.5){vec3 q=vec3(0.,1.13,0.);p-=q;p=rx(k)*p;n=rx(k)*n;p+=q;}vec3 q=vec3(-sg*.0+(L&&l<9.?.19:-.19),1.42,0.);p-=q;p=rz(b)*rx(a)*p;n=rz(b)*rx(a)*n;p+=q;}
 if(l==10.&&po!=1.&&po!=7.)p*=0.;if(l==11.&&po!=5.)p*=0.;
 p.y+=abs(cos(ph))*am*.03;if(po==4.)p.y-=.45;if(po==3.)p.y-=.42;
 if(po==2.){p=rx(-1.5)*(p-vec3(0.,.1,0.));n=rx(-1.5)*n;p.y+=.14;}
 p*=iA.w;}
`)
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nvec3 bp0=position;bend(bp0,objectNormal);')
      .replace('#include <begin_vertex>', depth ? 'vec3 transformed=position;vec3 bn=vec3(0.);bend(transformed,bn);' : 'vec3 transformed=bp0;vL2=position;vPart=aP.y;vCol=aP.y<.5?iS:aP.y<1.5?iT:aP.y<2.5?iK:aP.y<3.5?iH:aP.y<4.5?vec3(.05):vec3(.3,.17,.08);');
    if (!depth) s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vCol;varying float vPart;varying vec3 vL2;' + NOISE.replace(/uniform[^;]*;uniform[^;]*;/, ''))
      .replace('#include <color_fragment>', `vec3 c=vCol;if(vPart<1.5){c*=.75+.4*fbm(vL2.xy*9.+vL2.z*5.);if(vPart<.5&&abs(vL2.x)<.012&&vL2.z>.05)c*=.4;}
 if(vPart>1.5&&vPart<2.5&&vL2.y>1.5&&vL2.z>.05){float e=length((vec2(abs(vL2.x),vL2.y)-vec2(.034,1.665))*vec2(1.,1.5));c=mix(c,vec3(.03),smoothstep(.017,.012,e));c=mix(c,c*.35,smoothstep(.008,.003,abs(vL2.y-1.69))*step(.018,abs(vL2.x))*step(abs(vL2.x),.055));c=mix(c,vec3(.35,.13,.11),smoothstep(.008,.004,abs(vL2.y-1.592))*step(abs(vL2.x),.026));}
 diffuseColor.rgb=c*.82;`);
  };
  m.customProgramCacheKey = () => 'people' + (depth ? 'd' : '');
  return m;
}
export const leafMat = tex => { const m = new THREE.MeshStandardMaterial({ map: tex, alphaTest: .45, side: THREE.DoubleSide, roughness: .9, vertexColors: false }); m.onBeforeCompile = s => { s.uniforms.uTime = U.uTime; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uTime;').replace('#include <begin_vertex>', 'vec3 transformed=position;transformed.x+=sin(uTime*1.3+position.y*2.+instanceMatrix[3].x)*.05*position.y*.2;'); }; return m; };
