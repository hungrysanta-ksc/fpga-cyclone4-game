# SPDX-License-Identifier: MIT
"""M5U: shorten the tile-reader lease without moving the display fence."""
from zipfile import ZipFile
import shutil
import sys
from prepare_boards1338 import OUT as UNION, TREE, NAME
from prepare_fps1414 import split_snapshot
from prepare_fps1430 import ARM as BASE, OUT as PRIOR, MODES, edit

OLD=UNION/'trial02'
OUT=PRIOR.parent/'nes-window1431'
ARM=OUT/'motion'
RTL=OUT/'close'
IDS=(0x84,0xb5)


def board():
    for mode in MODES:
        with ZipFile(PRIOR/'handoff'/f'NES-1430-{mode.upper()}-SD-ROOT.zip') as z:
            assert z.read('sd2snes/'+NAME)==(OLD/NAME).read_bytes()
    b=RTL/TREE
    shutil.copytree(OLD/'fit/inputs',b)
    split_snapshot(b)
    # M5U already checks held when advancing its dirty-page ledger.
    # Similarly ignore a stale END on the edge acquiring the next snapshot.
    snap=b/'nes_chr_snapshot.sv'
    assert 'if(held && retire && retire_gen==owner && !discard)' in snap.read_text()
    edit(snap,('discard || (retire && retire_gen==owner)',
               'discard || (held && retire && retire_gen==owner)'))


# Aggregate between the first and last observed ACK, including the guard
# records after 5.5 s. This does not change DM61's fixed-window denominator.
TAIL=r'''
struct traffic1431 {
 uint32_t magic,intervals,ingress,output,peak_in,peak_out,upload,invalid;
 uint32_t calls[9],bytes[9];
};
_Static_assert(sizeof(struct movement_log)==7512,"DM61 offsets");
_Static_assert(sizeof(struct movement_log)+sizeof(struct traffic1431)<=sizeof(struct log900),"DM61 tail");
#define traffic ((struct traffic1431 *)(void *)(ptrcache+sizeof(struct movement_log)/4))
static void interval1431(unsigned i){
 struct traffic1431 *t=traffic;
 if(i==1){
  t->magic=0x31345144;
  for(unsigned j=0;j<9;j++){
   t->calls[j]=nes_cost471_ops[j].calls;
   t->bytes[j]=nes_cost471_ops[j].bytes;
  }
  return;
 }
 uint32_t gap=ack_clock-movement->rows[i-1].ack;
 uint32_t out=ack_clock-commit_clock915;
 if(!nes_cost471_available || commit_gen915!=movement->rows[i].page[0]+256u*movement->rows[i].page[1] ||
    out>gap || !gap)++t->invalid;
 else{
  t->intervals++;t->ingress+=gap-out;t->output+=out;
  if(gap-out>t->peak_in)t->peak_in=gap-out;
  if(out>t->peak_out)t->peak_out=out;
  t->upload+=__builtin_popcountll(native_runtime165.resident->map_upload);
 }
 if(movement->done){
  for(unsigned j=0;j<9;j++){
   t->calls[j]=nes_cost471_ops[j].calls-t->calls[j];
   t->bytes[j]=nes_cost471_ops[j].bytes-t->bytes[j];
  }
 }
}
'''


def firmware():
    for mode in MODES:
        dst=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        edit(src/'nes_native165_bulk.inc',
             ('The CS1, AXD, M4B, MXR and NROM','The M5U, CS1, AXD, M4B, MXR and NROM'),
             ('bool host=((unsigned)(nes_board_id-0x81)',
              'bool host=(nes_board_id==0x84 || nes_board_id==0xb5 || (unsigned)(nes_board_id-0x81)'))
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                edit(src/name,('1430','1431',n))
            edit(src/'nes_budget210.c',
                 ('static unsigned staged_bytes;', 'static unsigned staged_bytes;'+TAIL),
                 ('if(i){m->used=i+1;if((uint16_t)(tick-m->start)>=552)m->done=1;}',
                  'if(i){m->used=i+1;if((uint16_t)(tick-m->start)>=552)m->done=1;interval1431(i);}'),
                 ('memset(movement,0,sizeof *movement);','memset(movement,0,sizeof *log900p);'))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    if sys.argv[1]=='board':board()
    elif sys.argv[1]=='arm':firmware()
    else:raise ValueError(sys.argv[1])
