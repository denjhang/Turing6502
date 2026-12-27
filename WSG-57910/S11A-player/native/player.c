#include "engine.h"
#include <wchar.h>
#include <process.h>
#include <io.h>
#include <fcntl.h>
#include <sys/stat.h>

#define field cJSON_GetObjectItemCaseSensitive
#define num cJSON_AddNumberToObject
#define str cJSON_AddStringToObject
#define flag cJSON_AddBoolToObject
#define add cJSON_AddItemToObject

// Only the writer thread performs transactions while a song runs. Web threads
// copy a small display snapshot. The writer never waits for an HTTP response.
typedef struct {
    const char *mode;
    bool connected,linked;
    double pos,duration;
    Stats stats;
    int omitted;
    Event voices[VOICES];
    Metrics perf;
    char error[256];
    cJSON *file,*cfg,*read;
    int64_t last_probe;
    Config current;
} Display;
static Display ui={.mode="idle"};
static SRWLOCK display=SRWLOCK_INIT,commands=SRWLOCK_INIT;
static HANDLE worker;
static Track track;
static Bus bus;
static bool isolate;
static wchar_t path[32768];
static Config patch;
static cJSON *next_cfg;
static char profile[128];
static const char *mode_idle="idle";

cJSON *read_json(const wchar_t *name){
    FILE *f=_wfopen(name,L"rb");
    if(!f)return NULL;
    char *buf=NULL;
    cJSON *r=NULL;
    if(!fseek(f,0,SEEK_END)){
        long n=ftell(f);
        if(n>0&&n<=16777216&&!fseek(f,0,SEEK_SET)&&(buf=malloc((size_t)n+1))){
            if(fread(buf,1,n,f)==(size_t)n){
                buf[n]=0;
                r=cJSON_ParseWithOpts(buf,NULL,1);
            }
        }
    }
    free(buf);
    fclose(f);
    return r;
}

static cJSON *duplicate(const cJSON *obj){
    return obj?cJSON_Duplicate(obj,true):cJSON_CreateNull();
}
static void replace(cJSON **old,cJSON *value){
    cJSON_Delete(*old);
    *old=value;
}
static void publish_locked(Track *t){
    ui.pos=fmin(t->position,t->finish);
    ui.perf=t->bus->timing;
    memcpy(ui.voices,t->voices,sizeof(ui.voices));
}
void publish_track(Track *t,bool full){
    if(full){
        AcquireSRWLockExclusive(&display);
        ui.mode="playing";
        ui.duration=t->finish;
        ui.stats=t->song.stats;
        ui.omitted=t->song.omitted;
        ui.connected=ui.linked=t->bus->linked;
        ui.current=t->cfg;
    }else if(!TryAcquireSRWLockExclusive(&display))return;
    publish_locked(t);
    ReleaseSRWLockExclusive(&display);
}
bool take_patch(Track *t){
    if(!TryAcquireSRWLockExclusive(&display))return false;
    t->cfg=patch;
    replace(&ui.cfg,next_cfg);
    next_cfg=NULL;
    InterlockedExchange(&t->edited,0);
    ReleaseSRWLockExclusive(&display);
    return true;
}
static unsigned __stdcall writer(void *arg){
    Track *t=arg;
    cJSON *read=NULL;
    bool completed=false;
    if(!song_load(path,&t->cfg,&t->song,&t->cancel,t->error)||t->cancel)goto done;
    bus.timing=(Metrics){0};
    if(!bus.offline&&!clock_open(&t->clock,isolate,&bus.timing)){
        snprintf(t->error,256,"Cannot initialize the Windows playback clock");
        goto done;
    }
    if(!bridge_open(&bus)||!mute(&bus)||!check_muted(&bus))goto done;
    completed=run_score(t);
    if(!bus.fault&&mute(&bus)&&!t->switching)
        read=snapshot(&bus,t->cfg.clockHz,t->cancel?"Stopped":"Track end",bus.silent||bus.offline);
done:
    if(bus.fault){
        snprintf(t->error,256,"%s",bus.error);
        bridge_close(&bus);
        bus.fault=false;
    }
    clock_close(&t->clock);
    AcquireSRWLockExclusive(&display);
    if(read)replace(&ui.read,read);
    if(t->finish>0){
        if(completed&&!t->cancel)t->position=t->finish;
        publish_locked(t);
    }
    if(!t->cancel||bus.error[0])snprintf(ui.error,256,"%s",t->error);
    ui.mode=mode_idle;
    ui.linked=bus.linked;
    ui.last_probe=0;
    memset(ui.voices,0,sizeof(ui.voices));
    ReleaseSRWLockExclusive(&display);
    song_free(&t->song);
    return 0;
}
static bool active(void){return worker&&WaitForSingleObject(worker,0)!=WAIT_OBJECT_0;}
static bool stop_worker(bool switching,DWORD timeout){
    if(worker){
        if(switching)InterlockedExchange(&track.switching,1);
        InterlockedExchange(&track.cancel,1);
        SetEvent(track.wake);
        if(WaitForSingleObject(worker,timeout)!=WAIT_OBJECT_0)return false;
        CloseHandle(worker);
        worker=NULL;
    }
    if(track.wake){CloseHandle(track.wake);track.wake=NULL;}
    replace(&next_cfg,NULL);
    return true;
}
static cJSON *dynamics_info(const Display *s){
    const Stats *a=&s->stats;
    if(!a->count)return cJSON_CreateNull();
    cJSON *r=cJSON_CreateObject();
    add(r,"raw",cJSON_CreateDoubleArray(a->raw,3));
    add(r,"effective",cJSON_CreateDoubleArray(a->effective,3));
    num(r,"meanRank",a->meanRank);
    num(r,"muted",a->muted);
    num(r,"count",a->count);
    /* Also expose the stopped track's targets without opening the bridge. */
    cJSON *options=cJSON_AddArrayToObject(r,"levelsByLift");
    Config cfg=s->current;
    for(cfg.lift=0;cfg.lift<=MAX_LIFT;cfg.lift++){
        double levels[3];
        for(int i=0;i<3;i++)levels[i]=15*peak_level(a,NULL,&cfg,a->effective[i]);
        cJSON_AddItemToArray(options,cJSON_CreateDoubleArray(levels,3));
        if(cfg.lift==s->current.lift)add(r,"levels",cJSON_CreateDoubleArray(levels,3));
    }
    return r;
}
static cJSON *status(void){
    if(TryAcquireSRWLockExclusive(&commands)){
        if(!bus.offline&&!active()&&GetTickCount64()-(uint64_t)ui.last_probe>3000){
            bool present=bridge_present();
            if(!present&&bus.linked)bridge_close(&bus);
            AcquireSRWLockExclusive(&display);
            ui.linked=bus.linked;
            ui.connected=present;
            ui.last_probe=GetTickCount64();
            ReleaseSRWLockExclusive(&display);
        }
        ReleaseSRWLockExclusive(&commands);
    }
    AcquireSRWLockShared(&display);
    Display s=ui;
    s.file=duplicate(ui.file);
    s.cfg=duplicate(ui.cfg);
    s.read=duplicate(ui.read);
    ReleaseSRWLockShared(&display);
    cJSON *obj=cJSON_CreateObject();
    str(obj,"board","S11D R3c");str(obj,"backend","C / Win32 / D2XX");
    str(obj,"mode",s.mode);str(obj,"device",s.connected?"Connected":"Disconnected");
    flag(obj,"linked",s.linked);flag(obj,"silent",bus.silent||bus.offline);
    flag(obj,"isolationRequested",isolate);
    num(obj,"acks",s.perf.count);
    add(obj,"file",s.file);add(obj,"cfg",s.cfg);add(obj,"read",s.read);
    num(obj,"position",s.pos/1000);num(obj,"duration",s.duration/1000);
    str(obj,"error",s.error);str(obj,"calibration",profile);
    num(obj,"notes",s.stats.count);num(obj,"omitted",s.omitted);
    add(obj,"dynamics",dynamics_info(&s));
    double vel[]={s.stats.raw[0],s.stats.raw[2],15*peak_level(&s.stats,NULL,&s.current,s.stats.effective[0]),
                 15*peak_level(&s.stats,NULL,&s.current,s.stats.effective[2])};
    add(obj,"velocity",s.stats.count?cJSON_CreateDoubleArray(vel,4):cJSON_CreateNull());
    cJSON *voices=cJSON_AddArrayToObject(obj,"voices");
    for(int i=0;i<VOICES;i++){
        Event v=s.voices[i];
        int values[]={v.key,v.step,v.tone};
        cJSON *row=v.step?cJSON_CreateIntArray(values,3):cJSON_CreateNull();
        if(v.step)cJSON_AddItemToArray(row,cJSON_CreateBool(v.attack));
        cJSON_AddItemToArray(voices,row);
    }
    cJSON *p=cJSON_AddObjectToObject(obj,"timing");
    flag(p,"isolated",s.perf.isolated);flag(p,"mmcss",s.perf.mmcss);
    num(p,"maxRequestMs",s.perf.worst);num(p,"requestsOver5ms",s.perf.slow);
    num(p,"maxLateMs",s.perf.late);num(p,"maxWakeLateMs",s.perf.wake);
    num(p,"extraPolls",s.perf.polls);num(p,"merged",s.perf.merged);
    num(p,"preparedPitches",s.perf.prepared);num(p,"attacks",s.perf.attacks);
    num(p,"pitchWrites",s.perf.pitchWrites);
    num(p,"ackHighRetries",s.perf.highPolls);num(p,"ackLowRetries",s.perf.lowPolls);
    num(p,"maxHighRoundTripMs",s.perf.highMax);num(p,"maxLowRoundTripMs",s.perf.lowMax);
    num(p,"maxDriverReadMs",s.perf.readMax);num(p,"maxDriverWriteMs",s.perf.writeMax);
    num(p,"maxGateDelayMs",s.perf.gateMax);num(p,"gatesOver5ms",s.perf.gateLate);
    num(p,"maxGateDueMs",s.perf.gateAt);
    num(p,"zeroGaps5To50ms",s.perf.shortGaps);num(p,"zeroGaps50ms",s.perf.gaps);
    num(p,"heldZeroGaps50ms",s.perf.heldGaps);
    num(p,"maxZeroGapMs",s.perf.gapMax);num(p,"maxZeroGapStartMs",s.perf.gapAt);
    unsigned total=0;
    for(int i=0;i<500&&s.perf.count;i++){
        total+=s.perf.buckets[i];
        if((uint64_t)total*100>=(uint64_t)s.perf.count*99){
            num(p,"p99BelowMs",(i+1)*.01);
            break;
        }
    }
    if(s.perf.slow){
        cJSON *last=cJSON_AddObjectToObject(p,"lastSlow");
        num(last,"ms",s.perf.last_ms);num(last,"voice",s.perf.last_ch);
        num(last,"op",s.perf.last_op);num(last,"at",s.perf.last_at);
    }
    return obj;
}
static bool error_text(char *err,const char *text){snprintf(err,256,"%s",text);return false;}
static bool start(const cJSON *body,bool restore,char *err){
    const cJSON *name=field(body,"file"),*obj=field(body,"cfg");
    Config cfg;
    if(!config_parse(obj,&cfg,err))return false;
    const cJSON *value=field(body,restore?"position":"start");
    double from=value?cJSON_GetNumberValue(value):0;
    if(!(from>=0&&from<=21601))return error_text(err,"Invalid seek position");
    wchar_t local[32768];
    if(!cJSON_IsString(name)||!resolve_midi(name->valuestring,local,err))
        return error_text(err,"Select a MIDI file in the library");
    if(!stop_worker(true,5000))return error_text(err,"Waiting for USB transfers to finish");
    wcscpy(path,local);
    track=(Track){.cfg=cfg,.start=from*1000,.bus=&bus};
    if(!restore&&!(track.wake=CreateEventW(NULL,TRUE,FALSE,NULL)))return error_text(err,"Cannot create cancel event");
    AcquireSRWLockExclusive(&display);
    ui.mode=restore?mode_idle:"loading";
    ui.error[0]=0;
    replace(&ui.file,duplicate(name));
    replace(&ui.cfg,duplicate(obj));
    ui.current=cfg;
    ui.pos=from*1000;
    ui.duration=0;
    ui.stats=(Stats){0};
    ui.perf=(Metrics){0};
    ui.omitted=0;
    if(restore){
        double duration=cJSON_GetNumberValue(field(body,"duration"));
        if(duration>0&&duration<86400)ui.duration=duration*1000;
        const char *mode=cJSON_GetStringValue(field(body,"mode"));
        if(mode&&!strcmp(mode,"paused"))ui.mode="paused";
        Song song;
        if(song_load(path,&cfg,&song,NULL,err)){
            ui.stats=song.stats;
            ui.omitted=song.omitted;
            song_free(&song);
        }
    }else{
        worker=(HANDLE)_beginthreadex(NULL,0,writer,&track,0,NULL);
        if(!worker){
            ui.mode=mode_idle;
            CloseHandle(track.wake);
            track.wake=NULL;
            error_text(err,"Cannot start playback thread");
        }
    }
    ReleaseSRWLockExclusive(&display);
    return restore||worker!=NULL;
}
static bool command(const char *op,const cJSON *body,char *err){
    if(!strcmp(op,"/play"))return start(body,false,err);
    if(!strcmp(op,"/instrument")){
        const cJSON *obj=field(body,"cfg");
        Config cfg;
        if(!config_parse(obj,&cfg,err))return false;
        AcquireSRWLockExclusive(&display);
        const Config *old=&ui.current;
        bool ok=true;
        if(!strcmp(ui.mode,"playing")||!strcmp(ui.mode,"loading")){
            if(old->speed!=cfg.speed||old->clockHz!=cfg.clockHz||old->drums!=cfg.drums||
               old->ymRom!=cfg.ymRom||old->pianoRom!=cfg.pianoRom||old->pianoPriority!=cfg.pianoPriority)
                ok=error_text(err,"Stop before changing playback settings");
            else{
                patch=cfg;
                replace(&next_cfg,duplicate(obj));
                InterlockedExchange(&track.edited,1);
            }
        }
        ReleaseSRWLockExclusive(&display);
        return ok;
    }
    if(!strcmp(op,"/stop")||!strcmp(op,"/pause")){
        if(!stop_worker(false,5000))return error_text(err,"Waiting for USB transfers to finish");
        AcquireSRWLockExclusive(&display);
        if(!strcmp(op,"/stop")){ui.mode=mode_idle;ui.pos=0;}
        else if(!ui.error[0])ui.mode="paused";
        ReleaseSRWLockExclusive(&display);
        return true;
    }
    if(strcmp(op,"/read")&&strcmp(op,"/release"))return error_text(err,"Unknown command");
    if(active())return error_text(err,"Pause or stop before reading or releasing the device");
    cJSON *read=NULL;
    if(!strcmp(op,"/release"))bridge_close(&bus);
    else{
        const cJSON *p=field(body,"clockHz");
        double hz=p?cJSON_GetNumberValue(p):4000000;
        if(hz!=4000000&&hz!=5000000&&hz!=6000000)return error_text(err,"Invalid clock");
        if(bridge_open(&bus))read=snapshot(&bus,(int)hz,"Manual",false);
        if(!read){error_text(err,bus.error);bridge_close(&bus);}
    }
    AcquireSRWLockExclusive(&display);
    ui.linked=bus.linked;
    ui.last_probe=0;
    if(read){replace(&ui.read,read);ui.error[0]=0;ui.connected=bus.linked;}
    ReleaseSRWLockExclusive(&display);
    return !err[0];
}
cJSON *player_request(const char *op,const cJSON *body,char *err){
    if(!body&&!strcmp(op,"/state"))return status();
    if(!cJSON_IsObject(body)){error_text(err,"Invalid command");return NULL;}
    if(!strcmp(op,"/preview")){
        AcquireSRWLockShared(&display);
        Stats stats=ui.stats;
        ReleaseSRWLockShared(&display);
        return preview(body,stats.count?&stats:NULL,err);
    }
    AcquireSRWLockExclusive(&commands);
    bool ok=command(op,body,err);
    ReleaseSRWLockExclusive(&commands);
    if(!ok)return NULL;
    cJSON *out=cJSON_CreateObject();
    flag(out,"ok",true);
    return out;
}
bool player_init(int argc,wchar_t **argv,char *err){
    codes_init();
    if(!calibration_init(err))return false;
    cJSON *cal=read_json(L"inst16-volume.json");
    const char *s=cJSON_GetStringValue(field(cJSON_GetArrayItem(cal,0),"profile"));
    snprintf(profile,sizeof(profile),"%s",s?s:"Inst16");
    cJSON_Delete(cal);
    ui.file=cJSON_CreateString("");
    for(int i=1;i<argc;i++){
        if(!wcscmp(argv[i],L"--isolate-codex"))isolate=true;
        if(!wcscmp(argv[i],L"--offline-test"))bus.offline=true;
        if(!wcscmp(argv[i],L"--silent-test")||!wcscmp(argv[i],L"--silent"))bus.silent=true;
        if(!wcscmp(argv[i],L"--restore")&&i+1<argc){
            cJSON *data=read_json(argv[++i]);
            if(data&&!start(data,true,err))fprintf(stderr,"Restore skipped: %s\n",err);
            err[0]=0;
            cJSON_Delete(data);
        }
    }
    return true;
}
static HANDLE test_done;
static BOOL WINAPI cancel_test(DWORD code){
    InterlockedExchange(&track.cancel,1);
    if(code==CTRL_CLOSE_EVENT||code==CTRL_SHUTDOWN_EVENT)WaitForSingleObject(test_done,4500);
    return TRUE;
}
int diagnostic(int argc,wchar_t **argv){
    if(argc<3){fputs("Expected a JSON play request path\n",stderr);return 2;}
    FILE *log=NULL;
    for(int i=3;i<argc;i++)if(!wcscmp(argv[i],L"--trace")){
        int fd=log||++i>=argc?-1:_wopen(argv[i],_O_CREAT|_O_EXCL|_O_WRONLY|_O_BINARY,_S_IREAD|_S_IWRITE);
        if(fd<0||!(log=_fdopen(fd,"wb"))){
            if(fd>=0)_close(fd);
            fputs("Trace needs a new output file\n",stderr);
            return 2;
        }
        bus.capacity=100000;
        bus.log=calloc(bus.capacity,sizeof(RequestTime));
        if(!bus.log){fclose(log);return 2;}
    }
    cJSON *obj=read_json(argv[2]);
    char err[256]="";
    if(!obj||!start(obj,false,err)){
        fprintf(stderr,"Cannot start test: %s\n",err);
        cJSON_Delete(obj);
        if(log)fclose(log);
        free(bus.log);
        return 2;
    }
    cJSON_Delete(obj);
    test_done=CreateEventW(NULL,TRUE,FALSE,NULL);
    if(test_done)SetConsoleCtrlHandler(cancel_test,TRUE);
    while(WaitForSingleObject(worker,42)==WAIT_TIMEOUT){
        cJSON *s=status();
        char *data=cJSON_PrintUnformatted(s);
        free(data);
        cJSON_Delete(s);
    }
    if(log){
        fputs("start_ms,end_ms,ch,op,level,high_ms,low_ms,read_max_ms,write_max_ms,up_retry,down_retry,gate_due_ms\n",log);
        for(unsigned i=0;i<bus.timing.count&&i<bus.capacity;i++){
            RequestTime *r=bus.log+i;
            fprintf(log,"%.4f,%.4f,%d,%d,%d,%.4f,%.4f,%.4f,%.4f,%u,%u,%.4f\n",
                r->start,r->end,r->ch,r->op,r->level,r->high,r->low,r->read,r->write,r->up,r->down,r->due);
        }
        if(ferror(log)||bus.timing.count>bus.capacity)snprintf(ui.error,256,"Trace incomplete");
        if(fclose(log))snprintf(ui.error,256,"Trace flush failed");
        free(bus.log);
    }
    cJSON *s=status();
    cJSON_DeleteItemFromObject(s,"file");
    char *data=cJSON_PrintUnformatted(s);
    puts(data);
    free(data);
    cJSON_Delete(s);
    if(test_done){
        SetConsoleCtrlHandler(cancel_test,FALSE);
        SetEvent(test_done);
        CloseHandle(test_done);
    }
    return track.cancel||ui.error[0]||!ui.perf.count||!ui.read;
}
void player_close(void){
    stop_worker(false,INFINITE);
    bridge_close(&bus);
    cJSON_Delete(ui.cfg);
    cJSON_Delete(ui.file);
    cJSON_Delete(ui.read);
}
