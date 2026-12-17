# SPDX-License-Identifier: MIT
"""Compile the dedicated direct-map image. Preserve the previous SPI image."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from build_nes_window1207 import ROOT, QUARTUS, stage, compact, share_objects, pack_slots, replace

PORTS="""output wire hreq,hwe,output wire [12:0] haddr,output wire [7:0] hdata,
 input wire hdone,input wire [7:0] hrdata,"""
WIRES="""wire hreq,hwe,hdone;wire [12:0] haddr;wire [7:0] hdata,hrdata;"""
BIND=".hreq(hreq),.hwe(hwe),.haddr(haddr),.hdata(hdata),.hdone(hdone),.hrdata(hrdata),"


def queue(b):
    # Move the same 96-bit mailbox behind the FIFO. No raw asynchronous
    # request, write data or SRAM grant crosses the clock boundary.
    q=b/"nes_native_queue1191.sv"
    text=q.read_text()
    old=text[text.index(" wire in_valid"):text.index(" function automatic")]
    text=text.replace("output reg dst_valid,input wire dst_ready,output wire [95:0] dst_data",
                      "output wire host_valid,input wire host_ready,output wire [95:0] host_data")
    text=text.replace(old,""" reg in_valid;
 wire in_ready;
 reg [95:0] incoming;
 assign src_ready=!reset && !in_valid;
 always @(posedge src_clk)begin
   if(reset || in_ready)in_valid<=0;
   else if(src_ready && src_valid)begin incoming<=src_data;in_valid<=1;end
 end
 reg dst_valid;
 wire dst_ready;
 wire [95:0] dst_data;
 nes_native_mailbox165 #(.WIDTH(96)) cdc(.src_clk(src_clk),.dst_clk(dst_clk),.reset(reset),
   .src_valid(dst_valid),.src_ready(dst_ready),.src_data(dst_data),
   .dst_valid(host_valid),.dst_ready(host_ready),.dst_data(host_data));
""").replace("posedge dst_clk or posedge host_reset","posedge src_clk").replace("if(host_reset)","if(reset)")
    assert "host_reset" not in text and "reg dst_valid;" in text
    q.write_text(text)
    replace(b/"nes_live_joint.sv",[
        (".src_clk(clk),.dst_clk(host_clk),.reset(reset),.src_valid(native_tx_valid)",
         ".src_clk(clk),.dst_clk(host_clk),.reset(reset||cart_stop),.src_valid(native_tx_valid)"),
        (".dst_valid(native_host_valid),.dst_ready(native_host_ready),.dst_data(native_host_data)",
         ".host_valid(native_host_valid),.host_ready(native_host_ready),.host_data(native_host_data)"),
        ("wire scratch_fault1191;","""wire scratch_fault1191;
 (* async_reg="true" *) reg [1:0] storage_fault;
 always @(posedge host_clk or posedge native_spi_reset)
   if(native_spi_reset)storage_fault<=0;else storage_fault<={storage_fault[0],scratch_fault1191};"""),
        (".storage_fault(scratch_fault1191)",".storage_fault(storage_fault[1])"),
        ("wire native_spi_reset;",""),("wire scratch_fault1191;","wire native_spi_reset,scratch_fault1191;")
    ])


def external(b):
    for fn in (stage,compact,share_objects,pack_slots):
        fn(b)
    with (b/"board.qsf").open("a") as qsf:
        for m in ("nes_sram1211","nes_history1211"):
            shutil.copy(ROOT/f"src/nes/rtl/{m}.sv",b)
            print(f"set_global_assignment -name SYSTEMVERILOG_FILE {m}.sv",file=qsf)
    for name in ("nes_live_joint","nes_native_capture201","nes_native_frame201",
                 "nes_port1207","nes_window1207"):
        path=b/(name+".sv")
        s=path.read_text()
        start=s.index("input wire",s.index("module "+name))
        path.write_text(s[:start]+PORTS+s[start:])
    replace(b/"nes_live_joint.sv",[("nes_native_capture201 native_frame(","nes_native_capture201 native_frame("+BIND)])
    replace(b/"nes_native_frame201.sv",[(" cart(.shared_req"," cart("+BIND+".shared_req")])
    replace(b/"nes_window1207.sv",[
        ("wire grant=pos","wire grant;wire row_ready=pos"),
        ("nes_rows1208 rows(","nes_history1211 rows("),
        ("end else begin: full","end else begin: full\n  assign grant=row_ready;")])
    # The display ACK can arrive before queue END is accepted. Preserve
    # the completed reader's release until the exporter has also finished.
    replace(b/"nes_port1207.sv",[(" assign source_free=staged_source && sampled;",""" reg reader_complete;
 always @(posedge clk)begin
   if(reset || stop || take || fault)reader_complete<=0;
   else if(staged_source && sampled)reader_complete<=1;
 end
 assign source_free=reader_complete || (staged_source && sampled);""")])
    queue(b)
    top=b/"fxpak_nes_screen137_top.sv"
    replace(top,[("nes_live_joint core(",WIRES+"""
 nes_sram1211 shared_ram(.clk(SNES_SYSCLK),.reset(cart_stop),.ram_addr(RAM_ADDR),
    .ram_data(RAM_DATA),.soen(RAM_OE),.swen(RAM_WE),.*);
 nes_live_joint core("""+BIND),
        (".ram_addr(RAM_ADDR),.ram_data(RAM_DATA),.soen(RAM_OE),.swen(RAM_WE)",
         ".ram_addr(),.ram_data(),.soen(),.swen()"),
        ("nes_sink_bridge165 sink(.qmem_req(qmem_req),.qmem_we(qmem_we),.qmem_addr(qmem_addr),.qmem_wdata(qmem_wdata),.qmem_rdata(qmem_rdata),.qmem_done(qmem_done),",
         "nes_sink_bridge165 sink(.qmem_req(1'b0),.qmem_we(1'b0),.qmem_addr(13'd0),.qmem_wdata(8'd0),.qmem_rdata(),.qmem_done(),")])
    # Disable the retired reverse-DMA aperture explicitly. Old clients get
    # failure, never an unchecked success. The active direct map still uses
    # the independent forward/reverse reader, consume and final ACK fences.
    bus=b/"nes_sink_bus165.sv"
    text=bus.read_text()
    old=text[text.index(" nes_map_bus1184 verify_bus"):text.index(" wire write_active=")]
    replace(bus,[(old," assign checked_status=8'd2;\n")])
    replace(b/"nes_sink_bridge165.sv",[("inout wire [7:0] ram_data","output wire [7:0] ram_data"),(" nes_queue_ram1208 queue_ram(.reset(session_reset||stop||fault),.*);",
        " assign qmem_done=0;assign qmem_rdata=0;assign ram_addr=0;assign ram_data=0;assign soen=1;assign swen=1;")])


def build(out,generate=external):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="external1211-") as tmp:
        b=Path(tmp)/"board"
        generate(b)
        shutil.copytree(b,out/"inputs")
        with (out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                              cwd=b,stdout=log,stderr=subprocess.STDOUT).returncode
        if (b/"output_files").is_dir():
            shutil.copytree(b/"output_files",out/"output_files")
        return rc


if __name__=="__main__":
    import sys
    raise SystemExit(build(Path(sys.argv[1])))
