# SPDX-License-Identifier: MIT
from rtl_fps1479 import TESTS,simulate,change,MODULES,fields,json,re
from board_fps1480 import OUT
import sys

def original(key):
    return OUT.parent/('nes-window1476' if key in ['boat','next'] else 'nes-window1475')/key

def replay(key,num,variant):
    RTL=OUT/'active/v47'
    if variant.startswith('inject'):
        # Exercise the actual patch SRAM gate with identical extra raw-line
        # requests, after the pressure fixture's naturally busy bands.
        from shutil import copytree
        from prepare_boards1311 import edit
        src=RTL if variant!='inject1479' else OUT.parent/'nes-window1475/active/v47'
        RTL=OUT/variant
        copytree(src,RTL,dirs_exist_ok=True)
        extra=[209,213,218] if variant!='injectOverflow' else list(range(209,217))
        edit(RTL/'nes_native_frame201.sv',('raster_patch || compact_patch || fetch_patch',
             'raster_patch || compact_patch || fetch_patch || '+' || '.join('scanline=='+str(i) for i in extra)))
    out=OUT/(variant+'-'+key)
    out.mkdir(exist_ok=True)
    rows=[]
    tb=(TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=change(tb,'logic [7:0] obj_attribute,obj_x','logic [10:0] obj_attribute;logic [7:0] obj_x')
    tb=change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    if variant!='old':
        # Preserve x/z bits. Loading one word per event keeps the ten-frame
        # check practical compared with repeated decimal string scans.
        a=tb.index('  f=$fopen')
        b=tb.index('   if(gap<2',a)
        tb=tb[:a]+'''  $readmemb("pins.txt",stim);
  for(integer j=0;j<77151;j++)begin
   {gap,v,y,x,rgb}=stim[j];
'''+tb[b:]
        tb=change(tb,' logic [351:0] v;', ' logic [407:0] stim[0:77150]; logic [351:0] v;')
    for i in range(num):
        name='idle'+str(i)
        pins=original(key)/f'idle{i}-pins.txt'
        if variant!='old':
            converted=out/'packed.txt'
            with pins.open('rb') as stream,converted.open('wb') as packed:
                for j,line in enumerate(stream):
                    gap,vector,y,x,rgb=line.split()
                    assert len(vector)==352
                    packed.write(b'%s%s%s%s%s\n'%(format(int(gap),'032b').encode(),vector,
                        format(int(y,16),'09b').encode(),format(int(x,16),'09b').encode(),format(int(rgb,16),'06b').encode()))
                assert j==77150
            pins=converted
        log=simulate('replay-1338-'+name,RTL,'replay1106',tb,MODULES,OUT=out,pins=pins)
        capture=next(l for l in log.splitlines() if 'CAPTURE pins=' in l)
        print(key,name,capture,flush=True)
        info=dict(re.findall(r'(\w+)=(\w+)',capture))
        assert info['owned']=='1'
        if info['valid']=='1':
            p=fields(name,OUT=out,edition=1338)
            assert len(p[1])==len(p[4])==224 and len(p[2])==int(info['objects'])
        rows.append(info)
    (out/'compare.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':
    if sys.argv[1]=='inject':
        for v in ('inject1479','inject1480','injectOverflow'):replay('pressure',1,v)
        sys.exit()
    for key in sys.argv[1:]:
        replay(key,len(json.loads((original(key)/'compare.json').read_bytes())),'surf')
