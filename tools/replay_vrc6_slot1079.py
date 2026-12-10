"""Load the two physical slot revisions through the linked ARM FatFS implementation."""
import json
import os
import re
import zlib
import struct
import subprocess
import tempfile
from pathlib import Path
from check_ff12_slot1066 import ROOT_DIR, RAM, FIL, BUF, boot, load, mount_file
from check_ff3_sd1043 import fat16
from probe_vrc61078 import OUT, ROM, ROOT
from probe_mmc1_1063 import MESEN


def mounted(variant, disk, root):
    m=boot(root,variant,disk,ROM.name)
    m.rom(0x871fd397)
    m.state=bytearray(21264)
    m.u.mem_write(m.sym['nes_board_id'],bytes([0x8d]))
    m.u.mem_write(m.sym['nes_cart_bytes'],struct.pack('<I',0x60000))
    return m


def check(root=OUT):
    disk=fat16()
    writer=mounted('release',disk,root)
    writer.u.mem_write(writer.sym['ff3_writing_save'],bytes([1]))
    for path in ('/sd2snes','/sd2snes/nesstate'):
        writer.u.mem_write(RAM,path.encode()+bytes(1))
        assert writer.call('f_mkdir',RAM)==0
    for bank in 'ab':
        name=f'871fd397-60000-1{bank}-Akumajou D.nsv'
        data=(Path.home()/'Downloads'/name).read_bytes()
        assert mount_file(writer,ROOT_DIR+name,10)==0
        writer.u.mem_write(BUF,data)
        assert writer.call('f_write',FIL,BUF,len(data),RAM+256)==0
        assert int.from_bytes(writer.u.mem_read(RAM+256,4),'little')==len(data)
        assert writer.call('f_close',FIL)==0
        for variant in ('release','debug'):
            m=mounted(variant,disk[:],root)
            assert load(m,0) and bytes(m.state)==data[36:] and m.flags==0
            print(variant,bank,len(m.state),'bytes matched after resume',flush=True)


def bench(tb, original, tmp, raw, words, vrc_slot, physical, spi=False, candidate=False, slot_file=None):
    path=slot_file or Path.home()/"Downloads"/f"871fd397-60000-1{vrc_slot}-Akumajou D.nsv"
    data=path.read_bytes()
    fields=struct.unpack_from("<9I",data)
    assert fields[:6]==(0x5353454e,1,zlib.crc32(raw),len(raw)-16,1,words*8)
    if slot_file is None:
        assert fields[6]==1+(vrc_slot=="b")
    assert len(data)==36+words*8 and fields[7:]==(zlib.crc32(data[36:]),zlib.crc32(data[:32]))
    (tmp/"physical.hex").write_text("".join(f"{v:016x}\n" for v, in struct.iter_unpack("<Q",data[36:])))
    collector=(ROOT/"tests/nes-functional/dq4_castle1060.svh").read_text().split("always @(posedge clk) if(measuring1060 && ce && line_no>=7")[0]
    collector=collector.replace(".snapshot_conflict(1'b0),","").replace("init_done && pa[21:13]==9'h100","init_done && pa[21:18]==4'h8")
    tb=tb[:tb.index(" initial begin\n  fd=")]+collector+(ROOT/"tests/nes-functional/vrc6_slot1079.svh").read_text()+"\nendmodule"
    if slot_file is not None:
        tb=tb.replace('if(frames==2)hold_up<=1;',f'if(frames==1)$display("NEUTRAL serial={fields[6]} crc={fields[7]:08x}");')
    tb=tb.replace('wire [7:0] buttons=$test', 'reg hold_up=0; wire [7:0] buttons=hold_up ? 8\'h10 : $test')
    dump=original[original.index('    $display("GEOMETRY '):]
    dump=dump[:dump.index('   end')].replace("proof_frame","frames")
    stop_at=66 if candidate and vrc_slot=='b' else 72 if vrc_slot=='b' else 8
    tb=tb.replace("frames==48",f"frames=={stop_at}")
    tb=tb.replace("    colors<=0;pixels<=0;","    if(valid_capture && (frames inside {1,3,8,16,24,[32:65],71}))begin\n"+dump+"    end\n    colors<=0;pixels<=0;")
    if candidate:
        tb=tb.replace("integer frames=0;", """reg [7:0] actual_pixels[0:57343];
reg settled=0;
always @(posedge clk) settled<=ce;
always @(posedge clk) if(measuring1060 && settled && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
 actual_pixels[(line_no-8)*256+dot-2]<=color;
integer frames=0;""")
        tb=tb.replace("    colors<=0;pixels<=0;","""    if(frames inside {3,38,58,65})begin
      if(!valid_capture)$fatal(1,"candidate rejected field %0d err=%h patch=%h",frames,errors,collector.patch_errors);
      $write("SOURCE %0d ",frames);
      for(int i=0;i<57344;i++)$write("%02h",actual_pixels[i]);
      $display("");
    end
    colors<=0;pixels<=0;""")
    if physical:
        ports=(ROOT/"tests/nes-functional/mixed_boot1068.svh").read_text().split('initial begin\n fd=$fopen')[0]
        ports=ports.replace("wire ram_hit=(pa>=RAM_BASE && pa<RAM_BASE+RAM_SIZE);","wire ram_hit=0; wire [7:0] plane1;")
        ports=ports.replace("service(.clk(clk)", "service(.chr_plane1(plane1),.clk(clk)").replace("reader(\n .clk", "reader(\n .bg_word(plane1),.clk")
        ports=ports.replace("SOURCE_HOLDS_KEY(1)","SOURCE_HOLDS_KEY(0)").replace("ca<524288","ca<262144")
        ports=ports.replace('"CPU sample %h",ca','"CPU sample %h pc=%h line=%d dot=%d pending=%h req=%b ready=%b valid=%b",ca,core.core.prg_addr,line_no,dot,service.pending_address,core_req,core_ready,cpu_valid')
        ports=ports.replace('"CHR sample %h line=%d dot=%d",pa,line_no,dot','"CHR sample %h line=%d dot=%d pending=%h req=%b ready=%b valid=%b",pa,line_no,dot,service.pending_address,core_req,core_ready,ppu_valid')
        tb=tb.replace('always #5 clk','always #22.727 clk')
        tb=tb.replace(' nes_probe core(', ' wire [7:0] cpu_rom_data,ppu_rom_data;\n nes_probe core(')
        tb=re.sub(r"\.external_cpu_data\(prg\[.*?\]\),\.external_ppu_data\(pattern\[.*?\]\)",".external_cpu_data(cpu_rom_data),.external_ppu_data(ppu_rom_data)",tb)
        tb=tb.replace('integer frames=0;',ports.replace('wire [7:0] cpu_rom_data,ppu_rom_data;','')+'\ninteger frames=0;')
    if spi:
        # Use the live endpoint's checked byte strobes rather than the walker stimulus.
        assert not physical
        port=(ROOT/'tests/nes-functional/sxrom_slot1066.svh').read_text()
        top=port[:port.index('@PACKET@')].replace('.stream_read(get)', '.stream_read(),.state_push(slot_push),.state_byte(slot_byte)')
        packet=(ROOT/'tests/nes-functional/ff3_spi_tb.sv').read_text()
        top+=packet[packet.index(' reg [7:0] tx[13]'):packet.index(' endtask',packet.index(' task automatic packet'))+8]
        a=tb.index(' always @(posedge clk) begin\n   if(core_reset) lanes_left')
        b=tb.index(' task automatic check_resumed_cpu',a)
        e=tb.index(' endtask',b)+8
        tb=tb[:a]+top+'\n'+tb[e:]
        tb=tb.replace('reg reset=1, pause_req=0, save_req=0, load_req=0;', 'reg reset=1; wire pause_req,save_req,load_req,slot_push; wire [7:0] slot_byte; wire boot_hold;')
        tb=tb.replace('wire selected,miso,boot_hold;','wire selected,miso;').replace('reg ack=0;','wire ack;')
        tb=tb.replace('.state_push(lanes_left!=0),.state_byte(get[8*restore_lane+:8])','.state_push(slot_push),.state_byte(slot_byte)')
        tb=tb.replace('.reset_nes(core_reset)', '.reset_nes(core_reset||boot_hold)').replace('.cold_reset(core_reset)', '.cold_reset(core_reset||boot_hold)')
        a=tb.index(' @(negedge clk);pause_req=1;')
        b=tb.index(' if(loads!=WORDS',a)
        tb=tb[:a]+""" packet(0,0,0);
 if(rx[1]!==3 || !boot_hold)$fatal(1,"cold status");
 packet(1,0,0);
 do packet(0,0,0);while(rx[1]!==3);
 packet(4,0,0);
 for(int i=0;i<WORDS;i++)begin
   do packet(0,0,0);while(rx[1]!==31);
   if({rx[2],rx[3]}!==16'(i))$fatal(1,"SPI word %0d",i);
   packet(6,i,checkpoint[i]);loads++;
 end
 do packet(0,0,0);while((rx[1]&8'hb7)!==8'h23);
"""+tb[b:]
        tb=tb.replace('@(negedge clk);pause_req=0;wait(!paused);measuring1060=1;', 'packet(2,0,0);wait(!paused);measuring1060=1;')
        if not candidate:
            tb=tb.replace(f'if(frames=={stop_at})', 'if(frames==3)')
    return tb


PINS = [('ppu_ce',1),('scanline',9),('dot',9),('color',6),('emphasis',3),
        ('bg_low',1),('bg_high',1),('obj_low',1),('obj_high',1),('obj_valid',1),('extra_sprites',1),
        ('bg_attribute',2),('obj_attribute',8),('obj_x',8),('ppu_read',1),('ppu_valid',1),
        ('logical_address',14),('physical_address',22),('scroll_v',15),('scroll_t',15),('fine_x',3),
        ('pattern_mode',3),('display_mask',8),('palette',192),('scroll_access',1)]


def record_pins(tb):
    pins=','.join('collector.'+name for name,_ in PINS)
    bits=sum(size for _,size in PINS)
    logic=f"""
integer tracefile, ticks=0;
wire [{bits-1}:0] bundle={{{pins}}};
reg [{bits-1}:0] prev;
initial tracefile=$fopen("pins.txt","w");
always @(negedge clk) if(frames>=55 && frames<=59)begin
  if(!ticks || bundle!==prev)$fdisplay(tracefile,"%0d %h",ticks,bundle);
  prev=bundle;ticks++;
end
always @(posedge clk) if(frames==57 && collector.compact.commit_row)begin
 $write("CELLS %0d %0d ",collector.compact.row_count,collector.compact.row_fine);
 for(int i=0;i<33;i++)$write("%04h",collector.compact.maps[1088+i]);
 $display("");
end
"""
    return tb.replace('integer frames=0;','integer frames=0;'+logic).replace('if(frames==72)','if(frames==60)')


def reference():
    source=(ROOT/'tests/nes-functional/vrc6_slot1079.lua').read_text()
    with tempfile.TemporaryDirectory() as name:
        temp=Path(name)
        for bank in 'ab':
            slot=Path.home()/'Downloads'/f'871fd397-60000-1{bank}-Akumajou D.nsv'
            (temp/'slot.bin').write_bytes(slot.read_bytes()[36:])
            runs=[]
            for button in ('false','true'):
                trace=temp/'frames.txt'
                lua=source.replace('@SLOT@',json.dumps((temp/'slot.bin').as_posix(),ensure_ascii=False))
                lua=lua.replace('@TRACE@',json.dumps(trace.as_posix(),ensure_ascii=False)).replace('@UP@',button)
                script=temp/'run.lua'
                script.write_text(lua,encoding='utf8')
                subprocess.run([MESEN,'--testRunner',script,ROM,'--timeout=45','--doNotSaveSettings',
                       '--debug.scriptWindow.allowIoOsAccess=true','--nes.autoConfigureInput=false',
                       '--nes.port1.type=NesController','--preferences.overrideSaveDataFolder=true',
                       '--preferences.saveDataFolder='+name],cwd=temp,env=dict(os.environ,
                       DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                       creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,check=True,timeout=60)
                rows=[line.split() for line in trace.read_text().splitlines()]
                assert len(rows)==180
                runs.append(rows)
            neutral,up=runs
            blank=[i for i in range(180) if up[i][2]=='1' and neutral[i][2]!='1']
            assert blank and up[blank[-1]+1][2]!='1' and up[blank[-1]+1][3]!=neutral[blank[-1]+1][3]
            print(bank,'UP-only blank interval',blank[0],blank[-1],flush=True)


if __name__=='__main__':
    check()
    reference()
