"""Keep all board images fixed and gate both ARM links on trainer and save priority."""
import json
from prepare_cart1121 import OUT, PRIOR, ARGS, GAMES, CARTS
from test_cart1121 import scene
from package_cart1104 import package
from package_cart1119 import render


def verify():
    for suffix in ('','-nes2','-nes3'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(v['crc32'],v['header_id'],v['result']) for v in before]==[
            (v['crc32'],v['header_id'],v['result']) for v in after]
    trainer=json.loads((OUT/'trainer.json').read_bytes())
    for mode in ('debug','release'):
        a=trainer[mode]
        assert a['ids']==[148,149,150,151,152,163] and a['trainer_readback']==a['volatile_readback']==512
        assert a['failed_readback_stopped_at']==257 and a['battery_priority']==8192
        assert a['checkpoint_priority']==21264 and a['ram_corruption_rejected']
    return dict(trainer=trainer,
                trainer_scope='In-memory trainer, linked ARM with modeled battery SPI. Stock game for post-start RTL checkpoint and pixels.',
                **render(OUT=OUT,edition=1121))


if __name__=='__main__':
    package(edition=1121,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'deja':'First room after Start, NMI 2200'},reuse_fit=PRIOR,replace_boards=True,
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
