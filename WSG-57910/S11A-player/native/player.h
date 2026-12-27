#pragma once
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include "cJSON.h"

enum { MAX_LIFT = 5, VOICES = 6, FRAME_TICKS = 42 * VOICES, WORK_BYTES = 6 * VOICES };

typedef struct { double start,off; int key; double vel; } Note;
typedef struct { Note *note; int count; } Lane;
typedef struct { double raw[3],effective[3],meanRank; int muted,count; } Stats;
typedef struct { Lane lanes[VOICES]; Stats stats; double *sorted; int omitted; } Song;
typedef struct { double ms; int key,step,tone; bool attack; } Event;
typedef struct { Event *data; int count,capacity; } Events;
typedef struct { int level; double draw_gain,peak; bool has_peak,has_carrier; Event carrier; } EgMemory;
typedef struct {
    int ar,dr,sl,rr,vol,ksl;
    bool eg,sus,ksr,am,draw;
    double period;
    int waves[5],curves[5][32],lengths[5];
} Env;
typedef struct {
    int clockHz,wave,tail,volume,lift;
    double decay,speed;
    bool drums,pianoPriority,calibrated,ymRom,pianoRom;
    Env env;
} Config;

bool song_load(const wchar_t *path,const Config *cfg,Song *out,volatile LONG *cancel,char *err);
void song_free(Song *song);
bool config_parse(const cJSON *obj,Config *cfg,char *err);
bool calibration_init(char *err);
cJSON *preview(const cJSON *obj,const Stats *stats,char *err);
double peak_level(const Stats *stats,const double *sorted,const Config *cfg,double vel);
bool render_note(const Note *note,double limit,const Config *cfg,const Song *song,EgMemory *mem,Events *out,char *err);

bool resolve_midi(const char *relative,wchar_t *out,char *err);
bool player_init(int argc,wchar_t **argv,char *err);
void player_close(void);
int diagnostic(int argc,wchar_t **argv);
cJSON *read_json(const wchar_t *path);
cJSON *player_request(const char *path,const cJSON *body,char *err);
