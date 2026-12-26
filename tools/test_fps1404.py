# SPDX-License-Identifier: MIT
"""Check delayed cold release, ordinary reload, and a no-input early screen."""
from prepare_fps1404 import *
import test_boards1348 as boards, test_fps1372 as bench
from capture_fps1404 import state
from unittest.mock import patch

def test():
    # Delay boot_hold release past the initial scrub and validate that no
    # CPU ROM read or restored save can leak into the cold boot.
    original=boards.run
    def gate(*args,**kw):
        old=kw['adapt']
        def adapt(s):
            tb=old(s)
            anchor='repeat(4)@(negedge clk);boot_hold=0;tracking=1;'
            assert tb.count(anchor)==1
            return tb.replace(anchor,'''repeat(81920)begin
   @(negedge clk); if(core.rom_cpu_sample || restored || !boot_hold)$fatal(1,"premature release");
 end
 boot_hold=0;tracking=1;''')
        kw['adapt']=adapt
        original(*args,**kw)
    with patch.object(boards,'run',gate):
        boards.cold(RTL,'kuro')
    bench.boundary(RTL)
    from prepare_fps1373 import RTL as old
    shutil.copyfile(old/'kuro-gameplay.bin',RTL/'kuro-gameplay.bin')
    bench.spi.checkpoint(OUT=RTL,CARTS={TREE:bench.CARTS['mx195s']},cart_name=TREE,scene='kuro',words=2146)
    import test_fps1391 as pins
    keys=['u10','u11','u12']
    with patch.object(pins,'state',state),patch.object(sys,'argv',['test','fit01','pins',*keys]):
        pins.measure(RTL,'pins')
if __name__=='__main__':test()
