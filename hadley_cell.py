from atmospheric_streamline import loop
from altitude_controller import scale_height
def paths(hemisphere,scale):
    return [loop(lon,hemisphere*0,hemisphere*30,scale_height(15000,scale),False) for lon in range(-180,180,30)]
