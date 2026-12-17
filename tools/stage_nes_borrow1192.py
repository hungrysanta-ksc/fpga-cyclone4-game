# SPDX-License-Identifier: MIT
"""Stage the bounded old-display wait in the normal nes_native_runtime165.c."""
import argparse
from pathlib import Path
from nes_delta231 import BASE, once

SRC=BASE/'probes/nes-cart1160/debug/link/src'

def stage(src,out):
    text=(src/'nes_native_runtime165.c').read_text()
    text=once(text,'if(reason==3){s->prefetch_left=17;reason=2;}',
              'if(reason==3){s->prefetch_left=17;return check(ctx);}')
    text=once(text,'while(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE){',
              'if(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE){')
    text=once(text,'if(r->next_token==before)break;','if(r->next_token!=before){')
    left=text.index('   /* SEAL has no later output')
    right=text.index('  if(reason==4)return check(ctx);',left)
    text=text[:left]+'''   }
   /* Recheck the previous receipt after this block.  Only D2 confirmation
    * spends the bounded prefetch credit. COMMIT still follows checked EA. */
  }
'''+text[right:]
    out.write_text(text)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('--src',type=Path,default=SRC)
    a=p.parse_args();stage(a.src,a.out)
