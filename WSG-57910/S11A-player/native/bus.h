#pragma once
#include "player.h"
typedef struct {
    unsigned count,slow, polls;
    double worst,late,wake;
    double last_ms, last_at;
    int last_ch,last_op;
    unsigned buckets[501]; // 10 us steps, capped at 5 ms
    int prepared,merged,attacks;
    bool isolated,mmcss;
} Metrics;
typedef struct {
    int64_t freq,base;
    HANDLE timer,mmcss,desktop;
    DWORD_PTR old_cpu,old_desktop;
} Clock;
typedef struct {int op,v;} Cmd;
typedef struct {
    int memory[4][6]; // offline protocol check only
    bool offline,silent,linked,fault;
    Metrics timing;
    char error[256];
} Bus;
int64_t qpc(void);
bool clock_open(Clock *t, bool isolate,Metrics *timing);
void clock_close(Clock *t);
void clock_wait(Clock *t,double ms,HANDLE cancel,Metrics *timing);
void codes_init(void);
int pitch_plan(int old,int target,Cmd result[5]);
bool bridge_present(void);
bool bridge_open(Bus *b);
void bridge_close(Bus *b);
bool mute(Bus *b);
bool check_muted(Bus *b);
bool transmit(Bus *b,int ch,int op,int value);
cJSON *snapshot(Bus *b,int hz,const char *kind,bool verify);
