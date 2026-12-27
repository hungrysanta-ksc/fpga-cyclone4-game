# SPDX-License-Identifier: MIT
"""MN4 ROM loader, address wiring and cold BEGIN checks. Run inside FLOAT."""
import json
import re
from unittest.mock import patch
import loader_cart1102 as spi
from mn4_cart1424 import OUT, ORIG
from test_boards1311 import change


# BEGIN (serial), final ID, PRG KiB, CHR KiB, {NROM,vertical,small PRG,TxSROM}.
# The fast preloaded path uses the adjacent odd value in each pair.
MODES = (
    (2, 0xa7, 32, 8, 8), (6, 0xa7, 16, 8, 10),
    (10, 0xa7, 32, 8, 12), (14, 0xa7, 16, 8, 14),
    (66, 0x98, 256, 256, 0), (82, 0x98, 256, 256, 4),
    (74, 0x97, 128, 256, 2), (90, 0x97, 128, 256, 6),
    (70, 0x9e, 256, 256, 1), (78, 0x9e, 128, 128, 3),
)


def sweep(trial='mn04'):
    """Compare the SPI sources submitted to both Lite builds, not a decoder model."""
    import test_boards1363 as check
    root = OUT/trial
    paths = {'mn4_old': ORIG.parent, 'mn4': root}

    def folder(name, mode='debug'):
        base = paths[name]
        assert (base/'fit/inputs/nes_rom_spi.sv').read_bytes() == (base/'mn4/nes_rom_spi.sv').read_bytes()
        return base/'fit'

    with patch.multiple(check, NAMES=list(paths), folder=folder, OUT=root):
        check.simulate(include_release=False)
    result = json.loads((root/'begin.json').read_bytes())
    old = set(result['mn4_old']['arguments'])
    new = set(result['mn4']['arguments'])
    expected = {arg+fast for arg, *_ in MODES for fast in (0, 1)}
    assert len(old) == 18 and old == expected - {78, 79} and new == expected and len(new) == 20
    print('PASS MN4 old 18, new 20, only new BEGIN bytes 0x4e and 0x4f')


def _loader():
    # Keep the existing bit timings, packet CRC, lane transformation and status
    # checks. Drive the complete loader, including the real epoch synchronizer.
    base = (spi.TESTS/'namco1099_loader.sv').read_text()
    tb = base[:base.index(' localparam logic')] + """
 bit clk,nes,reset=1,ss=1,sck,mosi,bad_crc,bad_inverse,inject;
 always #3 clk=!clk;
 always #23 nes=!nes;
 wire miso,ready,loaded,running,failed,spi_failed,oe;
 wire nrom,vertical,m4_small,mt_small,mem_ready,immutable,writing;
 wire [31:0] epoch;
 wire [19:0] count;
 wire [3:0] error;
 tri [15:0] psram_data;
 assign psram_data = !oe ? 16'ha65b : 16'hzzzz;
 nes_spi_boot top(.clk(nes),.mem_clk(clk),.reset(reset),.source_local_reset207(reset || !running),
   .read_reset(reset || !running),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.spi_miso(miso),
   .nrom(nrom),.vertical(vertical),.m4_small(m4_small),.mt_small(mt_small),
   .load_ready(ready),.loaded(loaded),.run_enable(running),.loaded_bytes(count),
   .boot_fault(failed),.spi_fault(spi_failed),.boot_error(error),
   .source_ready204(mem_ready),.source_rom204(immutable),.source_write204(writing),.source_epoch204(epoch),
   .rom_request(1'b0),.rom_address(22'b0),.psram_oe(oe),.psram_data(psram_data));
 wire check_fault=top.check_fault;
 wire [3:0] cfg={nrom,vertical,m4_small,mt_small};
 int prg,n,seen,admitted=0;
 byte PROFILE;
 always @(posedge clk)if(top.check_request)admitted++;
"""
    bus = base[base.index(' byte rx'):base.index(' int prg,n,seen;')]
    bus = change(bus, 'b[5]=~arg;', 'b[5]=(~arg)^bad_inverse;')
    bus = change(bus, 'b[6]=crc;', 'b[6]=crc^bad_crc;')
    bus = change(bus, "packet('h67,address,0);", """byte expected;
  expected=(address<prg ? address[0] : address[3]) ? 8'h5b : 8'ha6;
  packet('h67,address,0);""")
    bus = change(bus, "rx[3]!==8'ha6", "rx[3]!==expected")
    bus = change(bus, "packet('h68,address,8'ha6);", "packet('h68,address,expected);")
    edge = base[base.index(' function automatic int pins'):base.index(' initial begin')]
    edge = change(edge, 'boot.loader.low_full=(&addr[7:0]);', '')
    edge = edge.replace('boot.', 'top.boot.').replace('endpoint.', 'top.control.')
    edge = change(edge, 'if(check_response &&', 'if(top.check_response &&')
    edge = change(edge, 'pins(check_address)', 'pins(top.check_address)')
    edge = change(edge, ',check_address,', ',top.check_address,')
    tb += bus + edge + """
 task automatic mode_check(input int arg,id,p,c,expected_cfg);
   PROFILE=id;prg=p*1024;n=(p+c)*1024;
   restart();packet('h65,0,0);
   if(rx[1]!==8'he0 || loaded || ready || running)$fatal(1,"initial family");
   bad_crc=1;packet('h60,0,arg);bad_crc=0;
   if(!spi_failed || top.control.mt_bound || loaded || ready)$fatal(1,"CRC");
   restart();bad_inverse=1;packet('h60,0,arg);bad_inverse=0;
   if(!spi_failed || top.control.mt_bound || loaded || ready)$fatal(1,"inverse");
   restart();packet('h60,0,arg);
   if(cfg!==expected_cfg[3:0] || !ready || count!==0)$fatal(1,"mode %h %h",arg,cfg);
   status(1,0);
   packet('h60,0,(arg==78 ? 2 : 78));
   if(!spi_failed || cfg!==expected_cfg[3:0] || running)$fatal(1,"rebind");
   restart();packet('h60,0,arg);packet('h62,0,0);
   if(!(spi_failed || failed) || loaded)$fatal(1,"early END");
   restart();packet('h60,0,arg+1);packet('h62,n-1,0);
   if(!(spi_failed || failed) || loaded || running)$fatal(1,"short fast END");

   // Advance only the byte cursor between checks. Each sampled boundary
   // still performs the real SPI DATA packet, PSRAM write and count carry.
   restart();packet('h60,0,arg);
   edge_write(0);edge_write(prg-1);edge_write(prg);edge_write(prg+8);
   if(c==256)begin edge_write(prg+'h1ffff);edge_write(prg+'h20000);end
   edge_write(n-1);
   if(ready || !top.boot.loader.count_complete)$fatal(1,"length");
   packet('h62,n,0);status(2,n);
   packet('h66,0,0);readback(0);readback(1);
   for(int a=prg-1;a<=prg+15;a++)begin
     @(negedge clk);top.control.check_next=a;readback(a);
   end
   if(c==256)begin
     @(negedge clk);top.control.check_next=prg+'h1ffff;
     readback(prg+'h1ffff);readback(prg+'h20000);
   end
   @(negedge clk);top.control.check_next=n-1;readback(n-1);
   if(top.control.check_next!==n)$fatal(1,"check length");
   packet('h69,n,0);status('h82,n);
   packet('h63,n,0);status('h86,n);
   if(!mem_ready || !immutable || writing || epoch!==1)$fatal(1,"serial epoch");
   packet('h64,n,0);status(2,n);
   packet('h63,n,0);if(!spi_failed || running || mem_ready)$fatal(1,"unauthorized restart");

   restart();packet('h60,0,arg+1);packet('h62,n,0);status('h82,n);
   if(cfg!==expected_cfg[3:0] || mem_ready)$fatal(1,"fast mode");
   repeat(2)begin
     packet('h63,n,0);status('h86,n);
     if(!mem_ready || !immutable || writing || epoch!==1)$fatal(1,"fast epoch");
     packet('h64,n,1);status('h82,n);
     if(mem_ready || cfg!==expected_cfg[3:0])$fatal(1,"retained STOP");
   end
   packet('h66,0,0);seen=admitted;
   @(negedge clk);top.control.check_next=n;packet('h67,n,0);
   if(!spi_failed || admitted!=seen)$fatal(1,"past end");
   restart();packet('h60,0,arg+1);packet('h62,n,0);packet('h66,0,0);
   inject=1;force top.check_response_address=20'h00008;
   packet('h67,0,0);packet('h6a,0,0);
   if(!spi_failed || running)$fatal(1,"wrong bank");
   release top.check_response_address;inject=0;
   $display("PASS MN4 BEGIN %0d/%0d id=%h PRG=%0d CHR=%0d",arg,arg+1,PROFILE,p,c);
 endtask
 initial begin
   for(int k=86;k<=95;k++)if(k<88 || k>=94)begin
     restart();packet('h60,0,k);
     if(!spi_failed || top.control.mt_bound || ready || loaded)$fatal(1,"vertical TxSROM %d",k);
   end
"""
    tb += ''.join('   mode_check(' + ','.join(map(str, row)) + ');\n' for row in MODES)
    return tb + """   $display("PASS MN4 10 profiles serial and fast");$finish;
 end
endmodule
"""


def _registers(board):
    # Use the actual mask/flags connections from the fitted wrapper. The
    # independent size table supplies the expected PRG and CHR address limits.
    probe = (board/'nes_probe.sv').read_text()
    ports = []
    for name in ('mapper_flags', 'prg_mask', 'chr_mask'):
        line, = [s.strip() for s in probe.splitlines() if s.strip().startswith('.'+name+'(')]
        ports.append(line.replace('mapper_flags', 'flags'))
    base = (spi.TESTS/'cart1105_tb.sv').read_text()
    tb = base[:base.index(' initial begin')]
    tb = change(tb, ' cart_top dut(', ''' bit nrom,vertical,m4_small,mt_small;
 cart_top dut(''' + ''.join(ports))
    tb += """
 task automatic check_mode(input int p,c,cfg);
   {nrom,vertical,m4_small,mt_small}=cfg[3:0];
   reset=1;wr=0;tick();tick();reset=0;tick();
   addr='hffff;#2;if(prg!==p*1024-1)$fatal(1,"PRG mask %h",cfg);
   if(nrom)begin
     for(int j=0;j<16384;j++)begin
       ppu=j;addr='h8000+2*j;#1;
       if(prg!==((2*j)&(p*1024-1)) || hint!==('h200000+(j&8191)) ||
          a10!==(vertical ? ppu[10] : ppu[11]))$fatal(1,"NROM %h",j);
       if(chr!==(ppu[13] ? 'h3a0000+(a10*1024)+(j&1023) : hint))$fatal(1,"NROM CHR");
     end
   end else begin
"""
    tb += base[base.index('  for(int mode=0;'):base.index("   ppu='h2800;")].replace('(1<<@C@)', '(c*1024)')
    tb += """
     for(int m=0;m<2;m++)for(int layout=0;layout<16;layout++)begin
       for(int r=0;r<(m?4:2);r++)begin
         write_reg('h8000,128*m+(m?2:0)+r);
         write_reg('h8001,(layout[r]<<7)+2*r);
       end
       for(int mirror=0;mirror<2;mirror++)begin
         write_reg('ha000,mirror);
         for(int k=0;k<4;k++)begin
           ppu='h2000+1024*k+123;#2;
           if(a10!==(mt_small ? layout[m?k:k/2] : (mirror ? k[1] : k[0])) ||
              chr!=='h3a007b+1024*a10)$fatal(1,"CIRAM %h %d %d %d",cfg,m,layout,k);
         end
       end
     end
"""
    tb += base[base.index("   write_reg('ha001,'h80);"):base.index('   $display("PASS')]
    tb += """   end
 endtask
 initial begin
"""
    tb += ''.join(f'   check_mode({p},{c},{cfg});\n' for _, _, p, c, cfg in MODES)
    tb += """   $display("PASS MN4 4 fixed profiles, 6 banked x 512 CHR and 256 CIRAM checks");$finish;
 end
endmodule
"""
    return ((board/'rtl/regs_savestates.sv').read_text() + '\nimport regs_savestates::*;\n' +
            (board/'cart_nrom.sv').read_text() + '\n' + tb)


def boot(trial='mn04'):
    root = OUT/trial
    board = root/'mn4'
    files = ('nes_rom_loader nes_rom_physical nes_rom_boot nes_rom_spi '
             'nes_domain_reset124 nes_source_epoch207 nes_spi_boot')
    log = spi.run('mnboot', board, 'namco1099_loader', _loader(), files, OUT=root)
    assert [int(x) for x in re.findall(r'# PASS MN4 BEGIN (\d+)/', log)] == [m[0] for m in MODES]
    spi.run('mnregs', board, 'cart1105_tb', _registers(board), '', OUT=root)
