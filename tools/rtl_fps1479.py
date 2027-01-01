# SPDX-License-Identifier: MIT
"""Use the same real PPU pins for both versions of the planner."""
from board_fps1475 import OUT as BASE
from nes_library1458 import save, header
OUT=BASE.parent/'nes-window1479'
from test_cart1102 import run
from test_boards1311 import change
from plan_cart1106 import fields
from loader_cart1102 import run as simulate,TESTS
from shutil import copytree
import json,sys,re

from board_fps1475 import inherited
from nes_library1458 import rom
cases={'mn4':(0xdbb3bc30,2,(0x98,18,18,0)),'m36':(0xa86bdda9,3,(0x7c,19,18,1))}
MODULES='nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201'

def capture(key,idx,num,buttons):
    CRC,gen,cart=cases[key]
    path=save(CRC,idx,gen)
    assert header(path)==(CRC,rom(CRC).stat().st_size-16,idx,gen)
    state=path.read_bytes()[36:]
    def adapt(tb):
        cfg=".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0)," if key=='m36' else ".nrom(1'b0),.m4_small(1'b0),"
        tb=change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
        tb=change(tb,'nes_probe core(','nes_probe core('+cfg+(".vertical(1'b0),.mt_small(1'b0)," if key=='mn4' else ''))
        tb=change(tb,'if(resume_fetch[0][23:8]!==checkpoint[1][15:0])$fatal(1,"NMI entry");','')
        tb=change(tb,'integer pins_fd,', 'integer screens=0; integer pins_fd,')
        tb=change(tb,'recording=0;complete=1;$fclose(pins_fd);',
                    f'recording=0;screens++;delayed_ce=0;if(screens=={num})begin complete=1;$fclose(pins_fd);end')
        tb=change(tb,'delayed_ce=core.tap_ce;', 'delayed_ce=recording && core.tap_ce;')
        tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
        return change(tb,'5200000','65000000')
    out=OUT/('pins-'+key)
    copytree(inherited(key),out/key,dirs_exist_ok=True)
    run('slot',OUT=out,GAMES={'slot':(key,CRC)},CARTS={key:cart},
        seed=lambda _:state,rom=lambda _:rom(CRC),buttons=buttons,record_trace=True,pins_only=True,adapt=adapt)
    with (out/'slot-pins.txt').open('rb') as inp:
        for i in range(num):
            with (out/f'idle{i}-pins.txt').open('wb') as dst:
                for line in inp:
                    dst.write(line)
                    if int(line.split()[2],16)==234:break
        assert not inp.read()



def replay(key,num,variant):
    RTL=inherited(key) if variant=='old' else OUT/variant/key
    out=OUT/(variant+'-'+key)
    out.mkdir(exist_ok=True)
    rows=[]
    tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    if key=='mn4':tb=change(tb,' dut('," dut(.m4_small(1'b0),.vertical(1'b0),")
    if variant!='old':
        # Preserve x/z bits. Loading one word per event keeps the ten-frame
        # check practical compared with repeated decimal string scans.
        a=tb.index('  f=$fopen')
        b=tb.index('   if(gap<2',a)
        tb=tb[:a]+'''  $readmemb("pins.txt",stim);
  for(integer j=0;j<77151;j++)begin
   {gap,v,y,x,rgb}=stim[j];
'''+tb[b:]
        tb=change(tb,' logic [351:0] v;', ' logic [407:0] stim[0:77150]; logic [351:0] v;')
    for i in range(num):
        name='idle'+str(i)
        pins=OUT/('pins-'+key)/f'idle{i}-pins.txt'
        if variant!='old':
            converted=out/'packed.txt'
            with pins.open('rb') as stream,converted.open('wb') as packed:
                for j,line in enumerate(stream):
                    gap,vector,y,x,rgb=line.split()
                    assert len(vector)==352
                    packed.write(b'%s%s%s%s%s\n'%(format(int(gap),'032b').encode(),vector,
                        format(int(y,16),'09b').encode(),format(int(x,16),'09b').encode(),format(int(rgb,16),'06b').encode()))
                assert j==77150
            pins=converted
        log=simulate('replay-1338-'+name,RTL,'replay1106',tb,MODULES,OUT=out,pins=pins)
        capture=next(l for l in log.splitlines() if 'CAPTURE pins=' in l)
        print(key,name,capture,flush=True)
        info=dict(re.findall(r'(\w+)=(\w+)',capture))
        assert info['owned']=='1'
        if info['valid']=='1':
            p=fields(name,OUT=out,edition=1338)
            assert len(p[1])==len(p[4])==224 and len(p[2])==int(info['objects'])
        rows.append(info)
    (out/'compare.json').write_text(json.dumps(rows,indent=2))



def status():
    # Compare the two SPI streams on every half-cycle across all commands.
    modules='nes_run_observer134 nes_screen_status151 nes_rom_spi nes_display1010 nes_menu_reply'
    source=OUT/'offset/mn4'
    tb=''
    for part in modules.split()[:2]:
        tb+=(OUT/'shared/mn4'/(part+'.sv')).read_text().replace('module '+part+'(', 'module old_'+part+'(')+'\n'
    tb+=(OUT/'shared/mn4/nes_rom_spi.sv').read_text().replace('module nes_rom_spi_check(', 'module old_nes_rom_spi_check(')+'\n'
    tb+='''module compare1479;
 logic [19:0] length_reg;
 logic [23:0] addr;
 logic [63:0] pkt;
 wire [63:0] w0,w1;

 logic clk=0,sck=0,ss=1,mosi=0,rst=1;
 wire [3:0] a,b;
 integer edges=0;
 task automatic step(input integer n);
   repeat(n)begin
    #5;clk=1;#5;clk=0;
    if(!rst && (w0!==w1 || { |orig.offset[23:20],orig.offset[19:0]}!==revised.offset ||
       orig.raw_causes!==revised.raw_causes || orig.offset_matches_next!==revised.offset_matches_next))
     $fatal(1,"offset comparison %h %h at %d",orig.offset,revised.offset,edges);
    if(!rst && (a!==b || $isunknown(a[3:2]) || (a[3] && $isunknown(a[1])) || (a[2] && $isunknown(a[0]))))
      $fatal(1,"SPI mismatch %b %b",a,b);
    edges++;
   end
 endtask
 initial begin
  step(10);rst=0;step(80);
  for(int cmd=0;cmd<256;cmd++)begin
    addr=$urandom;
    if(cmd>=96 && cmd<112)addr=0;
    length_reg=addr[19:0];
    pkt={cmd[7:0],addr,8'h40,8'hbf,8'h00,8'ha5};
    for(int j=63;j>=16;j--)pkt[15:8]={pkt[14:8],1'b0}^((pkt[15]^pkt[j])?8'h07:8'h00);
    rst=1;step(5);rst=0;step(10);ss=0;step(10);
    for(int i=0;i<((cmd>=96 && cmd<112)?64:80);i++)begin
      mosi=i<64 ? pkt[63-i] : 1'b0;step(5);sck=1;step(7);sck=0;step(5);
    end
    ss=1;step(9);
  end
  $display("PASS streams=%0d",edges);
  $finish;
 end
'''
    for prefix,out in [('old_','a'),('','b')]:
        for i,part in enumerate(modules.split()[:2]):
            head=(source/(part+'.sv')).read_text().split('module '+part+'(')[1].split(');')[0]
            args=[]
            for item in head.split(','):
                if 'input ' in item or 'output ' in item:incoming='input ' in item
                name=item.split()[-1]
                values={'clk':'clk','reset':'rst','SPI_SCK':'sck','SPI_SS':'ss','SPI_MOSI':'mosi',
                        'active':"1'b1",'fault_trigger':"1'b1",'fault_context':"64'h5be1bfede3960123",
                        'ppu_fault_state154':"64'had3320447be092ff",'rom_error':"4'h7",'cpu_sample':"1'b1",
                        'rom_fault':"1'b1",'read_n':"1'b1",'write_n':"1'b1",'pawr_n':"1'b1",
                        'selected':f'{out}[{i+2}]','miso':f'{out}[{i}]'}
                if incoming or name in values:
                    val=values.get(name,"'0")
                    args.append(f'.{name}({val})')
            tb+=prefix+part+' '+out+str(i)+'('+','.join(args)+');\n'
    for prefix,inst,bus in [('old_','orig','w0'),('','revised','w1')]:
        tb+=f'''{prefix}nes_rom_spi_check {inst}(
        .mem_clk(clk),.reset(rst),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
        .load_ready(1'b1),.loaded(1'b0),.run_enable(1'b0),.boot_fault(1'b0),
        .boot_error(4'b0),.loaded_bytes(length_reg),.check_ready(1'b1),
        .check_response(1'b0),.check_fault(1'b0),.check_response_address(20'd0),.check_data(8'd0));
        assign {bus}={{{inst}.spi_miso,{inst}.spi_selected,{inst}.load_begin,{inst}.load_chr32,
           {inst}.load_valid,{inst}.load_end,{inst}.start,{inst}.stop,{inst}.load_data,
           {inst}.fault,{inst}.error_code,{inst}.check_enable,{inst}.check_request,{inst}.check_address,
           {inst}.nrom,{inst}.vertical,{inst}.mt_small,{inst}.m4_small,{inst}.pending_causes}};
        '''
    tb+='endmodule'
    simulate('compare',source,'compare1479',tb,modules,OUT=OUT)
    tb='''module ready1479;
 bit clk,rst;
 wire checked;
 nes_rom_loader dut(.mem_clk(clk),.reset(rst),.mt_small(1'b0),.nrom(1'b0),.m4_small(1'b0),
   .load_begin(1'b0),.load_chr32(1'b0),.load_valid(1'b0),.load_end(1'b0),.start(1'b0),
   .stop(1'b0),.load_data(8'b0),.commands_blocked(1'b0),.check_loaded(checked));
 task automatic verify;
  #1;
  if(checked!==(!dut.active_reset && !dut.fault && dut.phase[4]))$fatal(1,"READY mismatch");
  if(rst && (checked!==0 || dut.phase!==1))$fatal(1,"asynchronous reset");
 endtask
 task automatic clock_one;
  #3;clk=1;verify();#4;clk=0;verify();
 endtask
 initial begin
  rst=1;verify();clock_one();rst=0;repeat(4)clock_one();
  for(int j=0;j<32;j++)begin
    dut.phase=1<<(j%16);dut.fault=j>=16;verify();
    rst=1;verify();clock_one();rst=0;repeat(4)clock_one();
  end
  $display("PASS READY states=32");$finish;
 end
endmodule'''
    simulate('ready',OUT/'ready/mn4','ready1479',tb,'nes_rom_loader',OUT=OUT)


if __name__=='__main__':
    for key in cases:
        if 'capture' in sys.argv and not (OUT/('pins-'+key)/'idle9-pins.txt').exists():capture(key,1,10,130)
        for v in sys.argv[1:]:
            if v!='capture':replay(key,10,v)
    if 'shared' in sys.argv:status()
