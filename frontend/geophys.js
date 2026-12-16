"use strict";
(function(){
 const el=id=>document.getElementById(id);
 const allowed=/^[a-zA-Z0-9_]+$/;
 let selected="archived", index=null, objectURL=null, token=0;
 function valid(row,key){
   return !!row&&allowed.test(key)&&row.preview===key+".png"&&row.kmz===key+".kmz"&&/^[0-9a-f]{64}$/.test(row.preview_sha256)&&typeof row.title==="string"&&typeof row.source==="string"&&typeof row.note==="string"&&typeof row.kind==="string";
 }
 function clearImage(){
   if(objectURL){URL.revokeObjectURL(objectURL);objectURL=null}
   el("preview").hidden=true;el("download").hidden=true;
 }
 async function bytes(url,max){
   const r=await fetch(url,{cache:"no-store"});
   if(!r.ok)throw new Error("HTTP "+r.status);
   const expected=r.headers.get("Content-Length");
   if(expected&&Number(expected)>max)throw new Error("Response too large");
   const b=await r.arrayBuffer();if(b.byteLength>max)throw new Error("Response too large");return b;
 }
 async function show(){
   const id=++token;clearImage();
   const key=el("product").value,row=index?.products?.[key];
   if(!valid(row,key)){el("status").textContent="No verified preview available.";return}
   el("class").textContent=row.kind.replaceAll("_"," ");
   el("metadata").textContent=row.source+" · "+row.valid_time;
   el("limitation").textContent=row.note;
   el("status").textContent="Verifying preview…";
   try{
     const binary=await bytes("geophys_"+selected+"/"+row.preview,3000000);
     const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",binary))).map(x=>x.toString(16).padStart(2,"0")).join("");
     if(hash!==row.preview_sha256)throw new Error("Preview checksum mismatch");
     if(id!==token)return;
     objectURL=URL.createObjectURL(new Blob([binary],{type:"image/png"}));
     el("preview").src=objectURL;el("preview").hidden=false;
     el("download").href="../google_earth/geophys_"+selected+"/"+row.kmz;el("download").hidden=false;
     el("status").textContent=row.title+" · "+(selected==="archived"?"Bundled historical/reference data":"Refreshed/published snapshot")+" · "+(row.unit||"");
   }catch(e){if(id===token)el("status").textContent="Unavailable: "+e.message}
 }
 async function load(){
   selected=el("archive").value;const id=++token;clearImage();index=null;
   el("product").replaceChildren();el("product").disabled=true;
   el("class").textContent="";el("metadata").textContent="";el("limitation").textContent="";
   if(!["archived","live"].includes(selected))return;
   el("status").textContent="Reading archive…";
   try{
     const b=await bytes("geophys_"+selected+"/viewer.json",1000000);
     const v=JSON.parse(new TextDecoder().decode(b));
     if(v.schema!==1||!v.products||typeof v.products!=="object")throw new Error("Invalid archive manifest");
     const keys=Object.keys(v.products);
     if(!keys.length||keys.length>100||keys.some(k=>!valid(v.products[k],k)))throw new Error("Invalid product entries");
     if(id!==token)return;index=v;
     for(const key of keys){const o=document.createElement("option");o.value=key;o.textContent=v.products[key].title;el("product").append(o)}
     el("product").disabled=false;await show();
   }catch(e){if(id===token)el("status").textContent="Unavailable: "+e.message+". Choose another archive or run the export command."}
 }
 el("archive").addEventListener("change",load);el("product").addEventListener("change",show);
 el("reload").addEventListener("click",load);
 load();
})();
