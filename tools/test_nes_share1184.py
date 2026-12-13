# SPDX-License-Identifier: MIT
"""Compare physical SPI MISO bit-for-bit with the fitted baseline, and exercise the checked bus."""
import argparse
from pathlib import Path
import shutil
import tempfile

from measure_nes_aperture1164 import ROOT,run_process


def bind_receipts(trace, destination):
    """Replace replay markers with the actual page receiver's ordered retirement log."""
    import struct
    groups={}
    wire=trace.with_name("source_wire.txt").read_text().splitlines()
    times=trace.with_name("source.txt").read_text().splitlines()
    assert len(times)==len(wire)
    for i,(hex_packet,row) in enumerate(zip(wire,times)):
        packet=bytes.fromhex(hex_packet)
        g,seq,n,start,ready,ack=map(int,row.split())
        assert start<ready<=ack and len(packet)==16+n
        assert struct.unpack_from("<H",packet,2)[0]==seq==i%65536
        assert struct.unpack_from("<H",packet,8)[0]==g
        groups.setdefault(g,[]).append(packet[0])
    assert set(groups)==set(range(905,976))
    for ops in groups.values():
        assert ops[-3:]==[7,3,7] and all(op==2 for op in ops[:-3])
    bound=[]
    with destination.open("w") as out:
        for row in trace.read_text().splitlines():
            kind,g,op=map(int,row.split())
            if kind!=2:
                print(row,file=out)
                continue
            ops=groups[g] if g<907 else (groups[g][-2:] if op==3 else groups[g][:-2])
            for actual in ops:
                print(2,g,actual,file=out)
                bound.append((g,actual))
    assert bound==[(g,op) for g,ops in groups.items() for op in ops]


def run(a):
    a.out.mkdir()
    tb=ROOT/"tests/nes-functional"
    with tempfile.TemporaryDirectory(prefix="share1184-") as tmp:
        wd=Path(tmp)
        names=["nes_sink_bridge165","nes_sink_spi165","nes_sink_bus165","nes_domain_reset124",
               "nes_e0_image1184","nes_map_bus1184"]
        for n in names:
            shutil.copyfile(a.board/(n+".sv"),wd/(n+".sv"))
        shutil.copyfile(a.board/"sink-program.hex",wd/"sink-program.hex")
        shutil.copyfile(tb/"map_bus1183_tb.sv",wd/"map_bus1183_tb.sv")
        s=(tb/"progress680_tb.sv").read_text()
        s=s.replace(" nes_sink_bridge165 dut(",""" reg [31:0] sampled;
 always @(posedge clk)sampled<={address,din};
 nes_sink_bridge165 dut(.sampled_bus(sampled),.menu_status(8'b0),""")
        ref=(a.base/"nes_sink_spi165.sv").read_text().replace("module nes_sink_spi165(","module ref_spi(")
        (wd/"ref.sv").write_text(ref)
        base=(a.board/"nes_sink_bridge165.sv").read_text()
        start=base.index(" nes_sink_spi165 endpoint(")
        inst=base[start:base.index(");",start)+2]
        import re
        outputs={"tr_retired","tr_op","tr_gen","selected","miso","sn_data","packet_ready","packet_length","fault"}
        def port(m):
            name,net=m.groups()
            if name in outputs: value={"selected":"ref_select","miso":"ref_miso"}.get(name,"")
            elif name in {"SPI_SS","SPI_SCK","SPI_MOSI"}:value={"SPI_SS":"ss","SPI_SCK":"sck","SPI_MOSI":"mosi"}[name]
            else:value="dut."+net
            return "."+name+"("+value+")"
        inst=re.sub(r"\.(\w+)\((\w+)\)",port,inst).replace("nes_sink_spi165 endpoint(","ref_spi reference(")
        s=s.replace(" always #5.952 clk", " wire ref_select,ref_miso;\n"+inst+"\n always #5.952 clk")
        s=s.replace("rx[k][b]=selected?miso:0;",'''if(selected!==ref_select || (selected && miso!==ref_miso))
     $fatal(1,"MISO mismatch byte %0d bit %0d",k,b);
    rx[k][b]=selected?miso:0;''')
        # The wrap scenario directly sets both cumulative counters.
        for name in ("accepted","retired"):
            for line in s.splitlines():
                if "dut.endpoint."+name+"=" in line and "16'hffff" in line:
                    s=s.replace(line,line+"\n"+line.replace("dut.endpoint.","reference."));break
        if a.wire:
            packets=[bytes.fromhex(row) for row in a.wire.read_text().splitlines()]
            if a.through is not None:
                packets=[b for b in packets if int.from_bytes(b[8:10],"little")<=a.through]
            assert packets and all(16<=len(b)<=256 for b in packets)
            (wd/"packets.txt").write_text("".join(f"{len(b)} "+b.hex(" ")+"\n" for b in packets))
            s=s.replace(" initial begin\n  #(PHASE);restart();", """
 integer file,sz,got,seen;reg [15:0] wire_crc;
 initial begin
  #(PHASE);restart();
  if($test$plusargs("PACKETS"))begin
   file=$fopen("packets.txt","r");seen=0;
   while($fscanf(file,"%d",sz)==1)begin
    tx[0]='he1;wire_crc=c16('hffff,tx[0]);
    for(int j=0;j<sz;j++)begin
     got=$fscanf(file,"%h",tx[j+1]);if(got!=1)$fatal;
     wire_crc=c16(wire_crc,tx[j+1]);
    end
    tx[sz+1]=wire_crc[15:8];tx[sz+2]=wire_crc[7:0];
    transfer(sz+3);
    if(!dut.endpoint.packet_ready || fault)$fatal(1,"E1 rejected at %d",seen);
    for(int j=0;j<sz;j++)begin
     address='h400000+j;rn=0;romsel=0;#100;
     if(dout!==tx[j+1])$fatal(1,"head %d offset %d got %h expected %h",seen,j,dout,tx[j+1]);
     rn=1;romsel=1;#40;
    end
    ack[0]=(tx[1]==3);ack[1]=tx[1];for(int j=2;j<10;j++)ack[j]=tx[j+1];
    ack[10]='h65;ack[11]='h9a;publish();status();
    for(int j=0;j<12;j++)if(rx[7+j]!==ack[j])$fatal(1,"E0 identity packet %d",seen);
    if(fault || dut.endpoint.retired!==seen[15:0]+16'd1)$fatal(1,"bad receipt %d",seen);
    seen++;
   end
   $display("PASS source packets %0d",seen);$finish;
  end
""")
        (wd/"transport.sv").write_text(s)
        def cmd(tool,args,log):
            return run_process(a.bin/(tool+".exe"),args,wd,a.out/(log+".log"))
        cmd("vlib",["work"],"vlib")
        cmd("vlog",["-sv",str(a.lib),*[n+".sv" for n in names],"ref.sv","transport.sv","map_bus1183_tb.sv"],"build")
        def sim(top,args,key,want):
            msg=cmd("vsim",["-c",top,*args,"-do","onerror {quit -code 1}; run -all; quit -f"],key)
            assert want in msg
        if a.boot:
            ref=(a.base/"nes_rom_spi.sv").read_text().replace("module nes_rom_spi_check(", "module ref_spi563(")
            (wd/"ref_boot.sv").write_text(ref)
            shutil.copyfile(a.board/"nes_rom_spi.sv",wd/"boot.sv")
            shutil.copyfile(tb/"arg564_tb.sv",wd/"boot_tb.sv")
            cmd("vlog",["-sv","boot.sv","ref_boot.sv","boot_tb.sv"],"boot_build")
            sim("arg564_tb",[],"boot","PASS564")
        for ph in ("0","3.5"):
            sim("progress680_tb",["-gPHASE="+ph],"transport"+ph,"PASS680")
        sim("map_bus1183_tb",[],"directed","PASS board")
        if a.wire:
            # Replay at the original 2.625 MHz SPI clock, with a trace-sized watchdog.
            fast=s.replace("#20000000", "#1000000000")
            (wd/"transport.sv").write_text(fast)
            cmd("vlog",["-sv","transport.sv"],"wire_compile")
            sim("progress680_tb",["+PACKETS"],"packets",f"PASS source packets {len(packets)}")
        for trace in a.traces:
            if trace.with_name("source_wire.txt").exists():
                bind_receipts(trace,wd/"bus.txt")
            else:
                shutil.copyfile(trace,wd/"bus.txt")
            sim("map_bus1183_tb",["+TRACE=bus.txt"],trace.parent.parent.name+trace.parent.name,"PASS BOARD TRACE")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("board","base","bin","out","lib"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--through",type=int)
    p.add_argument("--boot",action="store_true")
    p.add_argument("--wire",type=Path)
    p.add_argument("--traces",nargs="*",type=Path,default=[])
    run(p.parse_args())
