# SPDX-License-Identifier: MIT
import sys,re
from prepare_fps1416 import RTL,FINAL,OLD,OUT,TREE,REPO
from loader_cart1102 import run
from trace_fps1414 import events

def blank(path):
    stim=events((OUT/'reference/demo.trace').read_bytes())
    pins=OUT/'events1416.txt'
    with pins.open('w') as f:
        for n,k in enumerate((655,2325,2977,655,663)):
            for frame,y,x,a,m in stim:
                if frame==k and 0<=y<232 and a<8192:
                    assert m&24==0
                    print(k,y*341+x,a>>7,file=f)
            print(k,-1,0,file=f)
    live=(path/TREE/'nes_live_joint.sv').read_text()
    chunk=live.split(' native_export(')[1].split('.patch_count(')[0]
    chunk=re.sub(r'\bfine_receipt\b(?!\()','fine',chunk)
    chunk=re.sub(r'\bclean_pages\b(?!\()','pages',chunk)
    chunk=re.sub(r'\bchr_unchanged\b(?!\()','clean',chunk).replace('snapshot_conflict','conflict')
    tb=(REPO/'tools/blank_fps1416.sv').read_text().replace('@RECEIPT@',chunk).replace('@NEW@',str(int(path!=OLD)))
    files='nes_tile205 nes_chr_snapshot nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201 nes_native_export203 nes_native_mailbox165 nes_native_spi165 nes_geometry_sender653 nes_input_times1035'
    log=run('blank-'+path.name,path/TREE,'blank1416',tb,files,pins=pins,OUT=OUT)
    print(*re.findall(r'# (?:OFFER|DROP|PASS).*',log),sep='\n',flush=True)

def main(case):
    if case=='before':blank(OLD)
    elif case=='after':blank(RTL)
    elif case=='selected':blank(FINAL)
    elif case=='status':
        top=(FINAL/TREE/'fxpak_nes_screen137_top.sv').read_text()
        expr=top.split('.bus_drive(')[1].split('),.receive_write')[0]
        run('status',FINAL/TREE,'status1416',"""
module status1416;
 reg clk=0, reset=1;
 reg [4:0] pins;
 wire core_reset,sink_oe204,bus_oe_n,bus_dir,sink_dir204;
 assign {core_reset,sink_oe204,bus_oe_n,bus_dir,sink_dir204}=pins;
 always #5 clk=!clk;
 nes_screen_status151 dut(.clk(clk),.reset(reset),
    .drive_reset(core_reset),.bus_drive(@DRIVE@));
 reg [1:0] expected=0;
 always @(posedge clk)
  if(reset)expected<=0;
  else expected<={expected[0],!core_reset && (sink_oe204!=bus_oe_n) && (sink_oe204?bus_dir:sink_dir204)};
 initial begin
  repeat(4)@(negedge clk);
  reset=0;
  for(int i=0;i<1024;i++)begin
    pins=i[4:0]^i[9:5];
    @(negedge clk);
    if(dut.observed_drive!==expected[1])$fatal;
  end
  $display("PASS status1416 1024 bus drive samples");$finish;
 end
endmodule
""".replace('@DRIVE@',expr),'nes_display1010 nes_menu_reply nes_screen_status151',OUT=FINAL)
    elif case=='lease':
        from lease_fps1414 import PARTS,bench,steady
        for phase in (1,2):
            for k,sv in [('lease',bench(RTL/TREE,phase,1,0)),('steady',steady(RTL/TREE,phase,1))]:
                run(f'{k}-{phase}',RTL/TREE,'snapshot1372_tb',sv,PARTS,OUT=RTL)
    elif case in ('boot','final'):
        board=FINAL if case=='final' else RTL
        import test_boards1344 as boot
        boot.boundary(board)
        for key in boot.CARTS: boot.boot(board,key)
    elif case.startswith('scene-'):
        import capture_fps1415 as src
        import prepare_fps1415
        from capture_fps1416 import CAP
        from unittest.mock import patch
        k=case[6:]
        with patch.object(prepare_fps1415,'BOARD',RTL),patch.object(src,'CAP',CAP if k!='u1204' else src.CAP):
            src.primary(k)
    elif case=='checkpoint':
        from test_boards1344 import spi
        from play_boards1344 import chip
        spi.checkpoint(OUT=RTL,CARTS={TREE:chip('contra')},cart_name=TREE,scene='u1204')
    else:raise ValueError(case)
    print('PASS',case,flush=True)

if __name__=='__main__':
    for key in sys.argv[1:]:main(key)
