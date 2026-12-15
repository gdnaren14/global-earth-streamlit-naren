from atmospheric_streamline import loop
from altitude_controller import scale_height
def paths(hemisphere,scale):
    return [loop(lon,hemisphere*30,hemisphere*60,scale_height(12000,scale),True) for lon in range(-180,180,30)]
