# SPDX-License-Identifier: MIT
from pathlib import Path
import sys,shutil,zlib,struct
from play_boards1349 import OUT as PRIOR,rom,CARTS,LARGE
from test_boards1349 import config,run,display,change,spi

OUT=PRIOR.parent/'nes-window1350'
BASE=PRIOR/'trial01/v4r'
TREE='v4r'
GAME={TREE:CARTS['vrc4d']}


def slot():
    for p in (Path.home()/'Downloads').glob('1f590c8c-80000-1b-*.nsv'):
        b=p.read_bytes()
        if len(b)!=21300 or zlib.crc32(b[36:])!=0x843b79be:continue
        assert struct.unpack('<9I',b[:36])==(0x5353454e,1,0x1f590c8c,0x80000,1,21264,4,0x843b79be,zlib.crc32(b[:32]))
        assert zlib.crc32(rom('tmnt').read_bytes())==0x1f590c8c
        return b[36:]
    raise FileNotFoundError('TMNT2 slot 1 generation 4')


def play(root,key,full=False):
    games={key:(TREE,0x1f590c8c)}
    if not (root/TREE).exists():shutil.copytree(BASE,root/TREE)
    def adapt(tb):
        tb=config(tb,'vrc4d')
        if key=='slot':
            tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        return tb
    def state(k):
        if k=='slot':return slot()
        from test_cart1148 import scene
        from play_boards1349 import GAMES
        return scene(k,OUT=OUT/'capture',GAMES=GAMES,CARTS=CARTS)
    run(key,OUT=root,GAMES=games,CARTS=GAME,seed=state,rom=lambda _:rom('tmnt'),
        buttons=0,record_trace=True,pins_only=not full,adapt=adapt)
    display(key,OUT=root,GAMES=games,edition=1350)


def replay(root,key,prior=False):
    from play_boards1349 import SCENES
    src=PRIOR/'trial01' if key in SCENES else OUT/('restore04' if key in ('tmnt720','tmnt600') else 'base')
    path=root/(key+'-pins.txt')
    if not path.exists():shutil.copyfile(src/path.name,path)
    files='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if prior:
        # Use a common PPU input to isolate capture from execution.
        for n,b in [('large',LARGE),('previous',BASE)]:
            spi.run(n+'-'+key,b,'replay1106',tb,files,OUT=root,pins=path)
        return
    tb=change(tb,' task tick;',"""
 integer translated=0,actual=0,prev_y=-1,dx,at;
 logic [15:0] shadow[0:32];
 logic [15:0] current[0:32];
 always @(posedge clk) begin
  if(dut.compact.write_cell) current[dut.compact.column]=dut.compact.cell_value;
  if(dut.compact.commit_row)begin
   if(dut.row_patched || dut.compact.empty_row)prev_y=-1;
   else begin
    dx=dut.walk;
    if(dut.compact.changed)begin
     for(int i=0;i<33;i++)shadow[i]=current[i];
     actual++;
     if(dx!=0)$fatal(1,"translated new group");
    end else begin
     if(prev_y<0 || dut.compact.row_fine!=prev_y+1)$fatal(1,"row discontinuity");
     for(int i=0;i<33;i++)begin
      at=i+dx;
      if(at>32)at=at-32;
      if(shadow[at]!==current[i] && !(dx && i==32 && dut.raster.line_fine==0))$fatal(1,"33 columns diverged");
     end
     if(dx!=0)translated++;
    end
    prev_y=dut.compact.row_fine;
   end
  end
 end
 task tick;""")
    tb=change(tb,'$display("CAPTURE','''$display("MAPS translated=%0d actual=%0d",translated,actual);
  if(actual>32 && geometry_valid)$fatal(1,"capacity");
  $display("CAPTURE''')
    if "scroll_next" not in (root/TREE/'nes_native_export203.sv').read_text():
        files+=' nes_native_export203'
        tb=change(tb,' nes_native_frame201 #',"""
 bit send,ready;
 wire req,transmit,done;
 wire [12:0] ix;
 wire [2:0] part;
 wire [95:0] payload;
 wire [3:0] fault;
 logic [63:0] expected[0:223];
 integer emitted=0,clocks=0;
 nes_native_export203 stream(.clk(clk),.reset(reset),.enable(send),.start_permitted(send),
   .discard_permitted(1'b1),.frame_owned(owned),.geometry_valid(geometry_valid),
   .frame_generation(generation),.patch_count(patch_count),.row_count(row_count),
   .object_count(object_count),.exception_count(exception_count),.group_count(group_count),
   .palette_count(palette_count),.release_frame(done),.query(req),.query_kind(part),.query_index(ix),
   .response(response),.hit(hit),.data(data),.tx_valid(transmit),.tx_ready(ready),.tx_data(payload),
   .ack_valid(stream.state==8),.ack_accept(1'b1),.ack_generation(generation),.error(fault));
 always @(posedge clk) if(send && transmit && ready && stream.state==4 && part==4)begin
   integer copies;
   copies=1;
   if(payload[95:93]==7 && payload[76:72]==5'b01100)copies=1+payload[71:64];
   else if(payload[95:93]!=4 || payload[76:64]!=emitted)$fatal(1,"bad start");
   repeat(copies)begin
     if(emitted>=224 || expected[emitted]!==payload[63:0])$fatal(1,"bad raster");
     emitted++;
   end
 end
 nes_native_frame201 #""")
        tb=change(tb,'.query(query),.query_kind(kind),.query_index(query_index)',
                  '.query(send ? req : query),.query_kind(send ? part : kind),.query_index(send ? {1\'b0,ix} : query_index)')
        tb=change(tb,'if(k!=4)continue;', 'if(k!=4)continue;expected[i]=data;')
        tb=change(tb,'  $display("PASS replay', """
  if(geometry_valid)begin
   query=0;tick();send=1;
   while(!done && clocks<100000)begin
     ready=(clocks%7)!=0;tick();clocks++;
   end
   if(!done || fault || emitted!=224)$fatal(1,"export failed %d %d",fault,emitted);
   $display("PASS raster export %0d",emitted);
  end
  $display("PASS replay""")
    spi.run('replay-1350-'+key,root/TREE,'replay1106',tb,files,OUT=root,pins=path)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key.startswith('cap:'):replay(root,key[4:])
        elif key.startswith('old:'):replay(root,key[4:],True)
        elif key.startswith('full:'):
            play(root,key[5:],True)
            spi.checkpoint(OUT=root,CARTS=GAME,cart_name=TREE,scene=key[5:])
        elif key=='edge':
            from test_boards1349 import edge
            edge(root)
        else:play(root,key)
        print('DONE',key,flush=True)
