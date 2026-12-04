"""Run the supplied Voyage image on the board NES CPU/PPU and compare its cartridge pins."""
import re
import sys
import subprocess
import tempfile
import zlib
from pathlib import Path

from check_ff3_checkpoint_rtl import BIN
from prepare_voyage1073 import board
from probe_exrom1072 import GAMES, OUT as TRACE, ROOT, probe

OUT = ROOT.parent / 'probes/nes-exrom1073'
TESTS = ROOT/'tests/nes-functional'


def simulate(target=None, report=OUT, physical_samples=4096):
    report.mkdir(exist_ok=True)
    if not (TRACE/'voyage.trace').exists():
        probe('voyage')
    name,crc = GAMES['voyage']
    raw = (Path.home()/'Downloads/test'/name).read_bytes()
    assert zlib.crc32(raw)==crc and len(raw)==16+0x140000
    target=board() if target is None else target
    with tempfile.TemporaryDirectory(prefix='mmc5-voyage-') as name:
        work=Path(name)
        (work/'prg.bin').write_bytes(raw[16:16+0x100000])
        (work/'chr.bin').write_bytes(raw[16+0x100000:])
        (work/'imports.sv').write_text('import regs_savestates::*;')
        def call(name, *args, label=None):
            log=report/((label or name)+'.log')
            with log.open('wb') as out:
                result=subprocess.run([BIN/(name+'.exe'),*args],cwd=work,stdout=out,stderr=subprocess.STDOUT,timeout=2400)
            s=log.read_text(errors='replace')
            if result.returncode or '** Fatal' in s or '** Error' in s:
                raise RuntimeError(s[-2500:])
            return s
        call('vlib','work')
        qsf=(target/'board.qsf').read_text()
        files=re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)
        call('vcom','-2008',*[target/f for f in files])
        files=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        files=[target/f for f in files]
        bench=(TESTS/'ff3_checkpoint_tb.sv').read_text()
        # Use the production CPU/PPU wiring with an independently addressed external ROM.
        # The second PRG RAM chip occupies the socket freed by the absence of CHR RAM.
        body=bench[bench.index(' nes_probe core('):bench.index(' always @(posedge clk) begin\n   ack<=0;')]
        body=body.replace('nes_probe core(', "nes_probe core(.cart_cpu_ready(1'b1),.cart_ppu_ready(1'b1),")
        body=body.replace("prg[ca[18:0]]", "prg[ca[19:0]]")
        body=body.replace(".external_ppu_data(8'hff)", ".external_ppu_data(pattern[pa[17:0]])")
        bench=bench[:bench.index(' wire [191:0] live_palette;')]+(TESTS/'voyage_boot1073.svh').read_text().replace('@CORE@',body)
        bench=bench.replace('prg[0:524287]','prg[0:1048575]')
        (work/'tb.sv').write_text(bench)
        call('vlog','-mfcu','-sv',files[0],'imports.sv',*files[1:],target/'nes_exrom_voyage1073.sv',
             target/'cart_nrom.sv',target/'nes_probe.sv',*[target/f for f in ('nes_local_memory.sv','nes_native_ciram165.sv')],target/'nes_checkpoint_memory.sv',
             TESTS/'voyage_pins1073.sv','tb.sv')
        if sys.argv[1:]==["--physical"]:
            # Common circuit stimulus uses the 22/168 MHz board clocks and competing
            # background fills. Every consumed byte is compared with its logical ROM index.
            common=(TESTS/'mixed_boot1068.svh').read_text()
            common=common.replace('wire [7:0] cpu_rom_data,ppu_rom_data;', '').replace('wire cpu_valid,ppu_valid,safe','wire safe')
            common=common.replace('RAM_BASE',"22'h3fffff").replace('RAM_SIZE','0')
            common=common.replace('prg[p[18:0]]','prg[p[19:0]]').replace('prg[ca[18:0]]','prg[ca[19:0]]')
            common=common.replace('ca<524288','ca<1048576')
            common=common.replace('if(!ppu_valid || ppu_rom_data!==pattern[pa[17:0]])',
                     'if(!ppu_valid || $isunknown(pa) || ppu_rom_data!==pattern[pa[17:0]])')
            common=common.replace('CHR sample %h line=%d dot=%d",pa,line_no,dot',
                     'CHR sample %h line=%d dot=%d tile=%h meta=%h ext=%b",pa,line_no,dot,core.core.multi_mapper.extension.tile_cell,core.core.multi_mapper.extension.metadata,core.core.multi_mapper.extension.extended_bg')
            common=common.replace('repeat(4000000)','repeat(24000000)')
            common=common.replace('cpu_samples<1000 || grants==0','cpu_samples<1000 || ppu_samples<4096 || grants<1000')
            common=common.replace('ppu_samples>=4096', f'ppu_samples>={physical_samples}').replace('ppu_samples<4096', f'ppu_samples<{physical_samples}')
            head=bench.split(' integer fields=')[0]
            head=head.replace('#5 clk=!clk','#22.727 clk=!clk')
            head=head.replace(' nes_probe core(', ' wire cpu_valid,ppu_valid; wire [7:0] cpu_rom_data,ppu_rom_data;\n nes_probe core(')
            head=head.replace(".cart_cpu_ready(1'b1),.cart_ppu_ready(1'b1)",".cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid)")
            head=head.replace('.external_cpu_data(prg[ca[19:0]])','.external_cpu_data(cpu_rom_data)')
            head=head.replace('.external_ppu_data(pattern[pa[17:0]])','.external_ppu_data(ppu_rom_data)')
            (work/'physical.sv').write_text(head+' integer fd,n;\n'+common+'\nendmodule\n')
            call('vlog','-sv',*[target/f for f in ('nes_rom_service.sv','nes_native_arbiter165.sv','nes_rom_physical.sv')],'physical.sv',label='physical-vlog')
            result=call('vsim','-c','-L','altera_mf_ver','ff3_checkpoint_tb','-do','onerror {quit -code 1}; run -all; quit -f',label='physical')
            assert 'PASS mixed boot' in result
            return
        def sim(top,label,*args):
            s=call('vsim','-c','-L','altera_mf_ver','-suppress','3009',top,*args,'-do',
                   'onerror {quit -code 1}; run -all; quit -f',label=label)
            assert '# PASS' in s
        (work/'pins.trace').write_bytes((TRACE/'voyage.trace').read_bytes())
        sim('voyage_pins1073','pins','+trace=pins.trace')
        pins=(TESTS/'ff3_load_count_tb.sv').read_text().replace('[19:0] count','[20:0] count').replace('#150ms','#250ms')
        (work/'load.sv').write_text(pins)
        readback=(TESTS/'readback1071_tb.sv').read_text().replace('[19:0]','[20:0]').replace('393216','1310720').replace('262144','1048576')
        (work/'readback.sv').write_text(readback)
        call('vlog','-sv','+define+TEST_MIXED_PINS',target/'nes_rom_loader.sv',target/'nes_rom_boot.sv',target/'nes_rom_physical.sv','load.sv','readback.sv',label='load-vlog')
        sim('readback1071_tb','readback')
        sim('ff3_load_count_tb','load','-gBYTES=1310720','-gPRG_BYTES=1048576')
        sim('ff3_checkpoint_tb','boot')
        (report/'core.pixels').write_bytes((work/'core.pixels').read_bytes())

if __name__=='__main__':
    if sys.argv[1:]==["--resume"]:
        from test_cart_resume1059 import run
        run(5, voyage=True)
    else:
        simulate()
