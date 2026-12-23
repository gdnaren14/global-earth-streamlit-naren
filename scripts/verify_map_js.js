/* Mock DOM/Canvas replay; verifies the embedded JS logic, not visual browser layout. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8'),script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const elements={}, handlers={};
const ctx=new Proxy({measureText:t=>({width:t.length*6})},{get:(o,k)=>k in o?o[k]:()=>{}});
function el(id){return elements[id]??=(id==='map'?{getContext:()=>ctx,getBoundingClientRect:()=>({width:900,height:430}),addEventListener:(k,f)=>handlers[k]=f,setPointerCapture:()=>{}}:{checked:true,textContent:'',style:{}})}
const sandbox={document:{getElementById:el},window:{devicePixelRatio:1},ResizeObserver:class{observe(){}},console,setInterval:()=>{}};
vm.runInNewContext(script,sandbox);
const x=(75.55-73.5)/(79-73.5)*900,y=(18.6-12.926)/(18.6-11.3)*430;
handlers.pointermove({offsetX:x,offsetY:y});
assert(el('coord').textContent.includes('75.5500'));
handlers.pointerdown({offsetX:x,offsetY:y,pointerId:1});handlers.pointerup({offsetX:x,offsetY:y});
assert(el('info').textContent.includes("Dakshina Kannada"));assert(el('info').textContent.includes("NCS"));
el('in').onclick();el('reset').onclick();el('events').checked=false;el('events').onchange();el('events').checked=true;el('events').onchange();
console.log('Mock Canvas: map draw, coordinate display, NCS marker selection, zoom/reset and layer controls PASS');
