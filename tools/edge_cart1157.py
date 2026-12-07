"""Replay the MMC5 STOP snapshot through both clock alignments."""
from prepare_cart1157 import OUT,PRIOR,rom
from bus_cart1156 import testbench,TESTS,BIN
from pathlib import Path
import re,subprocess,tempfile,struct


def edge(board):
    tb=testbench(board)
    tb=tb[:tb.index('integer denied_index')]+(TESTS/'cart1156_edge.svh').read_text()+"\nendmodule"
    tb=tb.replace('always #2.976 memclk=~memclk;',
        'initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=~memclk; end')
    with tempfile.TemporaryDirectory(prefix="edge1157-") as temp:
        w=Path(temp)
        (w/'tb.sv').write_text(tb)
        (w/'imports.sv').write_text("import regs_savestates::*;")
        (w/'prg.bin').write_bytes(rom('zrev').read_bytes()[16:16+524288])
        (w/'chr.bin').write_bytes(rom('zrev').read_bytes()[16+524288:])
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
        files+='cart_nrom.sv nes_probe.sv nes_local_memory.sv nes_native_ciram165.sv nes_checkpoint_memory.sv nes_checkpoint_spi.sv nes_rom_service.sv nes_native_arbiter165.sv nes_rom_physical.sv nes_exrom_voyage1073.sv'.split()
        tool('vlog','-mfcu','-sv','+define+FF3_FITTED',board/files[0],'imports.sv',*[board/n for n in files[1:]],'tb.sv')
        for phase in ('+phase1','+phase2'):
            variant='+fixed' if board.parent==OUT else '+baseline'
            log=tool('vsim','-c','-L','altera_mf_ver','-suppress','3009','ff3_checkpoint_tb',phase,variant,'-do','onerror {quit -code 1}; run -all; quit -f')
            assert 'PASS background ROM deadline matrix' in log

if __name__=='__main__':
    edge(OUT/'m5z')
