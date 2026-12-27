// Offline scheduling test. No HTTP, D2XX, real-time waits, audio or MIDI output.
// Link the real engine, envelope, pitch and SMF reader against a virtual clock.
#include "engine.h"
#include <assert.h>
#include <wchar.h>
#ifdef NDEBUG
#error This test requires assertions
#endif

extern int apply_code(int old,int op,int code);
static int64_t ticks;
static double cost,stallAt,stallMs;
static int k[VOICES],levels[VOICES],gaps,heldGaps;
static double noSound,totalGap,longest,first,peakBurst,burst,cutoff;
static unsigned prefixWrites,prefixAttacks;
static int prefixPrepared,prefixGaps;
static bool started,injected,details;
static Track *track;
static int lastCh;

int64_t qpc(void){return ticks;}
void clock_wait(Clock *c,double ms,HANDLE stop,Metrics *m){
    (void)stop;(void)m;
    int64_t next=c->base+(int64_t)ceil(ms*10000.);
    ticks=next>ticks?next:ticks+1;
}
bool take_patch(Track *t){(void)t;return false;}
void publish_track(Track *t,bool full){
    (void)full;
    if(t->position<=cutoff){
        Metrics *m=&t->bus->timing;
        prefixWrites=m->count;
        prefixAttacks=m->attacks;
        prefixPrepared=m->prepared;
        prefixGaps=gaps;
    }
    // Every currently sounding pitch must be completely programmed.
    for(int i=0;i<VOICES;i++)if(levels[i]){
        Event e=t->voices[i];
        assert(k[i]==(e.tone&128?1048576-e.step:e.step));
        assert((e.tone&15)==levels[i]);
    }
}
cJSON *read_json(const wchar_t *path){
    FILE *f=_wfopen(path,L"rb");
    if(!f)return NULL;
    char text[65536];
    size_t n=fread(text,1,sizeof text-1,f);
    fclose(f);
    text[n]=0;
    return cJSON_Parse(text);
}
static bool held(double time){
    for(int i=0;i<VOICES;i++){
        Lane *l=track->song.lanes+i;
        int j=0;
        while(j<l->count&&l->note[j].start<=time)j++;
        if(j>0&&l->note[j-1].off>time)return true;
    }
    return false;
}
bool transmit(Bus *b,int ch,int op,int value){
    double start=(ticks-b->origin)/10000.;
    ticks+=llround(cost*10000.);
    if(stallMs&&!injected&&start>=stallAt){
        injected=true;
        ticks+=llround(stallMs*10000.);
        if(details)printf("stall at %.3f ms op %d\n",start,op);
    }
    double end=b->last.end=(ticks-b->origin)/10000.;
    b->timing.count++;
    if(op!=5){
        assert(!levels[ch]);
        k[ch]=apply_code(k[ch],op,value);
        b->timing.pitchWrites++;
        if(lastCh!=ch)burst=0;
        peakBurst=fmax(peakBurst,++burst);
        lastCh=ch;
        return true;
    }
    burst=0;
    bool silent=!(levels[0]|levels[1]|levels[2]|levels[3]|levels[4]|levels[5]);
    levels[ch]=value&15;
    if(!silent&&!(levels[0]|levels[1]|levels[2]|levels[3]|levels[4]|levels[5]))noSound=end;
    if(levels[ch]){
        if(silent&&started&&end-noSound>=50){
            bool hold=held((noSound+end)*.5);
            heldGaps+=hold;
            if(details)printf("all zero %.3f..%.3f ms (%.3f ms), key held at midpoint %d\n",
                              noSound,end,end-noSound,hold);
            if(!gaps++)first=noSound;
            totalGap+=end-noSound;
            longest=fmax(longest,end-noSound);
        }
        started=true;
    }
    return true;
}
int wmain(int argc,wchar_t **argv){
    if(argc<3){
        fputs("test_schedule <local.mid> <request.json> [cost_ms [stall_at_ms stall_ms [details]]]\n",stderr);
        return 2;
    }
    cost=argc>3?wcstod(argv[3],NULL):0;
    stallAt=argc>4?wcstod(argv[4],NULL):0;
    stallMs=argc>5?wcstod(argv[5],NULL):0;
    details=argc>6;
    if(!isfinite(cost)||!isfinite(stallAt)||!isfinite(stallMs)||
       cost<0||cost>1000||stallMs<0||stallMs>60000)return 2;
    Bus b={0};
    Track t={.bus=&b,.clock={.freq=10000000}};
    track=&t;
    codes_init();
    cJSON *obj=read_json(argv[2]);
    if(!obj||!calibration_init(t.error)||
       !config_parse(cJSON_GetObjectItemCaseSensitive(obj,"cfg"),&t.cfg,t.error)){
        fprintf(stderr,"Check input JSON and calibration: %s\n",t.error);
        cJSON_Delete(obj);
        return 2;
    }
    cutoff=1000*cJSON_GetNumberValue(cJSON_GetObjectItemCaseSensitive(obj,"position"));
    cJSON_Delete(obj);
    if(!song_load(argv[1],&t.cfg,&t.song,NULL,t.error)||!run_score(&t)){
        fprintf(stderr,"Schedule test failed: %s\n",t.error);
        song_free(&t.song);
        return 1;
    }
    Metrics *m=&b.timing;
    assert(m->gaps==(unsigned)gaps&&m->heldGaps==(unsigned)heldGaps);
    if(gaps)assert(fabs(m->gapMax-longest)<.001);
    if(cutoff>0)printf("prefix_ms=%.3f writes=%u pre=%d gates=%u gaps50=%d\n",
                        cutoff,prefixWrites,prefixPrepared,prefixAttacks,prefixGaps);
    printf("cost=%.3f stall=%.2f notes=%d assigned=%d writes=%u pitch=%u pre=%d maxBurst=%.0f "
           "gates=%d late=%.3f gateDelay=%.3f gateOver5=%u merges=%d "
           "gaps50=%d held=%d total=%.3f longest=%.3f first=%.3f duration=%.3f short=%u gateAt=%.3f\n",
           cost,injected?stallMs:0,t.song.stats.count,t.song.stats.count-t.song.omitted,
           m->count,m->pitchWrites,m->prepared,peakBurst,m->attacks,m->late,m->gateMax,m->gateLate,
           m->merged,gaps,heldGaps,totalGap,longest,first,t.finish,m->shortGaps,m->gateAt);
    song_free(&t.song);
    return 0;
}
