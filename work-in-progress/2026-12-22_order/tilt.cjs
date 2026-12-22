// node tilt.cjs. Flat rim projection, millimetres. Exclude the square around each standoff.
const fs = require('fs'), assert = require('assert');
const source = __dirname+'/';
const deg=Math.PI/180, pitch=2.54, lead=2.11, limit=lead/Math.tan(13*deg);
const cards=fs.readFileSync(source+'shell_codes.csv','utf8').trim().split(/\r?\n/).slice(1).map(s=>{
  const [name,count,left,right]=s.split(','), n=Number(count), L=pitch*(n/2-1);
  const walls=[[-2.97,-5.51,-1.77,2.97],[L+1.77,-5.51,L+2.97,2.97]];
  const fixed=[[-5.59,-7.21,-3.47,4.67],[L+9.65,-7.21,L+10.85,4.67],
      [-13.4,-7.21,L+10.85,-6.01],[-13.4,3.47,L+10.85,4.67],[-1.27,-3.81,L+1.27,1.27],
      [-13.4,-7.21,-12.19,4.67],[-13.4,-6.01,-3.47,-4.57],[-13.4,2.03,-3.47,3.47],
      [L+3.47,-6.01,L+10.85,-4.57],[L+3.47,2.03,L+10.85,3.47]];
  for(const front of [false,true]){
    const y=front?1.77:-5.51, keys=[];
    for(const end of [left,right].entries())for(const k of end[1].split('・')){
      if((k[0]=='手')!==front)continue;
      const x=pitch*(Number(k[1])-1), cx=end[0]?L-x:x;
      keys.push(cx);
      fixed.push(front?[cx-.8,1.97,cx+.8,3.47]:[cx-.8,-6.01,cx+.8,-4.51]);
    }
    let start=-1.77;
    for(const x of keys.sort((a,b)=>a-b)){
      if(start<x-1.3)walls.push([start,y,x-1.3,y+1.2]);
      start=x+1.3;
    }
    walls.push([start,y,L+1.77,y+1.2]);
  }
  if(name==='reg8_574') {
    fixed[2][2]=-2.8;
    fixed.push([4.8,-7.21,L+10.85,-6.01]);
  }
  return {name,n,L,walls,fixed};
});
function clip(poly,axis,val,sign){
  let out=[],b=poly[poly.length-1],inB=(b[axis]-val)*sign>=-1e-9;
  for(const a of poly){
    const inA=(a[axis]-val)*sign>=-1e-9;
    if(inB!==inA){
      const t=(val-b[axis])/(a[axis]-b[axis]);
      out.push([b[0]+(a[0]-b[0])*t,b[1]+(a[1]-b[1])*t]);
    }
    if(inA)out.push(a);
    b=a;inB=inA;
  }
  return out;
}
function hull(pts){
  const a=[];
  pts.sort((p,q)=>p[0]-q[0]||p[1]-q[1]);
  for(const order of [pts,pts.slice().reverse()]){
    let l=a.length;
    for(const p of order){
      while(a.length>l+1){
        const q=a[a.length-2],r=a[a.length-1];
        if((r[0]-q[0])*(p[1]-q[1])-(r[1]-q[1])*(p[0]-q[0])>1e-11)break;
        a.pop();
      }
      a.push(p);
    }
    a.pop();
  }
  return a;
}
function dist(poly,x,y){
  if(!poly.length)return Infinity;
  let a=poly[poly.length-1],inside=poly.length>=3,best=Infinity;
  for(const b of poly){
    const dx=b[0]-a[0],dy=b[1]-a[1],xx=x-a[0],yy=y-a[1];
    if(dx*yy-dy*xx<0)inside=false;
    let k=Math.min(1,Math.max(0,(xx*dx+yy*dy)/(dx*dx+dy*dy||1)));
    best=Math.min(best,(xx-k*dx)**2+(yy-k*dy)**2);
    a=b;
  }
  return inside?0:Math.sqrt(best);
}
function fit(A,B,i,j,phi,ex,ey,detail=false){
  const u=Math.cos(phi*deg),v=Math.sin(phi*deg);
  const ax=pitch*(i>>1),ay=-pitch*(i&1), bx=pitch*(j>>1),by=-pitch*(j&1);
  const x=bx+ex,y=by+ey,tx=x-ax*u+ay*v,ty=y-ax*v-ay*u;
  const verts=[];
  for(const [l,b,r,t] of A.walls){
    const pp=[[l,b],[l,t],[r,t],[r,b]].map(([a,b])=>[tx+u*a-v*b,ty+v*a+u*b]);
    const xmin=Math.min(pp[0][0],pp[1][0],pp[2][0],pp[3][0]),xmax=Math.max(pp[0][0],pp[1][0],pp[2][0],pp[3][0]);
    const ymin=Math.min(pp[0][1],pp[1][1],pp[2][1],pp[3][1]),ymax=Math.max(pp[0][1],pp[1][1],pp[2][1],pp[3][1]);
    for(const [x0,y0,x1,y1] of B.fixed){
      if(xmax<x0-1e-9||xmin>x1+1e-9||ymax<y0-1e-9||ymin>y1+1e-9)continue;
      let p=pp;
      if(xmin<x0)p=clip(p,0,x0,1);
      if(p.length&&xmax>x1)p=clip(p,0,x1,-1);
      if(p.length&&ymin<y0)p=clip(p,1,y0,1);
      if(p.length&&ymax>y1)p=clip(p,1,y1,-1);
      for(const a of p){
        if(!detail&&(a[0]-x)**2+(a[1]-y)**2<best.d**2)return 0;
        verts.push(a);
      }
    }
  }
  const poly=hull(verts),d=dist(poly,x,y);
  if(detail)return {A:A.name,B:B.name,i:i+1,j:j+1,phi,ex,ey,x,y,tx,ty,d,theta:Math.atan2(lead,d)/deg,centerD:dist(poly,bx,by),poly};
  return d;
}
let best={d:0},n=0;
const cube=hull([[1,1],[1,-1],[-1,1],[-1,-1],[0,0]]);
assert(dist(cube,0,0)===0&&dist(cube,1.5,0)===.5&&dist(cube,4,5)===5);
console.log('13 degree threshold',limit);
function scan(phis,offsets){
  for(const A of cards)for(const B of cards)for(const phi of phis)
  for(let i=0;i<A.n;i++)for(let j=0;j<B.n;j++){
    if(A===B&&i===j&&(Math.abs(phi)<6||Math.abs(phi-360)<6))continue;
    for(const ex of offsets)for(const ey of offsets){
      n++;
      if(fit(A,B,i,j,phi,ex,ey)>best.d+1e-9)best=fit(A,B,i,j,phi,ex,ey,true);
    }
  }
  console.log(n,best);
}
const near=[-3,-2,-1,0,1,2,3,177,178,179,180,181,182,183], sh=[-.5,0,.5];
scan(near,sh);
scan(Array.from({length:174},(_,i)=>4+2*(i%87)+(i>=87?180:0)),[0]);
