from atmospheric_streamline import loop
from altitude_controller import scale_height
def paths(hemisphere,scale):
    return [loop(lon,hemisphere*60,hemisphere*89,scale_height(8000,scale),False) for lon in range(-180,180,30)]
