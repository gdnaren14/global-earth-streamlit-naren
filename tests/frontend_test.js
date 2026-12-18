/* Node-based pure projection, scalar and particle tests; not a browser render. */
"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const ctx={window:null,console,Math,requestAnimationFrame:()=>1,cancelAnimationFrame:()=>{}};
ctx.window=ctx;vm.createContext(ctx);
for(const file of ["projection","scalar_overlay","wind_particles","ocean_particles"])vm.runInContext(fs.readFileSync("frontend/"+file+".js","utf8"),ctx);
const P=ctx.EarthProjection,S=ctx.EarthScalar;
for(const mode of ["map","globe"]){
  const xy=P.project(30,40,800,400,mode,10),ll=P.invert(...xy,800,400,mode,10);
  assert(Math.abs(ll[0]-30)<1e-8);assert(Math.abs(ll[1]-40)<1e-8);
}
assert.equal(P.project(180,0,800,400,"globe",0),null);
const field={lon:[-135,-45,45,135],lat:[-45,45],values:[[1,2,3,4],[null,6,7,8]]};
assert.equal(S.nearest(field,-135,-45),1);assert.equal(S.nearest(field,225,-45),1);
assert.equal(S.nearest(field,-135,45),null);assert.equal(S.nearest(field,0,95),null);
const payload=JSON.parse(fs.readFileSync("frontend/data.json","utf8"));
assert.equal(payload.schema,1);assert.equal(payload.fields.wind.valid,"2026-12-14T00:00:00Z");
assert(!payload.fields.pm25);
assert(Number.isFinite(S.nearest(payload.fields.wind,77,13)));
console.log("PASS: projection round-trip, globe visibility, periodic sampling, mask preservation, historical payload");
const demo=JSON.parse(fs.readFileSync("frontend/demo/data.json","utf8"));
assert.equal(Object.keys(demo.fields).length,7);
for(const key of ["pm25","pm10","ozone_column","co_column","no2_column","so2_column","aod550"]){
 assert.equal(demo.fields[key].kind,"synthetic");assert(Number.isFinite(S.nearest(demo.fields[key],77,13)));
}
assert.equal(demo.fields.ozone_column.units,"mg/m²");assert.equal(demo.fields.aod550.units,"1");
console.log("PASS: distinct synthetic CAMS payload, 7 species, column/AOD units and finite sampling");
const marine=JSON.parse(fs.readFileSync("frontend/marine_demo/data.json","utf8"));
assert.equal(Object.keys(marine.fields).length,16);
assert.equal(marine.fields.ocean_sst.kind,"synthetic");
assert.equal(marine.fields.ocean_sst.actual_depth_m,.494);
assert.equal(marine.fields.ocean_ice.units,"%");
assert.equal(S.nearest(marine.fields.ocean_sst,25,15),null);
assert(Number.isFinite(S.nearest(marine.fields.ocean_sst,-40,0)));
assert.equal(marine.fields.ocean_thetao_200m.actual_depth_m,193.6);
console.log("PASS: marine payload 16 layers, actual depths, masks, and ice units");
