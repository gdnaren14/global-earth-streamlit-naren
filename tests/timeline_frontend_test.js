const assert=require("node:assert/strict"),fs=require("node:fs"),T=require("../frontend/timeline.js");
const p=JSON.parse(fs.readFileSync("frontend/timeline_examples/synthetic_forecast_wind/data.json"));
assert.equal(T.validate(p).frames.length,6);
assert.equal(T.advance(5,6,false),null);assert.equal(T.advance(5,6,true),0);assert.equal(T.advance(0,6,false),1);
const bad=JSON.parse(JSON.stringify(p));bad.frames[1].run="2000-01-02T00:00:00Z";assert.throws(()=>T.validate(bad));
const o=JSON.parse(fs.readFileSync("frontend/timeline_examples/synthetic_ocean_ocean_speed/data.json"));
assert.equal(T.validate(o).frames.length,5);assert.equal(o.kind,"synthetic");assert.equal(o.frames[0].fields.ocean_speed.units,"m/s");
console.log("PASS: timeline frame validation, end/loop behavior, mixed forecast cycle rejection, daily ocean");
