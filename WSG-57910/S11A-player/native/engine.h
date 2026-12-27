#pragma once
#include "bus.h"

typedef struct {
    Config cfg;
    Song song;
    Clock clock;
    Bus *bus;
    // Optional test transport for one due operation or one complete pitch.
    bool (*send_group)(Bus *,int,const Cmd *,int);
    double start,finish,position;  // milliseconds
    Event voices[VOICES];
    HANDLE wake;
    volatile LONG cancel,switching,edited;
    char error[256];
} Track;
bool take_patch(Track *t);
void publish_track(Track *t,bool full);
bool run_score(Track *t);
