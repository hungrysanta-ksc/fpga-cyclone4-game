# SPDX-License-Identifier: MIT
"""Keep END last when adding it hits the short batch threshold."""
import sys
import shutil
from unittest.mock import patch
import stage_nes_slots1300 as prev

BOARD=prev.ROOT
ROOT=BOARD.with_name('nes-window1301')
FINAL=ROOT/'final'
LINK=FINAL/'sense'/prev.arm.SUB
once=prev.board.once

def stage(mode):
    FINAL.mkdir(exist_ok=True,parents=True)
    if not (FINAL/'column').exists():
        shutil.copytree(prev.FINAL/'column',FINAL/'column')
    with patch.object(prev,'FINAL',FINAL), patch.object(prev,'LINK',LINK):
        prev.stage(mode)
    src=LINK/mode/'link/src'
    f=src/'nes_plan_service200.c'
    f.write_text(once(f.read_text(),'if(p->count<15 || !p->obj_start)return true;',
        '''/* END may itself fill the batch. Let end() set ending before flush()
  * so a leading zero tile can never rotate past END. Capacity flushes
  * before END is appended still use the normal, nonterminal path. */
 if(p->count<15 || !p->obj_start || q->kind==3)return true;'''))
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            data=updated=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1300')
                updated=updated.replace(prefix+b'1300',prefix+b'1301')
            if updated!=data:f.write_bytes(updated)
        assert count==7,count
        f=src/'nes_runtime_board165.inc'
        key='memcpy(buf+116,nes_budget210.bins,1104);'
        f.write_text(once(f.read_text(),key,key+'''
  _Static_assert(1568+sizeof native_runtime165<=sizeof *log900p,"runtime snapshot");
  memcpy(buf+392,&native_runtime165,sizeof native_runtime165);'''))

if __name__=='__main__':
    assert sys.argv[1]=='sense'
    stage(sys.argv[2])
