/* Keep the identity prefix stable even if the ROM is renamed or moved. */
extern char selected_rom[];
static FRESULT open_bank(FIL *file, struct nes_save_id id, int bank, BYTE mode)
{
    char path[64], entry[64];
    unsigned end=snprintf(path,sizeof path,NES_STATE_DIR "%08lx-%05lx-%lu%c",
                          (unsigned long)id.rom_crc,(unsigned long)id.rom_bytes,
                          (unsigned long)id.slot,bank?'b':'a');
    const unsigned dirlen=sizeof(NES_STATE_DIR)-1;
    DIR dir;
    FILINFO info;
    info.lfname=entry;
    info.lfsize=sizeof entry;
    path[dirlen-1]=0;
    FRESULT rc=f_opendir(&dir,path);
    path[dirlen-1]='/';
    if(rc!=FR_OK)return rc;
    bool legacy=false,named=false;
    while((rc=f_readdir(&dir,&info))==FR_OK && info.fname[0]){
        if(info.fattrib&AM_DIR || strncasecmp(entry,path+dirlen,end-dirlen))continue;
        const char *tail=entry+end-dirlen;
        unsigned n=strlen(tail);
        if(n==4 && !strcasecmp(tail,".nsv"))legacy=true;
        if(n<6 || n>15 || *tail!='-' || strcasecmp(tail+n-4,".nsv"))continue;
        if(named){rc=FR_INVALID_NAME;break;}
        strcpy(path+end,tail);
        named=true;
    }
    FRESULT closed=f_closedir(&dir);
    if(rc!=FR_OK || closed!=FR_OK)return rc!=FR_OK ? rc : closed;
    if(named && legacy)return FR_INVALID_NAME;
    if(!named){
        char prior[64];
        bool relabel=legacy && mode!=FA_READ && selected_rom[0];
        if(relabel){memcpy(prior,path,end);strcpy(prior+end,".nsv");}
        if(!legacy || mode!=FA_READ){
            const char *name=selected_rom;
            for(const char *p=name;*p;p++)if(*p=='/' || *p=='\\')name=p+1;
            unsigned len=strlen(name);
            if(len>4){ /* selected_rom is a validated .nes path */
                path[end++]='-';
                unsigned count=len-4;
                if(count>10)count=10;
                memcpy(path+end,name,count);
                end+=count;
            }
        }
        strcpy(path+end,".nsv");
        if(relabel){
            rc=f_rename(prior,path);
            if(rc!=FR_OK)return rc;
        }
    }
    return f_open(file,path,mode);
}
