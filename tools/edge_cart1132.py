"""Replay the TFROM STOP snapshot through both clock alignments."""
from prepare_cart1132 import OUT,PRIOR,rom
from replay_cart1088 import bench,TESTS,BIN
from pathlib import Path
import re,subprocess,tempfile,struct

def decode_stop(data):
    # nes_run136 stores the high word first, little endian within each word.
    assert len(data)==328 and data[20:23]==bytes((4,3,1)) and data[32]==1 and data[41]==2
    def pair(offset):
        hi,lo=struct.unpack_from('<II',data,offset)
        return (hi<<32)|lo
    ctx,ppu=pair(12),pair(24)
    assert (ctx,ppu)==(0xe20141490820a48c,0x0e3a280042323230)
    return dict(line=ppu>>55,dot=(ppu>>46)&511,bg=(ppu>>45)&1,sprite=(ppu>>44)&1,
                rendering=(ppu>>43)&1,logical=hex((ppu>>18)&0x3fff),age=(ctx>>47)&255,
                pending=hex((ctx>>25)&0x3fffff),demand=hex(ctx&0x1ffffff),response=(ctx>>59)&1)


def edge(board):
    tb=bench(board,True)
    tb=tb[:tb.index("integer cpu_reads=0,")]+(TESTS/"cart1132_edge.svh").read_text()+"\nendmodule"
    tb=tb.replace('always #2.976 memclk=~memclk;',
        'initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=~memclk; end')
    tb=tb.replace("nes_probe core(","nes_probe core(.cart_cpu_ready(cpu_valid),.cart_ppu_ready(ppu_valid),")
    tb=tb.replace("pattern[{p[17:4]","pattern[{p[16:4]")
    with tempfile.TemporaryDirectory(prefix="edge1132-") as temp:
        w=Path(temp)
        (w/'tb.sv').write_text(tb)
        (w/'imports.sv').write_text("import regs_savestates::*;")
        (w/'prg.bin').write_bytes(rom('avengers').read_bytes()[16:16+131072])
        (w/'chr.bin').write_bytes(rom('avengers').read_bytes()[16+131072:])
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
            assert 'PASS background ROM deadline matrix' in log

if __name__=='__main__':
    for root in (PRIOR,OUT):edge(root/'tf')
