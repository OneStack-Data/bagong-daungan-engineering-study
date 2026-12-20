import {R,BAY} from './physics.js';
const add=(a,b)=>a.map((v,i)=>v+b[i]), sub=(a,b)=>a.map((v,i)=>v-b[i]), mul=(a,k)=>a.map(v=>v*k);
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const norm=a=>mul(a,1/(Math.hypot(...a)||1));
const color=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
const C={floor:color('#536964'),road:color('#273f42'),stone:color('#778079'),roof:color('#405653'),amber:color('#e7b45d'),green:color('#83d4ab'),cart:color('#c98c4b'),dark:color('#14292e'),crate:color('#b8b496')};
export const point=(x,z,h=0)=>[(R-h)*Math.sin(x/R),R-(R-h)*Math.cos(x/R),z];
function quad(out,a,b,c,d,col){
  const n=norm(cross(sub(b,a),sub(c,a))),light=.63+.37*Math.abs(dot(n,norm([.4,1,.3])));
  for(const v of [a,b,c,a,c,d])out.push(...v,...col.map(x=>x*light));
}
function box(out,x,z,h,w,l,t,col,heading=0,origin=null){
  const p=(a,b,c)=>{let px=x+a,pz=z+b;if(origin){const [ox,oz]=origin;const dx=px-ox,dz=pz-oz;px=ox+dx*Math.cos(heading)+dz*Math.sin(heading);pz=oz+dz*Math.cos(heading)-dx*Math.sin(heading);}return point(px,pz,h+c);};
  const a=p(-w/2,-l/2,0),b=p(w/2,-l/2,0),c=p(w/2,l/2,0),d=p(-w/2,l/2,0),e=p(-w/2,-l/2,t),f=p(w/2,-l/2,t),g=p(w/2,l/2,t),j=p(-w/2,l/2,t);
  quad(out,a,b,f,e,col);quad(out,b,c,g,f,col);quad(out,c,d,j,g,col);quad(out,d,a,e,j,col);quad(out,e,f,g,j,col);
}
function floor(out,x0,x1,z0,z1,h,col){for(let x=x0;x<x1;x+=2){const end=Math.min(x1,x+2);quad(out,point(x,z0,h),point(end,z0,h),point(end,z1,h),point(x,z1,h),col);}}
function world(mode){
  const v=[];
  floor(v,-Math.PI*R,Math.PI*R,-20,150,-.025,C.floor);
  if(mode==='delivery'){
    floor(v,-4,4,0,120,.01,C.road);floor(v,-5,25,60,68,.02,C.road);
    floor(v,2.8,6.7,44,61,.025,C.road);floor(v,6.7,8,44,68,.03,C.stone);
    floor(v,-.12,.12,8,40,.035,C.amber);
    quad(v,point(-.12,40,.04),point(.12,40,.04),point(BAY.x+.12,50,.04),point(BAY.x-.12,50,.04),C.amber);
    floor(v,BAY.x-.12,BAY.x+.12,50,54,.04,C.amber);
    floor(v,6.9,7.1,50,64,.045,C.green);floor(v,7,19,63.9,64.1,.045,C.green);
    for(let z=10;z<120;z+=13){if(z>54&&z<73)continue;for(const x of [-9,9]){if(x>0&&z===49)continue;
      box(v,x,z,0,7,9,5.8,C.stone);box(v,x,z,5.8,7.4,9.4,.22,C.roof);
      const front=x>0?5.45:-5.45;
      box(v,front,z,1.4,.09,3,1.6,C.dark);box(v,front,z+2.8,0,.12,1.1,2.3,C.dark);
      box(v,x>0?4.8:-4.8,z,2.7,1.4,8,.13,C.amber);
      for(const wz of [z-2.5,z+2.5])box(v,front,wz,3.7,.1,1.3,1.25,color('#c1d4c2'));
    }}
    floor(v,3.3,6.3,49,59,.035,C.amber);floor(v,3.45,6.15,49.15,58.85,.04,C.road);
    floor(v,16.5,20,61.5,66.5,.04,C.green);
    box(v,21,64,0,2,7,4,C.stone);box(v,19.95,64,.2,.1,2,2.5,C.dark);box(v,19.5,64,3,1,5,.15,C.green);
  }else{
    floor(v,-94,94,0,120,.01,C.road);
    for(let x=-90;x<=90;x+=10)floor(v,x-.04,x+.04,0,120,.02,color('#657b78'));
    for(let z=0;z<=120;z+=10)floor(v,-94,94,z-.04,z+.04,.02,color('#657b78'));
    floor(v,-90,90,63.9,64.1,.03,C.amber);
    for(let x=-75;x<=75;x+=15){floor(v,x,x+3,64,64.3,.04,C.green);floor(v,x+2.7,x+3,63,65.3,.04,C.green);}
  }
  // Distant geometry makes the enclosing drum curvature visible, without city assets.
  for(let x=-310;x<=310;x+=25){if(Math.abs(x)<(mode==='lab'?100:35))continue;for(let z=12;z<140;z+=24)box(v,x,z,0,9,14,4+(Math.abs(x)%7),C.roof);}
  for(let z=0;z<=140;z+=14)box(v,0,z,108,.8,10,.8,color('#d4e6c5'));
  return new Float32Array(v);
}
function vehicle(out,s,park=false){
  const x=s.x,z=s.z,heading=s.heading,hand=s.hand&&!park;
  const b=(dx,dz,h,w,l,t,c)=>box(out,x+dx,z+dz,h,w,l,t,c,heading,[x,z]);
  const wheel=(dx,dz,r)=>{
    const p=(a,b,c)=>point(x+a*Math.cos(heading)+b*Math.sin(heading),z+b*Math.cos(heading)-a*Math.sin(heading),c);
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6+s.wheel,bb=a+Math.PI/6;
      const l0=p(dx-.075,dz+Math.sin(a)*r,r+Math.cos(a)*r),l1=p(dx-.075,dz+Math.sin(bb)*r,r+Math.cos(bb)*r),r0=p(dx+.075,dz+Math.sin(a)*r,r+Math.cos(a)*r),r1=p(dx+.075,dz+Math.sin(bb)*r,r+Math.cos(bb)*r);
      quad(out,l0,l1,r1,r0,C.dark);quad(out,p(dx+.076,dz,r),r0,r1,p(dx+.076,dz,r),i%3?C.dark:C.amber);
    }
  };
  if(hand){
    b(0,0,.24,.6,.9,.12,C.cart);for(const dx of [-.23,.23])for(const dz of [-.32,.32])wheel(dx,dz,.14);
    b(-.26,-.58,.35,.04,.04,.7,C.stone);b(.26,-.58,.35,.04,.04,.7,C.stone);b(0,-.58,1.01,.56,.05,.05,C.stone);
    if(s.cargo)b(0,0,.36,.47,.64,.45,C.crate);
  }else{
    b(0,0,.35,1.05,2.15,.18,C.cart);wheel(-.43,-.82,.24);wheel(-.43,.82,.24);wheel(.48,-.15,.24);
    b(-.3,-.2,.53,.35,.5,.25,C.dark);b(-.3,-.42,.75,.35,.08,.4,C.dark);
    b(.28,-.12,.53,.5,1.7,.12,C.stone);if(s.cargo>0){for(let i=0;i<(s.cargo>150?3:2);i++)b(.28,-.65+i*.52,.65,.43,.46,.5,C.crate);}
    for(const dz of [-.9,.9])b(-.5,dz,.53,.04,.04,1.05,C.stone);
    b(-.25,0,1.58,.65,2.4,.08,C.cart);b(-.3,.6,.9,.45,.06,.06,C.dark);
  }
}
export function createRenderer(canvas){
  const gl=canvas.getContext('webgl',{antialias:true});if(!gl)throw new Error('WebGL is unavailable in this browser.');
  const shader=(type,src)=>{const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(s));return s;};
  const program=gl.createProgram();
  gl.attachShader(program,shader(gl.VERTEX_SHADER,'attribute vec3 p;attribute vec3 c;uniform mat4 vp;varying vec3 col;varying float depth;void main(){gl_Position=vp*vec4(p,1.);col=c;depth=gl_Position.w;}'));
  gl.attachShader(program,shader(gl.FRAGMENT_SHADER,'precision mediump float;varying vec3 col;varying float depth;void main(){float fog=clamp((depth-35.)/240.,0.,.8);gl_FragColor=vec4(mix(col,vec3(.10,.19,.22),fog),1.);}'));
  gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));gl.useProgram(program);
  const vp=gl.getUniformLocation(program,'vp'),pos=gl.getAttribLocation(program,'p'),col=gl.getAttribLocation(program,'c');
  gl.enable(gl.DEPTH_TEST);gl.clearColor(.10,.19,.22,1);
  const staticBuffer=gl.createBuffer(),dynamic=gl.createBuffer();let mode=null,count=0,camera=null;
  const draw=(buffer,n)=>{gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.vertexAttribPointer(pos,3,gl.FLOAT,false,24,0);gl.vertexAttribPointer(col,3,gl.FLOAT,false,24,12);gl.enableVertexAttribArray(pos);gl.enableVertexAttribArray(col);gl.drawArrays(gl.TRIANGLES,0,n);};
  return function render(s,dt){
    const ratio=Math.min(devicePixelRatio,1.75),w=Math.round(canvas.clientWidth*ratio),h=Math.round(canvas.clientHeight*ratio);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}gl.viewport(0,0,w,h);
    if(mode!==s.mode){mode=s.mode;const data=world(mode);count=data.length/6;gl.bindBuffer(gl.ARRAY_BUFFER,staticBuffer);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);camera=null;}
    const behind=s.hand?4.3:6.8;
    const targetCam=point(s.x-Math.sin(s.heading)*behind,s.z-Math.cos(s.heading)*behind,s.hand?3.1:3.9);
    camera=camera?camera.map((v,i)=>v+(targetCam[i]-v)*(1-Math.exp(-dt*6))):targetCam;
    const target=point(s.x+Math.sin(s.heading)*4,s.z+Math.cos(s.heading)*4,.7);
    // Shift the view centre right so the vehicle is not covered by the instrument panel.
    const up=[-Math.sin(s.x/R),Math.cos(s.x/R),0],back=norm(sub(camera,target)),right=norm(cross(up,back)),u=cross(back,right);
    const view=[right[0],u[0],back[0],0,right[1],u[1],back[1],0,right[2],u[2],back[2],0,-dot(right,camera),-dot(u,camera),-dot(back,camera),1];
    const f=1/Math.tan(Math.PI/6),near=.1,far=500,aspect=w/h;
    const projection=[f/aspect,0,0,0,0,f,0,0,canvas.clientWidth>800?-.25:-.2,0,(far+near)/(near-far),-1,0,0,2*far*near/(near-far),0];
    const matrix=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)matrix[c*4+r]+=projection[k*4+r]*view[c*4+k];
    gl.uniformMatrix4fv(vp,false,matrix);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);draw(staticBuffer,count);
    const vertices=[];vehicle(vertices,s);if(s.hand&&s.park){
      vehicle(vertices,{...s,...s.park,hand:false,cargo:150,wheel:0},true);
      if(s.stage===2)for(let i=0;i<48;i++){
        const a=i*Math.PI/24,b=(i+1)*Math.PI/24;
        const p=(angle,r)=>point(s.park.x+Math.sin(angle)*r,s.park.z+Math.cos(angle)*r,.055);
        quad(vertices,p(a,2.5),p(a,2.6),p(b,2.6),p(b,2.5),C.green);
      }
    }
    gl.bindBuffer(gl.ARRAY_BUFFER,dynamic);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.DYNAMIC_DRAW);draw(dynamic,vertices.length/6);
  };
}
