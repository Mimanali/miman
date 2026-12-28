// Film 3D : une villa se construit, du terrain nu à la maison habitée.
// setProgress(0..1) pilote toute la scène.
import * as T from './vendor/three.module.min.js';

const rnd=(s=>()=>(s=(s*16807)%2147483647)/2147483647)(4217);
const R=(a,b)=>a+(b-a)*rnd();
const clamp=(v,a=0,b=1)=>Math.min(b,Math.max(a,v));
const ease=k=>k*k*(3-2*k);
const span=(p,a,b)=>ease(clamp((p-a)/(b-a)));

// ---------- textures dessinées ----------
const tex=(w,h,draw,rep=1,srgb=true)=>{const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h);
  const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(rep,rep);t.anisotropy=8;if(srgb)t.colorSpace=T.SRGBColorSpace;return t};
const speckle=(g,w,h,n,a)=>{for(let i=0;i<n;i++){g.fillStyle=`rgba(${rnd()<.5?'0,0,0':'255,255,255'},${rnd()*a})`;g.fillRect(rnd()*w,rnd()*h,1+rnd()*2,1+rnd()*2)}};
const plaster=(base)=>tex(512,512,(g,w,h)=>{g.fillStyle=base;g.fillRect(0,0,w,h);for(let i=0;i<70;i++){const x=rnd()*w,y=rnd()*h,r=40+rnd()*120,q=g.createRadialGradient(x,y,0,x,y,r);q.addColorStop(0,`rgba(${rnd()<.5?'40,10,0':'255,220,190'},.07)`);q.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=q;g.fillRect(0,0,w,h)}speckle(g,w,h,9000,.07)},.25);
const stoneDraw=bump=>(g,w,h)=>{g.fillStyle=bump?'#222':'#4a443d';g.fillRect(0,0,w,h);let y=0,row=0;const seed=[.31,.72,.18,.9,.44,.63,.27,.81,.55,.09,.38,.95];
  const hs=[70,54,84,60,76,50,68,50];hs.forEach(H=>{let x=-(row%2)*50,i=0;while(x<w){const s=seed[(row*5+i*3)%12],W=62+s*110,v=.72+seed[(row*7+i)%12]*.5;
    g.fillStyle=bump?`rgb(${150+s*80|0},${150+s*80|0},${150+s*80|0})`:`rgb(${150*v|0},${137*v|0},${118*v|0})`;g.fillRect(x+3,y+3,W-6,H-6);
    x+=W;i++}y+=H;row++});if(!bump)speckle(g,w,h,14000,.13)};
const wood=tex(512,512,(g,w,h)=>{for(let i=0;i<8;i++){const v=.85+rnd()*.3;g.fillStyle=`rgb(${142*v|0},${94*v|0},${60*v|0})`;g.fillRect(0,i*64,w,64);for(let k=0;k<26;k++){g.strokeStyle=`rgba(50,22,8,${rnd()*.22})`;g.beginPath();const y=i*64+rnd()*64;g.moveTo(0,y);g.bezierCurveTo(w*.3,y+rnd()*8-4,w*.6,y+rnd()*8-4,w,y);g.stroke()}g.fillStyle='rgba(20,8,2,.75)';g.fillRect(0,i*64,w,4)}},.45);
const curtain=tex(256,64,(g,w,h)=>{for(let x=0;x<w;x++){const v=205+Math.sin(x*.22)*26+Math.sin(x*.61)*14;g.fillStyle=`rgb(${v|0},${v*.96|0},${v*.88|0})`;g.fillRect(x,0,1,h)}},1);
const ripple=tex(256,256,(g,w,h)=>{const d=g.createImageData(w,h),q=2*Math.PI/w,H=(x,y)=>Math.sin(q*(3*x+2*y))+Math.sin(q*(-2*x+5*y)+1)+.7*Math.sin(q*(7*x+3*y)+2)+.5*Math.sin(q*(4*x-9*y));
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4;d.data[i]=128+(H(x+1,y)-H(x-1,y))*190;d.data[i+1]=128+(H(x,y+1)-H(x,y-1))*190;d.data[i+2]=255;d.data[i+3]=255}g.putImageData(d,0,0)},1,false);
const grassT=tex(512,512,(g,w,h)=>{g.fillStyle='#5d7a3c';g.fillRect(0,0,w,h);for(let i=0;i<16000;i++){g.strokeStyle=`hsla(${82+rnd()*28},${32+rnd()*22}%,${18+rnd()*30}%,.6)`;const x=rnd()*w,y=rnd()*h;g.beginPath();g.moveTo(x,y);g.lineTo(x+rnd()*6-3,y-3-rnd()*6);g.stroke()}},14);
const soilT=tex(512,512,(g,w,h)=>{g.fillStyle='#a5805f';g.fillRect(0,0,w,h);speckle(g,w,h,24000,.2);for(let i=0;i<200;i++){g.fillStyle=`rgba(60,35,18,${rnd()*.15})`;g.beginPath();g.ellipse(rnd()*w,rnd()*h,8+rnd()*40,4+rnd()*12,rnd()*3,0,7);g.fill()}},12);

// ---------- matières ----------
const S=o=>new T.MeshStandardMaterial({roughness:.9,metalness:0,...o});
const M={
  terra:S({map:plaster('#b5795a'),roughness:.94}),
  stone:S({map:tex(512,512,stoneDraw(false),.32),bumpMap:tex(512,512,stoneDraw(true),.32,false),bumpScale:3}),
  core:S({map:plaster('#3a3c40'),roughness:.75}),
  conc:S({map:plaster('#b9b4ab')}),
  slabw:S({color:'#e7e2d8'}),
  black:S({color:'#17181a',roughness:.4,metalness:.5}),
  wood:S({map:wood,roughness:.7}),
  curt:S({map:curtain,emissive:'#ffb56b',emissiveMap:curtain,emissiveIntensity:0,side:T.DoubleSide}),
  room:S({color:'#d8c4a6',emissive:'#ffa552',emissiveIntensity:0,side:T.DoubleSide}),
  lamp:S({color:'#ffe2b0',emissive:'#ffc67a',emissiveIntensity:0}),
  steel:S({color:'#6d4a3a',roughness:.6,metalness:.4}),
  crane:S({color:'#e0a63a',roughness:.5,metalness:.3}),
  cush:S({color:'#55565a'}),pillow:S({color:'#b5532f'}),
  coping:S({color:'#d9cfbd'}),
  basin:S({color:'#4fa3a3',emissive:'#2f9a98',emissiveIntensity:0}),
  trunk:S({color:'#6b6052'}),
  leaf:S({color:'#fff',side:T.DoubleSide,roughness:.8,vertexColors:false}),
  frond:S({color:'#5d7440',side:T.DoubleSide,roughness:.7})
};
const glass=new T.MeshPhysicalMaterial({color:'#9fb4bb',roughness:.04,metalness:.1,transparent:true,opacity:.34,envMapIntensity:1.7,side:T.DoubleSide,depthWrite:false});
const water=new T.MeshPhysicalMaterial({color:'#2f9297',roughness:.05,metalness:0,transparent:true,opacity:.8,normalMap:ripple,normalScale:new T.Vector2(.2,.2),envMapIntensity:1.5});
ripple.repeat.set(1.7,.8);

export function createFilm(canvas,{small=false}={}){
  const renderer=new T.WebGLRenderer({canvas,antialias:!small,powerPreference:'high-performance'});
  renderer.toneMapping=T.ACESFilmicToneMapping;renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.shadowMap.autoUpdate=false;
  const scene=new T.Scene();scene.fog=new T.Fog('#ccc',38,120);
  const cam=new T.PerspectiveCamera(34,1,.3,400);

  // ciel
  const skyU={top:{value:new T.Color()},mid:{value:new T.Color()},low:{value:new T.Color()},sun:{value:new T.Vector3()},glow:{value:new T.Color()},night:{value:0}};
  const sky=new T.Mesh(new T.SphereGeometry(200,32,20),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,fog:false,uniforms:skyU,
    vertexShader:'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:`varying vec3 d;uniform vec3 top,mid,low,sun,glow;uniform float night;
    float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
    float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
    float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n(p);p=p*2.03+3.1;a*=.5;}return s;}
    void main(){vec3 v=normalize(d);float y=max(v.y,0.);vec3 c=mix(low,mid,smoothstep(0.,.22,y));c=mix(c,top,smoothstep(.16,.75,y));
    float s=max(dot(v,normalize(sun)),0.);c+=glow*(pow(s,6.)*.35+pow(s,60.)*.6);
    vec2 q=v.xz/(y+.16)*vec2(.9,1.7);float k=smoothstep(.5,.86,fb(q+4.))*smoothstep(.02,.2,y);c=mix(c,mix(low*1.12,glow,.25+.4*pow(s,3.)),k*.62);
    gl_FragColor=vec4(c,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    }`}));
  scene.add(sky);
  const pm=new T.PMREMGenerator(renderer);const envScene=new T.Scene();const envSky=new T.Mesh(sky.geometry,sky.material);envScene.add(envSky);
  const envG=new T.Mesh(new T.CircleGeometry(190,24).rotateX(-Math.PI/2),new T.MeshBasicMaterial({color:'#4a4334'}));envG.position.y=-3;envScene.add(envG);
  let envRT=null,envKey=-1;
  const hemi=new T.HemisphereLight('#cfe0f0','#6b543c',.7);scene.add(hemi);
  const sun=new T.DirectionalLight('#fff',3);sun.castShadow=true;sun.shadow.mapSize.set(small?1024:2048,small?1024:2048);Object.assign(sun.shadow.camera,{left:-22,right:22,top:20,bottom:-20,near:5,far:90});sun.shadow.bias=-.0004;sun.shadow.normalBias=.05;scene.add(sun,sun.target);

  // ---------- étapes ----------
  const steps=[];
  const add=(o,a,b,mode='rise',c)=>{o.userData={...o.userData,a,b,mode,c,y:o.position.y,s:o.scale.clone()};o.traverse(m=>{if(m.isMesh&&!m.userData.ns){m.castShadow=m.material!==glass;m.receiveShadow=true}});steps.push(o);scene.add(o);return o};
  const box=(x0,x1,y0,y1,z0,z1,mat)=>{const w=x1-x0,h=y1-y0,d=z1-z0,g=new T.BoxGeometry(w,h,d);g.translate(0,h/2,0);const p=g.attributes.position,n=g.attributes.normal,u=g.attributes.uv;
    for(let i=0;i<p.count;i++){const X=p.getX(i)+(x0+x1)/2,Y=p.getY(i)+y0,Z=p.getZ(i)+(z0+z1)/2;Math.abs(n.getX(i))>.5?u.setXY(i,Z,Y):Math.abs(n.getY(i))>.5?u.setXY(i,X,Z):u.setXY(i,X,Y)}
    const m=new T.Mesh(g,mat);m.position.set((x0+x1)/2,y0,(z0+z1)/2);return m};
  const group=(...a)=>{const g=new T.Group();g.add(...a);return g};

  // terrain avec réservation du bassin
  const P={x0:-13.5,x1:-1.5,z0:9,z1:13.6};
  const sh=new T.Shape([[-150,-150],[150,-150],[150,150],[-150,150]].map(a=>new T.Vector2(...a)));
  sh.holes.push(new T.Path([[P.x0,-P.z1],[P.x1,-P.z1],[P.x1,-P.z0],[P.x0,-P.z0]].map(a=>new T.Vector2(...a))));
  const gg=new T.ShapeGeometry(sh);gg.rotateX(-Math.PI/2);{const p=gg.attributes.position,u=gg.attributes.uv;for(let i=0;i<p.count;i++)u.setXY(i,p.getX(i)/40,p.getZ(i)/40)}
  const soil=new T.Mesh(gg,S({map:soilT,roughness:1}));soil.receiveShadow=true;scene.add(soil);
  const lawnM=S({map:grassT,roughness:1,transparent:true,opacity:0});const lawn=new T.Mesh(gg,lawnM);lawn.position.y=.015;lawn.receiveShadow=true;scene.add(lawn);
  const lid=new T.Mesh(new T.PlaneGeometry(P.x1-P.x0,P.z1-P.z0).rotateX(-Math.PI/2),S({map:soilT,roughness:1}));{const u=lid.geometry.attributes.uv,q=lid.geometry.attributes.position;for(let i=0;i<u.count;i++)u.setXY(i,(q.getX(i)+(P.x0+P.x1)/2)/40,(q.getZ(i)+(P.z0+P.z1)/2)/40)}lid.position.set((P.x0+P.x1)/2,0,(P.z0+P.z1)/2);lid.receiveShadow=true;scene.add(lid);

  // tracé au sol
  const L=[],ln=(a,b,c,d)=>{const n=Math.max(1,Math.round(Math.hypot(c-a,d-b)/.5));for(let i=0;i<n;i++)L.push(a+(c-a)*i/n,.05,b+(d-b)*i/n,a+(c-a)*(i+1)/n,.05,b+(d-b)*(i+1)/n)},rc=(a,b,c,d)=>{ln(a,b,c,b);ln(c,b,c,d);ln(c,d,a,d);ln(a,d,a,b)};
  rc(-7.4,-4.6,9.2,4.2);rc(-8.5,-4.5,1.6,6);rc(1.6,-4.5,3.6,5);rc(3.6,-5,5.4,3.8);ln(-3,-4.6,-3,3.6);ln(-7.4,-.4,1.6,-.4);ln(5.4,-1,9.2,-1);rc(P.x0,P.z0,P.x1,P.z1);rc(-13.5,5.8,3.4,8.7);
  for(let i=-2;i<4;i++){ln(-16,i*3.4-3,-14.6,i*3.4-3)}for(let i=0;i<6;i++)ln(-7+i*3.3,-8.4,-7+i*3.3,-7.2);
  const lg=new T.BufferGeometry();lg.setAttribute('position',new T.Float32BufferAttribute(L,3));
  const lineM=new T.LineBasicMaterial({color:'#fffaf0',transparent:true,fog:false});const plan=new T.LineSegments(lg,lineM);scene.add(plan);
  const stakes=group(...[[-8.5,6],[1.6,6],[9.2,4.2],[9.2,-4.6],[-8.5,-4.6],[P.x0,P.z1],[P.x1,P.z1]].map(([x,z])=>box(x-.05,x+.05,0,.8,z-.05,z+.05,M.pillow)));add(stakes,.015,.05,'rise',.2);

  // ossature
  add(box(-7.8,9.4,-.3,.28,-4.8,5.2,M.conc),.09,.15);
  const xs=[-6.6,-3,.7,4.5,8.3],zs=[-4,-.4,3.1];
  xs.forEach((x,i)=>zs.forEach((z,j)=>{if(x>4&&j===2)z=1.6;const t=.14+(i*3+j)*.0045;add(box(x-.17,x+.17,.28,3.3,z-.17,z+.17,M.conc),t,t+.045);
    const t2=.25+(i*3+j)*.0045;add(box(x-.17,x+.17,3.55,6.75,z-.17,z+.17,M.conc),t2,t2+.045);
    [[t+.02,3.2,.23],[t2+.02,6.7,.36]].forEach(([q,y,e])=>add(group(...[-.1,.1].flatMap(a=>[-.1,.1].map(b=>box(x+a-.018,x+a+.018,y,y+1,z+b-.018,z+b+.018,M.steel)))),q,q+.03,'rise',e))}));
  add(group(box(-8.2,1.5,3.3,3.55,-4.4,5.4,M.conc),box(1.5,9,3.3,3.55,-4.4,2.2,M.conc)),.215,.25,'drop');
  add(group(box(-8.1,1.4,6.75,6.98,-4.4,5.4,M.conc),box(1.4,5.3,6.75,6.98,-4.4,2.2,M.conc)),.33,.365,'drop');
  add(box(5,9,6.35,6.6,-4.4,2.4,M.conc),.34,.375,'drop');

  // enveloppe
  add(box(3.6,5.4,0,8.8,-5,3.8,M.core),.38,.47);
  const st=(...a)=>box(...a,M.stone);
  add(group(st(1.6,2.15,0,7.9,-4.5,5),st(3.05,3.6,0,7.9,-4.5,5),st(2.15,3.05,0,.7,-4.5,5),st(2.15,3.05,3,4.2,-4.5,5),st(2.15,3.05,6.9,7.9,-4.5,5),st(2.15,3.05,0,7.9,-4.5,4.3)),.42,.51);
  const te=(...a)=>box(...a,M.terra);
  add(group(te(5.4,6.1,0,6.8,-4.5,2.6),te(7.1,7.7,0,6.8,-4.5,2.6),te(8.7,9.2,0,6.8,-4.5,2.6),te(6.1,7.1,0,.6,-4.5,2.6),te(7.7,8.7,0,.6,-4.5,2.6),te(6.1,7.1,2.9,4.2,-4.5,2.6),te(7.7,8.7,2.9,4.2,-4.5,2.6),te(6.1,8.7,6.4,6.8,-4.5,2.6),te(6.1,8.7,0,6.8,-4.5,2)),.45,.54);
  add(te(-8.5,1.6,3.5,3.95,-4.5,6),.47,.52,'left');add(te(-8.5,-8.1,3.95,7.1,-4.5,-2.6),.5,.55,'left');add(te(-8.5,-8.1,3.95,7.1,2.4,6),.5,.55,'left');
  add(group(te(-8.5,-8.1,3.95,4.4,-2.6,2.4),te(-8.5,-8.1,6.6,7.1,-2.6,2.4)),.51,.56,'left');
  add(te(-8.5,1.6,3.95,7.1,-4.5,-4.1),.5,.55,'left');add(te(1.2,1.6,3.95,7.1,-4.1,6),.52,.56,'drop');
  add(te(-8.1,-7.1,3.95,7.1,5.5,6),.53,.57,'front');add(te(-.9,1.2,3.95,7.1,5.5,6),.53,.57,'front');add(group(te(-7.1,-.9,3.95,4.3,5.5,6),te(-7.1,-.9,6.8,7.1,5.5,6)),.54,.58,'front');
  add(te(-8.5,1.6,7.1,7.55,-4.5,6),.55,.595,'drop');
  add(group(box(-8.5,1.6,7.55,7.62,-4.5,6,M.black),box(5.4,9.25,6.8,6.87,-4.5,2.65,M.black),box(1.6,3.65,7.9,7.97,-4.5,5.05,M.black)),.59,.61,'drop');

  // intérieurs, vitrages, menuiseries
  const pl=(w,h,x,y,z,mat,ry=0)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),mat);m.position.set(x,y,z);m.rotation.y=ry;return m};
  const rooms=group(box(-7,1.5,.3,3.28,-1.2,-1,M.room),box(-8,1.2,3.98,7.05,.6,.8,M.room),box(6.1,8.7,.6,6.4,2.02,2.06,M.room),box(2.15,3.05,.7,6.9,4.32,4.36,M.room));
  add(rooms,.585,.6,'pop');
  const mull=[],gl=[];const glaz=(x0,x1,y0,y1,z,n,f=.05)=>{gl.push(pl(x1-x0,y1-y0,(x0+x1)/2,(y0+y1)/2,z,glass));for(let i=0;i<=n;i++){const x=x0+(x1-x0)*i/n;mull.push(box(x-f/2-.01,x+f/2+.01,y0,y1,z-.05,z+.07,M.black))}mull.push(box(x0,x1,y0,y0+.08,z-.05,z+.07,M.black),box(x0,x1,y1-.08,y1,z-.05,z+.07,M.black))};
  glaz(-7.2,1.6,.28,3.45,3.7,6);glaz(-7.1,-.9,4.3,6.8,5.2,4);glaz(2.15,3.05,.7,3,4.75,1);glaz(2.15,3.05,4.2,6.9,4.75,1);glaz(6.1,7.1,.6,2.9,2.4,1);glaz(7.7,8.7,.6,2.9,2.4,1);glaz(6.1,7.1,4.2,6.4,2.4,1);glaz(7.7,8.7,4.2,6.4,2.4,1);
  gl.push(pl(7.9,3.17,-7.2,1.865,-.25,glass,-Math.PI/2),pl(5,2.2,-8.25,5.5,-.1,glass,-Math.PI/2));
  for(let i=0;i<=5;i++){const z=-4.2+i*1.58;mull.push(box(-7.26,-7.14,.28,3.45,z-.035,z+.035,M.black))}for(let i=0;i<=3;i++){const z=-2.6+i*1.667;mull.push(box(-8.32,-8.18,4.4,6.6,z-.035,z+.035,M.black))}
  add(group(...mull),.6,.64,'rise');add(group(...gl),.625,.66,'pop');
  const cur=(w,h,x,y,z,rx,ry=0)=>{const m=pl(w,h,x,y,z,M.curt,ry),u=m.geometry.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,u.getX(i)*rx);return m};
  add(group(cur(2.3,2.95,-6,1.85,3.35,2),cur(1.6,2.95,.7,1.85,3.35,1.4),cur(1.7,2.5,-6.2,5.55,4.7,1.5),cur(1.5,2.5,-1.7,5.55,4.7,1.3)),.655,.69,'curtain');
  // salon aperçu
  add(group(box(-4.6,-1,.3,.75,.6,1.6,M.cush),box(-4.6,-1,.75,1.15,.55,.8,M.cush),box(-3.6,-2,.3,.6,2.2,2.9,M.wood),box(-4.3,-2.1,1.7,2.7,-.98,-.94,M.pillow)),.66,.7,'drop');
  const lampG=new T.SphereGeometry(.16,16,12);
  add(group(...[[-3.6,2.5,1.4],[-2.9,2.2,1.4],[-2.2,2.6,1.4],[-5.6,6,3],[-3.4,6.1,3]].map(([x,y,z])=>{const m=new T.Mesh(lampG,M.lamp);m.position.set(x,y,z);m.userData.ns=1;return m})),.68,.7,'pop');
  // appliques sur pierre
  add(group(box(1.75,1.95,2,2.45,5,5.1,M.lamp),box(3.25,3.45,2,2.45,5,5.1,M.lamp)),.7,.72,'pop');

  // bassin, plages, terrasse
  const {x0,x1,z0,z1}=P;
  add(group(box(x0,x1,-1.5,-1.4,z0,z1,M.basin),box(x0-.05,x0,-1.5,0,z0,z1,M.basin),box(x1,x1+.05,-1.5,0,z0,z1,M.basin),box(x0,x1,-1.5,0,z0-.05,z0,M.basin),box(x0,x1,-1.5,0,z1,z1+.05,M.basin)),.6,.61,'pop');
  const wm=new T.Mesh(new T.PlaneGeometry(x1-x0,z1-z0).rotateX(-Math.PI/2),water);wm.position.set((x0+x1)/2,-1.4,(z0+z1)/2);scene.add(wm);
  add(group(box(x0-.45,x1+.45,.0,.09,z0-.4,z0,M.coping),box(x0-.45,x1+.45,.0,.09,z1,z1+.45,M.coping),box(x0-.45,x0,.0,.09,z0,z1,M.coping),box(x1,x1+.45,.0,.09,z0,z1,M.coping)),.64,.68,'drop');
  for(let i=0;i<14;i++){const a=-13.95+i*1.27;add(box(a,a+1.24,.0,.14,5.2,8.6,M.wood),.655+i*.004,.69+i*.004,'drop')}
  for(let i=0;i<9;i++){const z=6+i*1.35;add(box(5.2,7,.0,.07,z,z+1.1,M.coping),.7+i*.005,.73+i*.005,'drop')}
  const lounger=(x,z,r)=>{const g=group(box(-.42,.42,.16,.34,-1,.55,M.cush),box(-.36,.36,0,.16,-.9,.9,M.black),box(-.26,.26,.5,.66,.75,1.05,M.pillow));const b=box(-.42,.42,0,.16,0,.95,M.cush);b.position.set(0,.3,.5);b.rotation.x=-.62;g.add(b);g.position.set(x,.14,z);g.rotation.y=r;return g};
  add(lounger(.6,9.6,Math.PI/2),.78,.81,'drop');add(lounger(.6,11.2,Math.PI/2),.79,.82,'drop');add(lounger(.6,12.8,Math.PI/2),.8,.83,'drop');

  // ---------- végétal ----------
  const cluster=(n,seg)=>{const p=[],nn=[];for(let i=0;i<n;i++){const u=rnd()*2-1,a=rnd()*6.283,r=Math.sqrt(1-u*u),d=new T.Vector3(r*Math.cos(a),u,r*Math.sin(a)),c=d.clone().multiplyScalar(.72+rnd()*.3),t=new T.Vector3(R(-1,1),R(-1,1),R(-1,1)).cross(d).normalize(),b=d.clone().cross(t).lerp(d,R(0,.7)).normalize(),s=seg*(.6+rnd()*.8);
      [[-.5,0],[.5,0],[0,1.6]].forEach(([k,l])=>{const v=c.clone().addScaledVector(t,k*s).addScaledVector(b,l*s);p.push(v.x,v.y,v.z);nn.push(d.x,d.y+.25,d.z)})}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('normal',new T.Float32BufferAttribute(nn,3));return g};
  const cg=cluster(small?420:760,.17);
  const cf=cluster(small?1300:3000,.062);const foliage=(list,a,b,geo=cg)=>{const m=new T.InstancedMesh(geo,M.leaf,list.length),o=new T.Object3D(),c=new T.Color();list.forEach(([x,y,z,s,h,l],i)=>{o.position.set(x,y,z);o.scale.set(s,s*R(.75,1),s);o.rotation.y=rnd()*6;o.updateMatrix();m.setMatrixAt(i,o.matrix);m.setColorAt(i,c.setHSL(h??R(.2,.27),R(.22,.36),l??R(.16,.27)))});m.castShadow=true;m.receiveShadow=true;m.frustumCulled=false;if(a!=null)add(m,a,b,'grow');else scene.add(m);return m};
  const back=[];for(let i=0;i<84;i++){const a=Math.PI*(-.12+1.24*i/83),r=R(27,42);back.push([Math.cos(a)*r*1.15,R(.6,2),-Math.sin(a)*r+4,R(2.4,4.6),R(.21,.28),R(.09,.15)])}
  foliage(back,null,null,cf);
  const hedge=[];for(let i=0;i<20;i++)hedge.push([-17.5+R(-.5,.5),R(.4,1),-9+i*1.35,R(.9,1.5)]);for(let i=0;i<20;i++)hedge.push([13.5+R(-.6,.6),R(.4,1),-9+i*1.3,R(.9,1.5)]);for(let i=0;i<22;i++)hedge.push([-16+i*1.45,R(.4,1.1),-10+R(-.5,.5),R(1,1.7)]);
  foliage(hedge,.76,.86);
  const beds=[];[[-15.2,6,8],[-15.4,11.5,10],[4.4,6.8,8],[8.2,4.4,10],[2.6,14.8,9],[-9,15.3,10],[9.6,9.5,7]].forEach(([x,z,n])=>{for(let i=0;i<n;i++)beds.push([x+R(-1.4,1.4),R(.1,.4),z+R(-.7,.7),R(.28,.62),rnd()<.16?R(.96,1.0):R(.17,.28),R(.2,.33)])});
  foliage(beds,.78,.88);
  // palmiers
  const frondG=(()=>{const p=[];const N=26,len=2.9;for(let i=0;i<N;i++){const t=i/N,x=len*t,y=.75*Math.sin(t*2.2)-1.5*t*t*t,l=.75*Math.sin(Math.PI*(.12+.86*t))+.05;for(const s of[-1,1]){p.push(x,y,0,x+.1,y,0,x+l*.55,y-l*.45,s*l)}p.push(x,y,-.03,x+len/N,.75*Math.sin((t+1/N)*2.2)-1.5*(t+1/N)**3,0,x,y,.03)}const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.computeVertexNormals();return g})();
  const palm=(x,z,h,a)=>{const g=new T.Group(),lean=R(-.5,.5),cv=new T.CatmullRomCurve3([new T.Vector3(0,0,0),new T.Vector3(lean*.3,h*.5,0),new T.Vector3(lean,h,0)]);const tr=new T.Mesh(new T.TubeGeometry(cv,14,.17,8),M.trunk);g.add(tr);
    const im=new T.InstancedMesh(frondG,M.frond,46),o=new T.Object3D(),c=new T.Color();for(let i=0;i<46;i++){const e=i/46;o.position.set(lean,h,0);o.rotation.set(0,i*2.4,0);o.rotateZ(1.05-1.75*e+R(-.1,.1));o.scale.setScalar(R(.85,1.1));o.updateMatrix();im.setMatrixAt(i,o.matrix);im.setColorAt(i,c.setHSL(R(.2,.25),R(.8,1.2)*.3,.42-.2*e))}im.frustumCulled=false;g.add(im);g.position.set(x,0,z);return add(g,a,a+.08,'grow')};
  M.frond.color.set('#fff');
  palm(-13.8,1.5,9.2,.77);palm(-11.6,-3.4,7.4,.79);palm(11.6,5.4,7.6,.8);palm(10.8,-3.8,9.4,.78);palm(-16.4,14.2,5.2,.81);
  // herbe
  const bl=new T.BufferGeometry();bl.setAttribute('position',new T.Float32BufferAttribute([-.018,0,0,.018,0,0,.03,.2,.02],3));bl.setAttribute('normal',new T.Float32BufferAttribute([0,1,0,0,1,0,0,1,0],3));
  const ng=small?5000:16000,grass=new T.InstancedMesh(bl,S({color:'#fff',side:T.DoubleSide}),ng);{const o=new T.Object3D(),c=new T.Color();let i=0;while(i<ng){const x=R(-19,14),z=R(4,24);if((x>x0-.6&&x<3.6&&z<z1+.6&&z>5)||(x>5&&x<7.2&&z<18)||z<5.4&&x<10)continue;o.position.set(x,.01,z);o.rotation.set(R(-.4,.4),rnd()*6,0);o.scale.setScalar(R(.6,1.5));o.updateMatrix();grass.setMatrixAt(i,o.matrix);grass.setColorAt(i,c.setHSL(R(.19,.25),R(.3,.45),R(.2,.34)));i++}}grass.receiveShadow=true;add(grass,.72,.84,'rise');grass.castShadow=false;

  // grue
  const crane=new T.Group(),lat=(len,w,ax)=>{const a=[],n=Math.round(len/w);for(let i=0;i<n;i++){const s=i*w,e=s+w,f=w/2;[[-f,-f,f,-f],[f,-f,f,f],[f,f,-f,f],[-f,f,-f,-f]].forEach(([a0,b0,c0,d0])=>a.push([[a0,s,b0],[a0,e,b0]],[[a0,s,b0],[c0,e,d0]],[[a0,s,b0],[c0,s,d0]]))}
    const m=new T.InstancedMesh(new T.BoxGeometry(1,1,1),M.crane,a.length),o=new T.Object3D(),u=new T.Vector3(0,1,0);a.forEach(([p,q],i)=>{const A=new T.Vector3(...p),B=new T.Vector3(...q);if(ax){A.set(A.y,A.x,A.z);B.set(B.y,B.x,B.z)}const d=B.clone().sub(A),l=d.length();o.position.copy(A).addScaledVector(d,.5);o.quaternion.setFromUnitVectors(u,d.normalize());o.scale.set(.07,l,.07);o.updateMatrix();m.setMatrixAt(i,o.matrix)});m.castShadow=true;m.frustumCulled=false;return m};
  crane.add(lat(15,1));const jib=new T.Group(),j1=lat(17,.8,true),j2=lat(5,.8,true);j2.rotation.y=Math.PI;jib.add(j1,j2,box(-5,-3.4,-1.1,.2,-.6,.6,M.conc),box(-.5,.5,-.9,.6,.5,1.3,M.slabw));const cable=box(-.02,.02,-6,0,-.02,.02,M.black),load=box(-1,1,-6.3,-6,-.5,.5,M.conc);jib.add(cable,load);jib.position.y=15.4;crane.add(jib);crane.position.set(7.4,0,-8.6);add(crane,.07,.12,'rise',.6);

  // lumières de nuit
  const night=[[-3,2.4,1.5,30,'#ffb066'],[-3.5,5.8,3.5,22,'#ffb066'],[-7.5,-.8,11.2,9,'#4fe0d8'],[2.6,2.6,6,14,'#ffb878']].map(([x,y,z,i,c])=>{const l=new T.PointLight(c,0,14,1.8);l.position.set(x,y,z);l.userData.i=i;scene.add(l);return l});

  // ambiance selon l'avancement : aube, plein jour, crépuscule
  const C=c=>new T.Color(c),key=[
    {p:0,top:C('#5b7fa8'),mid:C('#a9bccb'),low:C('#f0cdb0'),glow:C('#ffb98a'),sun:C('#ffd2a6'),si:2.3,pos:[-30,11,16],h:.75,fog:C('#d9c5b4'),ex:.92},
    {p:.38,top:C('#3f77b5'),mid:C('#86afd2'),low:C('#dfe8ec'),glow:C('#fff0d8'),sun:C('#fff1dc'),si:3.5,pos:[-17,32,22],h:.95,fog:C('#cfdbe0'),ex:.9},
    {p:.72,top:C('#4377ad'),mid:C('#9cb8cc'),low:C('#f1dfc4'),glow:C('#ffdcae'),sun:C('#ffe3ba'),si:3.3,pos:[-24,20,26],h:.85,fog:C('#d8d4c8'),ex:.92},
    {p:.88,top:C('#34507f'),mid:C('#b08d92'),low:C('#ffb27a'),glow:C('#ff9a55'),sun:C('#ffb170'),si:2.5,pos:[-30,8.5,20],h:.6,fog:C('#c69c86'),ex:.95},
    {p:1,top:C('#1c2c52'),mid:C('#5d5a7e'),low:C('#e58a63'),glow:C('#ff7f4a'),sun:C('#ff9a6a'),si:.85,pos:[-32,6,12],h:.5,fog:C('#75606e'),ex:1.08}];
  const views=[ // position, cible
    {p:0,a:[-2,25,27],b:[-1.5,0,4]},{p:.12,a:[-15,12,25],b:[-1,.5,3]},{p:.3,a:[-23,6,15],b:[0,3.4,1]},{p:.46,a:[-19,3.4,21],b:[-.4,4,1.2]},{p:.6,a:[-9,5,25],b:[0,3.9,2]},{p:.74,a:[-2,8.5,28],b:[-1,2.6,4]},{p:.88,a:[-11,3.4,26.5],b:[-1.4,3.7,2.4]},{p:1,a:[-15.5,2.3,23.5],b:[-1.6,4,2]}];
  const cA=new T.CatmullRomCurve3(views.map(v=>new T.Vector3(...v.a)),false,'centripetal'),cB=new T.CatmullRomCurve3(views.map(v=>new T.Vector3(...v.b)),false,'centripetal');
  const par=p=>{let i=0;while(i<views.length-2&&p>views[i+1].p)i++;const f=clamp((p-views[i].p)/(views[i+1].p-views[i].p));return(i+f)/(views.length-1)};
  const tA=new T.Vector3(),tB=new T.Vector3(),mix=(a,b,f)=>a+(b-a)*f;
  let W=1,H=1,pr=-1,look=[0,0],dolly=1;

  function apply(p){
    for(const o of steps){const u=o.userData,k=span(p,u.a,u.b);let v=k>0;if(u.c!=null&&p>u.c){const g=1-span(p,u.c,u.c+.05);o.visible=g>.001;o.scale.y=Math.max(g,.001);continue}
      o.visible=v;if(!v)continue;const m=u.mode;
      if(m==='rise')o.scale.y=Math.max(k,.001);else if(m==='grow')o.scale.setScalar(Math.max(k,.001));else if(m==='drop')o.position.y=u.y+(1-k)*3.2;
      else if(m==='left')o.position.x=(u.px??=o.position.x)-(1-k)*14;else if(m==='front')o.position.z=(u.pz??=o.position.z)+(1-k)*14;else if(m==='curtain')o.scale.y=1}
    lg.setDrawRange(0,Math.floor(L.length/6*span(p,-.03,.075))*2);lineM.opacity=1-span(p,.3,.42);plan.visible=lineM.opacity>0;
    lid.visible=p<.605;lawnM.opacity=span(p,.7,.8);lawn.visible=lawnM.opacity>0;
    wm.visible=p>.7;wm.position.y=-1.35+1.27*span(p,.7,.79);
    jib.rotation.y=2.4+Math.sin(p*17)*1.1;load.position.y=-2.2+Math.sin(p*40)*1.6;cable.scale.y=(-load.position.y)/6;cable.position.y=load.position.y;cable.position.x=load.position.x=9+Math.sin(p*23)*4;
    let i=0;while(i<key.length-2&&p>key[i+1].p)i++;const a=key[i],b=key[i+1],f=ease(clamp((p-a.p)/(b.p-a.p)));
    for(const n of['top','mid','low','glow'])skyU[n].value.lerpColors(a[n],b[n],f);
    const pos=a.pos.map((v,q)=>mix(v,b.pos[q],f));sun.position.set(...pos);skyU.sun.value.set(...pos);sun.color.lerpColors(a.sun,b.sun,f);sun.intensity=mix(a.si,b.si,f);hemi.intensity=mix(a.h,b.h,f);hemi.color.copy(skyU.mid.value);scene.fog.color.lerpColors(a.fog,b.fog,f);renderer.toneMappingExposure=mix(a.ex,b.ex,f);
    const n=span(p,.88,.985);night.forEach(l=>l.intensity=l.userData.i*n);M.room.emissiveIntensity=.95*n;M.curt.emissiveIntensity=.5*n;M.lamp.emissiveIntensity=3.2*n;M.basin.emissiveIntensity=.8*n;glass.opacity=mix(.34,.16,n);
    const ek=Math.round(p*16);if(ek!==envKey){envKey=ek;const r=pm.fromScene(envScene,0,.1,300);scene.environment=r.texture;scene.environmentIntensity=.55;envRT?.dispose();envRT=r}
    renderer.shadowMap.needsUpdate=true;
  }
  function camera(p){const t=par(p);cA.getPoint(t,tA);cB.getPoint(t,tB);tA.sub(tB).multiplyScalar(dolly);const y=look[0]*.12;const x=tA.x*Math.cos(y)-tA.z*Math.sin(y),z=tA.x*Math.sin(y)+tA.z*Math.cos(y);cam.position.set(tB.x+x,Math.max(tB.y+tA.y+look[1]*1.2,1.2),tB.z+z);cam.lookAt(tB)}
  return{
    resize(w,h,dpr){W=w;H=h;renderer.setPixelRatio(dpr);renderer.setSize(w,h,false);cam.aspect=w/h;const a=w/h;cam.fov=a<1?46:34;dolly=a<.62?1.95:a<1?1.4:a<1.5?1.2:1.14;scene.fog.near=38*dolly;scene.fog.far=120*dolly;
      // titre à gauche sur grand écran, en haut sur téléphone
      if(a>=1.2)cam.setViewOffset(w,h,-w*.1,0,w,h);else cam.setViewOffset(w,h,0,-h*.07,w,h);cam.updateProjectionMatrix();pr=-1},
    look(x,y){look=[x,y]},
    render(p,time=0){ripple.offset.set(time*.012,time*.02);if(Math.abs(p-pr)>1e-5){apply(p);pr=p}camera(p);renderer.render(scene,cam)},
    dispose(){renderer.dispose()}
  };
}
