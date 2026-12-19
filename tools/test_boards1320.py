"""Run with the repository FLOAT wrapper, one simulation at a time."""
import shutil
import sys
from prepare_boards1320 import OUT,TREE,PROBES
from play_boards1320 import CAP,CARTS,GAMES,rom
from test_boards1311 import change,geometry_cases
from test_cart1142 import reset_guard
from test_cart1102 import seed,run
import loader_cart1102 as spi


def scene(key):
    state=seed(key,OUT=CAP)
    assert state[40]&16
    state[20]&=~8
    return state


def replay(root,key,small,tree=TREE,tag='1320'):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    if tree==TREE:
        tb=change(tb,'#(.TILE_QUERY(0)) dut(',f"#(.TILE_QUERY(0)) dut(.m4_small(1'b{small}),")
    spi.run(f'replay-{tag}-'+key,root/tree,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=root,pins=root/(key+'-pins.txt'))


def play(root,key,legacy=False):
    name,crc=GAMES[key.split('-')[0]]
    small=int(name=='m4sc')
    tree=name if legacy else TREE
    if legacy:
        assert small
        root=root/'legacy'
        root.mkdir(exist_ok=True)
        if not (root/name).exists():
            shutil.copytree(PROBES/'nes-cart1106/fit-m4sc/inputs',root/name)
    chips={tree:CARTS[name]}
    games={key:(tree,crc)}
    def adapt(tb):
        if legacy:return tb
        tb=change(tb,'nes_probe core(',f"nes_probe core(.mt_small(1'b{int(name=='txs')}),.m4_small(1'b{small}),")
        return change(tb,'nes_rom_early service(',f"nes_rom_early service(.m4_small(1'b{small}),")
    run(key,OUT=root,GAMES=games,CARTS=chips,rom=lambda _:rom(key.split('-')[0]),seed=scene,
        record_trace=True,adapt=adapt,pins_only=key=='joe-start')
    if not legacy and key!='joe-start':
        spi.checkpoint(OUT=root,CARTS=chips,cart_name=tree,scene=key)
        for p in root.glob('checkpoint-*.log'):
            shutil.copyfile(p,root/(key+'-'+p.name))
    replay(root,key,small,tree)
    if key=='joe-start' and not legacy:
        replay(root,key,0,tag='no-split')


def first_band(root):
    # Exercise the actual collector decision even if a replay never changes
    # a cell between two nonzero fine scroll rows in the first eight lines.
    tb="""module band_tb;
    bit clk,rst,start,send,commit;
    bit [63:0] data;
    bit [7:0] row;
    wire [1:0] raw;
    wire [7:0] faults[2];
    always #5 clk=~clk;
    for(genvar i=0;i<2;i++)begin
      nes_native_compact181 dut(.clk(clk),.m4_small(i==1),.reset(rst),.release_scene(1'b0),
        .begin_scene(start),.end_scene(1'b0),.source_fault(1'b0),.event_valid(send),.event_data(data),
        .blank_no_fetch(1'b0),.row_commit(commit),.row_patched(raw[i]),.committed_row(row),
        .query(1'b0),.next_rank(3'd0),.query_kind(2'd0),.query_address(11'd0),
        .row_needs_patch(raw[i]),.errors(faults[i]));
    end
    initial begin
      rst=1; @(negedge clk); rst=0;start=1; @(negedge clk);start=0;
      for(row=0;row<11;row++)begin
        send=1;
        for(int c=0;c<(row==10?32:33);c++)begin
          data=0;data[40:33]=c;data[32:25]=row;data[15:13]=row[2:0];
          data[0]=(row==7 || row==9) && c==32;
          @(negedge clk);
        end
        send=0;
        if(raw!==(row==7?2'b10:row==10?2'b11:2'b00)) $fatal(1,"row %d raw %b",row,raw);
        commit=1;@(negedge clk);commit=0;repeat(35)@(negedge clk);
        if(faults[0]!==0 || faults[1]!==0)$fatal(1,"collector rejected row %d",row);
      end
      $display("PASS first band split only for 128 KiB, both patch incomplete row");$finish;
    end
    endmodule"""
    spi.run('band',root/TREE,'band_tb',tb,'nes_native_compact181',OUT=root)


def io(root,name,*,TREE=TREE,CARTS=CARTS,unified=False):
    tx=int(name=='txs')
    v=int(name in ('m4sv','m4lv'))
    bits=CARTS[name][1]
    short=int(bits==17)
    def transfer(tb):
        tb=reset_guard(tb).replace("count<'h80000",f"count<'h{(1<<bits)+262144:x}")
        if not short:
            tb=change(tb,"edge_write(n-1);","edge_write(prg+'h1ffff);edge_write(prg+'h20000);edge_write(n-1);")
            tb=change(tb,"addr+=n-prg","addr+='h20000")
        tb=geometry_cases(tb,tx,prefix='mt',family='bf' if unified else 'be')
        tb=change(tb,'wire short_prg,','wire short_prg,m4_small,')
        tb=change(tb,'.load_begin(first),','.load_begin(first),.m4_small(m4_small),')
        tb=change(tb,'.read_reset(!running),.load_begin(first),.m4_small(m4_small),.mt_small(mt_small),',
                      '.read_reset(!running),.load_begin(first),.m4_small(m4_small),')
        tb=change(tb,f"packet('h60,0,{74+4*tx});","packet('h60,0,78);")
        if short:
            tb=change(tb,"packet('h60,0,66","packet('h60,0,74")
            tb=change(tb,"packet('h60,0,67","packet('h60,0,75")
        if unified:
            tb=change(tb,'wire short_prg,','wire short_prg,vertical,')
            tb=change(tb,'.mt_small(mt_small),','.mt_small(mt_small),.vertical(vertical),')
            if v:
                for x in (66+8*short,67+8*short):
                    tb=change(tb,f"packet('h60,0,{x}",f"packet('h60,0,{x+16}")
            # None of the combinations Tx+small, Tx+vertical, or all three
            # may bind. Both CRC and inverse still cover the full argument.
            tb=change(tb,"restart();packet('h60,0,78);","""restart();packet('h60,0,86);
   if(!spi_failed || ready || loaded || endpoint.mt_bound)$fatal(1,"vertical Tx");
   restart();packet('h60,0,94);
   if(!spi_failed || ready || loaded || endpoint.mt_bound)$fatal(1,"small vertical Tx");
   restart();packet('h60,0,78);""")
            tb=change(tb,'|| mt_small!==',f"|| vertical!==1'b{v} || mt_small!==")
        return change(tb,'|| mt_small!==',f"|| m4_small!==1'b{short} || mt_small!==")
    spi.loader(TREE,OUT=root,CARTS={TREE:CARTS[name]},adapt=transfer)
    for p in root.glob('loader-'+TREE+'-*.log'):
        shutil.copyfile(p,root/p.name.replace(TREE,name))
    b=root/TREE
    tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@',str(bits)).replace('@C@','18')
    tb=change(tb,'cart_top dut(',f"cart_top dut(.prg_mask(21'd{(1<<bits)-1}),.flags(64'd{118 if tx else 4+(v<<14)}),")
    if v:
        tb=change(tb,'if(a10!==1)$fatal(1,"horizontal reset")','if(a10!==0)$fatal(1,"vertical reset")')
        tb=change(tb,"write_reg('ha000,0);#1;if(a10!==0)", "write_reg('ha000,1);#1;if(a10!==1)")
    if tx:
        tb=tb[:tb.index("   ppu='h2800;")]+tb[tb.index("   write_reg('ha001,"):]
    tb=change(tb,"   write_reg('ha001,'h80);","""   for(int mode=0;mode<2;mode++)begin
    for(int layout=0;layout<16;layout++)begin
     for(int r=0;r<(mode?4:2);r++)begin
      write_reg('h8000,128*mode+(mode?2:0)+r);
      write_reg('h8001,(layout[r]<<7)+2*r);
     end
     for(int m=0;m<2;m++)begin
      write_reg('ha000,m);
      for(int k=0;k<4;k++)begin
       ppu='h2000+1024*k+123;#2;
       if(a10!==(@PAGE@) || chr!=='h3a007b+1024*a10)$fatal(1,"page %d %d %d %d",mode,layout,k,m);
      end
     end
    end
   end
   write_reg('ha001,'h80);""".replace('@PAGE@','layout[mode?k:k/2]' if tx else 'm?k[1]:k[0]'))
    units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
    spi.run('registers-'+name,b,'cart1105_tb',units+tb.replace('reset mirror, switch',name+' 256 CIRAM cases'),'',OUT=root)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key=='band':first_band(root)
        elif key in CARTS:io(root,key)
        elif key.startswith('legacy-'):play(root,key[7:],True)
        else:play(root,key)
        print('PASS',key,flush=True)
