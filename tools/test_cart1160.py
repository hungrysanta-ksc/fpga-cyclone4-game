from prepare_cart1160 import OUT,RAM
from replay_cart1088 import BIN,TESTS
from pathlib import Path
import tempfile,subprocess,sys,traceback
def run(tag,name,*,root=OUT,tree=None,small=None):
    b=root/(tree or tag)
    with tempfile.TemporaryDirectory() as temp:
        def tool(label,cmd,*args):
            log=root/f'{tag}-{name}-{label}.log'
            with log.open('wb') as fp:
                r=subprocess.run([BIN/(cmd+'.exe'),*args],cwd=temp,stdout=fp,stderr=subprocess.STDOUT,timeout=400)
            text=log.read_text(errors='replace')
            assert not r.returncode and '** Fatal' not in text and '** Error' not in text, text[-600:]
            return text
        tool('lib','vlib','work')
        tb=(TESTS/(name+'.sv')).read_text().replace('@PAIR@',str(int(tag=='z2'))).replace('@WORDS@',str(33505+RAM[tag]//8))
        if small is not None:
            for inst in ('cart_top cart(', 'savestates w('):
                tb=tb.replace(inst,inst+'.mw_small('+small+'),')
        Path(temp,'tb.sv').write_text(tb)
        if name=='walker1160':
            tool('vhd','vcom','-2008',b/'rtl/bus_savestates.vhd',b/'rtl/savestates.vhd')
            files=[b/'cart_nrom.sv',b/'nes_checkpoint_memory.sv',b/'nes_local_memory.sv',b/'nes_native_ciram165.sv']
        elif name=='reply1160':
            from prepare_cart1160 import SRC
            baseline=(SRC/'nes_rom_spi.sv').read_text().replace('module nes_rom_spi_check','module original')
            ref=Path(temp,'original.sv')
            ref.write_text(baseline.replace("snapshot<={8'hb6","snapshot<={8'h"+('b8' if tag=='gaiden' else 'b9')))
            files=[b/'nes_rom_spi.sv',ref]
        elif name=='epoch1160':files=[b/'nes_domain_reset124.sv',b/'nes_source_epoch207.sv']
        elif name=='map1160':
            import struct
            d=(OUT/'ports'/(tag+'.trace')).read_bytes()
            assert struct.unpack('<HHBBh',d[-8:])[:2]==(7212,0)
            with Path(temp,'ports.hex').open('w') as f:
                for frame,a,v,mask,line in struct.iter_unpack('<HHBBh',memoryview(d)[:-8]):
                    assert 0x5100<=a<=0x5206 or 0x2000<=a<0x2008
                    f.write(f'{a:04x}{v:02x}\n')
            files=[b/'cart_nrom.sv']
        else:files=[b/'nes_checkpoint_memory.sv',b/'nes_chr_snapshot.sv']
        tool('compile','vlog','-sv',*files,'tb.sv')
        assert '# PASS ' in tool('vsim','vsim','-c',name,'-do','onerror {quit -code 1};run -all;quit -f')
if __name__=='__main__':
    try:
        for name in sys.argv[1:] or ['reply1160','map1160','epoch1160','shadow1160','walker1160']:
            for tag in RAM:run(tag,name)
    except Exception:
        (OUT/'test-error.log').write_text(traceback.format_exc())
        raise
