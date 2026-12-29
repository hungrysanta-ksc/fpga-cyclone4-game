# SPDX-License-Identifier: MIT
"""Replay identical restored item/boss pins, then exercise dirty receipt edges."""
from pathlib import Path
from prepare_fps1443 import OUT, PRIOR, SOURCES
from trace_fps1443 import scenario
from test_fps1442 import spi,change,FILES,M5,MLOAD,MONITOR
from loader_cart1102 import run

def pattern(item):
    if item:return scenario(True)[1][784:8976]
    values=dict(tuple(int(x,16) for x in l.split()) for l in (PRIOR/'battle/dqk-updates.txt').read_text().splitlines())
    return bytes(values[i] for i in range(8192))

def capture(key,new):
    dest=OUT/('after' if new else 'before')
    dest.mkdir(exist_ok=True)
    pins=dest/(key+'.txt')
    item=key.startswith('item')
    name='diag' if item else 'm5f'
    if item:
        rows=(OUT/'diag/contra-pins.txt').read_bytes().splitlines()
        i=int(key[-1])*77151
        assert len(rows)==77151*3 and rows[i].split()[2:4]==[b'007',b'101']
        pins.write_bytes(b'\n'.join(rows[i:i+77151])+b'\n')
    else:pins.write_bytes((PRIOR/'battle/dqk-pins.txt').read_bytes())
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    files=FILES.rsplit(' ',1)[0]
    if item and not new:
        tb=change(tb,' dut('," dut(.snapshot_conflict(1'b0),")
    else:
        m=M5.replace("6'd0","7'd0") if new else M5
        if item:m=m.replace('.slot(slot),','')
        tb=change(tb,' nes_native_frame201 #',m+' nes_native_frame201 #')
        tb=change(tb,' dut('," dut(.snapshot_conflict(1'b0),.blank_bg(blank),")
        tb=change(tb,'repeat(17000)tick();',MLOAD)
        tb=change(tb,' task tick;',MONITOR+' task tick;')
        files+=' nes_chr_snapshot'
    log=spi.run('replay-1338-'+key,OUT/name/name if new else SOURCES[name],'replay1106',tb,
                files,OUT=dest,pins=pins,chr_bytes=pattern(item))
    print(key,new,next(l for l in log.splitlines() if 'CAPTURE pins=' in l),flush=True)
    assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in log

BURST="""
 int hit=0,maximum=0,elapsed=0,before_writes;
 task lease;start=1;tick();start=0;endtask
 task release_ok;generation=11;retire=1;tick();retire=0;endtask
 initial begin
   reset=1;tick();reset=0;refresh();lease();release_ok();
   before_writes=writes;
   for(int f=0;f<16;f++)begin
     for(int i=0;i<64;i++)begin
       automatic int addr=1536+64*(f%4)+i;
       repeat(251)begin slot=($time/10)%12==2;tick();end
       slot=($time/10)%12==2;modify(addr,f+i+1);
     end
     elapsed=0;
     while(!can_start && elapsed<12216)begin
       slot=($time/10)%12==2;tick();elapsed++;
     end
     if(elapsed>maximum)maximum=elapsed;
     if(can_start)hit++;
     refresh();lease();release_ok();
   end
   $display("PASS scroll ready=%0d/16 worst=%0d writes=%0d",hit,maximum,writes-before_writes);
   @CHECK@
   $finish;
 end
endmodule
"""
PAIR="""
   lease();modify(1536,5);modify(1600,6);modify(1728,7);release_ok();refresh();lease();
   if(!mirror.fine_receipt || mirror.clean_pages!==76)$fatal(1,"pair missing");
   release_ok();modify(1728,10);modify(1792,11);refresh();lease();
   if(mirror.fine_receipt || mirror.clean_pages[1])$fatal(1,"false pair");
   release_ok();modify(0,7);refresh();lease();
   if(!mirror.fine_receipt || mirror.clean_pages!==0)$fatal(1,"single");
   discard=1;tick();discard=0;refresh();lease();
   if(mirror.fine_receipt || mirror.clean_pages[0])$fatal(1,"discard");
"""
def verify(only_old=False):
    for name,new in [('m5f',False),('m5f',True),('diag',False),('diag',True),('retail',True)]:
        if only_old and (name!='diag' or new):continue
        tb=Path('tools/guard_fps1441.sv').read_text()
        if name!='m5f':tb=tb.replace('.slot(slot),','').replace("6'h3a","6'h3f")
        if not new and name=='diag':
            tb=tb.replace('.blank_bg(blank),.bg_lookup(lookup),','').replace('if(blank!==zero)','if(0)')
        if new:
            tb=tb.replace('[5:0] group_id','[6:0] group_id').replace('addr>>7','addr>>6')
            log=run('guard-'+name,OUT/name/name,'checks',tb,'nes_chr_snapshot',OUT=OUT)
            assert '# PASS' in log
        tb=tb[:tb.index(' initial begin')]+BURST.replace('@CHECK@',PAIR if new else '')
        log=run('burst-'+name+str(int(new)),OUT/name/name if new else SOURCES[name],'checks',tb,'nes_chr_snapshot',OUT=OUT)
        print(name,new,next(l for l in log.splitlines() if '# PASS' in l),flush=True)
        assert 'ready=16/16' in log

if __name__=='__main__':
    import sys
    if 'legacy' in sys.argv:verify(True)
    if len(sys.argv)==1 or 'guard' in sys.argv:verify()
    for key in ['item0','boss','item1','item2']:
        if len(sys.argv)==1 or key in sys.argv:
            for new in (False,True):capture(key,new)
