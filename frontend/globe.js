"use strict";
(() => {
  let data=null,particles=null;
  const el=id=>document.getElementById(id);
  function render(){
    if(!data)return;if(particles)particles.stop();particles=null;
    const {layer,mode,center}=EarthControls.values(),f=data.fields[layer];
    EarthScalar.render(el("base"),f,mode,center,data.coastlines);
    el("legend").replaceChildren();
    if(!f){el("status").textContent="Layer unavailable — no validated data. No synthetic substitution.";return;}
    const age=(Date.now()-Date.parse(f.valid))/3600000;
    el("status").textContent=(f.kind==="synthetic"?"SYNTHETIC TEST DATA — NOT OBSERVATIONS":f.kind.toUpperCase())+" | "+f.source+" | valid "+f.valid+(age>(f.time_semantics==="daily_mean"?48:12)?" | Historical/stale":"")+(f.time_semantics==="daily_mean"?" | Daily mean":"")+(f.actual_depth_m!=null?" | actual depth "+f.actual_depth_m.toFixed(2)+" m":"");
    const [lo,hi,colors]=f.scale,ramp=document.createElement("span");ramp.className="ramp";ramp.style.background="linear-gradient(90deg,"+colors.join(",")+")";
    el("legend").append(f.label+" ("+f.units+"): "+lo+" ",ramp," "+hi+" (clipped)");
    if(f.period_start&&f.period_end){const interval=document.createElement("div");interval.textContent="UTC period: "+f.period_start+" to "+f.period_end;el("legend").append(interval);}
    if(f.provenance_note){const p=document.createElement("div");p.textContent=f.provenance_note;el("legend").append(p);}
    if(f.interpretation){const note=document.createElement("div");note.textContent=f.interpretation;el("legend").append(note);}
    if(f.attribution){const credit=document.createElement("div");credit.textContent=f.attribution;el("legend").append(credit);}
    const [u,v]=layer==="wind"?["u10","v10"]:layer==="ocean_speed"?["ocean_u","ocean_v"]:[null,null];
    if(u&&data.fields[u]&&data.fields[v]&&!EarthControls.paused){
      const a=data.fields[u],b=data.fields[v];
      if(a.valid===b.valid&&a.run===b.run&&a.source===b.source&&a.valid===f.valid){
        const C=layer==="wind"?EarthParticles:EarthOceanParticles;particles=new C(el("particles"),a,b,mode,center);particles.start();
      }
    }
  }
  async function reload(){
    try{const obj=window.EMBEDDED_DATA||await (await fetch(window.DATA_URL||"data.json",{cache:"no-store"})).json();if(obj.schema!==1||!obj.fields)throw Error("Invalid data schema");data=obj;render();}
    catch(e){el("status").textContent="Data reload failed: "+e.message+(data?" (retaining prior view)":"");}
  }
  EarthControls.init(render,reload);if(window.INITIAL_LAYER)el("layer").value=window.INITIAL_LAYER;
  reload();if(!window.EMBEDDED_DATA)setInterval(reload,300000);
})();
