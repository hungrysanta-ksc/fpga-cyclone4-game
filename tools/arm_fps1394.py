# SPDX-License-Identifier: MIT
"""Bounded input and receipt polling for the shared ARM path."""
from prepare_fps1394 import OUT,BASE,RTL,REPO,NAME,edit,sys,shutil
def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        s=link/'src'
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=s/name
                d=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    d=d.replace(key+b'1393',key+b'1394')
                assert d!=f.read_bytes()
                f.write_bytes(d)
        runtime=s/'nes_native_runtime165.c'
        if root.name in ('arm01','arm03'):
            edit(runtime,('<84u*56u','<84u*32u'),('reason==0 ? 84u*24u','reason==0 ? 84u*56u'))
        if root.name in ('arm02','arm03'):
            edit(s/'nes_planner211.c',('(p->map_dirty&63)==63','(p->map_dirty&60)==60'))
        if root.name in ('arm04','arm06','arm07','arm08','arm09','arm10','arm11','arm12','arm13'):
            # Single, synchronous D1/D2 sender. Only D2 touches the first
            # eight bytes. The rest stays zero across reads and restarts.
            edit(s/'nes_native165.c',('uint8_t tx[259],rx[259];','static uint8_t tx[259] __attribute__((aligned(4))); uint8_t rx[259];'),('memset(tx,0,n+3);','memset(tx,0,8);'))
        if root.name in ('arm05','arm06','arm07'):
            plan=s/'nes_plan_service200.c'
            edit(plan,('if(p->bank_history==2 && p->sent==1 && !p->ending)','if(p->bank_history==2 && p->sent==1 && !p->ending && p->split1282)'),
                 ('(p->ending || (bg675(p)', '(p->ending || (p->bank_history==2 && p->sent>1 && !p->split1282) || (bg675(p)'))
        if root.name=='arm07':
            edit(s/'nes_plan_service200.c',('for(unsigned i=0;i<12;i++)','for(unsigned i=0;i<1;i++)'))
        if root.name in ('arm08','arm09','arm10','arm11','arm12','arm13'):
            # Before any E9 there is no tile of this generation to service.
            # This is only map scheduling. No E9 credit or receipt inferred.
            plan=s/'nes_plan_service200.c'
            edit(plan,('>=3))return true;\r\n if(!poll(p,&flags,NES_PLAN215_FLUSH))','>=3))return true;\r\n if(!p->sent && !p->bulk_pending && !p->bulk_valid && !p->split1282){*ready=true;return nes_plan200_valid(p);}\r\n if(!poll(p,&flags,NES_PLAN215_FLUSH))'))
        if root.name in ('arm12','arm13'):
            # Recheck actual map credit on the first full queue instead
            # of waiting until after all the tile packets to issue a row.
            edit(plan,('if((uint16_t)(p->window->sent-p->window->retired)>=3 ||\r\n    (p->bulk_pending', 'if(!p->sent && !p->bulk_pending && !p->bulk_valid && !p->split1282) return nes_plan200_valid(p) && nes_window532_room(p->window,ready);\r\n if((uint16_t)(p->window->sent-p->window->retired)>=3 ||\r\n    (p->bulk_pending'),
                 ('if(!p->sent && !p->bulk_pending && !p->bulk_valid && !p->split1282){*ready=true;return nes_plan200_valid(p);}', ''))
        if root.name=='arm13':
            edit(s/'nes_native_sink165.c',('s->plan->count>=5 || !s->map_pair683','s->plan->count>=8 || !s->map_pair683'))
        if root.name in ('arm09','arm11'):
            edit(runtime,('84u*80u','84u*48u'))
        if root.name in ('arm10','arm11'):
            edit(s/'nes_plan_service200.c',('for(unsigned i=0;i<12;i++)','for(unsigned i=0;i<1;i++)'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
