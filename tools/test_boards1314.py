"""Advance the stage-clear slot and replay the next gameplay checkpoints."""
import sys
import shutil
from test_boards1313 import OUT as PRIOR, replay, display
OUT=PRIOR.parent/'nes-window1314'
BASE=PRIOR/'trial06'


def guard(root,key,*,source=OUT/'base',edition=1314):
    # For one dot change only OBJ enable on a row with a real object.
    # As a control, do this on an empty row with a clipping-bit change.
    y,bit=(151,4) if key=='sprite' else (193,2)
    events=edits=0
    with (root/(key+'-pins.txt')).open('wb') as out:
        for line in (source/'f480-pins.txt').read_bytes().splitlines():
            gap,b,r,x,color=line.split()
            if int(r,16)==y-1 and b[-300:-297]==b'101':
                events+=1
            if int(r,16)==y and int(x,16)==83:
                assert b[-194-bit]==49
                b=b[:-194-bit]+b'0'+b[-193-bit:]
                edits+=1
            out.write(b' '.join((gap,b,r,x,color))+b'\n')
    assert edits==1 and bool(events)==(key=='sprite')
    display(key,OUT=root,GAMES={key:('m4v',0)},edition=edition)


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for key in sys.argv[2:]:
        if key=='reference':
            from play_boards1313 import reference
            reference(OUT,advance=True)
        elif key in ('sprite','clip'):
            guard(root,key)
        elif key.startswith('capture:'):
            key=key.split(':')[1]
            path=(OUT/'base' if key in ('f480','f530','f830') else BASE)/(key+'-pins.txt')
            shutil.copyfile(path,root/path.name)
            display(key,OUT=root,GAMES={key:('m4v',0)},edition=1314)
        else:
            assert root.name=='base'
            if not (root/'m4v').exists():
                shutil.copytree(BASE/'m4v',root/'m4v')
            replay(root,key,OUT=OUT,gameplay='f530',edition=1314)
        print(key,flush=True)
