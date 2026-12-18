"use strict";
const $=id=>document.getElementById(id);
const indexURL=new URL("../data/satellite/archived/index.json",location.href);
let index, raster, pixels, meta, generation=0, objectURL;
function options(select,values,label){select.replaceChildren();for(const v of values){const opt=document.createElement("option");opt.value=v;opt.textContent=label(v);select.append(opt)}}
function status(message){$("status").textContent=message}
async function bounded(url,max){
  const response=await fetch(url,{cache:"no-cache"});
  if(!response.ok)throw Error("HTTP "+response.status);
  if(new URL(response.url).origin!==location.origin)throw Error("Unexpected response origin");
  const reader=response.body.getReader();let size=0;const chunks=[];
  while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>max){await reader.cancel();throw Error("Transfer limit exceeded")}chunks.push(value)}
  const out=new Uint8Array(size);let offset=0;for(const chunk of chunks){out.set(chunk,offset);offset+=chunk.length}return out;
}
function render(){
  if(!pixels)return;
  const cn=$("view"),ctx=cn.getContext("2d"),lon=Number($("lon").value),lat=Number($("lat").value);
  $("lonOut").value=lon+"°";$("latOut").value=lat+"°";
  if($("projection").value==="map"){
    cn.width=raster.width;cn.height=raster.height;ctx.fillStyle="#162230";ctx.fillRect(0,0,cn.width,cn.height);ctx.drawImage(raster,0,0);return;
  }
  let size=560;cn.width=cn.height=size;const dst=ctx.createImageData(size,size);
  const rad=Math.PI/180,phi0=lat*rad,l0=lon*rad,sp=Math.sin(phi0),cp=Math.cos(phi0);
  for(let j=0;j<size;j++)for(let i=0;i<size;i++){
    const x=(i+.5-size/2)/(size/2),y=-(j+.5-size/2)/(size/2),r2=x*x+y*y;if(r2>1)continue;
    const z=Math.sqrt(1-r2),phi=Math.asin(Math.max(-1,Math.min(1,y*cp+z*sp))),lam=l0+Math.atan2(x,z*cp-y*sp);
    const u=Math.floor(((lam/rad+180)%360+360)%360/360*raster.width),v=Math.max(0,Math.min(raster.height-1,Math.floor((90-phi/rad)/180*raster.height)));
    const a=(v*raster.width+u)*4,b=(j*size+i)*4,alpha=pixels[a+3]/255;
    for(let k=0;k<3;k++)dst.data[b+k]=Math.round(pixels[a+k]*alpha+[22,34,48][k]*(1-alpha));dst.data[b+3]=255;
  }ctx.putImageData(dst,0,0)
}
async function load(){
  const ticket=++generation;const key=$("product").value,date=$("date").value;pixels=null;if(raster)raster.close();raster=null;$("download").hidden=true;
  const cn=$("view");cn.getContext("2d").clearRect(0,0,cn.width,cn.height);status("Loading requested image…");
  try{
    const row=index.products[key][date],m=row.meta;
    if(!/^[a-z0-9_]+$/.test(key)||!new RegExp("^rasters/"+key+"_[a-f0-9]{64}\\.png$").test(row.file)||m.key!==key||m.requested_time!==date||m.kind!=="provider_browse"||m.width<360||m.width>2048||m.height*2!==m.width||m.crs!=="EPSG:4326"||JSON.stringify(m.bounds)!=="[-180,-90,180,90]")throw Error("Invalid raster metadata");
    const bytes=await bounded(new URL(row.file,indexURL),18*1024*1024);
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),b=>b.toString(16).padStart(2,"0")).join("");
    if(digest!==m.raster_sha256)throw Error("Checksum mismatch");
    const blob=new Blob([bytes],{type:"image/png"}),img=await createImageBitmap(blob);
    if(ticket!==generation){img.close();return}
    if(img.width!==m.width||img.height!==m.height)throw Error("Raster dimensions mismatch");
    const src=document.createElement("canvas");src.width=img.width;src.height=img.height;const ctx=src.getContext("2d",{willReadFrequently:true});ctx.drawImage(img,0,0);
    raster=img;pixels=ctx.getImageData(0,0,img.width,img.height).data;meta=m;render();
    $("limitation").textContent=m.limitation;$("metadata").textContent=m.provider+" · "+m.layer+" · "+m.time_status;
    status(date+" UTC · Archived/stored browse image, not numerical measurements. Coverage may be incomplete.");
    if(objectURL)URL.revokeObjectURL(objectURL);objectURL=URL.createObjectURL(blob);
    $("download").href=objectURL;$("download").download=key+".png";$("download").hidden=false;
  }catch(e){if(ticket===generation)status("Unavailable: "+e.message)}
}
function dates(){options($("date"),Object.keys(index.products[$("product").value]).sort().reverse(),v=>v);load()}
async function setup(){
  try{index=JSON.parse(new TextDecoder().decode(await bounded(indexURL,2000000)));
    if(index.schema!==1||index.kind!=="provider_browse")throw Error("Expected provider archive schema 1");
    const keys=Object.keys(index.products).filter(k=>Object.keys(index.products[k]).length);
    if(!keys.length)throw Error("No imagery available");
    options($("product"),keys,k=>Object.values(index.products[k])[0].meta.title);if(keys.includes("true_color"))$("product").value="true_color";dates();
  }catch(e){status("Archive unavailable: "+e.message+". Serve the repository over HTTP(S).")}
}
$("product").addEventListener("change",dates);$("date").addEventListener("change",load);for(const id of ["projection","lon","lat"])$(id).addEventListener("input",render);setup();
