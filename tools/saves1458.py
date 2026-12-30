# SPDX-License-Identifier: MIT
"""Upgrade the NES file namespace without changing the NSV payload or deleting old banks."""
from pathlib import Path

from prepare_boards1311 import edit


OPEN = r"""/* Prefer a readable game title. Match the entire identity suffix even if
 * the ROM has moved or been renamed. Slots 1..4 and the battery keep their
 * NSV headers and both generations. Legacy bank numbers are read-only. */
extern char selected_rom[];
#define NES_BATTERY_DIR "/sd2snes/saves/nes/"
#define BANK_DIR(id) ((id).slot ? NES_STATE_DIR : NES_BATTERY_DIR)
enum { OLD_BANK=2 };
#if _MAX_LFN != 255 || _CODE_PAGE != 1252 || _LFN_UNICODE
#error NES name-length bound assumes the cartridge single-byte FatFS configuration
#endif

static FRESULT open_bank(FIL *file, struct nes_save_id id, int bank, BYTE mode)
{
    bool legacy=(bank&OLD_BANK)!=0, found=false;
    const char *folder=legacy ? NES_STATE_DIR : BANK_DIR(id);
    const char *format=legacy ? "%08lx-%05lx-%lu%c" :
        (id.slot ? " [%08lx-%05lx].slot%lu%c.nsv" : " [%08lx-%05lx].sram-%c.nsv");
    char tag[40];
    int side=(bank&1)?'b':'a';
    int k=legacy || id.slot ?
        snprintf(tag,sizeof tag,format,(unsigned long)id.rom_crc,(unsigned long)id.rom_bytes,
                 (unsigned long)id.slot,side) :
        snprintf(tag,sizeof tag,format,(unsigned long)id.rom_crc,(unsigned long)id.rom_bytes,side);
    if(k<=0 || (unsigned)k>=sizeof tag || (legacy && mode!=FA_READ))return FR_INVALID_NAME;
    unsigned len=(unsigned)k, prefix=strlen(folder);
    char path[sizeof NES_BATTERY_DIR+_MAX_LFN], entry[_MAX_LFN+1];
    memcpy(path,folder,prefix);
    path[prefix-1]=0;
    DIR dir;
    FILINFO info;
    info.lfname=entry;
    info.lfsize=sizeof entry;
    FRESULT rc=f_opendir(&dir,path);
    if(rc!=FR_OK)return rc;
    path[prefix-1]='/';
    while((rc=f_readdir(&dir,&info))==FR_OK && info.fname[0]){
        if(info.fattrib&AM_DIR)continue;
        unsigned n=strlen(entry);
        if(n<len)continue;
        if(legacy){
            /* Both the bare and the 1..10 byte labelled 1457 names. */
            if(strncasecmp(entry,tag,len) || strcasecmp(entry+n-4,".nsv"))continue;
            unsigned extra=n-len;
            if(extra!=4 && (extra<6 || extra>15 || entry[len]!='-'))continue;
        }else if(n==len || strcasecmp(entry+n-len,tag))continue;
        if(found){rc=FR_INVALID_NAME;break;}
        memcpy(path+prefix,entry,n+1);
        found=true;
    }
    FRESULT closed=f_closedir(&dir);
    if(rc!=FR_OK || closed!=FR_OK)return rc!=FR_OK ? rc : closed;
    if(!found){
        if(mode==FA_READ)return FR_NO_FILE;
        const char *name=selected_rom;
        for(const char *p=name;*p;p++)if(*p=='/' || *p=='\\')name=p+1;
        unsigned n=strlen(name);
        if(n>4)n-=4; /* selected_rom has already passed the .nes check */
        else {name="NES";n=3;}
        /* This FatFS pick_lfn counts a partial segment's NUL, then
         * reserves another terminator. 254 and 255 cannot be reopened. */
        if(n>_MAX_LFN-2-len)n=_MAX_LFN-2-len;
        memcpy(path+prefix,name,n);
        memcpy(path+prefix+n,tag,len+1);
        mode=FA_WRITE|FA_CREATE_NEW;
    }
    return f_open(file,path,mode);
}
"""

LATEST = """static int latest(struct nes_save_id id,unsigned bytes,uint32_t *serial,int *bank)
{
    /* Check both layouts before choosing the opposite writable bank. New
     * banks win ties. A failed write never hides the previous valid bank. */
    bool have=false, damaged=false;
    for(int i=0;i<4;i++){
        uint32_t next;
        int rc=inspect(id,bytes,i,&next,0);
        if(rc==NES_SAVE_IO)return rc;
        if(rc==NES_SAVE_MISSING)continue;
        if(rc!=NES_SAVE_OK){damaged=true;continue;}
        if(!have || (int32_t)(next-*serial)>0){
            *bank=i;
            *serial=next;
            have=true;
        }
    }
    return have ? NES_SAVE_OK : (damaged ? NES_SAVE_IO : NES_SAVE_MISSING);
}

"""


def apply(link_src: Path, mode: str):
    assert mode in ('debug', 'release')
    path = link_src/'nes_savefile.c'
    source = path.read_bytes().decode()
    old_open = source[source.index('/* Keep the identity prefix'):source.index('/* Invalid banks')]
    old_latest = source[source.index('static int latest('):source.index('/* These locals')]
    edit(path, (old_open, OPEN), (old_latest, LATEST),
         ('check_or_create_folder(NES_STATE_DIR)', 'check_or_create_folder(BANK_DIR(id))', 2),
         ('bank^=1;', 'bank=(bank^1)&1;', 2))
