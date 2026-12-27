#pragma once
#include "player.h"
typedef struct {
    unsigned count,slow, polls;
    double worst,late,wake;
    unsigned pitchWrites,gateLate,highPolls,lowPolls;
    double highMax,lowMax,readMax,writeMax,gateMax;
    unsigned gaps,heldGaps,shortGaps;
    double gapStart,gapMax,gapAt,gateAt;
    double last_ms, last_at;
    int last_ch,last_op;
    unsigned buckets[501]; // 10 us steps, capped at 5 ms
    int prepared,merged,attacks;
    bool isolated,mmcss;
} Metrics;
// Timing only. No note, waveform or MIDI data is exported.
typedef struct {
    double start,end,high,low,read,write,due;
    unsigned up,down;
    int ch,op,level;
} RequestTime;
typedef struct {
    int64_t freq,base;
    HANDLE timer,mmcss,desktop;
    DWORD_PTR old_cpu,old_desktop;
} Clock;
typedef struct {int op,v;} Cmd;
typedef struct {
    int memory[VOICES][6]; // offline protocol check only
    bool offline,silent,linked,fault;
    Metrics timing;
    RequestTime last,*log;
    size_t capacity;
    int64_t origin,freq;
    double songTime;
    bool measuring;
    char error[256];
} Bus;
int64_t qpc(void);
bool clock_open(Clock *t, bool isolate,Metrics *timing);
void clock_close(Clock *t);
void clock_wait(Clock *t,double ms,HANDLE cancel,Metrics *timing);
void codes_init(void);
// D5 both selects the digit bank and carries payload bit 6. Return -1 on mismatch.
static inline int r3_address(int ch,int op,int v){
    if((unsigned)ch>=VOICES||(unsigned)op>7||(unsigned)v>127)return -1;
    static const int group[2][8]={{2,3,4,-1,-1,0,1,-1},{-1,-1,-1,2,3,0,1,4}};
    int g=group[v>>6][op];
    if(g<0 || (op==7 && v<120) || (op==6 && (v<64?v>45:v>117)))return -1;
    return 6*g+ch+((v&64)>>1);
}
int pitch_plan(int old,int target,Cmd result[5]);
bool bridge_present(void);
bool bridge_open(Bus *b);
void bridge_close(Bus *b);
bool mute(Bus *b);
bool check_muted(Bus *b);
bool transmit(Bus *b,int ch,int op,int value);
cJSON *snapshot(Bus *b,int hz,const char *kind,bool verify);
