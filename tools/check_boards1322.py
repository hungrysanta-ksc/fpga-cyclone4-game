# SPDX-License-Identifier: MIT
"""Compare linked ARM routing, saved data and reconstructed pictures."""
import json,sys
from unittest.mock import patch
import check_boards1312 as vertical
import check_boards1319 as horizontal
from prepare_boards1322 import OUT,PRIOR,PROBES,NAME,REPO,TREE,V
from check_cart1102 import menu
from test_boards1322 import GAMES,CARTS,rom,game,hor,vert
from check_boards1317 import routes

BASE=PRIOR/'trial01'
IMAGE='/sd2snes/'+NAME
RETIRED={'nes-m4h.bi3','nes-m4v.bi3'}


def check(arm):
    with patch.object(vertical,'IMAGE',IMAGE),patch.multiple(horizontal,GAMES=hor.GAMES,CARTS=hor.CARTS,
                BASE=BASE,IMAGE=IMAGE,rom=hor.rom):
        horizontal.check(arm,1322)
    prior=json.loads((REPO/'analysis/nes-boards1321.json').read_bytes())
    images=(set(prior['installed_images'])-RETIRED)|{NAME}
    paths={m:routes(arm,m,images,baseline=BASE,replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})
           for m in ('debug','release')}
    assert paths['debug']==paths['release']
    print(paths,flush=True)
    (arm/'routes.json').write_text(json.dumps(paths))


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:]:
        if action=='check':check(arm)
        elif action=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(action)
