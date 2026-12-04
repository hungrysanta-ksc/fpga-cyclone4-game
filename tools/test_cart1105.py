"""Run with the sequential Starter wrapper, keeping per-scene evidence."""
from play_cart1105 import scene,run,ARGS,GAMES,CARTS,OUT
import loader_cart1102 as spi
import sys, traceback

def test(key,*,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS):
    if key=='loaders':
        for name in CARTS:
            spi.loader(name,OUT=OUT,CARTS=CARTS)
        return
    if key=='registers':
        tb=(spi.TESTS/'cart1105_tb.sv').read_text()
        for name in CARTS:
            board=OUT/name
            units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
            units+=(board/'cart_nrom.sv').read_text()+'\n'
            spi.run('registers-'+name,board,'cart1105_tb',units+tb.replace('@P@',str(CARTS[name][1])).replace('@C@',str(CARTS[name][2])),'',OUT=OUT)
        return
    run(key,seed=scene,**ARGS)
    spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name=GAMES[key][0],scene=key)
    for tool in ('vlib','vlog','vsim'):
        f=OUT/('checkpoint-'+tool+'.log')
        f.replace(OUT/(key+'-checkpoint-'+tool+'.log'))

def batch(keys,*,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS):
    failed=[]
    for key in keys or ['registers','loaders',*(k for k,v in GAMES.items() if v[0] in CARTS)]:
        try:
            test(key,OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
        except Exception:
            failed.append(key)
            (OUT/(key+'-error.log')).write_text(traceback.format_exc())
    if failed:raise RuntimeError(failed)

if __name__=='__main__':batch(sys.argv[1:])
