# SPDX-License-Identifier: MIT
"""Full-frame cold producer on empty startup, unchanged checked STOP handshake."""
from link_nes_gpio1258 import run,receiver,window,driver,UNITS,Path,sys

def stage(src,dest):
    if "release" in src.parts:
        debug=src.parents[2]/"debug/link/src"
        run.__globals__["stage"](debug,dest.with_name("nes_native_runtime165.c"))
        receiver(debug,dest)
    else:receiver(src,dest)
    p=dest.with_name("nes_native_runtime165.c")
    code=p.read_text()
    # Read-only FatFs access must not grant a log write window while the
    # display owns the bus. Keep the checkpoint timer and restore it on exit.
    assert code.count("!nes_return_checkpoint_enter112()")==1
    code=code.replace("!nes_return_checkpoint_enter112()","!nes_return_read1266()")
    code="extern _Bool nes_return_read1266(void);\n"+code
    guard=src/"nes_menu_return.c"
    g=guard.read_text()
    assert g.count("bool nes_return_checkpoint_enter112(void){")==1
    g=g.replace("bool nes_return_checkpoint_enter112(void){","static bool checkpoint1266(bool write){")
    g=g.replace("log_allowed=true;io_active=true;io_wait=", "log_allowed=write;io_active=true;io_wait=",1)
    assert "log_allowed=write;" in g
    g+="""\nbool nes_return_checkpoint_enter112(void){return checkpoint1266(true);}
bool nes_return_read1266(void){return checkpoint1266(false);}
"""
    dest.with_name(guard.name).write_text(g)
    old=" s->transport.wait=wait634;"
    assert code.count(old)==1
    # An idle, CRC-checked E0 after boot has no restart bits. No E9 planner
    # exists on this board. Begin with the same producer as after STOP.
    code=code.replace("resident->offer_map=offer527;","(void)offer527;")
    init=code[code.index(old):code.index("\n}",code.index(old))]
    assert init.endswith(" return true;")
    code=code.replace(init,""" (void)wait634;
 memset(&cold1246,0,sizeof cold1246);
 cold1246.window=s->transport;
 recovering1246=true;
 next_tile1246=0;
 return true;""")
    if "release" in src.parts:
        code=code.replace("!service||!limit||limit>=","!service||limit>=")
        code=code.replace("if((uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)",
                          "if(s->limit && (uint32_t)(s->ticks(s->ctx)-s->started)>=s->limit)")
        assert "s->limit &&" in code
        code=code.replace(" if(s->steps++", """ static uint32_t watchdog_tick1266;
 uint32_t now1266=s->ticks(s->ctx);
 if(now1266!=watchdog_tick1266){s->steps=0;watchdog_tick1266=now1266;}
 if(s->steps++""")
    p.write_text(code)

def checked_window(src,dest):
    flags=window(src,dest)
    old="if(!s->coverage[j]||get16_1244(p+16+2*j)!=s->coverage[j])return fail(w,1);"
    new="""if((j!=1&&!s->coverage[j])||get16_1244(p+16+2*j)!=s->coverage[j])return fail(w,1);
  /* An empty OBJ section has neither transfers nor referenced slots.
   * SEAL header 16 + lengths 24 + BG bitmap 128 precede 128 OBJ bits. */
  if(id<=2&&!s->coverage[1])
   for(unsigned i=168;i<184;i++)if(p[i])return fail(w,1);"""
    code=dest.read_text()
    assert code.count(old)==1
    dest.write_text(code.replace(old,new))
    return flags

def link(out,mode):
    assert mode in ("debug","release")
    g=run.__globals__
    src=g["SRC"]
    assert src.parts[-3:]==("debug","link","src")
    try:
        g["SRC"]=src.parents[2]/mode/"link/src"
        run(out,sd_stage=driver,receiver_stage=stage,window_stage=checked_window,
            optimize=("-flto","-flto-partition=one","-Wl,-u,nes_diag_begin,-u,nes_diag_observe,-u,nes_diag_progress,-u,nes_cf86_check094,-u,nes_checkpoint112,-u,nes_menu_classify076,-u,nes_display_enter146","-Oz"),
            rebuild=UNITS+("nes_sink_spi165","nes_css108","nes_cf86_session094","nes_diag_platform","nes_diag_runtime","nes_cost471","nes_menu_return","nes_checkpoint112","nes_menu076","hwinfo","crc32"),
            staged_units=("nes_menu_return",),receiver_flags=("-Oz","-flto"),runtime_flags=("-Oz","-flto"))
    finally:g["SRC"]=src

if __name__=="__main__":link(Path(sys.argv[1]),sys.argv[2])
