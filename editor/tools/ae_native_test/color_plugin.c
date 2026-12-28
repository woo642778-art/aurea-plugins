#include "ae_minimal.h"
#include <stdio.h>
#include <string.h>
enum { TINT=1, CENTER=2, STEPS=3, ROT=4, MIX=5, NUM=6 };
typedef struct { int32_t value, phase; char desc[32];
  int32_t valid_min, valid_max, slider_min, slider_max, dephault; } SliderDef;
typedef SliderDef FixedDef;
static PF_Err ParamsSetup(PF_InData* in, PF_OutData* out) {
    PF_ParamDef def; PF_Err err = 0;
    memset(&def,0,sizeof(def)); strcpy(def.name,"Tint");
    def.param_type=PF_Param_COLOR; def.uu.id=TINT;
    def.u.cd.dephault.alpha=0; def.u.cd.dephault.red=255;
    def.u.cd.dephault.green=128; def.u.cd.dephault.blue=0;
    def.u.cd.value=def.u.cd.dephault;
    err=PF_ADD_PARAM(in,-1,&def); if(err) return err;
    memset(&def,0,sizeof(def)); strcpy(def.name,"Center");
    def.param_type=PF_Param_POINT; def.uu.id=CENTER;
    def.u.td.dephault_x=960<<16; def.u.td.dephault_y=540<<16;
    def.u.td.value_x=def.u.td.dephault_x; def.u.td.value_y=def.u.td.dephault_y;
    err=PF_ADD_PARAM(in,-1,&def); if(err) return err;
    memset(&def,0,sizeof(def)); strcpy(def.name,"Steps");
    def.param_type=PF_Param_SLIDER; def.uu.id=STEPS;
    { SliderDef* sd=(SliderDef*)&def.u;
      sd->value=sd->dephault=3; sd->valid_min=0; sd->valid_max=10;
      sd->slider_min=0; sd->slider_max=10; }
    err=PF_ADD_PARAM(in,-1,&def); if(err) return err;
    memset(&def,0,sizeof(def)); strcpy(def.name,"Rot");
    def.param_type=PF_Param_ANGLE; def.uu.id=ROT;
    def.u.ad.value=def.u.ad.dephault=45<<16;
    err=PF_ADD_PARAM(in,-1,&def); if(err) return err;
    memset(&def,0,sizeof(def)); strcpy(def.name,"Mix");
    def.param_type=PF_Param_FIXED; def.uu.id=MIX;
    { FixedDef* fd=(FixedDef*)&def.u;
      fd->value=fd->dephault=(PF_Fixed)(0.5*65536);
      fd->valid_min=0; fd->valid_max=1<<16;
      fd->slider_min=0; fd->slider_max=1<<16; }
    err=PF_ADD_PARAM(in,-1,&def); if(err) return err;
    out->num_params=NUM; return 0;
}
static PF_Err Render(PF_ParamDef* params[], PF_EffectWorld* output) {
    PF_EffectWorld* input=&params[0]->u.ld;
    PF_Pixel tint=params[TINT]->u.cd.value;
    double cx=params[CENTER]->u.td.value_x/65536.0;
    double cy=params[CENTER]->u.td.value_y/65536.0;
    int steps=((SliderDef*)&params[STEPS]->u)->value;
    double rot=params[ROT]->u.ad.value/65536.0;
    double mix=((FixedDef*)&params[MIX]->u)->value/65536.0;
    for(int y=0;y<input->height;y++){
      PF_PixelFloat* in_row=(PF_PixelFloat*)((char*)input->data+y*input->rowbytes);
      PF_PixelFloat* out_row=(PF_PixelFloat*)((char*)output->data+y*output->rowbytes);
      for(int x=0;x<input->width;x++){
        PF_PixelFloat p=in_row[x];
        p.red=(float)(tint.red/255.0*mix+cx/10000.0);
        p.green=(float)(tint.green/255.0+cy/10000.0);
        p.blue=(float)(steps/100.0+rot/1000.0);
        p.alpha=(float)(tint.alpha/255.0);
        out_row[x]=p;
      }
    }
    return 0;
}
PF_Err EffectMain(PF_Cmd cmd, PF_InData* in, PF_OutData* out,
                  PF_ParamDef* params[], PF_EffectWorld* output, void* extra){
    (void)extra;
    switch(cmd){
      case PF_Cmd_ABOUT: snprintf(out->return_msg,sizeof(out->return_msg),"ColorPoint 1.0"); return 0;
      case PF_Cmd_GLOBAL_SETUP: out->my_version=PF_VERSION(1,0,0,0,1);
        out->out_flags=0x3000; out->out_flags2=PF_OutFlag2_FLOAT_COLOR_AWARE; /* 1<<12 = 0x1000; was 0x20 (1<<5), not FLOAT */ return 0;
      case PF_Cmd_PARAMS_SETUP: return ParamsSetup(in,out);
      case PF_Cmd_FRAME_SETUP: out->width=in->width; out->height=in->height; return 0;
      case PF_Cmd_RENDER: return Render(params,output);
      default: return 0;
    }
}
int _fltused=0;
int DllMain(void* h, unsigned long r, void* v){(void)h;(void)r;(void)v;return 1;}
