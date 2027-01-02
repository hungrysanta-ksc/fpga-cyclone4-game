# SPDX-License-Identifier: MIT
from review_cart1468 import *
from unittest.mock import patch
import rtl_cart1467 as prior
from plan_cart1106 import fields
from prepare_cart1466 import OUT as PINS

def compare(k):
    p=fields(k,OUT=OUT,edition=1338)
    from check_battle1467 import b
    _,pat,pix=b.pose('old',675,'fixed')
    assert len(p[4])==224
    for y,line in enumerate(p[4]):
        if line>>43&1:
            assert not (line>>49&1) and set(pix[y*256:y*256+256])=={p[5][0]}
    # V26 uses a raw line at 132 where other boards can use native rows.
    # V47 exports walk in place of scroll_t. Compare complete decoded screens.
    result={}
    for mode in (['release'] if k=='gim' else ['release','debug']):
        root=OUT/('all' if k=='gim' else 'trial')
        chip=dict(v26=192,v47=162,gim=197,mxr=159)[k]
        a=b.c.Trial(root,mode,b.c.layout(root,mode))
        with patch.object(b.c,'picture',b.fold),patch.object(b.c.video,'upload',b.masked):
            result[mode]=b.c.play(a,chip,[(p,pat,pix)],False,dirty_pages=[255])['pixels_sha256']
    assert len(set(result.values()))==1
    return dict(pixels=result['release'],raw_rows=len(p[7])//256,certificates=sum(x>>43&1 for x in p[4]))

if __name__=='__main__':
    import traceback
    failed=[]
    with patch.multiple(prior,OUT=OUT,compare=compare),patch.object(prior.flash,'test',lambda k:None):
        for k in PILOTS:
            try:prior.check(k)
            except Exception:
                traceback.print_exc()
                failed.append(k)
    assert not failed,failed
