# SPDX-License-Identifier: MIT
"""Stage the cart window on the fitted MMC3 board and run the complete Lite flow."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import ROOT, QUARTUS, replace
from measure_nes_port1165 import Code


def list_routine(compact=False):
    # JSL with DBR=0, D=0, M=X=16, X=2*record, Y=checked byte offset.
    # $20/$24 point to the two WRAM maps; carry set rejects the frame.
    c=Code(0x8000)
    if compact:
        # Establish the destination index before computing the VRAM address.
        # X is restored on both exits. Y remains the aligned source offset.
        c.emit(0xda,0x8a,0x0a,0xaa,0x98)
        c.absolute(0x29,0xfffe);c.emit(0xa8,0x4a,0x18,0x65,0x4c)
    else:
        c.emit(0xda,0x98);c.absolute(0x29,0xfffe);c.emit(0xa8,0x4a,0x18,0x65,0x4c)
        c.emit(0x85,0x84,0x8a,0x0a,0xaa,0xa5,0x84)
    c.absolute(0x9d,0x1800)
    c.emit(0xb7,0x20,0xd7,0x24);c.branch(0xd0,"reject")
    c.absolute(0x9d,0x1802);c.emit(0xfa,0x18,0x6b)
    c.label("reject");c.emit(0xfa,0x38,0x6b)
    return bytes(c.finish())


def stage(src,dst,compact=False):
    shutil.copytree(src,dst)
    modules=["nes_capture_delta1185.sv","nes_cart_delta1186.sv"]
    for name in modules:
        shutil.copyfile(ROOT/"src/nes/rtl"/name,dst/name)
    from stage_nes_journals1186 import register_reads
    register_reads(dst/"nes_capture_delta1185.sv")
    with (dst/"board.qsf").open("a") as f:
        for name in modules:
            print("set_global_assignment -name SYSTEMVERILOG_FILE",name,file=f)
    code=list_routine(compact=compact)
    assert len(code)<=64
    (dst/"list1186.hex").write_text(code.ljust(64,b"\xff").hex("\n")+"\n")
    # Byte counts include the E1 command. Bytes 1..16 are the E1 header.
    spi=dst/"nes_sink_spi165.sv"
    replace(spi,[
        ("module nes_sink_spi165(", """module nes_sink_spi165(output wire put1186,finish1186,abort1186,
 output reg [15:0] owner1186,ordinal1186,output wire [6:0] index1186,
 output wire [7:0] data1186,input wire accepting1186,"""),
        (" wire ours=", """ reg map1186,interrupted1186;
 wire map_end=ss[1] && !prev_ss && command==8'he1 && map1186;
 wire map_ok=can_write && enable && !stop && !fault && !interrupted1186 &&
             !payload_high && payload_size==128 && byte_count==147 &&
             bit_count==0 && received_crc==request_crc && accepting1186;
 assign finish1186=map_end && map_ok;
 assign abort1186=map_end && !map_ok;
 assign put1186=map1186 && byte_step && byte_count>=17 && byte_count<=144;
 assign index1186=byte_count[6:0]-7'd17;
 assign data1186=incoming;
 always @(posedge clk)begin
   if(reset || ss[1])begin map1186<=0;interrupted1186<=0;end
   else begin
     if(stop || !enable || fault)interrupted1186<=1;
     if(byte_step && command==8'he1)case(byte_count)
       1:map1186<=incoming==8'h3a;
       9:owner1186[7:0]<=incoming;10:owner1186[15:8]<=incoming;
       11:ordinal1186[7:0]<=incoming;12:ordinal1186[15:8]<=incoming;
       default:;
     endcase
   end
 end
 wire ours="""),
        ("else if(!can_write||!enable", "else if(map1186)begin if(!map_ok)fault<=1;end\n     else if(!can_write||!enable"),
        ("if(can_write&&byte_count<=256)", "if(can_write&&!map1186&&byte_count<=256)")])
    bridge=dst/"nes_sink_bridge165.sv"
    replace(bridge,[(" nes_sink_spi165 endpoint(", """ wire put1186,finish1186,abort1186,accepting1186;
 wire [15:0] owner1186,ordinal1186;wire [6:0] index1186;wire [7:0] data1186,value1186;
 wire verify_we;wire [11:0] verify_addr;wire [7:0] verify_data;
 nes_cart_delta1186 delta(.verify_write(verify_we),.verify_address(verify_addr),.verify_byte(verify_data),.clk(clk),.reset(session_reset),.stop(stop||fault),
   .put(put1186),.finish(finish1186),.abort_frame(abort1186),.generation(owner1186),
   .ordinal(ordinal1186),.byte_index(index1186),.din(data1186),
   .final_ack(tr_retired && tr_op==3),.ack_generation(tr_gen),
   .read_addr(sampled_bus[18:8]),.dout(value1186),.accepting(accepting1186),.released());
 nes_sink_spi165 endpoint(.put1186(put1186),.finish1186(finish1186),.abort1186(abort1186),
  .owner1186(owner1186),.ordinal1186(ordinal1186),.index1186(index1186),.data1186(data1186),.accepting1186(accepting1186),"""),
    ("nes_sink_bus165 bus(","nes_sink_bus165 bus(.verify_we(verify_we),.verify_addr(verify_addr),.verify_data(verify_data),.value1186(value1186),")])
    bus=dst/"nes_sink_bus165.sv"
    replace(bus,[("module nes_sink_bus165(","module nes_sink_bus165(output wire verify_we,output wire [11:0] verify_addr,output wire [7:0] verify_data,input wire [7:0] value1186,"),
        (" wire verify_cmd=", """ reg [23:0] second_tag;always @(posedge clk)second_tag<=tag;
 assign verify_we=active && write_sync && !write_previous && read_previous && address_previous[23:12]==12'h412;
 assign verify_addr=address_previous[11:0];
 assign verify_data=data_previous;
 wire window1186=address[23:11]==13'h820 && address[10:0]<=11'h406;
 wire list1186=address[23:6]==18'h10600;
 wire cart1186=(window1186 || list1186) && !stop && !fault;
 reg [7:0] list_rom[0:63];reg [7:0] instruction;
 initial $readmemh("list1186.hex",list_rom);
 always @(posedge clk)instruction<=list_rom[address_sync[5:0]];
 wire verify_cmd="""),
        ("control||verify_cmd||verify_window);","control||verify_cmd||verify_window||address[23:12]==12'h412);"),
        ("||packet_select||verify_status);","||packet_select||verify_status||cart1186);"),
        ("(dir&&(verify_status||","(dir&&((cart1186&&tag==address&&(list1186||second_tag==address))||verify_status||"),
        ("assign data_out=verify_status?", "assign data_out=cart1186?(list1186?instruction:value1186):verify_status?")])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--compact-list",action="store_true")
    p.add_argument("src",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cart1186-") as tmp:
        wd=Path(tmp)/"board";stage(a.src,wd,compact=a.compact_list);shutil.copytree(wd,a.out/"inputs")
        with (a.out/"compile.log").open("wb") as log:
            result=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                                  cwd=wd,stdout=log,stderr=subprocess.STDOUT)
        if (wd/"output_files").exists():
            shutil.copytree(wd/"output_files",a.out/"output_files")
        return result.returncode


if __name__=="__main__":
    raise SystemExit(main())
