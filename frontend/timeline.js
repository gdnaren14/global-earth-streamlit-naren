"use strict";
(function(){
  const model=()=>{
    function validate(data){
      if(!data||data.schema!==1||!["model","synthetic"].includes(data.kind)||!Array.isArray(data.frames)||data.frames.length<1||data.frames.length>25)throw Error("Invalid timeline");
      for(let i=0;i<data.frames.length;i++){
        const a=data.frames[i],f=a.fields?.[data.layer];
        if(!f||f.kind!==data.kind||f.valid!==a.valid||!Number.isFinite(Date.parse(a.valid))||(i&&Date.parse(a.valid)<=Date.parse(data.frames[i-1].valid)))throw Error("Invalid frame metadata");
        if(data.mode==="forecast"&&(!a.run||a.run!==data.frames[0].run))throw Error("Mixed forecast runs");
      }
      return data;
    }
    function advance(i,n,loop){return i+1<n?i+1:loop?0:null;}
    return {validate,advance};
  };
  if(typeof module!=="undefined"&&module.exports){module.exports=model();return;}
  const api=model(),el=id=>document.getElementById(id);
  let data=null,i=0,task=null,particles=null;
  function stop(){if(task!==null)clearTimeout(task);task=null;el("play").textContent="Play";}
  function draw(){
    if(!data)return;
    if(particles)particles.stop();particles=null;
    const row=data.frames[i],f=row.fields[data.layer],mode=el("projection").value,center=Number(el("center").value);
    el("frame").value=i;el("date").value=i;el("prev").disabled=i===0;el("next").disabled=i===data.frames.length-1;
    el("status").textContent=(data.kind==="synthetic"?"SYNTHETIC DEMO — NOT OBSERVATIONS | ":"MODEL | ")+f.source+" | frame "+(i+1)+"/"+data.frames.length+" | valid "+row.valid+" | run "+(row.run||"not reported");
    EarthScalar.render(el("base"),f,mode,center,data.coastlines);
    const [lo,hi,colors]=f.scale,ramp=document.createElement("span");ramp.className="ramp";ramp.style.background="linear-gradient(90deg,"+colors.join(",")+")";
    el("legend").replaceChildren(f.label+" ("+f.units+") "+lo+" ",ramp," "+hi+" (fixed scale; clipped)");
    el("note").textContent=(data.gaps?.length?"Archive contains "+data.gaps.length+" timestamp gap(s). ":"")+(f.interpretation||"")+" "+(f.attribution||"")+(f.actual_depth_m!=null?" Actual depth "+f.actual_depth_m.toFixed(2)+" m.":"");
    const [u,v]=data.layer==="wind"?["u10","v10"]:data.layer==="ocean_speed"?["ocean_u","ocean_v"]:[null,null];
    if(u&&el("motion").checked&&row.fields[u]&&row.fields[v]){
      const a=row.fields[u],b=row.fields[v];
      if(a.valid===row.valid&&b.valid===row.valid&&a.run===b.run&&a.source===b.source){const C=data.layer==="wind"?EarthParticles:EarthOceanParticles;particles=new C(el("particles"),a,b,mode,center);particles.start();}
    }
  }
  function select(n){stop();i=Math.min(data.frames.length-1,Math.max(0,n));draw();}
  function tick(){const next=api.advance(i,data.frames.length,el("loop").checked);if(next===null){stop();return;}i=next;draw();task=setTimeout(tick,Number(el("speed").value));}
  el("play").onclick=()=>{if(!data)return;if(task!==null){stop();return;}if(i===data.frames.length-1){i=0;draw();}el("play").textContent="Pause";task=setTimeout(tick,Number(el("speed").value));};
  el("prev").onclick=()=>select(i-1);el("next").onclick=()=>select(i+1);
  el("frame").oninput=()=>select(Number(el("frame").value));el("date").onchange=()=>select(Number(el("date").value));
  for(const key of ["projection","center","motion"])el(key).oninput=draw;
  el("speed").onchange=()=>{if(task!==null){clearTimeout(task);task=setTimeout(tick,Number(el("speed").value));}};
  (async()=>{try{
    const res=window.TIMELINE_DATA||await (async()=>{const r=await fetch(window.TIMELINE_URL||"data.json");if(!r.ok)throw Error("Timeline fetch failed");return r.json();})();
    data=api.validate(res);el("summary").textContent=data.mode.replace("_"," ")+" • "+data.frames.length+" available frames • "+data.cadence_hours+"h nominal cadence";
    el("frame").max=data.frames.length-1;el("play").disabled=data.frames.length===1;
    for(const [n,r] of data.frames.entries()){const option=document.createElement("option");option.value=n;option.textContent=r.valid;el("date").append(option);}
    draw();
  }catch(e){el("status").textContent=e.message;el("play").disabled=true;}})();
})();
