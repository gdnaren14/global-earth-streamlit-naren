import math
def arrow(points,i=30):
    a,b=points[i-2],points[i]; dx=(b[0]-a[0])*111000*max(.02,math.cos(math.radians(b[1]))); dy=(b[1]-a[1])*111000; dz=b[2]-a[2]; n=math.sqrt(dx*dx+dy*dy+dz*dz); n=max(n,1); length=50000; base=(b[0]-length*dx/n/(111000*max(.02,math.cos(math.radians(b[1])))),b[1]-length*dy/n/111000,b[2]-length*dz/n); return [((x+180)%360-180,max(-90,min(90,y)),z) for x,y,z in [(base[0]-.25,base[1],max(0,base[2])),b,(base[0]+.25,base[1],max(0,base[2]))]]
