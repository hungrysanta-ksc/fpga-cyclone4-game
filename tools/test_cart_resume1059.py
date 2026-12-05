"""Run actual cartridge CPUs and independently compare the execution after restore."""
from pathlib import Path
import re
import subprocess
import tempfile
import zlib
from prepare_cart_state1059 import OUT
from prepare_nes_carts1056 import ROOT
from check_ff3_checkpoint_rtl import BIN


def run(m, castle_slot=None, geometry_output=None, *, zelda=None, opening=False, sxrom=False, title_fix=False, user_slot=None, mixed_boot=False, metal_title=None, metal_memory=False, slot_route=None, slot_edge=False, cpu_board=None, bombliss=False, tenchi=None, tenchi2=False, voyage=False, voyage_slot=None, vrc_slot=None, vrc_board=None, physical=False, vrc_spi=False, vrc_pins=False, vrc_short=False, vrc_file=None, vrc_output=None):
    board=OUT/f"board-{m}"
    names={5:"Dragon Quest IV (K1.2)",7:"Battletoads v1.0 (K)",21:"WaiwaiWorld 2 (K)"}
    checksums={5:0x9ac62bb9,7:0xca40be7e,21:0x20f150ff}
    output=OUT
    mixed=m in (191,192)
    if m in (10,190):
        from prepare_cart1086 import CARTS, OUT as output
        if user_slot:
            from prepare_cart1087 import OUT as output
        board=output/f"board-{m}"
        _,_,names[m],checksums[m]=CARTS[m]
    if m==24:
        from probe_vrc61078 import OUT as output, ROM
        board=output/"board"
        names[m]=ROM.stem
        checksums[m]=0x871fd397
    if mixed:
        from probe_mixed1067 import CASES, OUT as output
        board=output/f"shadow-{m}"
        name,checksums[m]=CASES[m]
        names[m]=Path(name).stem
    elif m==1 and cpu_board=="surom":
        from prepare_surom1085 import OUT as output, ROM
        board=output/"board"
        names[1]=ROM
        checksums[1]=0xd7712479
    elif m==1 and sxrom in ("wide","guarded","bank1092"):
        if sxrom=="bank1092":
            from prepare_cart1092 import OUT as output
            board=output/"sx16"
            sxrom="wide"
        elif sxrom=="guarded":
            from prepare_cart1091 import OUT as output
            board=output/"ff2"
            sxrom="wide"
        else:
            from prepare_cart1090 import OUT as output
            board=output/"board"
        names[1]="Final Fantasy II (J-K_v1.01_261012) (rel.quitDream)"
        checksums[1]=0xcfb3ce5b
    elif m==1 and sxrom:
        from prepare_sxrom1065 import BOARD as board, OUT as output
        names[1]="Final Fantasy 1 & 2 (J) [!]"
        checksums[1]=0x6f8906ad
    elif m==1:
        from prepare_nes_headers1064 import OUT as candidate
        assert zelda in (1,2)
        board=candidate/"board-1"
        if title_fix:
            from prepare_zelda_title1065 import BOARD as board
        output=candidate/f"zelda{zelda}"
        output.mkdir(exist_ok=True)
        names[1]=f"Zelda no Densetsu {zelda} (K)"
        checksums[1]=(0xdf472057,0x5696ba15)[zelda-1]
    if mixed_boot:
        from prepare_mixed_owner1068 import OUT as output
        assert mixed
        board=output/f"lanes-{m}"
    if metal_memory:
        from prepare_compat1069 import OUT as current
        assert mixed_boot and m==192
        board=current/"board-192"
        output=current/"metal-boot"
        output.mkdir(exist_ok=True)
    if slot_route:
        from prepare_compat1069 import PREV, OUT as current
        assert mixed_boot and m==192 and slot_route in ("base","candidate")
        board=PREV/"lanes-192" if slot_route=="base" else current/"board-192"
        output=current/(("edge-" if slot_edge else "slot-")+slot_route)
        output.mkdir(exist_ok=True)
    if metal_title is not None:
        from prepare_compat1069 import PREV, OUT as current
        assert m==192 and metal_title in ("base","candidate")
        board=PREV/"lanes-192" if metal_title=="base" else current/"board-192"
        output=current/("title-"+metal_title)
        output.mkdir(parents=True,exist_ok=True)
    if (cpu_board and cpu_board!="surom") or bombliss:
        from prepare_compat1070 import OUT as current, PREVIOUS
        if bombliss:
            from probe_mixed1067 import CASES
            names[1]=Path(CASES[1][0]).stem
            checksums[1]=CASES[1][1]
            board=current/"board-1"
            output=current/"opening"
        else:
            assert cpu_board in ("base","candidate") and slot_route
            board=(current if cpu_board=="candidate" else PREVIOUS)/"board-192"
            output=current/(("cpu-" if slot_edge else "slot-")+cpu_board)
        output.mkdir(exist_ok=True)
    if voyage:
        from probe_exrom1072 import GAMES
        assert m==5
        output=ROOT.parent/"probes/nes-exrom1073"
        board=output/"board"
        name,checksums[m]=GAMES["voyage"]
        names[m]=Path(name).stem
    if voyage_slot:
        from prepare_voyage1077 import BASE, OUT as latest
        assert voyage and voyage_slot in ('base','candidate')
        board=(BASE if voyage_slot=='base' else latest)/'board'
        output=latest/('slot-'+voyage_slot)
        output.mkdir(exist_ok=True)
    if tenchi2:
        from probe_exrom1072 import OUT as output, GAMES
        assert m==5
        name,checksums[m]=GAMES["tenchi2"]
        names[m]=Path(name).stem
    if tenchi:
        from prepare_compat1071 import OUT as current, TENCHI
        assert sxrom and opening and tenchi in ("base","candidate","rows")
        names[1],checksums[1]=Path(TENCHI[0]).stem,TENCHI[1]
        if tenchi in ("candidate","rows"):
            board=current/"board-sx"
        output=current/("tenchi-"+tenchi)
        output.mkdir(exist_ok=True)
    raw=(Path.home()/"Downloads/test"/(names[m]+".nes")).read_bytes()
    assert zlib.crc32(raw)==checksums[m]
    prg_bytes=16384*raw[4]
    words=6754 if sxrom=="wide" else 5730 if sxrom else 2785 if m==5 else 2658
    if mixed:
        chr_bytes=2048 if m==191 else 4096
        words-=(8192-chr_bytes)//8
    original=(ROOT/"tests/nes-functional/ff3_checkpoint_tb.sv").read_text()
    tb=original[:original.index(" wire [191:0] live_mapper")]+original[original.index(" // File indices"):original.index(" task automatic battery_byte")]
    tb+=original[original.index(" task automatic check_resumed_cpu"):original.index(" reg [5:0] reference_pixels")]
    tb=tb.replace("0:524287",f"0:{prg_bytes-1}").replace("WORDS=2658",f"WORDS={words}").replace("ca[18:0]",f"ca[{prg_bytes.bit_length()-2}:0]")
    if m in (10,21,24,190):
        tb=tb.replace("reg [7:0] prg[","reg [7:0] pattern[0:131071]; reg [7:0] prg[").replace(".external_ppu_data(8'hff)",".external_ppu_data(pattern[pa[16:0]])").replace(".DEVICE_CHR(USE_M9K)",".CHR_RAM(0)")
    if mixed:
        chr_rom_size=len(raw)-16-prg_bytes
        tb=tb.replace("reg [7:0] prg[",f"reg [7:0] pattern[0:{chr_rom_size-1}]; reg [7:0] prg[")
        tb=tb.replace(".external_ppu_data(8'hff)",f".external_ppu_data(pattern[pa[{chr_rom_size.bit_length()-2}:0]])")
    if voyage:
        tb=tb.replace("reg [7:0] prg[","reg [7:0] pattern[0:262143]; reg [7:0] prg[")
        tb=tb.replace(".external_ppu_data(8'hff)",".external_ppu_data(pattern[pa[17:0]])")
        tb=tb.replace("nes_probe core(", "nes_probe core(.cart_cpu_ready(1'b1),.cart_ppu_ready(1'b1),")
    ex="core.core.multi_mapper."+("extension" if voyage else "cartridge")+".exram"
    tb+="""
 initial begin
  fd=$fopen("prg.bin","rb");n=$fread(prg,fd);$fclose(fd);if(n!=$size(prg))$fatal;
  @INIT@
  repeat(8)@(negedge clk);reset=0;wait(init_done);
  repeat(300000)@(negedge clk);
  pause_req=1;wait(paused);@(negedge clk);save_req=1;@(negedge clk);save_req=0;
  wait(sleeping);wait(!sleeping);if(saves!=WORDS || checkpoint[0][63:32]!==2*WORDS)$fatal(1,"size");
  @SAVED@
  @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu(0);
  @(negedge clk);reset=1;repeat(10)@(negedge clk);reset=0;wait(init_done);
  @CLEAR@
  @(negedge clk);pause_req=1;wait(paused);@(negedge clk);load_req=1;
  @(negedge clk);load_req=0;wait(restored);wait(!sleeping);wait(paused);
  if(loads!=WORDS)$fatal(1,"incomplete restore");
  @SAVED@
  @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu(1);
  $display("PASS cartridge CPU resume 64 fetches and %0d words",WORDS);$finish;
 end
 initial begin repeat(8000000)@(posedge clk);$fatal(1,"timeout");end
endmodule
"""
    tb=tb.replace("@INIT@",f"for(int i=0;i<1024;i++){ex}[i]=8'(i*19^(i>>8));" if m==5 else 'fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);' if m in (10,21,24,190) or mixed else "")
    tb=tb.replace("@SAVED@",f"for(int i=0;i<1024;i++)if($isunknown({ex}[i]) || {ex}[i]!==checkpoint[97+i/8][8*(i%8)+:8])$fatal(1,\"exram %0d\",i);" if m==5 else "").replace("@CLEAR@",f"for(int i=0;i<1024;i++){ex}[i]=0;" if m==5 else "")
    if voyage:
        tb=tb.replace('  fd=$fopen("prg.bin"', '  fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;\n  fd=$fopen("prg.bin"')
    if m==1:
        tb=tb.replace("repeat(300000)@(negedge clk);", "wait(mapper_writes>=12); repeat(128)@(negedge clk);")
        tb=tb.replace('if(loads!=WORDS)', 'if(core.core.multi_mapper.mapper_state!==checkpoint[33][25:0])$fatal(1,"MMC1 registers after restore");\n  if(loads!=WORDS)')
        start_marker=" initial begin\n  fd="
        tb=tb.replace(start_marker,""" integer mapper_writes=0,fetch_count=0;
 always @(posedge clk) if(!core_reset && core.core.cpu_ce && core.core.cpu_Instrnew && !paused) begin
   fetch_count++;
   if(fetch_count<=16 || fetch_count%32768==0)
     $display("MMC1 fetch %0d CPU=%h physical=%h opcode=%h writes=%0d",fetch_count,
              core.core.cpu_addr_full[15:0],ca,core.core.internal_data_bus,mapper_writes);
 end
 always @(posedge clk) if(!reset && core.core.cart_ce && core.core.prg_write && core.core.prg_addr[15])
   mapper_writes++;
"""+start_marker)
        tb=tb.replace('  $display("PASS cartridge', '  if(!mapper_writes)$fatal(1,"no CPU mapper writes");\n  $display("MMC1 WRITES %0d",mapper_writes);\n  $display("PASS cartridge')
    if mixed:
        # Seed the actual live CHR banks while paused. Read back using the
        # independent native scan port both before and after cold restoration.
        tb=tb.replace("battery?{12'h1e0,ba}:sa", "battery?{12'h100,ba}:sa")
        start="wait(paused);@(negedge clk);save_req=1;"
        tb=tb.replace(start, f"""wait(paused);@(negedge clk);
  battery=1;bw=1;
  for(int i=0;i<{chr_bytes};i++)begin ba=i;bv=8'(i*37^(i>>7));@(negedge clk);end
  battery=0;bw=0;save_req=1;""")
        compare=f"""for(int i=0;i<{chr_bytes};i++)begin
    scan_address=i;repeat(2)@(negedge clk);
    if(scan_byte!==8'(i*37^(i>>7)) || checkpoint[98+i/8][8*(i%8)+:8]!==scan_byte)
      $fatal(1,"CHR mismatch offset=%0d RAM=%h file=%h",i,scan_byte,checkpoint[98+i/8][8*(i%8)+:8]);
  end"""
        tb=tb.replace('  @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu',compare+'\n  @(negedge clk);pause_req=0;wait(!paused);check_resumed_cpu')
    if mixed_boot:
        section=(ROOT/"tests/nes-functional/mixed_boot1068.svh").read_text()
        section=section.replace("RAM_BASE",hex(0x220000 if m==191 else 0x202000).replace("0x","22'h")).replace("RAM_SIZE",str(chr_bytes))
        tb=tb[:tb.index(" initial begin\n  fd=")]+section+"\nendmodule\n"
        tb=tb.replace("always #5 clk", "always #22.727 clk")
        tb=tb.replace(" nes_probe core(", " wire [7:0] cpu_rom_data,ppu_rom_data;\n nes_probe core(")
        tb=tb.replace("wire [7:0] cpu_rom_data,ppu_rom_data;\nwire [21:0]", "wire [21:0]")
        tb=re.sub(r"\.external_cpu_data\(prg\[.*?\]\),\.external_ppu_data\(pattern\[.*?\]\)", ".external_cpu_data(cpu_rom_data),.external_ppu_data(ppu_rom_data)",tb)
        assert ".external_cpu_data(cpu_rom_data)" in tb
    if slot_edge:
        assert slot_route
        part=(ROOT/"tests/nes-functional/metal_slot_edge1069.svh").read_text()
        if cpu_board:
            part=(ROOT/"tests/nes-functional/metal_cpu1070.svh").read_text()
        accepted=(cpu_board or slot_route)=="candidate"
        part=part.replace("HIGH_KEY","22'h2197ff" if accepted else "22'h209fff").replace("EXPECT_GOOD","1'b1" if accepted else "1'b0")
        tb=tb[:tb.index("integer cpu_samples=0")]+part+"\nendmodule"
    elif slot_route:
        part=(ROOT/"tests/nes-functional/metal_slot1069.svh").read_text()
        tb=tb[:tb.index('initial begin\n fd=$fopen("prg.bin"')]+part+"\nendmodule"
        start=tb.index(' wire [7:0] buttons=$test$plusargs')
        end=tb.index(' always @(posedge clk)',start)
        tb=tb[:start]+" wire [7:0] buttons;\n"+tb[end:]
        tb=tb.replace("reg [31:0] route_hash=0;", "reg [31:0] route_hash=0; assign buttons={7'd0,route_running && route_field>=5 && route_field<9};")
        tb=tb.replace("ROM deadline code=%d cpu=%h ppu=%h line=%d dot=%d", "ROM deadline code=%d cpu=%h ppu=%h line=%d dot=%d route=%0d").replace("code,ca,pa,line_no,dot);","code,ca,pa,line_no,dot,route_running);")
    if metal_memory:
        tb=tb.replace(" nes_probe core(", " wire reply_ready1069; nes_probe core(.cart_ppu_ready(reply_ready1069),")
        tb=tb.replace("wire ram_hit=", "assign reply_ready1069=ppu_valid || (init_done && pa[21:12]==10'h202);\nwire ram_hit=")
    if cpu_board=="candidate":
        tb=tb.replace("wire reply_ready1069;", "wire reply_cpu1070,reply_ready1069;").replace(".cart_ppu_ready(reply_ready1069),",".cart_ppu_ready(reply_ready1069),.cart_cpu_ready(reply_cpu1070),").replace("assign reply_ready1069=", "assign reply_cpu1070=cpu_valid;\nassign reply_ready1069=")
    if metal_title:
        testdir=ROOT/"tests/nes-functional"
        collector=(testdir/"dq4_castle1060.svh").read_text().split("always @(posedge clk) if(measuring1060 && ce && line_no>=7")[0]
        collector=collector.replace("init_done && pa[21:13]==9'h100","init_done && pa[21:18]==4'h8")
        if "input wire address_change" in (board/"nes_native_planes165.sv").read_text():
            collector=collector.replace(".ppu_read(pr)",".address_change(core.native_addr_write),.pattern_data(pq),.ppu_read(pr)")
        if metal_title=="candidate":
            tb=tb.replace(" nes_probe core(", " nes_probe core(.cart_ppu_ready(1'b1),")
        scene=(testdir/"zelda2_opening1065.svh").read_text()
        if metal_title=="candidate":
            scene=scene.replace("field1060==32","field1060==31").replace("integer changes=0", "integer logos=0; integer changes=0")
            scene=scene.replace('  colors<=0;', """  if(field1060>=25 && field1060<=30)begin
   if(valid_capture!==1 || $countones(colors)<5 || errors!==0 || collector.patch_errors!==0)
     $fatal(1,"Metal Max logo not admitted");
   logos++;
  end
  colors<=0;""").replace('$display("PASS opening capture trace")','if(logos!=6)$fatal; $display("PASS opening capture trace")')
        scene=scene.replace("repeat(8)@(negedge clk);", """fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;
 repeat(8)@(negedge clk);""")
        tb=tb[:tb.index(" initial begin\n  fd=")]+collector+scene+"\nendmodule"
    if sxrom:
        assert m==1 and (not opening or tenchi) and not castle_slot
        memory=(ROOT/"tests/nes-functional/sxrom_sram1065.svh").read_text()
        tb=tb.replace(" nes_checkpoint_memory #",memory+"\n nes_checkpoint_memory #").replace("mem(.clk(clk)", "mem(.sx_addr(sx_addr),.sx_oe(sx_oe),.sx_we(sx_we),.sx_data(sx_data),.clk(clk)")
        tb=tb.replace("wait(paused);@(negedge clk);save_req=1;", """wait(paused);@(negedge clk);
  for(int i=0;i<32768;i++)sx_memory[i]=sx_pattern(i);
  save_req=1;""")
        tb=tb.replace("if(loads!=WORDS)", """for(int i=0;i<32768;i++)
    if(checkpoint[1634+i/8][8*(i%8)+:8]!==sx_pattern(i) || sx_memory[i]!==sx_pattern(i))
      $fatal(1,"battery image mismatch byte %0d",i);
  if(loads!=WORDS)""")
    if sxrom=="wide":
        from test_cart1090 import widen
        tb=widen(tb,board)
        if "input wire cart_byte_ready," in (board/"nes_probe.sv").read_text():
            tb=tb.replace("nes_probe core(", "nes_probe core(.cart_byte_ready(1'b1),")
    with tempfile.TemporaryDirectory(prefix="cart-resume-") as tmp:
        tmp=Path(tmp)
        if slot_route:
            import struct
            from replay_metal_slot1069 import payload
            (tmp/"slot.hex").write_text("".join(f"{w:016x}\n" for w, in struct.iter_unpack("<Q",payload())))
        (tmp/"prg.bin").write_bytes(raw[16:16+prg_bytes])
        if m in (10,21,24,190) or mixed or voyage:(tmp/"chr.bin").write_bytes(raw[16+prg_bytes:])
        if voyage_slot=='candidate' or m==24:
            # Replay the checked word through the same byte strobe used by
            # the SPI endpoint. The walker itself owns the returned word.
            tb=tb.replace(' reg [63:0] checkpoint[', """ reg [3:0] lanes_left;
 wire [2:0] restore_lane=3'd0-lanes_left[2:0];
 reg [63:0] checkpoint[""")
            tb=tb.replace('   ack<=0;', """   if(core_reset) lanes_left<=0;
   else if(request && rnw) lanes_left<=8;
   else if(lanes_left!=0) lanes_left<=lanes_left-1;
   ack<=0;""")
            tb=tb.replace('.stream_read(get)', '.stream_read(put),.state_push(lanes_left!=0),.state_byte(get[8*restore_lane+:8])')
            tb=tb.replace('reply_delay=1+(idx%7);','reply_delay=(rnw?10:1)+(idx%7);')
        if vrc_slot:
            from replay_vrc6_slot1079 import bench
            assert m==24 and vrc_slot in ("a","b")
            board=vrc_board or board
            output=output.parent/"nes-vrc61079"/(board.parent.name+"-"+vrc_slot+("-physical" if physical else "")+("-spi" if vrc_spi else ""))
            if vrc_pins:
                output=output.parent/'source-pins'
            if vrc_short:
                output=output.with_name(output.name+'-short')
            if vrc_file is not None:
                assert vrc_output is not None
                output=vrc_output
            output.mkdir(parents=True,exist_ok=True)
            tb=bench(tb,original,tmp,raw,words,vrc_slot,physical,vrc_spi,candidate=vrc_board is not None,slot_file=vrc_file)
            if vrc_pins:
                from replay_vrc6_slot1079 import record_pins
                tb=record_pins(tb)
            if vrc_short:
                assert vrc_spi and vrc_board is not None
                tb=tb.replace('if(frames==66)' if vrc_slot=='b' else 'if(frames==8)','if(frames==3)')
        if voyage_slot:
            import struct
            slot=Path.home()/'Downloads/806521a1-140000-1a-Daikoukai .nsv'
            data=slot.read_bytes()
            fields=struct.unpack_from('<9I',data)
            assert fields[:7]==(0x5353454e,1,checksums[m],len(raw)-16,1,words*8,1)
            assert len(data)==36+words*8 and fields[7:]==(zlib.crc32(data[36:]),zlib.crc32(data[:32]))
            (tmp/'user.hex').write_text(''.join(f'{v:016x}\n' for v, in struct.iter_unpack('<Q',data[36:])))
            picture=original[original.index(' reg [5:0] reference_pixels'):original.index(' endtask',original.index(' task automatic compare_resumed_picture'))+8]
            checks=(ROOT/'tests/nes-functional/voyage_slot1077.svh').read_text()
            tb=tb[:tb.index(' initial begin\n  fd=')]+picture+'\n'+checks.replace('@OLD@',str(int(voyage_slot=='base')))+'\nendmodule'
        if castle_slot:
            import struct
            from prepare_cart_debug1060 import OUT as output
            raw_slot=castle_slot.read_bytes()
            header=struct.unpack_from('<9I',raw_slot)
            assert header[:6]==(0x5353454e,1,zlib.crc32(raw),prg_bytes,1,8*words)
            assert len(raw_slot)==36+words*8 and header[7:]==(zlib.crc32(raw_slot[36:]),zlib.crc32(raw_slot[:32]))
            (tmp/'physical.hex').write_text(''.join(f'{v:016x}\n' for v, in struct.iter_unpack('<Q',raw_slot[36:])))
            tb=tb.replace(" reg clk=0;", " reg [7:0] inspect_oam=0; reg clk=0;").replace(".native_oam_address(11'd0)", ".native_oam_address(inspect_oam)")
            tb=tb[:tb.index(" initial begin\n  fd=")]+(ROOT/"tests/nes-functional/dq4_castle1060.svh").read_text()+"\nendmodule"
            if geometry_output:
                output=geometry_output
                start=original.index('    $display("GEOMETRY ')
                end=original.index('   end',start)
                dump=original[start:end].replace('proof_frame','field1060')
                tb=tb.replace(' if(valid_capture)for', ' if(valid_capture)begin\n'+dump+' end\n if(valid_capture)for')
        if opening:
            assert ((m==1 and (zelda==2 or tenchi)) or tenchi2 or voyage or m==24) and not castle_slot
            if tenchi2 or m==24: output=output/"opening"
            elif voyage:
                board=ROOT.parent/"probes/nes-exrom1074/board"
                output=ROOT.parent/"probes/nes-exrom1075"
            elif not tenchi: output=candidate.parent/"nes-mmc1-1065"
            output.mkdir(exist_ok=True)
            collector=(ROOT/"tests/nes-functional/dq4_castle1060.svh").read_text().split("always @(posedge clk) if(measuring1060 && ce && line_no>=7")[0]
            if title_fix:
                output=output/"title-fix"
                output.mkdir(exist_ok=True)
                collector=collector.replace(".ppu_read(pr)",".address_change(core.native_addr_write),.pattern_data(pq),.ppu_read(pr)")
            tb=tb[:tb.index(" initial begin\n  fd=" if tenchi2 or voyage or m==24 else " integer mapper_writes=")]+collector + (ROOT/"tests/nes-functional/zelda2_opening1065.svh").read_text()+"\nendmodule"
            if voyage or m==24:
                tb=tb.replace("init_done && pa[21:13]==9'h100","init_done && pa[21:18]==4'h8")
                tb=tb.replace(' fd=$fopen("prg.bin"', ' fd=$fopen("chr.bin","rb");n=$fread(pattern,fd);$fclose(fd);if(n!=$size(pattern))$fatal;\n fd=$fopen("prg.bin"')
        if m==24 and opening:
            tb=tb.replace("collector.real_groups","collector.group_count").replace(".snapshot_conflict(1'b0),","")
            tb=tb.replace('integer changes=0','integer visible_fields=0; integer changes=0')
            tb=tb.replace('  colors<=0;', '  if(valid_capture && $countones(colors)>=2)visible_fields++;\n  colors<=0;')
            tb=tb.replace('wait(field1060==32);','wait(visible_fields>=2 || field1060==32); if(visible_fields<2)$fatal(1,"no visible captured fields");')
        if (tenchi2 or voyage) and opening:
            start=original.index('    $display("GEOMETRY ')
            dump=original[start:original.index('   end',start)].replace("proof_frame","field1060")
            tb=tb.replace("integer changes=0","integer visible1072=0; integer changes=0")
            tb=tb.replace("  colors<=0;","  if(valid_capture && $countones(colors)>=3)begin visible1072++;\n"+dump+" end\n  colors<=0;")
            tb=tb.replace("wait(field1060==32);", 'wait(visible1072>=2 || field1060==64); if(visible1072<2)$fatal(1,"no visible opening");')
            if voyage:
                tb=tb.replace("if(valid_capture && $countones(colors)>=3)begin visible1072++;",
                              "if(valid_capture && (field1060<=3 || $countones(colors)>=3))begin if($countones(colors)>=3)visible1072++;")
                # Capture settled pixels alongside geometry for the exact same field.
                # This port samples the registered output one master clock after CE.
                tb=tb.replace("reg [63:0] colors=0;", """reg [63:0] colors=0;
 reg sampled_ppu=0;
 reg [5:0] frame_pixels[0:57343];
 always @(posedge clk) begin
   sampled_ppu<=ce;
   if(measuring1060 && sampled_ppu && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
     frame_pixels[(line_no-8)*256+dot-2]<=color;
 end""")
                tb=tb.replace("  colors<=0;", """  if(valid_capture && (field1060<=3 || $countones(colors)>=3))begin
    $write("VOYAGE_PIXELS %0d ",field1060);
    for(int i=0;i<57344;i++)$write("%02h",frame_pixels[i]);
    $display("");
  end
  colors<=0;""")
        if tenchi:
            tb=tb.replace("wait(field1060==32)", "wait(field1060==19)")
            if "input wire address_change" in (board/"nes_native_planes165.sv").read_text():
                tb=tb.replace(".ppu_read(pr),.ppu_valid(init_done", ".address_change(core.native_addr_write),.pattern_data(pq),.ppu_read(pr),.ppu_valid(init_done")
            if tenchi in ("candidate","rows"):
                # Replay the same core on both collectors with identical release/ownership.
                old_inst=collector[collector.index("nes_native_frame201 #"):collector.index("always @(posedge clk)")]
                old_inst=old_inst.replace("nes_native_frame201 #","base_nes_native_frame201 #").replace(" collector("," old_capture(")
                old_inst=old_inst.replace(".release_frame(captured)",".release_frame(old_owned)").replace(".owned(captured)",".owned(old_owned)").replace(".geometry_valid(valid_capture)",".geometry_valid(old_valid)").replace(".errors(errors)",".errors(old_errors)").replace(".active(collector_active)",".active()")
                observe='wire old_owned,old_valid;wire [24:0] old_errors;\n'+old_inst
                tb=tb.replace("integer changes=0",observe+"\ninteger changes=0")
                tb=tb.replace("  colors<=0;", '  $display("CONTROL %0d %0d %h %h",field1060,old_valid,old_errors,old_capture.patch_errors);\n  colors<=0;')
                tb=tb.replace("field1060==19","fields1071>=8 || field1060==50")
                tb=tb.replace("integer changes=0","integer fields1071=0; integer changes=0")
                tb=tb.replace("  colors<=0;","  if($countones(colors)>=3)fields1071++;\n  colors<=0;")
                pixel_check=(ROOT/"tests/nes-functional/tenchi_title1071.svh").read_text()
                tb=tb.replace('reg [7:0] mask_sample;', 'reg [7:0] mask_sample;\n'+pixel_check)
            start=original.index('    $display("GEOMETRY ')
            dump=original[start:original.index('   end',start)].replace("proof_frame","field1060")
            tb=tb.replace("  colors<=0;", "  if(valid_capture && $countones(colors)>1)begin\n"+dump+" end\n  colors<=0;")
        if bombliss:
            output=current/"opening"
            tb=tb.replace("wait(field1060==32)", "wait(field1060==18)")
            tb=tb.replace("integer changes=0", "integer colored=0; integer changes=0")
            tb=tb.replace("  colors<=0;", """  if($countones(colors)>1 && mask_sample==8'h1a)begin
    if(valid_capture!==1 || errors!==0 || collector.patch_errors!==0)$fatal(1,"colored field not captured");
    colored++;
  end
  colors<=0;""")
            tb=tb.replace('$display("PASS opening capture trace")','if(colored<2)$fatal(1,"missing rendered fields"); $display("PASS opening captured %0d colored fields",colored)')
        if title_fix and not bombliss:
            check=(ROOT/"tests/nes-functional/zelda2_title_check1065.svh").read_text()
            start=original.index('    $display("GEOMETRY ')
            dump=original[start:original.index('   end',start)].replace("proof_frame","field1060")
            check=check.replace("   accepted_titles++;","   accepted_titles++;\n"+dump)
            tb=tb.replace("integer changes=0", check+"\ninteger changes=0")
            tb=tb.replace("wait(field1060==32)", "wait(field1060==24)")
            tb=tb.replace('$display("PASS opening capture trace")', 'if(!accepted_titles || rejected_titles)$fatal(1,"title fields valid=%0d rejected=%0d",accepted_titles,rejected_titles); $display("PASS opening capture trace")')
        if user_slot and m in (10,190):
            from replay_cart1087 import physical_slot
            tb=physical_slot(m,user_slot,tmp,tb,original,raw)
        elif user_slot:
            import struct
            from prepare_ff12_1066 import OUT as output
            assert sxrom
            data=user_slot.read_bytes()
            h=struct.unpack_from("<9I",data)
            assert h[:6]==(0x5353454e,1,checksums[1],prg_bytes,1,words*8)
            assert len(data)==36+h[5] and h[7:]==(zlib.crc32(data[36:]),zlib.crc32(data[:32]))
            (tmp/"user.hex").write_text("".join(f"{v:016x}\n" for v, in struct.iter_unpack("<Q",data[36:])))
            spi=(ROOT/"tests/nes-functional/ff3_spi_tb.sv").read_text()
            packet=spi[spi.index(" reg [7:0] tx[13]"):spi.index(" endtask",spi.index("task automatic packet"))+8]
            packet=packet.replace("if(j>0 && !selected)", "if(checking && j>0 && !selected)").replace("if(rx[12]!==crc)", "if(checking && rx[12]!==crc)")
            task=original[original.index(" task automatic check_resumed_cpu"):original.index(" reg [5:0] reference_pixels")]
            tb=tb[:tb.index(" always @(posedge clk) begin\n   ack<=0;")]+task+(ROOT/"tests/nes-functional/sxrom_slot1066.svh").read_text().replace("@PACKET@",packet)+"\nendmodule"
            tb=tb.replace("reg reset=1, pause_req=0, save_req=0, load_req=0;", "reg reset=1; wire pause_req,save_req,load_req,boot_hold;")
            tb=tb.replace("wire selected,miso,boot_hold;", "wire selected,miso;").replace("reg [63:0] get;", "wire [63:0] get;").replace("reg ack=0;", "wire ack;")
            tb=tb.replace(".reset_nes(core_reset)",".reset_nes(core_reset||boot_hold)").replace(".cold_reset(core_reset)",".cold_reset(core_reset||boot_hold)")
        (tmp/"tb.sv").write_text(tb)
        (tmp/"imports.sv").write_text("import regs_savestates::*;")
        def tool(name,*args):
            p=output/f"resume-{'sxrom' if sxrom else m}-{name}.log"
            with p.open("w") as out:
                timeout=7200 if physical or vrc_spi or vrc_pins else 2400 if voyage and opening else 1800 if metal_title or slot_route or tenchi else 900
                result=subprocess.run([BIN/(name+".exe"),*args],cwd=tmp,stdout=out,stderr=subprocess.STDOUT,timeout=timeout)
            log=p.read_text(errors="replace")
            if result.returncode or "** Error" in log or "** Fatal" in log:raise RuntimeError(log[-1500:])
            return log
        tool("vlib","work")
        qsf=(board/"board.qsf").read_text()
        tool("vcom","-2008",*[board/n for n in re.findall(r"^set_global_assignment -name VHDL_FILE (rtl/\S+)",qsf,re.M)])
        files=re.findall(r"^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)",qsf,re.M)
        files += ["cart_nrom.sv","nes_probe.sv","nes_local_memory.sv","nes_native_ciram165.sv","nes_checkpoint_memory.sv"]
        if sxrom=="wide":files.append("nes_chr_snapshot.sv")
        if voyage:files.append("nes_exrom_voyage1073.sv")
        if castle_slot or opening or metal_title or vrc_slot:
            files += ["nes_native_compact181.sv","nes_native_planes165.sv","nes_native_raster181.sv","nes_patch_capture181.sv","nes_patch_rows181.sv","nes_native_frame201.sv"]
        if mixed_boot or physical:files+=["nes_rom_service.sv","nes_native_arbiter165.sv","nes_rom_physical.sv"]
        if (user_slot and m not in (10,190)) or vrc_spi:files.append("nes_checkpoint_spi.sv")
        if tenchi in ("candidate","rows"):
            from prepare_sxrom1065 import BOARD as control
            modules=[n[:-3] for n in files if n.startswith(("nes_native_compact","nes_native_planes","nes_native_raster","nes_patch_capture","nes_patch_rows","nes_native_frame"))]
            pattern=re.compile(r"\b(?:"+"|".join(modules)+r")\b")
            for module in modules:
                base=tmp/("base_"+module+".sv")
                base.write_text(pattern.sub(lambda v:"base_"+v.group(),(control/(module+".sv")).read_text()))
                files.append(base)
        tool("vlog","-mfcu","-sv","+define+FF3_FITTED",board/files[0],"imports.sv",*[board/n for n in files[1:]],"tb.sv")
        expected="# PASS VRC6 physical slot" if vrc_slot else "# PASS Voyage physical slot" if voyage_slot else "# PASS slot edge" if slot_edge else "# PASS metal slot" if slot_route else "# PASS mixed boot" if mixed_boot else "# PASS physical slot" if user_slot else "# PASS opening" if opening or metal_title else "# PASS castle" if castle_slot else "# PASS cartridge CPU resume"
        assert expected in tool("vsim","-c","-L","altera_mf_ver","-suppress","3009","ff3_checkpoint_tb",*(["+walk_down"] if castle_slot else []),"-do","onerror {quit -code 1}; run -all; quit -f")
        if vrc_pins:
            from shutil import copyfile
            copyfile(tmp/'pins.txt',output/'pins.txt')
        if voyage_slot:
            picture=(tmp/'slot.pic').read_bytes()
            assert len(picture)==2*256*240
            (output/'slot.pic').write_bytes(picture)



if __name__=="__main__":
    import sys
    for mapper in sys.argv[1:]:run(int(mapper))
