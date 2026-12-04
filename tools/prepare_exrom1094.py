"""Generate the isolated wide ExROM capture / planner from frozen 1092 sources."""
from pathlib import Path
import re
from shutil import copyfile
from prepare_exrom1093 import SRC, OUT as PRIOR

OUT=PRIOR.with_name("nes-cart1094")
ROOT=Path(__file__).resolve().parents[1]
ARM=SRC.parent/"debug/link/src"
GAMES=("knight2","knight3","danpei2")


def emit(file, *changes):
    s=file.read_text()
    for a,b,*count in changes:
        assert s.count(a)==(count or [1])[0],(file,a,s.count(a))
        s=s.replace(a,b)
    (OUT/file.name).write_text(s,newline="\n")


def capture():
    # TILE_QUERY is disabled on capture201. Remove the legacy low-14 presence
    # set rather than publish an ambiguous lookup. Preserve the scrub delay.
    s=(SRC/"nes_native_planes165.sv").read_text()
    s=s[:s.index(" // One bit each")]+""" reg [13:0] scrub;
 reg pending,retiring;
 assign required_kind=0;
"""+s[s.index(" reg pair_pending;"):]
    s=s[:s.index(" // RAM accesses")]+s[s.index(" always @(posedge clk)begin\n  event_valid"):]
    s=s[:s.index("   last_write_valid")]+s[s.index("   if(!initialized)"):]
    s=s.replace("query_hit<=0;","").replace("last_write_valid<=0;","")
    s=s.replace("if(valid)query_hit<=1;","").replace("physical_address[21:18]==4'h8","physical_address[21:20]==2'b10")
    s=s.replace("[63:0] event_data","[67:0] event_data").replace("[17:4]!=","[19:4]!=").replace("physical_address[17:4];","physical_address[19:4];")
    s=s[:s.index("    pending_tile<=")]+s[s.index("    if(mark_high)"):]
    s=s.replace("event_data<=(cross_tile?cross_description:description)|plane_extension;",
                "event_data<={pair_address[19:18],physical_address[19:18],(cross_tile?cross_description:description)|plane_extension};")
    (OUT/"nes_native_planes165.sv").write_text(s)
    emit(SRC/"nes_native_frame201.sv",("TILE_QUERY=1","TILE_QUERY=0"),("[63:0] fetch_data","[67:0] fetch_data"))
    emit(SRC/"nes_native_compact181.sv",
         ("[63:0] event_data","[67:0] event_data"),("[15:0]","[17:0]",4),
         ("[32:0]","[34:0]",2),("[38:0]","[40:0]",3),
         ("[13:0] tile={","[15:0] tile={event_data[65:64],"),
         ("key={tile[13],","key={tile[15:13],"),("{object_q[49],","{object_q[59:58],object_q[49],"),
         ("{6'd0,row,key[38]","{4'd0,key[40:39],row,key[38]",2),
         ("[13:0] low_tile=cross_tile?{","[15:0] low_tile=cross_tile?{event_data[67:66],"),
         ("(!cross_tile && event_data[62])","(!cross_tile && (event_data[62] || event_data[67:66]!=event_data[65:64]))"),
         ("{48'd0,(group_count==0?16'd0:map_q)}","{46'd0,(group_count==0?18'd0:map_q)}"),
         ("{14'd0,object_q[49:0]}:{31'd0,exception_q}","{12'd0,object_q[59:58],object_q[49:0]}:{29'd0,exception_q}"),
         ("16'd0 : {8'd0,selected_group","18'd0 : {10'd0,selected_group"))
    # Three 18-bit cells per existing wide control record. 33 is divisible by
    # three. Carry the full cursor so omission/duplication cannot be hidden.
    emit(SRC/"nes_native_export203.sv",
         ("15'h111a,fine_receipt","15'h111b,1'b0"),
         ("tx_data[95:93]=0;tx_data[76:64]=pack_start;tx_data[63]=query_index==limit;",
          "tx_data[76:64]={10'h3c0,pack_start[10:8]};tx_data[63:54]={2'd0,pack_start[7:0]};"),
         ("if(data[63:16]!=0)fail(3);","if(data[63:18]!=0)fail(3);"),
         ("else begin held_data<=data;pack_count<=1;records<=records+1'b1;query_index<=query_index+1'b1;state<=VALUE;end",
          """else begin held_data<={10'd0,held_data[35:0],data[17:0]};pack_count<=pack_count+1'b1;
       records<=records+1'b1;query_index<=query_index+1'b1;state<=pack_count==2?VALUE:ASK;end"""))


def common():
    from package_cart1092 import PLAY_ONLY
    names=["ex5","192","m165","m165x","sx16","tf"]
    groups={}
    for name in names:
        d=SRC.parent/name if name not in PLAY_ONLY else SRC.parent.parent/PLAY_ONLY[name]
        s=(d/"rtl/nes.v").read_text()
        block=re.search(r"module nes_sprite_wait1069\b.*?endmodule",s,re.S)[0]
        key=(block,(d/"nes_native_arbiter165.sv").read_text())
        groups.setdefault(key,[]).append(name)
    for i,((wait,arb),names) in enumerate(groups.items()):
        (OUT/f"common{i}.sv").write_text(wait+"\n"+arb)
    (OUT/"profiles.txt").write_text("".join(" ".join(names)+"\n" for names in groups.values()))


def spi():
    emit(ROOT/"tests/nes-functional/native_spi165_tb.sv",
         ("dut(clk,reset,","dut(1'b0,1'b0,1'b0,clk,reset,"),
         ("3:width=3","3:width=5"),("ag!=12","ag!=1"),("8'hd3,12,1","8'hd3,1,1"))


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    capture()
    common()
    spi()
