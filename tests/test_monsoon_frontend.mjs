import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import assert from "node:assert/strict";
const html=readFileSync(new URL("../frontend/monsoon_circulation.html",import.meta.url),"utf8");
const field=(label,units)=>({label,units,valid:"2026-12-14T00:00:00Z",scale:[0,20,["#000","#fff"]]});
const data={fields:{rainfall:field("Rain","mm/h"),pressure:field("Pressure","hPa"),wind:field("Wind","m/s"),u10:{},v10:{}},coastlines:[]};
const code=html.match(/<script>\s*("use strict";[\s\S]*?)<\/script>/)[1].replace("__PAYLOAD__",JSON.stringify(data)).replace("__SCALAR__",JSON.stringify("rainfall")).replace("__CENTER__","80").replace("__PROJECTION__",JSON.stringify("globe"));
const nodes={};
for(const key of ["heading","lo","hi","ramp","base","particles","toggle","inspect"]){
 nodes[key]={style:{},width:960,height:480,textContent:"",listeners:{},addEventListener(k,v){this.listeners[k]=v},setAttribute(k,v){this[k]=v},
 getBoundingClientRect(){return {left:0,top:0,width:960,height:480}}};
}
let starts=0,stops=0,draws=0,inside=true,mask=false,reduced=false;
const globals={document:{getElementById:k=>nodes[k]},EarthScalar:{render(){draws++},nearest:f=>mask?null:f.label==="Rain"?2:f.label==="Pressure"?1000:3},
 EarthProjection:{invert:()=>inside?[70,10]:null},EarthParticles:class{start(){starts++}stop(){stops++}},matchMedia:()=>({matches:reduced})};
runInNewContext(code,globals);
assert.equal(draws,1);assert.equal(starts,1);
nodes.toggle.listeners.click();assert.equal(stops,1);
nodes.toggle.listeners.click();assert.equal(starts,2);
nodes.base.listeners.pointermove({clientX:10,clientY:10});assert.match(nodes.inspect.textContent,/Rain 2\.00 mm\/h.*Wind 4\.2 m\/s.*MSLP 1000\.0/);
mask=true;nodes.base.listeners.pointermove({clientX:10,clientY:10});assert.match(nodes.inspect.textContent,/masked/);
inside=false;nodes.base.listeners.pointermove({clientX:10,clientY:10});assert.equal(nodes.inspect.textContent,"Outside the globe");
reduced=true;runInNewContext(code,globals);assert.equal(nodes.toggle.textContent,"Play particles");
console.log("Mock DOM: combined scalar rendering, particle controls, multi-variable hover, mask handling, reduced motion PASS");
