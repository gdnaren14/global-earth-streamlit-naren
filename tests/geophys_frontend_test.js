"use strict";
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path"),{webcrypto}=require("node:crypto");
const controls={};
function element(){return {value:"",hidden:false,children:[],listeners:{},addEventListener(key,fn){this.listeners[key]=fn},replaceChildren(){this.children=[];this.value=""},append(o){this.children.push(o);if(this.children.length===1)this.value=o.value}}}
for(const name of ["archive","product","reload","class","metadata","limitation","preview","download","status"])controls[name]=element();
controls.archive.value="archived";
const root=path.resolve(__dirname,"../frontend"),manifest=JSON.parse(fs.readFileSync(path.join(root,"geophys_archived/viewer.json")));
let tamper=false,revoked=0;
const sandbox={console,crypto:webcrypto,TextDecoder,Uint8Array,Blob,URL:{createObjectURL(){return "blob:mock"},revokeObjectURL(){revoked++}},document:{getElementById:id=>controls[id],createElement:()=>element()},fetch:async(url)=>{
  if(url.includes("geophys_live"))return {ok:false,status:404};
  let buffer=fs.readFileSync(path.join(root,url));
  if(tamper&&url.endsWith(".png")){buffer=Buffer.from(buffer);buffer[0]^=1}
  return {ok:true,headers:{get:()=>String(buffer.length)},arrayBuffer:async()=>buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.length)};
}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(root,"geophys.js"),"utf8"),sandbox);
(async()=>{
  await controls.reload.listeners.click();
  assert.equal(controls.product.children.length,Object.keys(manifest.products).length);
  assert.equal(controls.preview.hidden,false);assert.equal(controls.download.hidden,false);
  controls.product.value="gravity";await controls.product.listeners.change();
  assert.match(controls.download.href,/gravity\.kmz$/);
  tamper=true;await controls.product.listeners.change();
  assert.match(controls.status.textContent,/checksum mismatch/);
  assert.equal(controls.preview.hidden,true);assert.equal(controls.download.hidden,true);
  assert.ok(revoked>0);
  controls.archive.value="live";await controls.archive.listeners.change();
  assert.match(controls.status.textContent,/HTTP 404/);
  assert.equal(controls.product.disabled,true);assert.equal(controls.preview.hidden,true);
  console.log("PASS: archive selection, 19 product previews, SHA-256 tamper rejection, KMZ linking, and absent live archive state (mock DOM)");
})().catch(e=>{console.error(e);process.exitCode=1});
