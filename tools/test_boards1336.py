# SPDX-License-Identifier: MIT
"""Verify 8/16 KiB SXROM’s live bus and state stream independently."""
import sys,json,struct,shutil
from test_cart1102 import seed as load_scene,run
from prepare_boards1336 import OUT,TREE,SMALL,LARGE
from play_boards1336 import CAP,GAMES,CARTS,SCENES,SAVE,rom
from test_boards1311 import change,geometry_cases
import loader_cart1102 as spi


def seed(key):
    fields,body=(CAP/(key+'.trace')).read_bytes().split(b'\n',1)
    ctrl,c0,c1,p=map(int,fields.split()[19:23])
    state=load_scene(key,OUT=CAP)
    state[20]&=~8
    struct.pack_into('<Q',state,33*8,ctrl|(c0<<5)|(c1<<10)|(p<<15)|(16<<20))
    data=body[4384:]
    chunks=[]
    for _ in range(3):
        size=struct.unpack_from('<I',data)[0]
        chunks.append(data[4:4+size])
        data=data[4+size:]
    battery,work,chr_ram=chunks
    assert not work and len(battery) in (8192,32768)
    assert len(chr_ram)==1<<CARTS[GAMES[SCENES[key]][0]][2]
    result=state[:784]+chr_ram+state[8976:13072]+battery.ljust(32768,b'\0')
    struct.pack_into('<Q',result,0,(len(result)//4)<<32)
    return result


def config(tb,name,legacy):
    small=name=='sx'
    wide=not (small and legacy)
    cfg='' if legacy else f".sx_small(1'b{int(small)}),"
    if wide:cfg+='.cart_byte_ready(cpu_valid),'
    tb=change(tb,'nes_probe core(', 'nes_probe core('+cfg)
    if legacy and wide:tb=tb.replace('core.native_addr_write,pq,core.scanline','core.scanline')
    mem=(spi.TESTS/'sxrom_sram1065.svh').read_text()
    ports='.sx_addr(sx_addr),.sx_oe(sx_oe),.sx_we(sx_we),.sx_data(sx_data),'
    if wide:
        mem+='\nwire [7:0] sx_out;wire sx_drive;assign sx_data=sx_drive?sx_out:8\'bz;\n'
        ports+='.sx_out(sx_out),.sx_drive(sx_drive),'
        tb=change(tb,'reg [12:0] scan_address','reg [13:0] scan_address')
        tb=change(tb,"pa[21:13]==9'h100","pa[21:14]==8'h80")
    tb=change(tb,' nes_checkpoint_memory #',mem+'\n nes_checkpoint_memory #')
    tb=change(tb,' mem(.clk(clk)', ' mem('+ports+'.clk(clk)')
    tb=change(tb,'repeat(44000)@(negedge clk);','wait(init_done);repeat(5)@(negedge clk);')
    tb=change(tb,'repeat(5200000)','repeat(10500000)')
    words=5730 if small else 6754
    tb=change(tb,'WORDS=2658',f'WORDS={words}')
    tb=change(tb,'!==5316','!==2*WORDS')
    tb=change(tb,'wait(loads==40);','wait(loads==1190);')
    assert 'ppu_rom_data!==pattern' not in tb and 'if($isunknown(pq))' in tb
    tb=change(tb,'reg tracking=0;',"""reg tracking=0;
 reg [21:0] previous_ppu;
 reg [7:0] chr_shadow[0:16383];
 always @(posedge clk)begin
   previous_ppu<=pa;
   if(sw && sa[24:14]==11'h080)chr_shadow[sa[13:0]]<=sd;
   else if(!paused && pw && pa[21:14]==8'h80)chr_shadow[pa[13:0]]<=pd;
   if(tracking && ce && pr && pa[21:14]==8'h80 && pa===previous_ppu &&
      pq!==chr_shadow[pa[13:0]])$fatal(1,"CHR RAM data %h",pa);
   if (tracking && pw && pa[21:18]==4'h8 && $isunknown(pd))
    $fatal(1,"unknown CHR write %h at %d %d",pa,line_no,dot);
 end""")
    tb=change(tb,'$fatal(1,"CHR mismatch %h",pa);',
              '$fatal(1,"CHR mismatch line=%d dot=%d pa=%h previous=%h q=%h pw=%b",line_no,dot,pa,previous_ppu,mem.q[3],pw);')
    # All four 8 KiB battery banks must follow the CHR-dependent tail.
    tb=change(tb,'if(loads!=WORDS)',"""
  for(int k=0;k<32768;k++)
   if(sx_memory[k]!==checkpoint[WORDS-4096+k/8][8*(k%8)+:8])$fatal(1,"wrong battery %d",k);
  if(loads!=WORDS)""")
    return tb


def play(root,key):
    game=SCENES[key]
    name,crc=GAMES[game]
    legacy=root.name=='cross'
    tree=name if legacy else TREE
    if legacy:shutil.copytree(SMALL if name=='sx' else LARGE,root/tree,dirs_exist_ok=True)
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=seed,rom=lambda _:rom(game),
        adapt=lambda tb:config(tb,name,legacy),record_trace=True,pins_only=legacy or game not in SAVE,buttons=0)
    replay(root,key,root/tree)
    print('PASS',key,flush=True)


def replay(OUT,key,board):
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(' dut('," dut(.snapshot_conflict(1'b0),")
    if board.name!='sx16':
        tb=tb.replace(' nes_native_frame201',' logic change; logic [7:0] pattern;\n nes_native_frame201')
        tb=tb.replace(' dut('," dut(.address_change(change),.pattern_data(pattern),")
        tb=tb.replace('{scanline,dot,color,','{change,pattern,scanline,dot,color,')
    spi.run('replay-1336-'+key,board,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))


def guards(root):
    for name,cart in CARTS.items():
        width=int(name=='sx')
        words=5730 if width else 6754
        limit=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
        limit=change(limit,'dut(.sleeping(',f"dut(.sx_small(1'b{width}),.sleeping(")
        limit+=f"""
 initial begin
  repeat(4)@(negedge clk);reset=0;
  paused=1;drained=1;packet(1,0,0);packet(4,0,0);sleeping=1;
  if(loads!=1)$fatal(1,"LOAD refused");
  issue(1,{words},0);
  if(!dut.fault || dut.pending || acks)$fatal(1,"out of range accepted");
  $display("PASS rejected first out-of-range word {words}");$finish;
 end
endmodule"""
        spi.run('limit-'+name,root/TREE,'ff3_spi_tb',limit,'nes_checkpoint_spi nes_run_observer134',OUT=root)
        prg=1<<cart[1]
        tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
        tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'h{(1<<cart[2])-1:x}),")
        tb+=r"""
 localparam int mask=@MASK@;
 int count=0,expected,outer;
 initial begin
  tick();reset=0;wordaddr=32;
  for(int ctl=0;ctl<32;ctl++)
   for(int c0=0;c0<32;c0++)
    for(int bank=0;bank<32;bank++)begin
     load=1;we=1;wordin=ctl|(c0<<5)|((31-c0)<<10)|(bank<<15)|(16<<20);
     tick();load=0;we=0;
     for(int j=0;j<8;j++)begin
      lane=j;#1;if(result[7:0]!==wordin[8*j+:8])$fatal(1,"save");
     end
     for(int a12=0;a12<2;a12++)
      for(int side=0;side<2;side++)begin
       ppu=a12<<12;addr='h8123+(side<<14);#1;
       expected=!(ctl&8)?((bank&14)|side):((((ctl>>2)&1)==side)?(side?15:0):(bank&15));
       outer=((ctl&16)&&a12)?31-c0:c0;
       if(pattern!==('h200000+((((ctl&16)?outer:((outer&2)|a12))<<12)&mask)) || pattern!==hint)$fatal(1,"CHR");
       addr='h6123;#1;
       if(phys!==((bank&16)?'h3fffff:('h3c0123+((outer&12)<<11))))$fatal(1,"RAM");
       addr='h8123+(side<<14);#1;
       outer=outer&16;
       if(phys!==((expected+outer)*16384+'h123))$fatal(1,"PRG");
       count++;
      end
    end
  $display("PASS MMC1 %d PRG, WRAM, slot lanes",count);$finish;
 end
endmodule"""
        spi.run('registers-'+name,root/TREE,'fme1103_tb',tb.replace('@MASK@',str((1<<cart[2])-1)),'cart_nrom',OUT=root)
        def adapt(tb):
            tb=geometry_cases(tb,int(name=='sx'),prefix='sx',family='cb')
            tb=change(tb,'.read_reset(!running),.load_begin(first),.sx_small(sx_small),',
                      '.read_reset(!running),.load_begin(first),')
            tb=change(tb,f'prg={prg};n={prg+(1<<cart[2])};',f'prg={prg};n=prg;')
            tb=change(tb,'boot.loader.loaded_bytes=addr;', 'boot.loader.loaded_bytes=addr;boot.loader.low_full=(&addr[7:0]);')
            tb=change(tb,'edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);',"""
   edge_write(0);
   for(int k=16384;k<n;k+=16384)begin
    edge_write(k-1);if(boot.loader.count_complete)$fatal(1,"early completion");
    edge_write(k);
   end""")
            return change(tb,'addr=prg;addr<=n;addr+=n-prg','addr=16384;addr<=n;addr+=16384')
        spi.loader(TREE,OUT=root,CARTS={TREE:cart},adapt=adapt)
        for f in root.glob('loader-'+TREE+'-*.log'):
            shutil.copyfile(f,root/f.name.replace(TREE,name))
    print('PASS guards',flush=True)


def cold(root,key):
    name,crc=GAMES[key]
    tree=name if root.name=='cross' else TREE
    def adapt(tb):
        tb=config(tb,name,False)
        # Use the normal cold release, never request a checkpoint load.
        tb=change(tb,'reg tracking=0;',"""reg tracking=0;
 bit vec_lo,vec_hi;
 always @(posedge clk) if(tracking && core.rom_cpu_sample) begin
  if(ca=='h3fffc) vec_lo<=1;
  if(ca=='h3fffd && vec_lo) vec_hi<=1;
 end""")
        start=tb.index(' $readmemh("slot.hex",checkpoint);')
        return tb[:start]+"""
 repeat(8)@(negedge clk);reset=0;
 wait(init_done);repeat(4)@(negedge clk);boot_hold=0;tracking=1;
 wait(cpu_reads>=256);
 if(!vec_hi || loads || restored)$fatal(1,"invalid reset capture");
 $display("PASS reset vector and 256 ROM reads");$finish;
end
initial begin repeat(360000)@(posedge clk);$fatal(1,"no ROM reads");end
endmodule"""
    run(key,OUT=root,GAMES={key:(tree,crc)},CARTS={tree:CARTS[name]},seed=lambda _:bytes(45840 if name=='sx' else 54032),
        rom=rom,adapt=adapt,boot_only=True,buttons=0)
    print('PASS cold',key,flush=True)

def stream(root,game):
    name=GAMES[game][0]
    board=root/(name if root.name=='cross' else TREE)
    report=json.loads((OUT/'streams/report.json').read_bytes())[game]
    tb=(spi.TESTS/'fme1103_tb.sv').read_text().split(' task cmd')[0]
    tb=change(tb,'cart_top dut(',f"cart_top dut(.chr_mask(20'h{(1<<CARTS[name][2])-1:x}),")
    tb+="""
 int fd,a,v,n,frames=0,writes=0;
 initial begin
  tick();reset=0;tick();
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"open");
  while(!$feof(fd))begin
   n=$fscanf(fd,"%d",a);
   if(n==1)begin
    if(a!=0)begin
     if($fscanf(fd,"%d",v)!=1)$fatal(1,"short write");
     addr=a;data=v;wr=1;tick();wr=0;tick();writes++;
    end else begin
     for(int k=0;k<12;k++)begin
      if($fscanf(fd,"%d",v)!=1)$fatal(1,"short frame");
      if(v==65535)$fatal(1,"missing mapping");
      if(k<4)begin
       ppu=0;addr='h8000+k*8192;#1;
       if(phys!==(v<<13))$fatal(1,"PRG %d/%d actual %h expected %d",frames,k,phys,v);
      end else begin
       ppu=(k-4)*1024;#1;
       if(pattern!==('h200000+(v<<10)) || hint!==pattern)$fatal(1,"CHR %d/%d actual %h expected %d",frames,k,pattern,v);
      end
     end
     frames++;
    end
   end else if(!$feof(fd))$fatal(1,"partial vector");
  end
  $display("PASS MMC1 stream frames=%0d writes=%0d",frames,writes);$finish;
 end
endmodule"""
    log=spi.run('stream-'+game,board,'fme1103_tb',tb,'cart_nrom',OUT=root,pins=OUT/'streams'/(game+'.txt'))
    assert f"PASS MMC1 stream frames=7212 writes={report['writes']}" in log
    print('PASS stream',game,flush=True)


def checkpoint(root,key):
    words=len(seed(key))//8
    tb=(spi.TESTS/'ff3_spi_tb.sv').read_text().split(' initial if(LINK)')[0]
    tb+=(spi.TESTS/'cart1102_spi.svh').read_text()
    tb=tb.replace('2658',str(words)).replace('2657',str(words-1)).replace('2659',str(words+1))
    tb=change(tb,'dut(.sleeping(',f"dut(.sx_small(1'b{int(words==5730)}),.sleeping(")
    spi.run('checkpoint',root/TREE,'ff3_spi_tb',tb,'nes_checkpoint_spi nes_run_observer134',OUT=root,scene=key)
    shutil.copyfile(root/'checkpoint-vsim.log',root/f'{key}-checkpoint-vsim.log')
    print('PASS SPI',key,flush=True)


def scrub(root):
    tb="""
module scrub1336;
 bit clk,reset=1,we;
 always #5 clk=!clk;
 bit [13:0] addr;
 wire done;
 wire [7:0] q;
 nes_checkpoint_memory ram(.clk(clk),.reset(reset),.paused(1'b1),.init_done(done),
    .state_address({11'h080,addr}),.state_read(1'b0),.state_write(we),.state_wdata(8'ha5),
    .chr_scan_address(addr),.chr_scan_data(q),.cpumem_write(1'b0),.ppumem_write(1'b0));
 task automatic restart;
  reset=1;repeat(4)@(negedge clk);reset=0;wait(done);@(negedge clk);
 endtask
 task automatic scan(input byte expected);
  for(int i=0;i<16384;i++)begin
   addr=i;@(negedge clk);
   if(q!==expected)$fatal(1,"stale CHR at %d",i);
  end
 endtask
 initial begin
  restart();we=1;
  for(int i=0;i<16384;i++)begin addr=i;@(negedge clk);end
  we=0;scan('ha5);restart();scan(0);
  $display("PASS warm scrub 16384 bytes");$finish;
 end
 initial begin repeat(400000)@(posedge clk);$fatal(1,"timeout");end
endmodule"""
    spi.run('scrub',root/TREE,'scrub1336',tb,
            'nes_native_ciram165 nes_local_memory nes_checkpoint_memory',OUT=root)


def deadline(root):
    from test_cart1091 import simulate
    from test_cart1092 import battle
    for name,fixture in [('bank',battle),('fetch',lambda tb:tb)]:
        simulate('ff2',True,board_path=root/TREE,output=root,log_name=name,
                 fixture=lambda tb:change(fixture(tb),'nes_probe core(',"nes_probe core(.sx_small(1'b0),"))


if __name__=='__main__':
    root=OUT/sys.argv[1]
    failures=[]
    for key in sys.argv[2:] or ['guards','scrub','cold','streams',*SCENES,'checkpoint','cross','references','deadline']:
        try:
            if key=='guards':guards(root)
            elif key=='scrub':scrub(root)
            elif key=='deadline':deadline(root)
            elif key=='cross':
                (OUT/'cross').mkdir(exist_ok=True)
                for game in SCENES:play(OUT/'cross',game)
            elif key=='checkpoint':
                for game in SCENES:
                    if SCENES[game] in SAVE:checkpoint(root,game)
            elif key.startswith('legacy-'):play(OUT/'cross',key[7:])
            elif key.startswith('spi-'):checkpoint(root,key[4:])
            elif key=='streams':
                for game in GAMES:
                    stream(root,game)
            elif key=='references':
                for game in GAMES:
                    stream(OUT/'cross',game)
            elif key=='cold':
                for game in GAMES:cold(root,game)
            else:play(root,key)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append(key)
    if failures:raise SystemExit(str(failures))
