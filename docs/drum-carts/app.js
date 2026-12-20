import {createState,step,interact,actionHint,normalAcceleration,G} from './physics.js';
import {createRenderer} from './scene.js';
const $=id=>document.getElementById(id),keys=new Set();
let s=createState(),paused=false,render,driveLatched=false,brakeLatched=false;
const say=t=>{$('toast').textContent=t;};
try{render=createRenderer($('scene'));}catch(e){say(e.message);throw e;}
const reset=(mode=s.mode)=>{driveLatched=false;brakeLatched=false;s=createState(mode);s.rpm=Number($('drum').value);s.grip=Number($('friction').value);if(mode==='lab'){s.z=64;s.heading=Math.PI/2;}$('labtools').hidden=mode!=='lab';document.querySelector('.cargo-action').hidden=mode!=='delivery';document.querySelector('.progress').hidden=mode!=='delivery';$('delivery').classList.toggle('selected',mode==='delivery');$('lab').classList.toggle('selected',mode==='lab');$('reset').textContent=mode==='lab'?'Reset apron ↺':'Restart round ↺';keys.clear();say(mode==='lab'?'With spin: heavier. Against spin: lighter. Compare at the same speed.':'Follow the amber guide into the roadside bay.');};
function park(){if(Math.hypot(s.vx,s.vz)>.12){say('Brake to a stop before setting the parking brake.');return;}s.parked=!s.parked;s.vx=0;s.vz=0;driveLatched=false;brakeLatched=false;say(s.parked?'Parking brake set. E handles cargo at the loading bay.':'Parking brake released.');}
function cargoAction(){
  if(paused){say('Resume the prototype before handling cargo.');return;}
  driveLatched=false;keys.clear();brakeLatched=true;
  const oldStage=s.stage;say(interact(s));
  if(s.stage!==oldStage){brakeLatched=false;s.vx=0;s.vz=0;}
  $('scene').focus();
}
function action(k){if(k==='p')park();if(k==='e')cargoAction();if(k==='r')reset();}
window.addEventListener('keydown',e=>{if(['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;const k=e.key.toLowerCase();if(e.target.tagName==='BUTTON'&&k===' ')return;if(['w','a','s','d',' ','p','e','r'].includes(k)){e.preventDefault();keys.add(k);if(!e.repeat)action(k);}});
window.addEventListener('keyup',e=>keys.delete(e.key.toLowerCase()));
window.addEventListener('blur',()=>{keys.clear();driveLatched=false;});
document.addEventListener('visibilitychange',()=>{if(document.hidden){keys.clear();paused=true;$('pause').textContent='Resume';}});
$('pause').onclick=()=>{paused=!paused;$('pause').textContent=paused?'Resume':'Pause';keys.clear();$('scene').focus();};
$('reset').onclick=()=>{reset();$('scene').focus();};$('delivery').onclick=()=>{reset('delivery');$('scene').focus();};$('lab').onclick=()=>{reset('lab');$('scene').focus();};
$('drum').onchange=()=>{s.rpm=Number($('drum').value);$('scene').focus();};
$('friction').oninput=()=>{s.grip=Number($('friction').value);$('mu').textContent=s.grip.toFixed(2);};
for(const [id,heading] of [['spinward',Math.PI/2],['antispin',-Math.PI/2]])$(id).onclick=()=>{driveLatched=false;brakeLatched=false;keys.clear();s.x=0;s.z=64;s.vx=0;s.vz=0;s.heading=heading;s.steer=0;s.parked=false;$('scene').focus();say('Test reset at rest. Hold W to compare wheel loading.');};
document.querySelectorAll('[data-key]').forEach(b=>{b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);keys.add(b.dataset.key);};for(const event of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(event,()=>keys.delete(b.dataset.key));});
$('touchpark').onclick=park;$('touchuse').onclick=cargoAction;$('cargoAction').onclick=cargoAction;
$('drive').onclick=()=>{driveLatched=driveLatched===1?0:1;brakeLatched=false;$('scene').focus();};
$('reverse').onclick=()=>{driveLatched=driveLatched===-1?0:-1;brakeLatched=false;$('scene').focus();};
$('stop').onclick=()=>{driveLatched=false;brakeLatched=true;$('scene').focus();};
const titles=['01 / Pull into the roadside bay','02 / Take the handcart to the shop','03 / Return the empty handcart','Delivery complete'];
const instructions=['Follow the amber guide off the travel lane. Park inside the outlined bay, press P, then E.','Follow the sidewalk, then the green cross street. Stop at the shop and press E to deliver 50 kg.','Return to the green ring around your parked sidecar. Brake, then press E or click Stow handcart.','50 kg delivered. The remaining 150 kg stay on the sidecar. Restart or explore the physics apron.'];
function hud(){
  $('actionHint').textContent=actionHint(s);$('cargoAction').textContent=['Take handcart · E','Deliver cargo · E','Stow handcart · E','Round complete'][s.stage];$('cargoAction').disabled=s.mode!=='delivery'||s.stage===3;document.querySelector('.cargo-action').hidden=s.mode!=='delivery';
  $('drive').textContent=driveLatched===1?'Release':'Drive';$('reverse').textContent=driveLatched===-1?'Release':'Reverse';
  const speed=Math.hypot(s.vx,s.vz),load=normalAcceleration(s.rpm,s.vx)/G;
  $('speed').textContent=speed.toFixed(1);$('weight').textContent=load.toFixed(2);$('loadbar').style.width=Math.min(100,load/1.5*100)+'%';$('position').textContent=s.x.toFixed(1)+' / '+s.z.toFixed(1)+' m';
  $('cargo').textContent=s.cargo+' kg'+(s.hand?' · handcart':'');$('brake').textContent=s.parked?'Set':'Released';$('grip').textContent=s.slip>.08?'Grip limited':'Within grip';
  $('direction').textContent=Math.abs(s.vx)<.1?'Axial / at rest':s.vx>0?'With spin →':'← Against spin';
  $('objective').textContent=s.mode==='lab'?'Circumferential test apron':titles[s.stage];
  $('instruction').textContent=s.mode==='lab'?'Drive across the drum. Change direction to feel the difference in available grip.':instructions[s.stage];
  $('progress').style.width=s.mode==='lab'?'100%':(s.stage===0?Math.min(25,Math.max(0,(s.z-8)/46*25)):s.stage/3*100)+'%';
}
let last=performance.now(),accumulator=0;
function frame(now){const dt=Math.min(.05,(now-last)/1000);last=now;if(keys.has('w')||keys.has('s')||keys.has(' ')){driveLatched=false;brakeLatched=false;}if(!paused){accumulator+=dt;while(accumulator>=1/120){step(s,{throttle:keys.has('w')?1:keys.has('s')?-1:driveLatched||0,steer:(keys.has('d')?1:0)-(keys.has('a')?1:0),brake:keys.has(' ')||brakeLatched},1/120);accumulator-=1/120;}}render(s,dt);hud();reset('lab');
requestAnimationFrame(frame);}
reset('lab');
requestAnimationFrame(frame);
