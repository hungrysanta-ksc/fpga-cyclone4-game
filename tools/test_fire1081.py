"""Compare Fire Emblem's reference routes, target RTL boot and linked ARM output."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from probe_mmc1_1063 import MESEN, ROOT
from check_ff3_checkpoint_rtl import BIN

OUT = ROOT.parent/'probes/nes-fire1081'
ROM = Path.home()/'Downloads/test/Fire Emblem v43 (K).nes'
TESTS = ROOT/'tests/nes-functional'


def reference(interactive=False, chapter_trace=False):
    output = OUT
    if chapter_trace:
        output = OUT / 'chapter'
    elif interactive:
        output = OUT / 'start-route'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fire-mesen-') as directory:
        work = Path(directory)
        script = work / 'fire.lua'
        settings = [f'ROOT={json.dumps(work.as_posix())}',
                    f'PLAY={str(interactive).lower()}',
                    f'TRACE={str(chapter_trace).lower()}']
        script.write_text('\n'.join(settings) + '\n' + (TESTS/'fire1081.lua').read_text())
        with (output/'mesen.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',script,ROM,'--timeout=180',
                            '--doNotSaveSettings','--enableStdout','--nes.autoConfigureInput=false',
                            '--nes.port1.type=NesController','--debug.scriptWindow.allowIoOsAccess=true',
                            '--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+directory],
                           cwd=work,stdout=log,stderr=subprocess.STDOUT,timeout=210,check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW,
                           env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'))
        for p in [*work.glob('*.ppm'), *work.glob('*.chr'), work/'mesen-fields.tsv']:
            shutil.copyfile(p,output/p.name)
    rows=(output/'mesen-fields.tsv').read_text().splitlines()
    if chapter_trace:
        assert rows[-1].split()[:3]==['600','11','cab15c53']
        print(rows[-1])
        return
    fields={int(n): (int(colors), digest) for n,colors,digest,_ in
            (row.split() for row in rows if row[0].isdigit())}
    # Visually identified on this cart: first map, chapter dialogue and unit status,
    # or the unassisted sword, Korean text, title and cavalry demonstration.
    expected=({300:'5fa4d215',600:'cab15c53',3600:'697593e2'} if interactive else
              {600:'11bae25a',900:'ec09c08c',1500:'7b8d220d',1800:'3beb91ba'})
    for frame,digest in expected.items():
        assert fields[frame][1]==digest, (frame,fields[frame])
    pad,polled,reads,ones=rows[-2].split()
    assert pad=='PAD' and int(polled)>=3500 and int(reads)>25000
    assert not interactive or int(ones)>1500
    end,total,rom,ram,banks,writes,irqs=rows[-1].split()
    assert end=='END' and int(total)==3600 and min(int(rom),int(ram))>100
    assert int(banks)>=(11 if interactive else 5) and int(writes)>35000 and int(irqs)==0
    print(rows[-1])


def boot(board=OUT/'board', raw=None, output=OUT, adapt=None, extra=()):
    if raw is None:
        raw=ROM.read_bytes()
        assert zlib.crc32(raw)==0x885f3408 and len(raw)==16+524288+131072
    orig=(TESTS/'ff3_checkpoint_tb.sv').read_text()
    # Keep the upstream core, local RAM, stream backpressure and CPU comparison
    # from the checkpoint harness. Supply this cartridge's PRG and CHR lengths.
    tb=orig[:orig.index(' wire [191:0] live_mapper')]+orig[orig.index(' // File indices'):orig.index(' task automatic battery_byte')]
    tb+=orig[orig.index(' task automatic check_resumed_cpu'):orig.index(' reg [5:0] reference_pixels')]
    tb=tb.replace('WORDS=2658','WORDS=2146').replace(' reg [7:0] prg[',' reg [7:0] pattern[0:131071]; reg [7:0] prg[')
    tb=tb.replace(".external_ppu_data(8'hff)",".external_ppu_data(pattern[pa[16:0]])")
    tb=tb.replace(' nes_probe core(', " nes_probe core(.cart_ppu_ready(1'b1),.cart_cpu_ready(1'b1),")
    collector=(TESTS/'dq4_castle1060.svh').read_text().split('always @(posedge clk) if(measuring1060 && ce && line_no>=7')[0]
    collector=collector.replace("init_done && pa[21:13]==9'h100","init_done && pa[21:18]==4'h8")
    geometry=orig[orig.index('    $display("GEOMETRY '):].split('   end')[0].replace('proof_frame','field1060')
    tb+=collector+(TESTS/'fire1081.svh').read_text().replace('@GEOMETRY@',geometry)+'\nendmodule'
    with tempfile.TemporaryDirectory(prefix='fire1081-sim-') as directory:
        work=Path(directory)
        if adapt:
            tb=adapt(tb)
        (work/'tb.sv').write_text(tb)
        (work/'imports.sv').write_text('import regs_savestates::*;')
        (work/'prg.bin').write_bytes(raw[16:16+524288])
        (work/'chr.bin').write_bytes(raw[16+524288:])
        def tool(name,*args):
            log=output/('boot-'+name+'.log')
            with log.open('w') as f:
                ret=subprocess.run([BIN/(name+'.exe'),*args],cwd=work,stdout=f,stderr=subprocess.STDOUT,timeout=5400)
            text=log.read_text(errors='replace')
            if ret.returncode or '** Error' in text or '** Fatal' in text:
                raise RuntimeError(text[-1800:])
            return text
        qsf=(board/'board.qsf').read_text()
        tool('vlib','work')
        tool('vcom','-2008',*[board/n for n in re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)])
        files=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        files+='cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_native_compact181.sv nes_native_planes165.sv nes_native_raster181.sv nes_patch_capture181.sv nes_patch_rows181.sv nes_native_frame201.sv'.split()
        tool('vlog','-mfcu','-sv','+define+FF3_FITTED',board/files[0],'imports.sv',*[board/f for f in files[1:]+list(extra)],'tb.sv')
        assert 'PASS Fire Emblem' in tool('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb','-do','onerror {quit -code 1}; run -all; quit -f')


def pixels():
    from check_ff3_backdrop1046 import captured,check
    from check_tenchi1071 import colors,inspect_plans
    log=OUT/'boot-vsim.log'
    rows=log.read_text(errors='replace')
    assert '# PASS Fire Emblem' in rows
    ref=(OUT/'ref-60.ppm').read_bytes().split(b'\n',3)[3]
    target=colors(ref)
    result={}
    for f,geometry in captured(log):
        src=bytes.fromhex(re.search(rf'^# SOURCE {f} ([0-9a-f]+)$',rows,re.M)[1])
        raw=bytes.fromhex(re.search(rf'^# RAM {f} ([0-9a-f]+)$',rows,re.M)[1])
        assert len(raw)==4096
        pattern=ROM.read_bytes()[16+524288:]+raw
        ids={}
        # Mesen and the FPGA expose different palette encodings. Normalize
        # colors only for their comparison; the linked ARM must match the
        # original six-bit PPU color at every position.
        assert bytes(ids.setdefault(p,len(ids)) for p in src)==target
        for mode in ('debug','release'):
            report=check(OUT/mode/'link/src', [], [(f,geometry)], board=0x8e,
                         inspect_frame=inspect_plans({f:src},pattern))[f]
            assert report['reconstructed_mismatches']==0
            result.setdefault(mode,{})[f]=report
    assert len(result['debug'])==2
    (OUT/'boot-pixels.json').write_text(json.dumps(result,indent=2))
    cart = OUT/'board/cart_nrom.sv'
    assert cart.stat().st_mtime_ns <= (OUT/'boot-vlog.log').stat().st_mtime_ns <= log.stat().st_mtime_ns
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    links = {mode: OUT/mode/'link/src/obj-nes-100' for mode in ('debug','release')}
    evidence = {'cart_nrom_sha256': sha(cart), 'boot_log_sha256': sha(log),
                'firmware_sha256': {mode: sha(link/'firmware.stm') for mode,link in links.items()},
                'elf_sha256': {mode: sha(link/'sd2snes.elf') for mode,link in links.items()},
                'fields': sorted(result['debug'])}
    (OUT/'boot-pixels-inputs.json').write_text(json.dumps(evidence,indent=2)+'\n')


if __name__=='__main__':
    commands = {'reference': reference, 'start-route': lambda: reference(interactive=True),
                'chapter-trace': lambda: reference(interactive=True,chapter_trace=True),
                'boot': boot, 'pixels': pixels}
    commands[sys.argv[1]]()
