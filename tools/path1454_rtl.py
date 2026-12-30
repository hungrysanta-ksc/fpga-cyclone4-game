# SPDX-License-Identifier: MIT
"""Replay Talk at 918 across the 32-group threshold, then its successor without reset."""
from unittest.mock import patch
from path1454_fields import OUT,rebuild,worker
import town1453_rtl as rt
import json,shutil


def adapted(tb,count):
    tb=tb.replace(".release_frame(1'b0)",".release_frame(release_frame)")
    assert ".release_frame(release_frame)" in tb
    tb=tb.replace('  while(!$feof(f))begin',"""  while(!$feof(f))begin
   if(count==@N@)begin
    repeat(500)tick();
    $display("FIRST owned=%b valid=%b errors=%h rows=%d groups=%d generation=%d",owned,geometry_valid,errors,row_count,group_count,generation);
    if(!owned||geometry_valid||errors!==25'h800||group_count!=32||generation!=1)$fatal(1,"expected a compact overflow");
    live=1;tick();
    if(!release_frame||error!==2||tx_valid)$fatal(1,"release");
    // The pin files omit lines 234..7. Charge full directory scrub
    // between visible intervals; this is not a timing measurement.
    live=0;repeat(17000)tick();
    if(!initialized)$fatal(1,"scrub incomplete");
    if(owned||release_frame||tx_valid||fault)$fatal(1,"failed to drain");
    $display("PASS overflow drop without D1");
   end""".replace('@N@',str(count)))
    tb=tb.replace('if(count<76000 || !owned)$fatal;', '''if(count<152000 || !owned || generation!=2)$fatal;''')
    # The collector clears group_count at successful COMMIT. Compare with
    # the expected count latched before giving the frame to the exporter.
    tb=tb.replace('integer f,n,gap,count=', 'integer expected_groups;integer f,n,gap,count=')
    tb=tb.replace('query=0;live=1;', 'expected_groups=group_count;query=0;live=1;')
    tb=tb.replace('seen_maps!=((group_count*33+3)&~3)', 'seen_maps!=((expected_groups*33+3)&~3)')
    return tb


def run():
    shot=(OUT/'ref/jbk918/checkpoint.bin').read_bytes()
    board=OUT.parent/'jbr/share/jbk'
    shutil.copytree(board,OUT/'seed/trial07/jbk',dirs_exist_ok=True)
    with patch.multiple(rt,OUT=OUT,START=918,LENGTH=2,slot=lambda:shot,JBR=OUT/'seed'):
        direct=rt.game.run
        def idle(*args,**kwargs):
            kwargs['buttons']=0
            return direct(*args,**kwargs)
        with patch.object(rt.game,'run',idle):
            if not (OUT/'frame1/jbk-pins.txt').exists():rt.record(OUT/'rtl')
    files=[(OUT/f'frame{i}/jbk-pins.txt').read_bytes() for i in range(2)]
    pair=OUT/'drop'
    pair.mkdir(exist_ok=True)
    (pair/'jbk-pins.txt').write_bytes(b''.join(files))
    if not (pair/'jbk').exists():shutil.copytree(board,pair/'jbk')
    original=rt.display.generate
    def generate():
        tb=adapted(original(),len(files[0].splitlines()))
        (pair/'pair.sv').write_text(tb)
        return tb
    with patch.multiple(rt.display,ROOT=pair,SLOT=pair,generate=generate):
        rt.display.display()
    log=(pair/'replay-1451-jbk-vsim.log').read_text(errors='replace')
    assert 'PASS overflow drop without D1' in log
    a=worker.cpu.fields('jbk',OUT=pair,edition=1451)
    b,_,_=rebuild(OUT,920)
    print('logical counts',list(map(len,a)),list(map(len,b)))
    for i,(l,r) in enumerate(zip(a,b)):
        if l!=r:print(i,[(n,hex(x),hex(y)) for n,(x,y) in enumerate(zip(l,r)) if x!=y][:10])
    assert a==b
    (OUT/'rtl-match.json').write_text(json.dumps(dict(source=918,discarded=1,committed=2,groups=len(a[0])//33)))

if __name__=='__main__':run()
