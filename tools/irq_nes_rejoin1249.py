# SPDX-License-Identifier: MIT
"""Charge Cortex-M exception frames and linked handlers at measured low SP."""
from fat_nes_rejoin1249 import P,lab,json,UC_ARM_REG_SP,UC_HOOK_CODE,Disk

def check(out,link="link02"):
    work=out/link
    stats=json.loads((work/"fat1000.json").read_text())
    low=int(stats["sp"],16)
    arm=Disk(work/"candidate/image.elf")
    arm.uc.mem_map(0x40000000,0x30000)
    arm.uc.mem_map(0x42000000,0x1000000)
    arm.low=low
    def watch(u,pc,size,arg):
        arm.low=min(arm.low,u.reg_read(UC_ARM_REG_SP))
    arm.uc.hook_add(UC_HOOK_CODE,watch)
    levels=[]
    for name,count in (("SysTick_Handler",130),("TIM2_IRQHandler",1)):
        # Assume worst alignment padding and nested handlers, including
        # an extended frame even if floating-point state isn't live.
        start=(arm.low-104)&~7
        lab.STACK=start
        arm.low=start
        for i in range(count):arm.invoke(name)
        levels.append(dict(name=name,calls=count,sp=hex(arm.low),body=start-arm.low))
    def word(name):return int.from_bytes(arm.uc.mem_read(arm.sym(name),4),"little")
    assert word("ticks")==130 and word("wokefromtimer")==1
    result=dict(levels=levels,extra=low-arm.low,margin=arm.low-arm.sym("__bss_end__"))
    assert result["margin"]>0
    print(result)
    (out/"irq.json").write_text(json.dumps(result,indent=2))
if __name__=="__main__":check(P/"nes-window1249")
