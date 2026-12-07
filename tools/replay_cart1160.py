"""Check debug and fast boot, and ownership with the post-start PPU trace."""
from test_cart1153 import boot,admission,spi
from prepare_cart1160 import RAM,OUT
from scene_cart1160 import scene
import traceback,sys

def check(tag, boot_only=False):
    key=tag+'30'
    ident=185 if tag=='z2' else 184
    boot(root=OUT,name=tag,profile=ident,size=1048576)
    if boot_only:return
    log=(OUT/(key+'-vsim.log')).read_text(errors='replace')
    assert '# PASS SAVE STOP cold LOAD 64 fetches 61440 pixels' in log
    assert log.count('visible pixels=61440')==3
    data=(OUT/(key+'-gameplay.bin')).read_bytes()
    assert len(data)==33505*8+RAM[tag] and data!=scene(tag,key)
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    tb=tb.replace(" dut("," dut(.snapshot_conflict(1'b0),")
    spi.run('replay-1160-'+key,OUT/tag,'replay1106',tb,
            'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
            OUT=OUT,pins=OUT/(key+'-pins.txt'))
    admission(root=OUT,name=tag,key=key,size=1048576)
if __name__=='__main__':
    boot_only='--boot' in sys.argv
    for tag in [arg for arg in sys.argv[1:] if arg!='--boot'] or RAM:
        try:check(tag,boot_only)
        except Exception:
            (OUT/(tag+'-replay-error.log')).write_text(traceback.format_exc())
            raise
