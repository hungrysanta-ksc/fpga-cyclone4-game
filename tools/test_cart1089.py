"""Cold boot both real SH2 images, check PSRAM pins and resume a captured state."""
import subprocess
import tempfile
from pathlib import Path
from zlib import crc32
from prepare_cart1089 import OUT
from test_fire1081 import TESTS, BIN, boot

BOARD=OUT/"board"
CASES={0x7aabbb0c:"fire010",0x680b27f3:"fire14"}


def images():
    result={}
    for file in (Path.home()/"Downloads/test").glob("Fire Emblem*.nes"):
        raw=file.read_bytes()
        if crc32(raw) in CASES:
            assert len(raw)==0xc0010 and len(set(raw[16+0xba000:]))==1
            result[CASES[crc32(raw)]]=raw
    assert len(result)==2
    return result


def pins(tb):
    tb=tb.replace("pattern[0:131071]","pattern[0:262143]").replace("6'h20) writable","6'h3b) writable")
    tb=tb.replace("always #5 clk","always #22.727 clk")
    tb=tb.replace(".cart_ppu_ready(1'b1),.cart_cpu_ready(1'b1)",".cart_ppu_ready(ppu_valid || ram_hit),.cart_cpu_ready(cpu_valid)")
    tb=tb.replace(".request_pause(pause_req)",".request_pause(pause_req && rom_idle)")
    tb=tb.replace(".external_cpu_data(prg[ca[18:0]])",".external_cpu_data(cpu_rom_data)").replace(".external_ppu_data(pattern[pa[16:0]])",".external_ppu_data(ppu_rom_data)")
    pin=(TESTS/"mixed_boot1068.svh").read_text().split("integer cpu_samples=")[0]
    pin=pin.replace("wire ram_hit=", "wire rom_idle; localparam RAM_BASE=22'h23b000, RAM_SIZE=4096;\nwire ram_hit=")
    pin=pin.replace("|| ppu_valid ||","|| (ppu_valid || ram_hit) ||").replace(".reset(reset),.native_core_safe",".reset(core_reset),.native_core_safe")
    pin=pin.replace(".fill_request(!core_reset && !fill_pending)",".fill_idle(rom_idle),.fill_request(1'b0)")
    pin=pin.replace(".reset(reset),.slot(",".reset(core_reset),.slot(").replace(".rom_ready(core_ready)",".rom_ready(core_ready && !sleeping)")
    pin+="""
integer sampled_prg=0,sampled_chr=0,upper=0;
always @(posedge clk) if(!core_reset) begin
 if(service_fault || arb_fault)$fatal(1,"deadline %h %h %h",code,ca,pa);
 if(core.rom_cpu_sample && ca<524288) begin
  if(!cpu_valid || cpu_rom_data!==prg[ca[18:0]])$fatal(1,"PRG %h",ca);
  sampled_prg++;
 end
 if(ce && pr && pa[21:18]==8 && !ram_hit) begin
  if(!ppu_valid || ppu_rom_data!==pattern[pa[17:0]])$fatal(1,"CHR %h",pa);
  sampled_chr++;
  if(pa[17])upper++;
 end
end
"""
    return tb.replace(" nes_probe core(",pin+"\n nes_probe core(").replace('$display("PASS Fire','''$display("ROM prg=%0d chr=%0d upper=%0d",sampled_prg,sampled_chr,upper);
 $display("PASS Fire''')


def spi(tb):
    prefix=tb[:tb.index(" always @(posedge clk) begin\n   ack<=0;")]
    prefix=prefix.replace("reg reset=1, pause_req=0, save_req=0, load_req=0;", "reg reset=1; wire pause_req,save_req,load_req,boot_hold;")
    prefix=prefix.replace("reg [63:0] get;", "wire [63:0] get;").replace("reg ack=0;", "wire ack;")
    prefix=prefix.replace("mem(.clk(clk),.reset(reset),.paused(paused)", "mem(.clk(clk),.reset(reset),.paused(paused||boot_hold)")
    prefix=prefix.replace(".reset_nes(core_reset)", ".reset_nes(core_reset||boot_hold)").replace(".cold_reset(core_reset)", ".cold_reset(core_reset||boot_hold)")
    port=(TESTS/"sxrom_slot1066.svh").read_text().split("@PACKET@")[0]
    port=port.replace("wire selected,miso,boot_hold;","wire selected,miso;").replace(".drained(1'b1)",".drained(rom_idle)")
    packet=(TESTS/"ff3_spi_tb.sv").read_text()
    packet=packet[packet.index(" reg [7:0] tx[13]"):packet.index(" endtask",packet.index(" task automatic packet"))+8]
    packet=packet.replace("ss=0;#100;","ss=0;#300;").replace(";#60;sck=1;#45;",";#190;sck=1;#150;").replace("#15;sck=0;","#40;sck=0;").replace("#65;ss=1;#100;","#200;ss=1;#450;")
    return pins(prefix)+port+packet+"\n"+(TESTS/"sh2_restart1089.svh").read_text()+"\nendmodule"


def mapper():
    pins_tb=(TESTS/"fire165_pins1081.sv").read_text().replace("220abc","23babc")
    pins_tb=pins_tb.replace("bank(4,31)","bank(4,168)").replace("phys(ppu,31)","phys(ppu,168)")
    pins_tb=pins_tb.replace("'h220000 : 'h200000+(((v>>2)&31)<<12)",
        "'h23b000 : (v>=232 ? 'h23a000 : 'h200000+((v>>2)<<12))")
    pending=(TESTS/"fire165_pending1081.sv").read_text().replace("220fe8","23bfe8")
    # Use page 42 as the second page to exercise both A17 and the delayed old reply.
    pending=pending.replace("'h8001,8)","'h8001,168)").replace("202fe8","22afe8")
    tape=(TESTS/"fire1081_chapter.sv").read_text().replace("argument>=22'h220000","argument>=22'h23b000")
    tape=tape[:tape.index('   if($test$plusargs("battle"))begin')]+"""
   if(field_count!=3 || history==0 || registers<100 || reads[0]+reads[1]<60000)
     $fatal(1,"incomplete SH2 trace %d %d %d %d",field_count,history,registers,reads[0]+reads[1]);
   $display("PASS SH2 %0d accesses, RAM=%0d writes=%0d",reads[0]+reads[1],ram[0]+ram[1],registers);
   $finish;
 end
endmodule
"""
    with tempfile.TemporaryDirectory(prefix="sh2-trace-") as folder:
        work=Path(folder)
        (work/"mapped.sv").write_text(pins_tb+"\n"+pending+"\n"+tape)
        (work/"imports.sv").write_text("import regs_savestates::*;\n")
        def run(label,tool,*args):
            target=OUT/(label+".log")
            with target.open("wb") as log:
                subprocess.run([BIN/(tool+".exe"),*args],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
            text=target.read_text(errors="replace")
            assert "** Error" not in text and "** Fatal" not in text and (tool!="vsim" or "# PASS " in text)
        run("pins-lib","vlib","work")
        run("pins-compile","vlog","-mfcu","-sv",BOARD/"rtl/regs_savestates.sv","imports.sv",
            BOARD/"cart_nrom.sv",BOARD/"nes_rom_service.sv","mapped.sv")
        cases=[name+s for name in CASES.values() for s in ("","-play")]
        for case in ("pins","pending",*cases):
            top="fire165_"+case+"1081"
            if case in cases:
                top="fire1081_chapter"
                (work/"trace.chr").write_bytes((OUT/f"{case}.chr").read_bytes())
            run("map-"+case,"vsim","-c",top,"+trace=trace.chr","-do","onerror {quit -code 1}; run -all; quit -f")


def guards():
    pair=(TESTS/"fire1082_planes.sv").read_text().replace("4096==32","4096==59")
    pair=pair.replace("'h3000|(lo<<6)","'h3c00|((lo&15)<<6)")
    pair=pair.replace("for (int a=0;a<=32;a++) for (int b=0;b<=32;b++)","for(int k=0;k<60;k++)submit(k,k,0);\n  for (int a=16;a<=31;a++) for (int b=0;b<60;b++)")
    pair=pair.replace("submit(32,0,1)","submit(59,59,1)").replace("submit(0,32,1)","submit(26,55,1)").replace("1089 plane","1020 plane")
    stop=(TESTS/"ff3_slot_stop1046_tb.sv").read_text().replace("20'ha0000","20'hc0000").replace("655360-byte","786432-byte")
    with tempfile.TemporaryDirectory(prefix="sh2-guards-") as folder:
        work=Path(folder)
        (work/"test.sv").write_text(pair+"\n"+stop)
        def run(label,tool,*args):
            log=OUT/(label+".log")
            with log.open("wb") as stream:
                subprocess.run([BIN/(tool+".exe"),*args],cwd=work,stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=300)
            text=log.read_text(errors="replace")
            assert "** Error" not in text and "** Fatal" not in text and (tool!="vsim" or "# PASS " in text)
        run("guards-lib","vlib","work")
        run("guards-compile","vlog","-sv",*[BOARD/n for n in ("nes_tile205.sv","nes_native_arbiter165.sv","nes_source_tile192.sv","nes_rom_spi.sv")],"test.sv")
        for name,top in [("planes","fire1082_planes"),("normal","ff3_slot_stop1046_tb"),("fire_full_length","ff3_slot_stop1046_tb")]:
            run(name,"vsim","-c",top,"+"+name,"-do","onerror {quit -code 1}; run -all; quit -f")


if __name__=="__main__":
    import sys
    for name in sys.argv[1:] or ["guards","mapper","spi","fire010","fire14"]:
        if name=="mapper":
            mapper()
        elif name=="guards":
            guards()
        else:
            folder=OUT/name
            folder.mkdir(exist_ok=True)
            extra=["nes_rom_service.sv","nes_native_arbiter165.sv","nes_rom_physical.sv"]
            if name=="spi":
                boot(BOARD,images()["fire010"],folder,spi,extra+["nes_checkpoint_spi.sv"])
            else:
                boot(BOARD,images()[name],folder,pins,extra)
