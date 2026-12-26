# SPDX-License-Identifier: MIT
"""Derive conservative CHR write receipts from the actual RAM write port."""
from prepare_fps1372 import OUT as OLD,TREE,NAME,REPO,edit
from audit_snapshot1372 import classify
from pathlib import Path
import sys,re,shutil
BASE=OLD/'arm01'
RTL=OLD/'trial01'
OUT=OLD.parent/'nes-window1373'

def pages(board):
    assert classify(board)=='mixed_applied'
    live=board/'nes_live_joint.sv'
    text=live.read_text()
    w,base=re.search(r"nes_mixed_snapshot1067 #\(\.WIDTH\((\d+)\),\.BASE\(18'h([0-9a-f]+)\)",text).groups()
    assert int(w) in (11,12) and int(base,16)%(1<<int(w))==0
    assert '.changed_group(changed_group)' in text
    mem=(board/'nes_checkpoint_memory.sv').read_text()
    assert 'assign changed_group=ppu_address[12:7];' in mem and 'assign chr_changed=wr;' in mem
    assert '.start(capture_begin611)' in text
    discard='native_release_frame && (!native_geometry_valid || native_export_error!=0)'
    assert '.discard('+discard+')' in text
    # The receiver uses tag[8:6]. Mirror the mask when physical address
    # bits above the RAM select alias another region. Extra dirt is safe.
    n=1<<(int(w)-10)
    logic="""assign fine_receipt=0;
 // One bit per 1 KiB. Each receipt describes writes since the preceding
 // capture, including writes after its frozen copy. Discard loses history.
 reg [N:0] dirty1373, clean1373;
 always @(posedge clk) begin
   if(reset || (DISCARD)) begin dirty1373<='1;clean1373<=0;end
   else if(capture_begin611 && snapshot_ready) begin
     clean1373<=~dirty1373;dirty1373<=0;
   end else if(chr_changed) dirty1373[changed_group[TOP:3]]<=1;
 end
 assign clean_pages={REPEAT{clean1373}};"""
    logic=logic.replace('N:0',str(n-1)+':0').replace('DISCARD',discard).replace('TOP',str(int(w)-8)).replace('REPEAT',str(8//n))
    edit(live,('assign fine_receipt=0; assign clean_pages={8{chr_unchanged}};',logic))

def board(trial):
    dest=trial/TREE
    shutil.copytree(RTL/'fit/inputs',dest)
    pages(dest)

def arm(trial):
    for mode in ('debug','release'):
        link=trial/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1372',key+b'1373')
                assert d!=f.read_bytes()
                f.write_bytes(d)
            edit(s/'nes_menu_diagnostic.c',('Cannot open selected NES file','NES I/O'),
                 ('Unsupported NES mapper or memory layout','NES layout'),
                 ('NES file close failed','NES I/O'))
            edit(s/'nes_checkpoint112.c',('bytes=%lu total=%lu','%lu/%lu'))
        # Size-optimize the common packet writer like the adjacent planner.
        f=s/'nes_native_sink165.c'
        f.write_bytes(b'#pragma GCC optimize ("Oz")\n'+f.read_bytes())
        f=s/'nes_planner211.c'
        d=f.read_text()
        start=d.index(' /* With no fine X')
        stop=d.index(' p->groups=(uint8_t)groups',start)
        d=d[:start]+''' /* An aligned 256-pixel row fits exactly one map page. Do not move
  * groups that add wave offsets or refer to non-consecutive scanlines.
  * Preserve the Y placement hint on the original NROM geometry. */
 unsigned origin=0;
 if(nes_board_id==0xa7 && !s->counts[3] && !s->patch_count && !backdrop_used){
  origin=(s->raster[0]>>5)&31;
  for(unsigned i=0;i<224;i++)p->vofs[i]=(p->vofs[i]+8*origin)&1023;
 }
'''+d[stop:]
        f.write_bytes(d.encode())
        edit(f,('  unsigned row1309=(g+origin)&31;', '''  unsigned row1309=(g+origin)&31;
  unsigned width1306=33;
  if(!wave && !compact1158){
   unsigned y=first[g];
   while(y<end[g] && !(p->hofs[y]&7))y++;
   if(y==end[g]){
    if(!tile(s,s->maps[(s->rows[first[g]]>>3)*33+32]&16383,1))return fail(p,6);
    width1306=32;
    memset(p->hofs+first[g],0,(end[g]-first[g])*sizeof p->hofs[0]);
   }
  }'''),
             ('reusable474|=UINT32_C(1)<<g;reused474++;nes_cost474_reused++;goto row549_done;', 'reused474++;nes_cost474_reused++;goto row549_done;'),
             ('if(!exceptional)reusable474|=', 'if(!exceptional && width1306==33)reusable474|='))
        f=s/'nes_native_sink165.c'
        d=f.read_text()
        start=d.index('  /* Only fold the immutable')
        stop=d.index('  if(g==32 &&',start)
        d=d[:start]+'''  /* Only the final pass owns the entire remaining map. Combine
   * adjacent, fully selected rows of a single word into a long fill.
   * Never cover a clean gap or a pending producer row. */
  if(!early && (s->serial>2 || nes_board_id==0xa7)){
   uint32_t gap=~(uint32_t)(mask>>g);
   unsigned run=gap ? __builtin_ctz(gap) : 32;
   const uint8_t *row=p->map+64*g;
   if(run>=4 && !memcmp(row,row+2,64*run-2)){
    if(!packet_wire(s,5,2,64*g,row,2,64*run))return false;
    g+=run;pair=false;continue;
   }
  }
'''+d[stop:]
        f.write_bytes(d.encode())
        # On cold fill, literal WRAM DMA beats the word loop on non-NROM
        # images, even though both encodings are valid.
        edit(f,('if(op==2 && n>=4 && !(n&1)){',
                'if(op==2 && n>=4 && !(n&1) && (section!=2 || s->serial>2 || nes_board_id==0xa7)){'))
        edit(s/'nes_native_runtime165.c',
             ('r->state==NES_NATIVE165_IDLE && s->prefetch_left==7 &&',
              '''(r->state==NES_NATIVE165_COMMITTED ||
    r->state==NES_NATIVE165_IDLE) &&'''),
             ('if(reason==1 && progress && (r->state==','if(reason<=1 && progress && (r->state=='),
             ('s->transport.last[1]==5 && s->transport.last[0]==2 &&',
              's->transport.last[1]>=3 && s->plan.ending &&'),
             ('?21:17;reason=2;', '?40:17;reason=2;'),
             ('s->prefetch_left<=4 ||','s->prefetch_left<=23 ||'),
             ('A checked table credit','A checked palette, OAM or table credit'),
             ('up to four.', 'up to the 40-block input limit.'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':(arm if sys.argv[1].startswith('arm') else board)(OUT/sys.argv[1])
