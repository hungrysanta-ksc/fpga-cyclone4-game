"""Run only under the sequential Starter wrapper."""
from play_cart1104 import scene,run,ARGS,GAMES,CARTS,OUT
import loader_cart1102 as spi
import sys
if __name__=='__main__':
    for key in sys.argv[1:] or ['registers',*GAMES]:
        if key=='registers':
            tb=(spi.TESTS/'cart1104_tb.sv').read_text()
            for name in CARTS:
                board=OUT/name
                units=(board/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
                units+=(board/'cart_nrom.sv').read_text()+'\n'
                spi.run('registers-'+name,board,'cart1104_tb',units+tb.replace('@MMC1@',str(int(name=='s1rom'))),'',OUT=OUT)
            continue
        name=GAMES[key][0]
        run(key,seed=scene,**ARGS)
        if key in ('ikari','smb3'):
            spi.loader(name,OUT=OUT,CARTS=CARTS)
        spi.checkpoint(OUT=OUT,CARTS=CARTS,cart_name=name,scene=key)
        for tool in ('vlib','vlog','vsim'):
            f=OUT/('checkpoint-'+tool+'.log')
            f.replace(OUT/(key+'-checkpoint-'+tool+'.log'))
