import argparse
import hadley_cell,ferrel_cell,polar_cell,walker_cell
from kml_core import document,folder,line,save,add
from atmospheric_arrow import arrow
from atmospheric_color import COLORS
from circulation_animation import monthly
from atmospheric_cross_section import section
from altitude_controller import scale_height
def build(year=2026,scale=20):
    scale_height(1,scale); r,d=document(); add(d,'description',f'Idealized paths; vertical exaggeration {scale}x; no observed wind data.')
    for name,mod in [('Hadley',hadley_cell),('Ferrel',ferrel_cell),('Polar',polar_cell)]:
        for h in [1,-1]:
            f=folder(d,('Northern ' if h==1 else 'Southern ')+name)
            for pts in mod.paths(h,scale):
                line(f,name,pts,COLORS[name]); line(f,'Direction',arrow(pts),COLORS[name]); line(f,'Direction',arrow(pts,90),COLORS[name])
    f=folder(d,'Walker schematic'); pts=walker_cell.path(scale); line(f,'Pacific schematic',pts,COLORS['Walker']); line(f,'Direction',arrow(pts),COLORS['Walker']); line(f,'Direction',arrow(pts,90),COLORS['Walker']); monthly(folder(d,'Monthly ITCZ'),year); section(folder(d,'Vertical reference section')); return r
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--year',type=int,default=2026); p.add_argument('--scale',type=float,default=20); a=p.parse_args(); save(build(a.year,a.scale),'circulation')
