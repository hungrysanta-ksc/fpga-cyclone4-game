"""Restore the user's SH2 slot over the fitted checkpoint interface and inspect the resumed fields."""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from test_fire1081 import BIN, MESEN, OUT as BASE, ROM, TESTS

OUT = BASE.with_name('nes-fire1082')


def reference(slot):
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sh2-ref-') as folder:
        work=Path(folder)
        (work/'slot.bin').write_bytes(slot.read_bytes()[36:])
        script=work/'ref.lua'
        script.write_text('ROOT='+json.dumps(work.as_posix())+'\n'+(TESTS/'fire1082_reference.lua').read_text())
        with (OUT/'slot-reference.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',script,ROM,'--timeout=120','--doNotSaveSettings',
                '--enableStdout','--debug.scriptWindow.allowIoOsAccess=true',
                '--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+folder],
                cwd=work,env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=subprocess.STDOUT,timeout=140,check=True)
        names=[f'dialogue-{i}.ppm' for i in range(1,9)]
        for name in names:
            shutil.copyfile(work/name,OUT/name)


def replay(slot, board, bus=False, full=False, read_edge=False):
    rom = ROM.read_bytes()
    data = slot.read_bytes()
    head = struct.unpack_from('<9I', data)
    assert head[:6] == (0x5353454e, 1, zlib.crc32(rom), len(rom)-16, 1, 2146*8)
    assert len(data) == 36+head[5] and head[7:] == (zlib.crc32(data[36:]), zlib.crc32(data[:32]))
    original = (TESTS/'ff3_checkpoint_tb.sv').read_text()
    tb = original[:original.index(' wire [191:0] live_mapper')]
    tb += original[original.index(' // File indices'):original.index(' always @(posedge clk) begin\n   ack<=0;')]
    tb = tb.replace('WORDS=2658', 'WORDS=2146').replace('reg [7:0] prg[', 'reg [7:0] pattern[0:131071]; reg [7:0] prg[')
    tb = tb.replace(' reg reset=1, pause_req=0, save_req=0, load_req=0;', ' reg reset=1; wire pause_req,save_req,load_req,boot_hold;')
    tb = tb.replace('reg [63:0] get;', 'wire [63:0] get;').replace('reg ack=0;', 'wire ack;')
    tb = tb.replace('.external_ppu_data(8\'hff)', '.external_ppu_data(pattern[pa[16:0]])')
    tb = tb.replace(' nes_probe core(', " nes_probe core(.cart_ppu_ready(1'b1),.cart_cpu_ready(1'b1),")
    tb = tb.replace('.reset_nes(core_reset)', '.reset_nes(core_reset||boot_hold)').replace('.cold_reset(core_reset)', '.cold_reset(core_reset||boot_hold)')
    collector = (TESTS/'dq4_castle1060.svh').read_text().split('always @(posedge clk) if(measuring1060 && ce && line_no>=7')[0]
    tb += collector.replace("init_done && pa[21:13]==9'h100","init_done && pa[21:18]==4'h8")
    spi = (TESTS/'sxrom_slot1066.svh').read_text().split('@PACKET@')[0]
    tb += spi.replace('wire selected,miso,boot_hold;', 'wire selected,miso;')
    packet = (TESTS/'ff3_spi_tb.sv').read_text()
    tb += packet[packet.index(' reg [7:0] tx[13]'):packet.index(' endtask',packet.index(' task automatic packet'))+8]
    geometry = original[original.index('    $display("GEOMETRY '):].split('   end')[0].replace('proof_frame', 'field1060')
    tb += (TESTS/'fire1082_slot.svh').read_text().replace('@GEOMETRY@',geometry)+'\nendmodule'
    if bus:
        # Exercise the reset-to-pause handover with the fitted arbiter and
        # READ16 PSRAM (only the external SRAM chips are modeled).
        tb=tb.replace('always #5 clk', 'always #22.727 clk')
        tb=tb.replace("core(.cart_ppu_ready(1'b1),.cart_cpu_ready(1'b1)", "core(.cart_ppu_ready(ppu_valid || ram_hit),.cart_cpu_ready(cpu_valid)")
        tb=tb.replace('.request_pause(pause_req)', '.request_pause(pause_req && rom_idle)')
        tb=tb.replace('.drained(1\'b1)', '.drained(rom_idle)')
        tb=tb.replace('.external_cpu_data(prg[ca[18:0]])','.external_cpu_data(cpu_rom_data)').replace('.external_ppu_data(pattern[pa[16:0]])','.external_ppu_data(ppu_rom_data)')
        tb=tb.replace('ss=0;#100;', 'ss=0;#300;').replace(';#60;sck=1;#45;', ';#190;sck=1;#150;').replace('#15;sck=0;', '#40;sck=0;').replace('#65;ss=1;#100;', '#200;ss=1;#450;')
        pin=(TESTS/'mixed_boot1068.svh').read_text().split('integer cpu_samples=')[0]
        pin=pin.replace('wire ram_hit=', 'wire rom_idle; localparam RAM_BASE=22\'h220000, RAM_SIZE=4096;\nwire ram_hit=')
        pin=pin.replace('|| ppu_valid ||','|| (ppu_valid || ram_hit) ||').replace(".reset(reset),.native_core_safe", ".reset(core_reset),.native_core_safe")
        pin=pin.replace(".fill_request(!core_reset && !fill_pending)",".fill_idle(rom_idle),.fill_request(1'b0)")
        pin=pin.replace('.reset(reset),.slot(','.reset(core_reset),.slot(')
        live=(board/'nes_live_joint.sv').read_text()
        ready=re.search(r'\.rom_ready\((rom_ready(?: && !state_sleep)?)\),\.rom_request\(rom_request\),\.rom_address',live)[1]
        pin=pin.replace('.rom_ready(core_ready)', '.rom_ready('+ready.replace('rom_ready','core_ready').replace('state_sleep','sleeping')+')')
        pin+='''
reg before_fault=0;
always @(posedge clk)begin
 if(port.operation && (core_req || (request && !port.permitted) || (port.fault && !before_fault)))
    $display("CHECKPOINT word=%0d req=%b pending=%b safe=%b held=%b paused=%b sleeping=%b idle=%b owner=%b cpu=%h ppu=%h core_req=%b core_key=%h rom_error=%d pc=%h be=%h",
      word_index,request,port.pending,port.permitted,pause_req,paused,sleeping,rom_idle,arb.owner,ca,pa,core_req,core_key,code,core.core.prg_addr,be);
 before_fault<=port.fault;
end
'''
        tb=tb.replace(' nes_probe core(', pin+'\n nes_probe core(')
        tb=tb.replace('checking=1;packet(1,0,0);','''checking=1; packet(0,0,0);
 if(rx[1]!==3)$fatal(1,"boot not safely held: %h",rx[1]); packet(1,0,0);''')
        if not full:
            tb=tb.replace('packet(6,word_index,checkpoint[word_index]);','''packet(6,word_index,checkpoint[word_index]);
   if(word_index==4)begin
     if(service_fault || arb_fault)$fatal(1,"fault after PAUSE: %d",code);
     @(negedge clk);reset=1;repeat(8)@(negedge clk);reset=0;
     repeat(44000)@(negedge clk);packet(0,0,0);
     if(rx[1]!==3 || !boot_hold)$fatal(1,"stale partial restore %h",rx[1]);
     $display("PASS physical PSRAM pause, first five words and cold STOP");$finish;
   end''')
            tb=tb.replace('repeat(14500000)', 'repeat(1200000)')
        else:
            tb=tb.replace('$display("PASS SH2 physical slot', '''if(service_fault || arb_fault)$fatal(1,"ROM fault after resuming, code=%d",code);
            $display("PASS SH2 physical slot''')
    if read_edge:
        tb=tb[:tb.index('initial begin\n core.core.ppu.spriteeval.eval_count=0;')]
        tb+=(TESTS/'fire1084_bg_read.svh').read_text()+'\nendmodule'
        tb=tb.replace('always #2.976 memclk=~memclk;',
                      'initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=~memclk; end')
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fire1082-') as folder:
        work = Path(folder)
        (work/'tb.sv').write_text(tb)
        (work/'imports.sv').write_text('import regs_savestates::*;')
        (work/'prg.bin').write_bytes(rom[16:524304])
        (work/'chr.bin').write_bytes(rom[524304:])
        (work/'slot.hex').write_text(''.join(f'{word:016x}\n' for word, in struct.iter_unpack('<Q',data[36:])))
        def run(tool,*args):
            prefix='edge-'+board.parent.name if read_edge else 'full' if full else 'bus' if bus else 'slot'
            phase='-phase2' if '+phase2' in args else ''
            path=OUT/f'{prefix}-{tool}{phase}.log'
            with path.open('wb') as f:
                rc=subprocess.run([BIN/(tool+'.exe'),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=2400)
            log=path.read_text(errors='replace')
            if rc.returncode or '** Error' in log or '** Fatal' in log:
                raise ValueError(log[-2500:])
            return log
        qsf=(board/'board.qsf').read_text()
        run('vlib','work')
        run('vcom','-2008',*[board/n for n in re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)])
        rtl=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        rtl+='cart_nrom.sv nes_probe.sv nes_checkpoint_spi.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_native_compact181.sv nes_native_planes165.sv nes_native_raster181.sv nes_patch_capture181.sv nes_patch_rows181.sv nes_native_frame201.sv'.split()
        if bus:
            rtl+='nes_rom_physical.sv nes_rom_service.sv nes_native_arbiter165.sv'.split()
        sources = {n:hashlib.sha256((board/n).read_bytes()).hexdigest() for n in rtl}
        sources['nes_live_joint.sv']=hashlib.sha256((board/'nes_live_joint.sv').read_bytes()).hexdigest()
        run('vlog','-mfcu','-sv','+define+FF3_FITTED',board/rtl[0],'imports.sv',*[board/n for n in rtl[1:]],'tb.sv')
        if read_edge:
            for phase in ('+phase1','+phase2'):
                variant='+fixed' if 'bg_pattern_read' in (board/'rtl/nes.v').read_text() else '+baseline'
                assert 'PASS background ROM deadline matrix' in run('vsim','-c','-L','altera_mf_ver',
                       '-suppress','3009','ff3_checkpoint_tb',phase,variant,'-do','onerror {quit -code 1}; run -all; quit -f')
            return
        marker='PASS physical PSRAM' if bus and not full else 'PASS SH2 physical slot'
        assert marker in run('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb','-do','onerror {quit -code 1}; run -all; quit -f')
        if full:
            (OUT/'full-inputs.json').write_text(json.dumps(sources,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('slot',type=Path)
    parser.add_argument('--board',type=Path,default=OUT/'board')
    parser.add_argument('--reference',action='store_true')
    parser.add_argument('--bus',action='store_true')
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--read-edge',action='store_true')
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args()
    OUT=args.out.resolve()
    if args.reference:
        reference(args.slot)
    else:
        replay(args.slot,args.board.resolve(),args.bus or args.full or args.read_edge,args.full,args.read_edge)
