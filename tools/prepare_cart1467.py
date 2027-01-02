# SPDX-License-Identifier: MIT
"""Port certified empty splits only to equivalent capture interfaces."""
from prepare_cart1466 import OUT as BASE, BASE as PREVIOUS,edit
from prepare_cart1465 import sources,STRICT,COMPACT,read,client
from pathlib import Path
from shutil import copytree
import sys,json

OUT=BASE.parent/'nes-window1467'
def inputs(k,b):
    if k in ('cool','m5u'):return BASE/k/'board'
    if k in STRICT:return PREVIOUS/k/('compact' if k in COMPACT else 'board')
    return b

def audit():
    report={}
    for k,b in sources().items():
        b=inputs(k,b)
        flags={}
        for unit in ['raster181','frame201','compact181','patch_capture181']:
            f=('nes_' if unit.startswith('patch') else 'nes_native_')+unit+'.sv'
            flags[unit]=[n for n in ('m5u','cool') if (inputs(n,None)/f).read_bytes()==(b/f).read_bytes()]
        raster=(b/'nes_native_raster181.sv').read_text()
        flags['same_blank_interface']=bool(flags['patch_capture181']) and "7'd0,bank,3'b0,line_mask[4]" in raster and '{2{line_mask[3] && line_mask[1]}}' in raster and 'non_backdrop' in raster
        flags['status']=('existing' if k in ('cool','m5u') else 'candidate' if flags['same_blank_interface'] else 'separate')
        report[k]=flags
    return report

def board(k):
    src=inputs(k,sources()[k])
    assert audit()[k]['status']=='candidate'
    dst=OUT/k/'board'
    copytree(src,dst,dirs_exist_ok=True)
    assert read(dst)==read(client(k))
    edit(dst/'nes_native_raster181.sv',("7'd0,bank,3'b0,line_mask[4]", "7'd0,bank,!non_backdrop && line_mask[3] && !line_mask[0],2'b0,line_mask[4]"))
if __name__=='__main__' and 'board' in sys.argv:
    OUT.mkdir(exist_ok=True)
    a=audit()
    (OUT/'audit.json').write_text(json.dumps(a))
    for k,v in a.items():
        if v['status']=='candidate':
            print(k)
            board(k)
CHIPS={'m5u':132,'cool':191,'m5f':193,'chrram':125,'m5d':182,'n19r':190,
       'lag':199,'191':135,'sxu':134}

def arm(mode):
    link=OUT/'trial'/mode/'link'
    copytree(BASE/'trial'/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':
        for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/n,('1466','1467',c))
    edge=Path(__file__).with_name('border1467.c').read_text()
    ids=' || '.join('nes_board_id=='+hex(i) for i in CHIPS.values())
    edit(src/'nes_planner211.c',
      ('static __attribute__((noinline)) int panes1466(',edge+'\nstatic __attribute__((noinline)) int panes1466('),
      (' for(unsigned y=0;y<224;y++){\n  unsigned d=dest[map[y]];', ''' unsigned first_box=start<216?map[start+8]:0;
 unsigned inset=(r && start<216)?border1467(s,p,start+8,map,source,width,dest,owner):0;
 for(unsigned y=0;y<224;y++){
  unsigned d=dest[map[y]];'''),
      ('if(source[g]<count){','bool move=g-first_box<inset;\n   if(source[g]<count && (x || !move)){'),
      ('s->maps[source[g]*33+x]','s->maps[source[g]*33+(move && x==1?0:x)]'),
      (' uint8_t slots[7],lines[8];',' bool certified1467='+ids+';\n uint8_t slots[7],lines[8];'),
      ('(nes_board_id!=0x84 && nes_board_id!=0xbf)','!certified1467'),
      ('(nes_board_id==0x84 || nes_board_id==0xbf) && !backdrop_used','certified1467 && !backdrop_used'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__' and 'arm' in sys.argv:
    for mode in ('debug','release'):arm(mode)
