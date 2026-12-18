"use strict";
window.EarthScalar = (() => {
  const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
  function nearest(f,x,y){
    if(!f||!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(y)>90)return null;
    const dx=f.lon[1]-f.lon[0],dy=f.lat[1]-f.lat[0],nx=f.lon.length,ny=f.lat.length;
    const i=((Math.round((x-f.lon[0])/dx)%nx)+nx)%nx,j=Math.min(ny-1,Math.max(0,Math.round((y-f.lat[0])/dy)));
    return f.values[j][i];
  }
  function render(canvas,field,mode,center,coasts){
    const ctx=canvas.getContext("2d"),w=canvas.width,h=canvas.height,im=ctx.createImageData(w,h);
    const [lo,hi,palette]=field?.scale||[0,1,["#112234","#112234"]],colors=palette.map(rgb);
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const ll=EarthProjection.invert(x+.5,y+.5,w,h,mode,center),v=ll&&nearest(field,...ll),off=(y*w+x)*4;
      let col=[11,22,36];
      if(ll&&Number.isFinite(v)){const t=Math.min(1,Math.max(0,(v-lo)/(hi-lo)))*(colors.length-1),i=Math.floor(t),j=Math.min(i+1,colors.length-1);col=colors[i].map((z,k)=>z+(colors[j][k]-z)*(t-i));}
      im.data.set([...col,255],off);
    }
    ctx.putImageData(im,0,0);ctx.lineWidth=.65;ctx.strokeStyle="#b6d3dfb8";
    for(const line of coasts||[]){
      ctx.beginPath();let old=null;
      for(const [x,y] of line){const p=EarthProjection.project(x,y,w,h,mode,center);
        if(!p){old=null;continue;}if(!old||Math.hypot(p[0]-old[0],p[1]-old[1])>w*.25)ctx.moveTo(...p);else ctx.lineTo(...p);old=p;
      }ctx.stroke();
    }
  }
  return {nearest,render};
})();
