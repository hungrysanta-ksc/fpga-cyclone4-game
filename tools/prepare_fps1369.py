# SPDX-License-Identifier: MIT
"""Assign one free suffix to all four SD debug files. Keep 1368 release."""
import shutil,sys
from prepare_boards1311 import PROBES,REPO,edit
BASE=PROBES/'nes-window1368/arm01'
OUT=PROBES/'nes-window1369'

def prepare(trial):
    assert not trial.exists()
    for mode in ('debug','release'):
        link=trial/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        if mode=='release':continue
        s=link/'src'
        edit(s/'nes_checkpoint112.h',('#define NES_CHECKPOINT112_H',
             '#define NES_CHECKPOINT112_H\nconst char *nes_log_path1369(unsigned kind);'))
        edit(s/'nes_checkpoint112.c',('static bool enabled;',r'''static bool enabled;
/* Foreground only. 51 bytes suffice even with a ten-digit suffix.
 * Probe complete sets before creating the first progress sector. */
static unsigned run_number;
const char *nes_log_path1369(unsigned kind){
 static const char tags[][10]={"progress","game-last","stop","frame"};
 static char path[52];
 char suffix[16]="";
 if(run_number)snprintf(suffix,sizeof suffix," (%u)",run_number);
 snprintf(path,sizeof path,"/sd2snes/nes-%s-debug1369%s.%s",tags[kind],suffix,kind<2?"txt":"bin");
 return path;
}'''),
        (' window=true;', ''' window=true;
 if(!sequence){
  for(unsigned k=0;k<4;){
   FRESULT rc=f_stat(nes_log_path1369(k),NULL);
   if(rc==FR_NO_FILE)k++;
   else if(rc==FR_OK && ++run_number)k=0;
   else goto fail;
  }
 }'''),
        ('"/sd2snes/nes-progress-debug1368.txt"','nes_log_path1369(0)'),
        ('FA_CREATE_ALWAYS','FA_CREATE_NEW'),('DEBUG1368','DEBUG1369'))
        edit(s/'nes_menu_diagnostic.c',('FA_CREATE_ALWAYS','FA_CREATE_NEW'),
             *[(f'"/sd2snes/nes-{tag}-debug1368.{ext}"',f'nes_log_path1369({k})')
               for k,(tag,ext) in enumerate([('game-last','txt'),('stop','bin'),('frame','bin')],1)])
        edit(s/'nes_runtime_board165.inc',('buf[1]=1368','buf[1]=1369'))
        edit(s/'nes_budget210.c',('edition=1368','edition=1369'))
        for f in s.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
