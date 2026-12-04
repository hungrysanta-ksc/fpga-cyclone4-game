"""Verify the folded register over the physical checkpoint SPI pins."""
import subprocess
import tempfile
from pathlib import Path

from check_ff3_checkpoint_rtl import BIN
from prepare_voyage1073 import ROOT, replace
from prepare_voyage1077 import OUT

def run():
    board=OUT/'board'
    tb=(ROOT/'tests/nes-functional/ff3_spi_tb.sv').read_text()
    tb=replace(tb,' wire [63:0] stream_read;', ''' wire state_push;
 wire [7:0] state_byte;
 reg [63:0] mock_shift;
 always @(posedge clk) if(state_push) mock_shift<={state_byte,mock_shift[63:8]};
 wire [63:0] stream_read;''')
    tb=replace(tb,'.stream_write(LINK?link_word:stream_write)',
               '.stream_write(LINK?link_word:(stream_rnw?mock_shift:stream_write))')
    tb=replace(tb,'savestates walker(.clk(clk)', 'savestates walker(.state_push(state_push),.state_byte(state_byte),.clk(clk)')
    for old,new in [('2657','2784'),('2658','2785'),('2659','2786'),('5316','5570'),
                    ('14c400000000','15c200000000'),('link_commits!=60','link_commits!=57'),
                    ('ram_writes!=20744','ram_writes!=21760')]:
        assert old in tb
        tb=tb.replace(old,new)
    # Polls, stale word data, and battery traffic between completed words
    # cannot change the retired register. An acknowledged retry must overwrite every byte.
    tb=replace(tb,'  @(negedge clk);restored=1;', '''  packet(0,0,~64'd0);packet(6,0,~64'd0);packet(8,0,~64'd0);
  if(stream_read!==64'hdeadbeef11223344)$fatal(1,"idle transfer overwrote register");
  @(negedge clk);restored=1;''')
    with tempfile.TemporaryDirectory(prefix='voyage-word-') as name:
        work=Path(name)
        (work/'tb.sv').write_text(tb)
        def call(tool,args,log):
            proc=subprocess.run([BIN/(tool+'.exe'),*args],cwd=work,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,timeout=600)
            (OUT/(log+'.log')).write_bytes(proc.stdout)
            if proc.returncode or b'** Fatal' in proc.stdout or b'** Error' in proc.stdout:
                raise RuntimeError(proc.stdout[-1400:].decode(errors='replace'))
            return proc.stdout
        call('vlib',['work'],'stream-lib')
        call('vcom',['-2008',board/'rtl/bus_savestates.vhd',board/'rtl/savestates.vhd'],'stream-vcom')
        call('vlog',['-sv',board/'nes_checkpoint_spi.sv',board/'nes_run_observer134.sv','tb.sv'],'stream-vlog')
        for label,args in [('guards',[]),('boot',['-gBOOT=1']),('linked',['-gLINK=1'])]:
            log=call('vsim',['-c',*args,'ff3_spi_tb','-do','onerror {quit -code 1}; run -all; quit -f'],'stream-'+label)
            assert b'PASS' in log

if __name__=='__main__':
    run()
