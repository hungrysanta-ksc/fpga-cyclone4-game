# SPDX-License-Identifier: MIT
"""1306 with foreground D0 at 1305 cadence. 1308 paces only joint idle retries."""
from unittest.mock import patch
import sys
import stage_nes_slots1306 as base
from stage_nes_hybrid1275 import once

def root(ed):
    assert ed in (1307,1308)
    return base.ROOT.with_name(f'nes-window{ed}')

def trial(ed):return 'ab02' if ed==1308 else 'ab01'

def link(ed):
    return root(ed)/trial(ed)/base.link().relative_to(base.ROOT/'trial06')

def stage(ed,mode):
    path=link(ed)
    with patch.object(base,'ROOT',root(ed)),patch.object(base,'link',lambda _:path):
        base.stage(mode,trial(ed))
    src=path/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            old=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1306')
                data=data.replace(prefix+b'1306',prefix+str(ed).encode())
            if old!=data:f.write_bytes(data)
        assert count==7
    f=src/'nes_native_runtime165.c'
    s=f.read_text()
    start=s.index('  uint32_t mark1306=')
    end=s.index('\n }',start)
    poll='  if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);'
    assert poll in s[start:end] and '96u:48u' in s[start:end]
    s=s[:start]+poll+s[end:]
    if ed==1308:
        s=once(s,' bool input_wait=reason<=1',''' /* Save only a genuine non-advancing post-SEAL retry. The first
  * check enters as reason 3. Never delay it or any retirement. */
 bool retry1308=reason==2 && !progress && nes_board_id==0xa7;
 bool input_wait=reason<=1''')
        s=once(s,'   if(r->next_token==before)break;', '''   if(r->next_token==before){
    /* Same token after a successful poll means an empty D0. No D1,
     * D2, complete input or in-progress block may take this pause. */
    if(retry1308 && !progress && r->state==NES_NATIVE165_IDLE)
     return nes_cost474_pause(ctx,check,reason,false,84u*48u);
    break;
   }''')
    f.write_text(s)
    prior=base.link()/mode/'link/src'
    for p in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc',src/'Makefile']:
        if p!=f:
            assert p.read_bytes().replace(str(ed).encode(),b'1306')==(prior/p.name).read_bytes(),p.name

if __name__=='__main__':stage(int(sys.argv[1]),sys.argv[2])
