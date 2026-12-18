"use strict";
window.EarthProjection = (() => {
  const rad=Math.PI/180,wrap=x=>((x+180)%360+360)%360-180;
  function project(lon,lat,w,h,mode,center) {
    const x=wrap(lon-center),y=lat*rad;
    if(mode==="map")return [(x+180)/360*w,(90-lat)/180*h];
    const l=x*rad,r=Math.min(w,h)*.475;
    if(Math.cos(y)*Math.cos(l)<0)return null;
    return [w/2+r*Math.cos(y)*Math.sin(l),h/2-r*Math.sin(y)];
  }
  function invert(x,y,w,h,mode,center) {
    if(mode==="map")return [wrap(x/w*360-180+center),90-y/h*180];
    const r=Math.min(w,h)*.475,a=(x-w/2)/r,b=(h/2-y)/r,c=1-a*a-b*b;
    if(c<0)return null;
    return [wrap(Math.atan2(a,Math.sqrt(c))/rad+center),Math.asin(Math.max(-1,Math.min(1,b)))/rad];
  }
  return {wrap,project,invert};
})();
