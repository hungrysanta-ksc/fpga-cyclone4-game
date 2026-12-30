# SPDX-License-Identifier: MIT
"""Bind the real MXR ROM and SPI endpoints to the same restored CPU.

Run megami1456.ps1 first for the restored-core base and immutable 1456 source
tree. The 1457 tree is the corresponding Quartus input, not a fitted netlist.
During boot hold no tile fill, display lease or input capture is active, so
reader_drained204 reduces to the actual arbiter's fill_idle. ROM samples are
provided on the external PSRAM pins. We do not stub out reader responses.
"""
import json,re,struct,subprocess,sys,tempfile
from pathlib import Path
from port1457 import BOARD,OUT,source,BIN,TESTS,slot,test
from megami1456 import raw

def bench(board):
    live=(board/'nes_live_joint.sv').read_text()
    gated='.rom_ready(rom_ready && !state_sleep)' in live
    assert gated or '.rom_ready(rom_ready),.rom_request(rom_request)' in live
    t=(source/'tb.sv').read_text().split(' always @(posedge clk) begin\n   ack<=0;')[0]
    assert 'core_reset' in t and 'ack<=0' not in t
    t=t.replace('reg pause_req=0,save_req=0,load_req=0,boot_hold=1;', 'wire pause_req,save_req,load_req,boot_hold;')
    t=t.replace('reg [63:0] get;', 'wire [63:0] get;').replace('reg ack=0;','wire ack;')
    assert t.count('.rom_ready(core_ready)') == 1
    if gated:
        t=t.replace('.rom_ready(core_ready)', '.rom_ready(core_ready && !sleeping)')
    t+='\n'+Path(__file__).with_suffix('.sv').read_text()
    p=(TESTS/'ff3_spi_tb.sv').read_text()
    p=p[p.index(' reg [7:0] tx[13]'):p.index(' task automatic issue(')]
    p=p.replace('ss=0;#100;','ss=0;#2000;').replace('#60;sck=1;#45;','#190.476;sck=1;#0.001;').replace('#15;sck=0;','#190.475;sck=0;')
    p=p.replace('#65;ss=1;#100;','#2000;ss=1;#4000;')
    return t.replace('// PACKET',p).replace('// GATED',f'localparam GATED={int(gated)};')
def run(old):
    board=BOARD if old else OUT.parent/'mxr'
    name='old' if old else 'new'
    tb=bench(board)
    assert f'localparam GATED={int(not old)};' in tb
    (OUT/f'{name}.sv').write_text(tb)
    with tempfile.TemporaryDirectory(prefix='ddscore1457-') as folder:
        w=Path(folder)
        (w/'tb.sv').write_text(tb)
        (w/'prg.bin').write_bytes(raw[16:262160])
        (w/'chr.bin').write_bytes(raw[262160:])
        (w/'imports.sv').write_text('import regs_savestates::*;')
        (w/'slot.hex').write_text(''.join(f'{word:016x}\n' for word, in struct.iter_unpack('<Q',slot)))
        def tool(n,*args):
            out=OUT/f'{name}-{n}.log'
            with out.open('wb') as log:
                subprocess.run([BIN/(n+'.exe'),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT,timeout=1800,check=True)
            text=out.read_text(errors='replace')
            assert '** Fatal' not in text and '** Error' not in text,text[-600:]
            return text
        qsf=(board/'board.qsf').read_text()
        tool('vlib','work')
        tool('vcom','-2008',*[board/n for n in re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)])
        files=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        files+='cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv'.split()
        tool('vlog','-mfcu','-sv','+define+FF3_FITTED',board/files[0],'imports.sv',*[board/n for n in files[1:]],'tb.sv')
        text=tool('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb','-do','onerror {quit -code 1}; run -all; quit -f')
        for line in text.splitlines():
            if line.startswith(('# REPRO ','# PASS ')):print(line,flush=True)
def report():
    logs=[(OUT/f'{prefix}vsim.log').read_text(errors='replace') for prefix in ('old-','new-','')]
    for text in logs:
        assert 'Errors: 0' in text and '** Fatal' not in text
    old,new,spi=logs
    assert (OUT/'old.sv').read_text() == bench(BOARD)
    assert (OUT/'new.sv').read_text() == bench(OUT.parent/'mxr')
    assert re.search(r'READ after=2 addr=07c5a8 idle=1',old)
    assert re.search(r'COLLISION idx=\s*2 ca=007c5a8 idle=0',old)
    assert re.search(r'REPRO failed index\s+2 after\s+2 words, flags=99',old)
    assert 'READ after=' not in new and 'COLLISION' not in new
    assert '# PASS MXR 2146' in new and '# PASS post-resume PPU 57344' in new
    assert '# PASS STOP during pending word 5' in spi and '# PASS DDS 2146 words' in spi
    def timing(log):
        return {index:round(int(ps)*1e-6,6) for index,ps in re.findall(r'# WORD\s+(\d+) ACK\s+\d+ polls\s+\d+ time\s+(\d+)',log)}
    result=dict(slot_payload_bytes=len(slot),spi_mhz=2.625,cs_guard_us=2,
                old=dict(words_accepted=2,transient_address='07c5a8',status='99',refused_index=2,ack_us=timing(old)),
                fixed=dict(words_accepted=2146,transient_reads=0,defined_pixels=57344,ack_us=timing(new),
                           ppu_check='First post-RESUME visible PPU region, lines 8..231, dots 2..257. Each color free of X/Z and no service/arbiter fault. No color dump or pixel equality assertion in this SPI run.'),
                endpoint_only=dict(words_accepted=2146,register_commits=60,ram_bytes=16648,
                                   palette_words=4,reset_with_pending_index=5,ack_us=timing(spi)),
                scope='MXR core and reader with tile fill idle, clocked SPI pins. Standalone endpoint plus VHDL walker checks partial STOP. No SD or physical-console timing.')
    (OUT/'comparison.json').write_text(json.dumps(result,indent=2))
    print('PASS old word 2 rejection and gated full load, RESUME, first picture, endpoint STOP')
if __name__=='__main__':
    if '--report' not in sys.argv:
        run(True)
        run(False)
        test()
    report()
