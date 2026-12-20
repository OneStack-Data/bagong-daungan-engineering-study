// SI units. x is circumferential arc length, positive spinward; z is axial.
export const R=112, G=9.80665;
export const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export const BAY={x:4.7,z:54,minX:3.5,maxX:5.7,minZ:50.5,maxZ:57.5};
export const inBay=s=>s.x>=BAY.minX&&s.x<=BAY.maxX&&s.z>=BAY.minZ&&s.z<=BAY.maxZ;
export const stowDistance=s=>s.park?Math.hypot(s.x-s.park.x,s.z-s.park.z):Infinity;
export function actionHint(s){
  if(s.mode!=='delivery')return 'Use the apron controls to compare spin directions.';
  if(s.stage===3)return 'Delivery complete — 50 kg delivered.';
  if(s.stage===0&&!inBay(s))return 'Pull fully into the amber roadside bay.';
  if(s.stage===1&&Math.hypot(s.x-18,s.z-64)>2)return 'Follow the green path to the shop.';
  if(s.stage===2&&stowDistance(s)>2.6)return `Return to the sidecar — ${Math.max(0,stowDistance(s)-2.6).toFixed(1)} m to stow area.`;
  if(Math.hypot(s.vx,s.vz)>.12)return 'Brake to a stop before handling cargo.';
  if(s.stage===0&&!s.parked)return 'Press P to set the parking brake.';
  return ['Take handcart · E','Deliver 50 kg · E','Stow handcart · E'][s.stage];
}
export function normalAcceleration(rpm,vx=0){const w=rpm*Math.PI/30;return (w*R+vx)**2/R;}
export function createState(mode='delivery'){
  return {mode,x:0,z:8,vx:0,vz:0,heading:0,steer:0,rpm:2,cargo:200,hand:false,parked:false,stage:0,grip:.65,slip:0,distance:0,wheel:0,park:null};
}
export function step(s,input,dt){
  if(s.parked)return;
  const hand=s.hand, speed=Math.hypot(s.vx,s.vz);
  const forward=s.vx*Math.sin(s.heading)+s.vz*Math.cos(s.heading);
  s.steer+=(clamp(input.steer||0,-1,1)*.48-s.steer)*Math.min(1,dt*5);
  s.heading-=forward*Math.tan(s.steer)/(hand?.65:1.65)*dt;
  const fx=Math.sin(s.heading),fz=Math.cos(s.heading),rx=fz,rz=-fx;
  const lateral=s.vx*rx+s.vz*rz;
  const normal=normalAcceleration(s.rpm,s.vx), budget=s.grip*normal;
  const mass=(hand?25:280)+s.cargo; // mass fixtures, not accepted vehicle engineering
  const cap=hand?1.5:s.mode==='lab'?5:3;
  const throttle=clamp(input.throttle||0,-1,1);
  let drive=throttle*(hand?110:650)/mass;
  if((forward>=cap&&drive>0)||(forward<=-1.2&&drive<0))drive=0;
  // Braking never reverses the longitudinal velocity in a single step.
  if(input.brake)drive=-Math.sign(forward)*Math.min(Math.abs(forward)/dt,4);
  else drive-=Math.sign(forward)*Math.min(Math.abs(forward)/dt,.035*normal);
  const side=-lateral*(hand?12:7), demand=Math.hypot(drive,side);
  const scale=demand>budget?budget/demand:1;
  s.slip=demand>budget?1-budget/demand:0;
  s.vx+=(fx*drive+rx*side)*scale*dt;
  s.vz+=(fz*drive+rz*side)*scale*dt;
  const ox=s.x,oz=s.z;
  s.x+=s.vx*dt;s.z+=s.vz*dt;
  // Powered vehicles may leave the axial lane only in the roadside pull-over.
  if(s.mode==='delivery'){
    const onRoad=s.x>=-2.8&&s.x<=2.8;
    const inPullOver=s.x>=2.8&&s.x<=6&&s.z>=44&&s.z<=61;
    const onSidewalk=s.x>=2.8&&s.x<=8&&s.z>=44&&s.z<=68;
    const onCrossStreet=s.x>=2.8&&s.x<=21&&s.z>=60&&s.z<=68;
    if(!(onRoad||(hand?(onSidewalk||onCrossStreet):inPullOver))){s.x=ox;s.z=oz;s.vx=0;s.vz=0;}
  }else if(Math.abs(s.x)>90){s.x=clamp(s.x,-90,90);s.vx=0;}
  if(s.z<3||s.z>112){s.z=clamp(s.z,3,112);s.vz=0;}
  s.distance+=Math.hypot(s.x-ox,s.z-oz);s.wheel+=forward*dt/(hand?.14:.24);
  if(speed<.015&&!throttle&&input.brake){s.vx=0;s.vz=0;}
}
export function interact(s){
  if(s.mode!=='delivery')return 'Use the test apron to compare spinward and antispinward travel.';
  if(Math.hypot(s.vx,s.vz)>.12)return 'Stop fully before handling cargo.';
  if(s.stage===0){
    if(!inBay(s))return 'Pull out of the travel lane into the amber roadside bay.';
    if(!s.parked)return 'Set the parking brake with P first.';
    s.park={x:s.x,z:s.z,heading:s.heading};s.hand=true;s.parked=false;s.cargo=50;s.x=s.park.x+1.5;s.z=s.park.z;s.heading=0;s.vx=0;s.vz=0;s.stage=1;
    return '50 kg transferred. Follow the sidewalk to the green cross street.';
  }
  if(s.stage===1){
    if(Math.hypot(s.x-18,s.z-64)>2)return 'Take the handcart to the green shop marker.';
    s.stage=2;s.cargo=0;return 'Delivered. Return the empty handcart to the parked sidecar.';
  }
  if(s.stage===2){
    if(stowDistance(s)>2.6)return actionHint(s);
    s.hand=false;s.x=s.park.x;s.z=s.park.z;s.heading=s.park.heading;s.parked=true;s.vx=0;s.vz=0;s.cargo=150;s.stage=3;
    return 'Round complete. 50 kg delivered; 150 kg remain secured on the sidecar.';
  }
  return 'Round complete. Reset to drive again, or try the physics apron.';
}
