import math
from altitude_controller import scale_height
def path(scale):
    return [( -150+50*math.cos(i*math.tau/120),0,1000+scale_height(14000,scale)*(1+math.sin(i*math.tau/120))/2) for i in range(120,-1,-1)]
