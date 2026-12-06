"""Replay the Taito STOP snapshot through both clock alignments."""
from prepare_cart1141 import OUT,PRIOR,rom
from replay_cart1088 import bench,TESTS,BIN
from pathlib import Path
import re,subprocess,tempfile,struct,zlib

def decode_stop(data):
    # nes_run136 stores the high word first, little endian within each word.
    assert len(data)==328 and data[20:23]==bytes((4,3,1)) and data[32]==1 and data[41]==2
    def pair(offset):
        hi,lo=struct.unpack_from('<II',data,offset)
        return (hi<<32)|lo
    ctx,ppu=pair(12),pair(24)
    assert (ctx,ppu)==(0xe301405dc4202ee2,0x7bce12003b8b8bfc)
    return dict(line=ppu>>55,dot=(ppu>>46)&511,bg=(ppu>>45)&1,sprite=(ppu>>44)&1,
                rendering=(ppu>>43)&1,logical=hex((ppu>>18)&0x3fff),age=(ctx>>47)&255,
                pending=hex((ctx>>25)&0x3fffff),demand=hex(ctx&0x1ffffff),response=(ctx>>59)&1)


def hardware():
    rows={}
    for index,key in enumerate(('don','don2'),1):
        def read(kind,ext):
            return (Path.home()/'Downloads'/f'nes-{kind}-debug1140-돈도코돈{index}.{ext}').read_bytes()
        result=dict(x.split('=',1) for x in read('game-last','txt').decode().split())
        times={m[1]:int(m[2]) for m in re.finditer(r'stage=(DISPLAY_NEXT|DISPLAY_STOPPED).*?elapsed_ms=(\d+)',read('progress','txt').decode())}
        stop=read('stop','bin')
        frame=read('frame','bin')
        assert len(stop)==328 and not any(frame[8:]) and len(frame)==7616
        assert int(result['crc'],16)==zlib.crc32(rom(key).read_bytes())
        assert result['stop']==result['base']==result['start']=='1'
        assert int(result['err'])==(4 if index==2 else 0)
        rows[key]=dict(ms=times['DISPLAY_STOPPED']-times['DISPLAY_NEXT'],frames=int(result['frames']),
                       generation=int(result['gen']),err=int(result['err']),rom=int(result['rom']),
                       stop=1,base=1,frame_samples=0)
        if index==2:
            rows[key].update(decode_stop(stop))
            assert rows[key]['pending']==rows[key]['demand']=='0x202ee2'
            assert (struct.unpack_from('<I',stop,24)[0]>>5)&31==16
    return rows

def edge(board):
    tb=bench(board,True)
    tb=tb[:tb.index("integer cpu_reads=0,")]+(TESTS/"cart1141_edge.svh").read_text()+"\nendmodule"
    tb=tb.replace('always #2.976 memclk=~memclk;',
        'initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=~memclk; end')
    tb=tb.replace("nes_probe core(","nes_probe core(.taito_config(2'b10),.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),")
    tb=tb.replace("pattern[0:131071]","pattern[0:262143]")
    with tempfile.TemporaryDirectory(prefix="edge1141-") as temp:
        w=Path(temp)
        (w/'tb.sv').write_text(tb)
        (w/'imports.sv').write_text("import regs_savestates::*;")
        (w/'prg.bin').write_bytes(rom('don2').read_bytes()[16:16+131072])
        (w/'chr.bin').write_bytes(rom('don2').read_bytes()[16+131072:])
        def tool(n,*args):
            log_key='edge-'+board.parent.name+('-phase2' if '+phase2' in args else '')
            path=OUT/f'{log_key}-{n}.log'
            with path.open('wb') as fp:
                result=subprocess.run([BIN/(n+'.exe'),*args],cwd=w,stdout=fp,stderr=subprocess.STDOUT,timeout=1800)
            s=path.read_text(errors='replace')
            assert not result.returncode and '** Error' not in s and '** Fatal' not in s,s[-600:]
            return s
        qsf=(board/'board.qsf').read_text()
        tool('vlib','work')
        tool('vcom','-2008',*[board/n for n in re.findall(r'^set_global_assignment -name VHDL_FILE (rtl/\S+)',qsf,re.M)])
        files=re.findall(r'^set_global_assignment -name SYSTEMVERILOG_FILE ((?:rtl|sys)/\S+)',qsf,re.M)
        files+='cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv'.split()
        tool('vlog','-mfcu','-sv','+define+FF3_FITTED',board/files[0],'imports.sv',*[board/n for n in files[1:]],'tb.sv')
        for phase in ('+phase1','+phase2'):
            variant='+fixed' if board.parent==OUT else '+baseline'
            log=tool('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb',phase,variant,'-do','onerror {quit -code 1}; run -all; quit -f')
            assert 'PASS PPUDATA deadline matrix' in log

if __name__=='__main__':
    for root in (PRIOR,OUT):edge(root/'t48x')
