"""Bind seven local gameplay captures to the three MMC3 boards."""
from package_cart1104 import package
from play_cart1105 import ARGS,OUT,PRIOR,CARTS,GAMES,scene,FRAMES

if __name__=='__main__':
    descriptions=dict(banana='Beach with palm trees',joe='Jungle',uninvited='Interactive inventory',
                      cat='Rooftops',chip2='First stage, crates',srw2='Tactical map',
                      gargoyle='Room with two characters')
    for key in descriptions:
        recorded=int((OUT/(key+'.trace')).read_bytes().split(b' ',1)[0])
        assert FRAMES[key]<=recorded<=FRAMES[key]+400
        descriptions[key]+=f', frame {recorded}'
    package(edition=1105,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions=descriptions,reference_dir=PRIOR)
