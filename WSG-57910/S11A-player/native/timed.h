#pragma once
#include "bus.h"

// Offline and muted bench use only. Counts are MPSSE SET_HIGH commands,
// not microseconds. Never clock SK (D0 is the voice address).
enum { PAD_SETUP=48, PAD_MAX=1536, GROUP_MAX=5, GROUP_BYTES=65536 };
typedef struct {
    BYTE data[GROUP_BYTES];
    unsigned bytes,count;
    bool sample;
} TimedGroup;

static void gpio(TimedGroup *g,BYTE cmd,BYTE value,BYTE mask){
    g->data[g->bytes++]=cmd;
    g->data[g->bytes++]=value;
    g->data[g->bytes++]=mask;
}
static void hold_c(TimedGroup *g,BYTE x,unsigned n){
    for(unsigned i=0;i<n;i++)gpio(g,0x82,x,0x3f);
}
static bool append_muted(TimedGroup *g,int ch,int op,int v,unsigned pad){
    if((unsigned)ch>=4||(unsigned)op>6||(unsigned)v>=128||
       (op==5?(v&15)!=0:v>=120)||pad>PAD_MAX||g->count>=GROUP_MAX)return false;
    unsigned need=9+3*(PAD_SETUP+2*pad)+(g->sample?2:0);
    if(g->bytes+need+1>sizeof g->data)return false;
    BYTE d=ch|(op<<2)|((v&64)>>1),x=v&63;
    gpio(g,0x80,d,0xff);
    hold_c(g,x,PAD_SETUP);
    gpio(g,0x80,d|64,0xff);
    hold_c(g,x,pad);
    if(g->sample)g->data[g->bytes++]=0x83;
    gpio(g,0x80,d,0xff);
    hold_c(g,x,pad);
    if(g->sample)g->data[g->bytes++]=0x83;
    g->count++;
    return true;
}
