"""Snes9x replay of a captured GBC774 Galaga frame with cartridge replies modeled."""
import ctypes as C, json, hashlib
from prepare_cart1092 import OUT
import numpy as np
P=OUT.parent/'gbc-rgb774/Galaga'
lib=C.CDLL(str(OUT.parent/'video-6plane/tools/snes9x_libretro.dll'))
ENV=C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p)
VIDEO=C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t)
AUDIO=C.CFUNCTYPE(None,C.c_int16,C.c_int16)
BATCH=C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t)
POLL=C.CFUNCTYPE(None)
INPUT=C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint)
fmt=0; last=None; dirs=str(P/'tools').encode(); options=[]
class Var(C.Structure): _fields_=[('key',C.c_char_p),('value',C.c_char_p)]
@ENV
def env(cmd,data):
    global fmt
    if cmd==10:
        fmt=C.cast(data,C.POINTER(C.c_int))[0]; return fmt in (0,1,2)
    if cmd==3: C.cast(data,C.POINTER(C.c_bool))[0]=True; return True
    if cmd in (9,31): C.cast(data,C.POINTER(C.c_char_p))[0]=dirs; return True
    if cmd==15: C.cast(data,C.POINTER(Var))[0].value=None; return False
    if cmd==17: C.cast(data,C.POINTER(C.c_bool))[0]=False; return True
    if cmd==16: return True
    return False
@VIDEO
def video(data,w,h,pitch):
    global last
    if data: last=(C.string_at(data,pitch*h),w,h,pitch,fmt)
@AUDIO
def audio(l,r): pass
@BATCH
def batch(d,n): return n
@POLL
def poll(): pass
@INPUT
def inp(p,d,i,k):
 if p==0 and 80<=frame_number<=84 and k==3:return 1
 if p==0 and 90<=frame_number<=94 and k==10:return 1
 if p==0 and 100<=frame_number<=104 and k==11:return 1
 if p==0 and 110<=frame_number<=115 and k in (10,11):return 1
 if p==0 and 134<=frame_number<=138 and k==0:return 1
 return 0
for n,fn in [('environment',env),('video_refresh',video),('audio_sample',audio),('audio_sample_batch',batch),('input_poll',poll),('input_state',inp)]:
    f=getattr(lib,'retro_set_'+n); f.argtypes=[type(fn)]; f(fn)
class Game(C.Structure): _fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]
class Info(C.Structure): _fields_=[('name',C.c_char_p),('version',C.c_char_p),('extensions',C.c_char_p),('fullpath',C.c_bool),('block_extract',C.c_bool)]
lib.retro_get_system_info.argtypes=[C.POINTER(Info)]; info=Info(); lib.retro_get_system_info(C.byref(info))
frame_number=0
lib.retro_init()
fixture=(P/'sixplane.sfc').read_bytes()
assert hashlib.sha256(fixture).hexdigest()=="081a76c44622ed08d2584b88aca5946ab1b98d7c9aa8be30f24f02817d343b32"
image=bytearray((OUT/'renderer/gbc_snes.bin').read_bytes())
for addr,value in {0x6000:0xc3,0x6007:0xb0,0x6002:0x0a,0x600c:0,0x600d:0x20}.items():
    for start,end in ((0x100,0x2100),(0x3000,0x4600),(0x4800,0x5000),(0x6000,0x7000)):
        image[start:end]=image[start:end].replace(bytes((0xad,addr&255,0x60)),bytes((0xa9,value,0xea)))
image[0x7fd7]=12
buf=C.create_string_buffer(bytes(image)+fixture[len(image):])
lib.retro_load_game.argtypes=[C.POINTER(Game)]; lib.retro_load_game.restype=C.c_bool
assert lib.retro_load_game(C.byref(Game(str(P/'sixplane.sfc').encode(),C.cast(buf,C.c_void_p),len(buf)-1,None)))
lib.retro_get_memory_data.argtypes=[C.c_uint]; lib.retro_get_memory_data.restype=C.c_void_p
lib.retro_get_memory_size.argtypes=[C.c_uint]; lib.retro_get_memory_size.restype=C.c_size_t

expected=np.load(P/'latest.npy')
old_menu=np.load(P/'snes100.npy')
results={}
for i in range(170):
    frame_number=i
    lib.retro_run()
    if i in (78,87,97,107,125,154,169):
        raw,w,h,pitch,fmt=last
        assert fmt==2
        pixels=np.frombuffer(raw,np.uint16).reshape(h,pitch//2)[:,:w]
        rgb=(pixels>>11)|((pixels>>6&31)<<5)|((pixels&31)<<10)
        ram=C.string_at(lib.retro_get_memory_data(2),128)
        score=int(np.sum(rgb[40:184,48:208]==expected))
        # $5D is also used by the ordinary upload path. Use visible pixels.
        results[i]=dict(active=ram[0x3f],matches=score,menu=int(np.sum(rgb[41:185,48:208]==old_menu)))
        print(i,results[i],flush=True)
lib.retro_unload_game()
lib.retro_deinit()
for i,r in results.items():
    assert r["active"]==1
    assert (r["matches"]==23040)==(i!=125)
    assert (r["menu"]==23040)==(i==125)
(OUT/"gbc-replay.json").write_text(json.dumps(results,indent=2))
