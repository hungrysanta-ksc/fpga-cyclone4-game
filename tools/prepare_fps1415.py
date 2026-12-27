# SPDX-License-Identifier: MIT
"""Keep primary OAM identity on AXD and reduce redundant tile and map traffic."""
import sys, shutil
from prepare_fps1414 import ARM as BASE, OUT as LAST, edit, RTL, NAME, TREE, REPO

OUT=LAST.parent/'nes-window1415'
ARM=OUT/'scroll'
BOARD=OUT/'primary'
def board():
    from prepare_cart1137 import primary_oam
    dst=BOARD/TREE
    shutil.copytree(RTL/TREE,dst)
    primary_oam(dst)
    # One M9K for the 64-entry lookup. Keep both eight-entry tables in LEs.
    for rel,bits in [('rtl/ppu.sv','[5:0] owners'),('nes_plan_batch206.sv','[13:0] alternate')]:
        edit(dst/rel,('(* ramstyle="M9K, no_rw_check" *) reg '+bits,
                      '(* ramstyle="logic" *) reg '+bits))

LIMIT=OUT/'bound'
FINAL=OUT/'latched'
def bound():
    dst=LIMIT/TREE
    shutil.copytree(BOARD/TREE,dst)
    edit(dst/'nes_rom_boot.sv',
        ('wire address_valid=check_address[19:15] < ux_total[19:15];',
         '''// AXD ROM lengths are one-hot in units of 32 KiB. Only the high
 // bits at and above the selected size must be zero. Keep the live
 // request and the sticky check fault on the same acceptance edge.
 (* keep *) wire [3:0] blocked_hi={|ux_total[18:15],|ux_total[17:15],
                                  |ux_total[16:15],ux_total[15]};
 wire address_valid=!check_address[19] && !(|(check_address[18:15] & blocked_hi));'''))
    for size in (1,2,4,8,16):
        for high in range(32):
            assert (high<size)==(high&~(size-1)==0)

def latched():
    dst=FINAL/TREE
    shutil.copytree(LIMIT/TREE,dst)
    # BEGIN sets the size before any loader data. CHECK is legal only
    # after the last write and END. Hold the checked limit while loaded.
    edit(dst/'nes_rom_boot.sv',
         ('(* keep *) wire [3:0] blocked_hi={', '''(* preserve *) reg [3:0] blocked_hi;
 always @(posedge mem_clk or posedge reset)
  if(reset)blocked_hi<=4'hf;
  else if(!check_loaded)blocked_hi<={'''))

def firmware(folder):
    for mode in ('debug','release'):
        dst=folder/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        s=dst/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1414',key+b'1415')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        # Rejected packing experiment, retained for comparison only.
        if folder.name=='queue':
            edit(s/'nes_native_sink165.c',
             ('if((s->plan && s->plan->sent>2) || different1393(b+112,b+116,396))',
              '''unsigned head=different1393(b+112,b+116,396)?192:112;
 if(head==192 && different1393(b+192,b+196,316))'''),
             ('packet(s,2,4,0,b,112)&&packet_wire(s,8,4,112,b+112,4,400)',
              'packet(s,2,4,0,b,head)&&packet_wire(s,8,4,head,b+head,4,512-head)'),
             ('(section==5 || nes_board_id==0xa7 || !data)','(section==5 || section==2 || nes_board_id==0xa7 || !data)'))
        if folder.name in ('ring','flow','scroll'):
            edit(s/'nes_planner211.c',
                 ('    memset(p->hofs+first[g],0,(end[g]-first[g])*sizeof p->hofs[0]);',
                  '''    /* Keep the coarse origin across a fine-X wrap. Column 32
     * remains clipped. Aligned copies below require column zero. */'''),
                 ('if(width1306==32 && !s->counts[3]){',
                  'if(width1306==32 && !p->hofs[first[g]] && !s->counts[3]){'))
        if folder.name in ('queue','flow','scroll'):
            edit(s/'nes_plan_service200.c',
                 ('if(p->bank_history==2 && !complete485(p))return false;',
                  '''/* A repeated E8 cannot release this bank. Check the op7
  * receipt first on warm transfers, including CHR RAM. */
 if(p->bank_history && !complete485(p))return false;'''))
            edit(s/'nes_native_runtime165.c',
                 ('(nes_board_id==0xa7 || NES_MX195(nes_board_id))?40:17',
                  '(s->plan.bank_history==1 || nes_board_id==0xa7 || NES_MX195(nes_board_id))?40:17'),
                 ('((nes_board_id==0xa7 || NES_MX195(nes_board_id)) && ((s->prefetch_left',
                  '((s->plan.bank_history==1 || nes_board_id==0xa7 || NES_MX195(nes_board_id)) && ((s->prefetch_left'))
        if folder.name=='scroll':
            edit(s/'nes_resident211.c',
                 ('Move by two slots per presentation. Rotate only the full NROM OBJ replacement scan.',
                  'Rotate the full OBJ scan to avoid repeatedly evicting the leading live set.'),
                 ('kind && nes_board_id==0xa7 ? (2*s->serial+i)&127 : i',
                  'kind ? ((nes_board_id==0xa7?2:4)*s->serial+i)&127 : i'))
        for f in s.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='board':board();continue
        if name=='bound':bound();continue
        if name=='latched':latched();continue
        assert name in ('queue','ring','flow','scroll')
        firmware(OUT/name)
