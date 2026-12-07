"""Replay the MMC5 STOP snapshot through both clock alignments."""
from prepare_cart1156 import OUT,PRIOR,rom
from bus_cart1156 import testbench,TESTS,BIN
from pathlib import Path
import re,subprocess,tempfile,struct


def recorded(stop,frames):
    from decode_cart1155 import decode
    def pair(off):
        hi,lo=struct.unpack_from('<II',stop,off)
        return (hi<<32)|lo
    assert len(stop)==328 and stop[20:23]==bytes((4,3,1)) and stop[41]==2
    ctx,ppu=pair(12),pair(24)
    assert (ctx,ppu)==(0xb202cc2016262003,0x01b5a800400c0c0e)
    run=decode(frames)
    assert run['generation']==565 and run['frames']==545 and not run['failed']
    return dict(context=f'{ctx:016x}',ppu=f'{ppu:016x}',line=ppu>>55,dot=(ppu>>46)&511,
                busy=ctx>>62&1,ready=ctx>>60&1,prior=hex(ctx>>25&0x3fffff),
                demand=hex(ctx&0x1ffffff),logical=hex(ppu>>18&0x3fff),run=run)

def transitions():
    mode=upper=None
    cells={}
    n=0
    for _,a,v in struct.iter_unpack('<HHB',(OUT.with_name('nes-cart1154')/'zrev.ports').read_bytes()):
        if a==0x5104:mode=v
        if a==0x5130:upper=v
        if 0x5c00<=a<0x6000:
            if mode==upper==1 and cells.get(a)==0x21 and v&63==0x22:n+=1
            cells[a]=v&63
    return n

def edge(board):
    tb=testbench(board)
    tb=tb[:tb.index('integer denied_index')]+(TESTS/'cart1156_edge.svh').read_text()+"\nendmodule"
    tb=tb.replace('always #2.976 memclk=~memclk;',
        'initial begin if($test$plusargs("phase2")) #2.9; forever #2.976 memclk=~memclk; end')
    with tempfile.TemporaryDirectory(prefix="edge1156-") as temp:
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
    for root in (PRIOR,OUT):edge(root/'m5z')
