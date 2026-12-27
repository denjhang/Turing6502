/* Offline only. Optionally pass MIDI files to measure the board codes over
   held time, excluding Attack, Release, Damp and rests. No FTDI calls. */
#include "envelope.c"
#include <assert.h>

cJSON *read_json(const wchar_t *path) {
    FILE *f=_wfopen(path,L"rb");
    if(!f)return NULL;
    char data[65536];
    size_t n=fread(data,1,sizeof data-1,f);
    fclose(f);
    data[n]=0;
    return cJSON_Parse(data);
}

static Config piano(void){
    return (Config){.volume=15,.lift=3,.clockHz=4000000,.speed=1,.pianoPriority=true,
        .pianoRom=true,.ymRom=true,.calibrated=true,.wave=8,
        .env={.ar=12,.dr=4,.sl=2,.rr=3,.period=16.667,.waves={-1,-1,-1,-1,-1}}};
}
typedef struct {double ms,weighted,low,zero,bottom,upper;} Window;
static void measure(const wchar_t *path,Config *cfg){
    Song song={0};
    char err[256]={0};
    if(!song_load(path,cfg,&song,NULL,err)){fprintf(stderr,"%s\n",err);exit(1);}
    Window w[2]={0};
    for(int ch=0;ch<VOICES;ch++){
        Lane l=song.lanes[ch];
        EgMemory m={.level=127};
        for(int i=0;i<l.count;i++){
            const Note *v=l.note+i;
            double end=i+1<l.count?l.note[i+1].start:INFINITY;
            double peak=peak_level(&song.stats,song.sorted,cfg,v->vel);
            Render r={.cfg=cfg,.mem=&m,.preview=cJSON_CreateArray(),.origin=v->start,
                .gate=v->off-v->start,.limit=end-v->start,.key=v->key,.peak=peak,
                .previous=m.peak,.err=err};
            assert(r.preview && adsr(&r));
            m.peak=peak;
            cJSON *row;
            cJSON_ArrayForEach(row,r.preview){
                int stage=cJSON_GetArrayItem(row,2)->valueint;
                if(stage!=DECAY&&stage!=SUSTAIN)continue;
                int code=cJSON_GetArrayItem(row,4)->valueint;
                double t=cJSON_GetArrayItem(row,0)->valuedouble;
                double until=fmin(r.gate,r.limit);
                if(row->next)until=fmin(until,cJSON_GetArrayItem(row->next,0)->valuedouble);
                double dt=fmax(0,until-t);
                Window *p=&w[stage-DECAY];
                p->ms+=dt;p->weighted+=dt*code;
                if(code==1||code==2)p->low+=dt;
                if(!code)p->zero+=dt;
                if(code<=4)p->bottom+=dt;
                if(code>=8)p->upper+=dt;
            }
            cJSON_Delete(r.preview);
        }
    }
    printf("%d,%.3f",song.stats.count,song.stats.effective[1]);
    for(int i=0;i<2;i++)printf(",%.3f,%.3f,%.3f,%.3f,%.3f,%.3f",w[i].ms,w[i].weighted,w[i].low,w[i].zero,w[i].bottom,w[i].upper);
    puts("");
    song_free(&song);
}
int wmain(int argc,wchar_t **argv){
    char err[256]={0};
    assert(calibration_init(err));
    Config cfg=piano();
    if(argc>1){
        puts("notes,mean,D_ms,D_code_ms,D_low_ms,D_zero_ms,D_bottom_ms,D_upper_ms,S_ms,S_code_ms,S_low_ms,S_zero_ms,S_bottom_ms,S_upper_ms");
        for(int i=1;i<argc;i++)measure(argv[i],&cfg);
        return 0;
    }
    Stats stats={.count=5,.effective={26,60,95},.meanRank=.6};
    double levels[]={26,42,49,88,95};
    for(int lift=0;lift<=5;lift++){
        cfg.lift=lift;
        assert(fabs(peak_level(&stats,levels,&cfg,26)*15-(1+lift))<1e-6);
        assert(fabs(peak_level(&stats,levels,&cfg,60)*15-fmin(9.26+lift,12.13))<1e-6);
        assert(peak_level(&stats,levels,&cfg,95)==1);
        assert(peak_level(&stats,levels,&cfg,0)==0);
        cJSON *input=cJSON_Parse("{\"wave\":8,\"pianoRom\":true,\"volume\":15,\"speed\":1,\"tail\":-1,\"decay\":1}");
        Config parsed;
        assert(config_parse(input,&parsed,err) && parsed.lift==0);
        cJSON *val=cJSON_AddNumberToObject(input,"lift",lift);
        assert(config_parse(input,&parsed,err) && parsed.lift==lift);
        cJSON_SetNumberValue(val,6);
        assert(!config_parse(input,&parsed,err));
        cJSON_Delete(input);
    }
    assert(fabs(peak_level(&stats,levels,&cfg,60)*15-12.13)<1e-6);
    double cases[][5]={{1,1,1,1,127},{1,127,127,127,127},{89,89,90,91,91},
                        {67,67,67,67,67},{1,2,3,4,5},{123,124,125,126,127}};
    for(size_t k=0;k<sizeof cases/sizeof cases[0];k++){
        double *v=cases[k],mean=(v[0]+v[1]+v[2]+v[3]+v[4])/5;
        Stats a={.count=5,.effective={v[0],mean,v[4]},
                 .meanRank=(bound(v,5,mean,false)+bound(v,5,mean,true))/10.};
        double mid=peak_level(&a,v,&cfg,mean)*15;
        assert(fabs(peak_level(&a,NULL,&cfg,mean)*15-mid)<1e-6);
        if(v[0]!=v[4]){
            double original=1+14*(.9*a.meanRank+.05);
            assert(mid>=original && mid<=original+cfg.lift+1e-6);
            assert(fabs(peak_level(&a,v,&cfg,v[0])*15-(1+cfg.lift))<1e-6);
            assert(fabs(peak_level(&a,v,&cfg,v[4])*15-15)<1e-6);
        }else assert(mid==15);
    }
    double previous=0;
    for(int velocity=0;velocity<=127;velocity++){
        double peak=peak_level(&stats,levels,&cfg,velocity);
        assert(peak>=previous && peak<=1);
        previous=peak;
    }
    for(int lift=3;lift<=5;lift++)for(int drawn=0;drawn<2;drawn++){
        cfg.lift=lift;
        cfg.env.draw=drawn;
        for(int s=0;s<5;s++)cfg.env.lengths[s]=1;
        cfg.env.curves[ATTACK][0]=15;cfg.env.curves[DECAY][0]=10;
        cfg.env.curves[SUSTAIN][0]=6;cfg.env.curves[RELEASE][0]=8;
        for(int cap=1;cap<=15;cap++){
            cfg.volume=cap;
            for(int i=0;i<3;i++){
                Song song={.stats=stats,.sorted=levels};
                EgMemory m={.level=127};
                Note note={.key=60,.start=0,.off=600,.vel=stats.effective[i]};
                Events ev={0};
                assert(render_note(&note,INFINITY,&cfg,&song,&m,&ev,err));
                int top=0,held=0,early=0;
                for(int j=0;j<ev.count;j++){
                    int c=ev.data[j].tone&15;
                    assert(c<=cap);
                    if(c>top)top=c;
                    if(ev.data[j].ms<=220)early=c;
                    if(ev.data[j].ms<600)held=c;
                }
                assert(ev.count>0 && ev.data[ev.count-1].tone==0);
                if(cap==15){
                    const int expected[]={1+lift,12,15};
                    assert(top==expected[i] && held<top);
                    /* The score changes the strike, never the envelope ratios.
                       Draw holds at 6/15. At 220 ms C4 has reached SL 2
                       (-6 dB), then decays further before key-off. */
                    if(drawn){
                        assert(held==(int)nearbyint(top*6./15) && early==held);
                    }else{
                        assert(early==(int)nearbyint(top*pow(10.,-6./20.)));
                        assert(held>0 && held<early);
                    }
                }
                free(ev.data);
            }
        }
    }
    puts("Velocity anchors, ADSR / Draw decay, peak limits and release passed.");
    return 0;
}
