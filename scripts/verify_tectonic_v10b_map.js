/* Replay the map's JavaScript in a mock DOM; not a real browser visual test. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync(process.argv[2],'utf8').split('<script>')[1].split('</script>')[0], nodes={}, handlers={};
const ctx=new Proxy({}, {get:(o,k)=>k in o?o[k]:()=>{}});
function node(id){return nodes[id]??=(id==='map'?{getContext:()=>ctx,getBoundingClientRect:()=>({width:900,height:480}),addEventListener:(k,f)=>handlers[k]=f,setPointerCapture:()=>{}}:{checked:true,textContent:'',style:{},append(...children){for(const child of children)if(child?.id)nodes[child.id]=child}})}
let timer;
const sandbox={document:{getElementById:node,createElement:()=>({id:'',style:{},append(...children){for(const ch of children)if(ch?.id)nodes[ch.id]=ch}}),createTextNode:s=>s},devicePixelRatio:1,ResizeObserver:class{observe(){}},setInterval:f=>{timer=f;return 1},clearInterval:()=>{timer=null},console};
vm.runInNewContext(src,sandbox);
const x=(75.5-73)/6*900,y=(19-12.5)/8*480;
handlers.pointermove({offsetX:x,offsetY:y});assert(node('coord').textContent.includes("75.5000"));
handlers.pointerdown({offsetX:x,offsetY:y,pointerId:1});handlers.pointerup({offsetX:x,offsetY:y});assert(node('details').textContent.includes("Test fixture"));
node('range').value=0;node('range').oninput();assert(node('date').textContent.includes("No events"));
handlers.pointerdown({offsetX:x,offsetY:y,pointerId:1});handlers.pointerup({offsetX:x,offsetY:y});assert(node('details').textContent.includes("Test polygon"));
node('play').onclick();timer();assert(node('date').textContent.includes("1 / 1"));node('all').onclick();node('plus').onclick();node('reset').onclick();
console.log("JS mock DOM: coordinate hover, earthquake select, polygon hit-test, playback, zoom/reset PASS")
