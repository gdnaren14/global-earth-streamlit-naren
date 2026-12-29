/* Headless Canvas-control and interpolation smoke test. Uses no browser dependencies. */
const assert=require('assert'),fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../live_engine/coastal_v10r/particles.html'),'utf8');
const input={y:[0,1,2],x:[20,21,22],u:[[1,1,1],[1,1,1],[1,1,1]],v:[[0,0,0],[0,0,0],[0,0,0]],coast:[[[20,0],[22,2]]],max:25,dt:2400,count:8,title:'Test wind'};
let draws=0,scheduled=null;
function canvas(){return {width:1000,height:510,getContext(){return new Proxy({}, {get(t,p){return (...args)=>{if(p==='stroke')draws++}},set(t,p,v){t[p]=v;return true}})}}}
const els={map:canvas(),label:{textContent:''},pause:{textContent:'Pause'},reset:{},rate:{value:'1'}};
const context={document:{getElementById:id=>els[id],createElement:()=>canvas()},requestAnimationFrame:fn=>{scheduled=fn},Math,Number,String,Array,console};
vm.createContext(context);vm.runInContext(html.replace('__DATA__',JSON.stringify(input)).split('<script>')[1].split('</script>')[0],context);
assert.strictEqual(els.label.textContent,'Test wind');assert.deepStrictEqual(Array.from(vm.runInContext('sample(.5,20.5)',context)),[1,0]);
assert.strictEqual(vm.runInContext('sample(.5,19)',context),null);assert.strictEqual(vm.runInContext('particles.length',context),8);
scheduled(40);assert(draws>1);els.pause.onclick();assert.strictEqual(els.pause.textContent,'Play');let old=draws;scheduled(100);assert.strictEqual(old,draws);els.pause.onclick();els.reset.onclick();assert.strictEqual(els.pause.textContent,'Pause');assert.strictEqual(vm.runInContext('particles.length',context),8);
vm.runInContext('D.u[0][0]=null',context);assert.strictEqual(vm.runInContext('sample(.5,20.5)',context),null);
console.log('PASS Canvas script, valid/missing neighbor interpolation, animation tick, pause/play and deterministic reset');
