def scale_height(height,scale):
    if not 1<=scale<=30: raise ValueError('scale must be 1..30')
    return height*scale
