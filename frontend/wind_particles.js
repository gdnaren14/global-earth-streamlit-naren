"use strict";
window.EarthParticles = class {
  constructor(canvas,u,v,mode,center,seconds=850){
    this.canvas=canvas;this.u=u;this.v=v;this.mode=mode;this.center=center;this.seconds=seconds;
    this.points=Array.from({length:450},()=>this.seed());this.id=null;
  }
  seed(){return {x:Math.random()*360-180,y:Math.random()*160-80,life:Math.floor(Math.random()*90)+20};}
  frame(){
    const ctx=this.canvas.getContext("2d"),w=this.canvas.width,h=this.canvas.height;
    ctx.globalCompositeOperation="destination-out";ctx.fillStyle="rgba(0,0,0,.12)";ctx.fillRect(0,0,w,h);
    ctx.globalCompositeOperation="source-over";ctx.strokeStyle="rgba(235,249,255,.7)";ctx.lineWidth=.85;
    const project=(x,y)=>EarthProjection.project(x,y,w,h,this.mode,this.center);
    this.points=this.points.map(p=>{
      const a=EarthScalar.nearest(this.u,p.x,p.y),b=EarthScalar.nearest(this.v,p.x,p.y);
      if(!Number.isFinite(a)||!Number.isFinite(b)||p.life--<=0||Math.abs(p.y)>83)return this.seed();
      const r=Math.PI/180,dx=a*this.seconds/(6371000*r*Math.max(.1,Math.cos(p.y*r))),dy=b*this.seconds/(6371000*r);
      const old=project(p.x,p.y);p.x=EarthProjection.wrap(p.x+dx);p.y+=dy;const next=project(p.x,p.y);
      if(!Number.isFinite(EarthScalar.nearest(this.u,p.x,p.y))||!Number.isFinite(EarthScalar.nearest(this.v,p.x,p.y)))return this.seed();
      if(old&&next&&Math.hypot(next[0]-old[0],next[1]-old[1])<w*.15){ctx.beginPath();ctx.moveTo(...old);ctx.lineTo(...next);ctx.stroke();}
      return p;
    });this.id=requestAnimationFrame(()=>this.frame());
  }
  start(){if(this.id===null)this.id=requestAnimationFrame(()=>this.frame());}
  stop(){if(this.id!==null)cancelAnimationFrame(this.id);this.id=null;this.canvas.getContext("2d").clearRect(0,0,this.canvas.width,this.canvas.height);}
};
