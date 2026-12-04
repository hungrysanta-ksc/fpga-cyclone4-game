"""Build both SD packs only with matching gameplay, menu, RTL and ARM evidence."""
from prepare_cart1107 import OUT,PRIOR,CARTS,GAMES,ARGS
from test_cart1107 import scene
from plan_cart1106 import fields,execute
from package_cart1104 import package,passed

def verify():
    key='star'
    name='replay-1107-star'
    capture=passed(name,'PASS replay normal=',OUT)
    assert any('valid=1' in line for line in capture)
    parts=fields(key,OUT=OUT,edition=1107)
    links={m:execute(OUT,m,key,parts,CARTS=CARTS,GAMES=GAMES) for m in ('debug','release')}
    print(links,flush=True)
    assert links['debug']==links['release'] and links['debug']['valid']==1 and links['debug']['plans']
    assert (OUT/'star.trace').read_bytes().startswith(b'2300 ')
    return dict(capture=capture,planner=links)

if __name__=='__main__':
    package(edition=1107,OUT=OUT,PRIOR=PRIOR,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS,
            descriptions={'star':'Chapter 1 island after registering a name, frame 2300'},
            reference_dir=OUT.parent/'nes-cart1104',extra=verify())
