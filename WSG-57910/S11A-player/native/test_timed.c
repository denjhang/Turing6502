// S11D R2 4 MHz bench, no player or HTTP server. Default is offline.
// Reuse the exact D2XX command functions and the original ACK read path.
#include "bus.c"
#include "timed.h"
#include "engine.h"
#include <wchar.h>
#include <assert.h>
#ifdef NDEBUG
#error assertions required
#endif

static TimedGroup group;
static unsigned pad_count;
static bool idle_confirmed;
static Bus bus={.silent=true};
static int64_t freq;
static double longest_submit,longest_read,latest_fence;
static void begin(bool sample){
    group.count=group.bytes=0;
    group.sample=sample;
}
static void add(int ch,int op,int v){
    assert(append_muted(&group,ch,op,v,pad_count));
}
static bool submit(BYTE *edges){
    assert(group.count&&group.sample==(edges!=NULL));
    if(edges)group.data[group.bytes++]=0x87;
    idle_confirmed=false;
    int64_t start=qpc();
    if(!write_bytes(&bus,group.data,group.bytes))return false;
    int64_t end=qpc();
    longest_submit=fmax(longest_submit,(end-start)*1000./freq);
    if(edges){
        if(!read_bytes(&bus,edges,2*group.count))return false;
        longest_read=fmax(longest_read,(qpc()-end)*1000./freq);
    }
    return true;
}
// Separate fence with the last address/data unchanged. Never issue a read
// command (which changes the address) until REQ is drained and ACK is low.
static bool fence(void){
    BYTE sample[]={0x83,0x87};
    DWORD n=0;
    int64_t start=qpc();
    if(!write_bytes(&bus,sample,sizeof sample)||ack(&bus,false)<0)return false;
    if(FT_GetQueueStatus(dev,&n)||n)return fail(&bus,"Unexpected RX bytes");
    idle_confirmed=true;
    latest_fence=(qpc()-start)*1000./freq;
    return true;
}
static bool edges_ok(const BYTE *edges,int count){
    for(int i=0;i<2*count;i++){
        if((edges[i]&64)!=(i%2?0:64)){
            fprintf(stderr,"ACK mismatch on write %d, edge %s, GPIO=%02x\n",i/2,i%2?"fall":"rise",edges[i]);
            return false;
        }
    }
    return true;
}
static bool check_words(int *phase,const int *words,const int *tones){
    for(int pass=0;pass<2;pass++){
        for(int ch=0;ch<4;ch++){
            int k=0,p=0;
            for(int j=0;j<5;j++){
                int x=byte_at(&bus,ch,j);
                if(x<0)return false;
                k|=(x>>4)<<(4*j);
                p|=(x&15)<<(4*j);
            }
            int tone=byte_at(&bus,ch,5);
            if(tone<0)return false;
            if(phase&&phase[ch]<0)phase[ch]=p;
            if(k!=words[ch]||tone!=tones[ch]||(phase&&p!=phase[ch])){
                fprintf(stderr,"pass=%d ch=%d K=%05x/%05x tone=%02x/%02x phase=%05x/%05x\n",
                    pass+1,ch,k,words[ch],tone,tones[ch],p,phase?phase[ch]:p);
                return false;
            }
        }
    }
    return true;
}
// One invariant voice, operation and value, including between probes.
// This deliberately includes too-short pulses as negative controls.
static bool probe(void){
    const unsigned pads[]={0,16,32,48,64,96,128,160,192,224,256,320,384,448,512,640,768,1024,1280,1536};
    if(request(&bus,0,5,0)<0)return false;
    for(size_t j=0;j<sizeof pads/sizeof pads[0];j++){
        pad_count=pads[j];
        int missed=0,busy=0;
        int64_t start=qpc();
        for(int i=0;i<96;i++){
            BYTE edges[2];
            begin(true);
            add(0,5,0);
            if(!submit(edges)||!fence())return false;
            missed+=!(edges[0]&64);
            busy+=!!(edges[1]&64);
        }
        printf("pad=%u probes=96 missed=%d busy=%d wall_with_fence_ms=%.3f\n",
               pad_count,missed,busy,(qpc()-start)*1000./freq);
    }
    return true;
}
static const int zero[4]={0};
// Repeat the identical C latch value. No REQ edges, no ACK samples, no
// song engine and no console or file I/O during the measurement window.
static bool idle_test(int *phase){
    if(request(&bus,0,5,0)<0)return false;
    BYTE same[]={0x82,0,0x3f};
    Clock clock={0};
    Metrics m={0};
    HANDLE cancel=CreateEventW(NULL,FALSE,FALSE,NULL);
    if(!cancel)return false;
    if(!clock_open(&clock,false,&m)){CloseHandle(cancel);return false;}
    double at[128],cost[128],worst=0;
    int count=0,slow=0;
    clock.base=qpc();
    for(int ms=1;ms<=30000;ms++){
        clock_wait(&clock,ms,cancel,&m);
        int64_t start=qpc();
        if(!write_bytes(&bus,same,sizeof same))break;
        int64_t end=qpc();
        double dt=(end-start)*1000./freq;
        if(dt>=5){
            if(slow<128){at[slow]=(start-clock.base)*1000./freq;cost[slow]=dt;}
            slow++;
        }
        worst=fmax(worst,dt);
        count++;
        int elapsed=(int)((end-clock.base)*1000/freq);
        if(elapsed>ms)ms=elapsed;
    }
    clock_close(&clock);
    CloseHandle(cancel);
    for(int i=0;i<slow&&i<128;i++)printf("slow idle at_ms=%.4f write_ms=%.4f\n",at[i],cost[i]);
    printf("idle mmcss=%d bytes=3 sends=%d slow=%d max_write_ms=%.4f max_wake_ms=%.4f\n",
           m.mmcss,count,slow,worst,m.wake);
    return !bus.fault&&fence()&&check_words(phase,zero,zero);
}
static bool tags(int *phase,bool sample){
    const int order[4]={0,3,1,2};
    for(int r=0;r<4;r++){
        int tones[4];
        BYTE edges[8];
        begin(sample);
        for(int i=0;i<4;i++){
            int ch=order[r%2?3-i:i];
            tones[ch]=((ch+r*3)%7+1)<<4;
            add(ch,5,tones[ch]);
        }
        if(!submit(sample?edges:NULL)||!fence()||(sample&&!edges_ok(edges,4))||
           !check_words(phase,zero,tones))return false;
    }
    printf("%s tags: 4 x 4 writes, exact double readback (including phase)\n",
           sample?"sampled":"write-only");
    return true;
}
static bool steps(bool sample){
    int words[4]={0};
    for(int r=0;r<4;r++){
        BYTE edges[10];
        begin(sample);
        for(int ch=0;ch<4;ch++){
            int code=16+((ch*29+r*21)%104);
            words[ch]=apply_code(0,6,code);
            add(ch,6,code);
        }
        if(!submit(sample?edges:NULL)||!fence()||(sample&&!edges_ok(edges,4))||
           !check_words(NULL,words,zero))return false;
        // All five digits on one voice, after a known whole-word write.
        begin(sample);
        for(int j=0;j<5;j++){
            int code=((r+1)*17+j*19)%120;
            words[r]=apply_code(words[r],j,code);
            add(r,j,code);
        }
        if(!submit(sample?edges:NULL)||!fence()||(sample&&!edges_ok(edges,5))||
           !check_words(NULL,words,zero))return false;
    }
    printf("%s step: 4 x (4 whole + 5 digits), exact double readback (excluding running phase)\n",
           sample?"sampled":"write-only");
    return true;
}
enum { GROUPS=128 };
static int cmp_ms(const void *a,const void *b){
    double x=*(const double *)a,y=*(const double *)b;
    return (x>y)-(x<y);
}
static bool compare(void){
    // Alternate the order of the three transports. Check every written
    // digit twice before overwriting it. Never include these audits in QPC.
    const char *names[]={"poll","sampled","write-only+end-check"};
    int digits[5][16]={{0}};
    for(int j=0;j<5;j++)for(int v=119;v>=0;v--)digits[j][apply_code(0,j,v)>>(4*j)]=v;
    for(int j=0;j<5;j++)for(int n=1;n<=15;n++)assert(apply_code(0,j,digits[j][n])==(n<<(4*j)));
    double ms[3][GROUPS],total[3]={0},wmax[3]={0},rmax[3]={0};
    bus.freq=freq;
    for(int block=0;block<GROUPS/4;block++){
        for(int trial=0;trial<3;trial++){
            int mode=(trial+block)%3,expected[4]={0};
            if(!mute(&bus))return false;
            bus.timing=(Metrics){0};
            bus.origin=qpc();
            longest_submit=longest_read=0;
            for(int ch=0;ch<4;ch++){
                int i=block*4+ch;
                BYTE edges[10];
                int64_t start=qpc();
                if(mode)begin(mode==1);
                for(int j=0;j<5;j++){
                    // Nonzero in every position, including the upper four bits.
                    int v=digits[j][1+((i*7+j*11+block/15)%15)];
                    expected[ch]=apply_code(expected[ch],j,v);
                    if(mode)add(ch,j,v);
                    else if(!transmit(&bus,ch,j,v))return false;
                }
                if(mode==1){
                    if(!submit(edges))return false;
                    if(!edges_ok(edges,5)){
                        fence();
                        return false;
                    }
                    idle_confirmed=true;
                }
                if(mode==2&&(!submit(NULL)||!fence()))return false;
                ms[mode][i]=(qpc()-start)*1000./freq;
                total[mode]+=ms[mode][i];
                wmax[mode]=fmax(wmax[mode],mode?longest_submit:bus.timing.writeMax);
                rmax[mode]=fmax(rmax[mode],mode==2?latest_fence:mode?longest_read:bus.timing.readMax);
            }
            if(!check_words(NULL,expected,zero)){
                fprintf(stderr,"Double check failed, block=%d transport=%s\n",block,names[mode]);
                return false;
            }
        }
    }
    for(int mode=0;mode<3;mode++){
        qsort(ms[mode],GROUPS,sizeof(double),cmp_ms);
        printf("mode=%s max_write_ms=%.4f max_read_or_fence_ms=%.4f\n",names[mode],wmax[mode],rmax[mode]);
        printf("mode=%s groups=%d writes_per_group=5 mean_ms=%.4f median_ms=%.4f p99_ms=%.4f max_ms=%.4f\n",
               names[mode],GROUPS,total[mode]/GROUPS,(ms[mode][GROUPS/2-1]+ms[mode][GROUPS/2])/2,
               ms[mode][(99*GROUPS-1)/100],ms[mode][GROUPS-1]);
    }
    return true;
}
static bool run(unsigned pad,bool benchmark,bool idle){
    int phase[4]={-1,-1,-1,-1};
    if(!mute(&bus)||!check_muted(&bus)||!check_words(phase,zero,zero))return false;
    idle_confirmed=true;
    puts("Original ACK self-check and two silent snapshots passed.");
    if(idle)return idle_test(phase);
    if(!pad)return probe()&&check_words(phase,zero,zero);
    pad_count=pad;
    printf("setup=%u pad=%u\n",PAD_SETUP,pad);
    if(!tags(phase,true)||!tags(phase,false)||!mute(&bus)||!check_words(phase,zero,zero))return false;
    return steps(true)&&steps(false)&&(!benchmark||compare());
}
static void check_gpio(int *at,BYTE cmd,BYTE value,BYTE mask){
    assert(group.data[(*at)++]==cmd);
    assert(group.data[(*at)++]==value);
    assert(group.data[(*at)++]==mask);
}
static void offline(void){
    int valid=0;
    for(int sample=0;sample<=1;sample++){
        for(int ch=0;ch<4;ch++)for(int op=0;op<8;op++)for(int v=0;v<128;v++){
            begin(sample);
            bool accepted=append_muted(&group,ch,op,v,16);
            assert(accepted==(op<7&&(op==5?v%16==0:v<120)));
            if(!accepted)continue;
            valid++;
            BYTE d=ch+4*op+32*(v/64);
            int at=0;
            check_gpio(&at,128,d,255);
            for(int i=0;i<PAD_SETUP;i++)check_gpio(&at,130,v%64,63);
            for(int s=1;s>=0;s--){
                check_gpio(&at,128,d+64*s,255);
                for(int i=0;i<16;i++)check_gpio(&at,130,v%64,63);
                if(sample)assert(group.data[at++]==131);
            }
            assert((unsigned)at==group.bytes);
        }
        begin(sample);
        for(int i=0;i<5;i++)assert(append_muted(&group,3,i,119,PAD_MAX));
        assert(!append_muted(&group,0,5,0,16)&&group.bytes<GROUP_BYTES);
    }
    printf("Offline: %d valid encodings, invalid commands rejected, masks and edges checked.\n",valid);
}
// Use the live engine and real Win32 clock without opening any player port.
// Only this single-purpose adapter can submit timed data. Every tone is muted.
static int expected_k[4],expected_t[4];
static bool timed;
static unsigned groups;
static double max_group;
enum { MAX_SLOW=128 };
typedef struct {double at,duration,write,read;int ch,n,op;} SlowGroup;
static SlowGroup slow[MAX_SLOW];
static unsigned slow_count;
static bool send_score(Bus *b,int ch,const Cmd *cmd,int n){
    assert(b==&bus&&b->silent&&n>=1&&n<=5);
    int64_t start=qpc();
    double w=0,r=0;
    longest_submit=0;
    if(timed)begin(false);
    for(int i=0;i<n;i++){
        int op=cmd[i].op,v=cmd[i].v;
        if(op==5){v&=112;expected_t[ch]=v;}
        else expected_k[ch]=apply_code(expected_k[ch],op,v);
        if(timed)add(ch,op,v);
        else if(!transmit(b,ch,op,v))return false;
        else{w=fmax(w,b->last.write);r=fmax(r,b->last.read);}
    }
    if(timed){
        if(!submit(NULL))return false;
        b->last.end=(qpc()-b->origin)*1000./freq;
        b->timing.count+=n;
        w=longest_submit;
        b->timing.writeMax=fmax(b->timing.writeMax,w);
    }
    groups++;
    double ms=(qpc()-start)*1000./freq;
    max_group=fmax(max_group,ms);
    if(ms>=5&&slow_count<MAX_SLOW)
        slow[slow_count++]=(SlowGroup){(start-b->origin)*1000./freq,ms,w,r,ch,n,cmd[0].op};
    return true;
}
void publish_track(Track *t,bool full){
    (void)full;
    if(t->position>=30000)t->cancel=1;
}
bool take_patch(Track *t){(void)t;return false;}
cJSON *read_json(const wchar_t *path){
    FILE *f=_wfopen(path,L"rb");
    if(!f)return NULL;
    char data[65536];
    size_t n=fread(data,1,sizeof data,f);
    bool ok=!ferror(f)&&n<sizeof data;
    fclose(f);
    return ok?cJSON_ParseWithLength(data,n):NULL;
}
static bool replay(const wchar_t *path,const wchar_t *state,bool reverse){
    Track t={.bus=&bus,.send_group=send_score};
    cJSON *obj=read_json(state);
    bool ok=obj&&calibration_init(t.error)&&
        config_parse(cJSON_GetObjectItemCaseSensitive(obj,"cfg"),&t.cfg,t.error)&&
        t.cfg.clockHz==4000000&&song_load(path,&t.cfg,&t.song,NULL,t.error);
    cJSON_Delete(obj);
    t.wake=CreateEventW(NULL,FALSE,FALSE,NULL);
    if(!t.wake)ok=false;
    for(int i=0;ok&&i<2;i++){
        timed=(i==1)!=reverse;
        memset(expected_k,0,sizeof expected_k);
        memset(expected_t,0,sizeof expected_t);
        memset(t.voices,0,sizeof t.voices);
        t.cancel=0;
        groups=slow_count=0;
        max_group=longest_submit=0;
        bus.timing=(Metrics){0};
        t.clock=(Clock){0};
        Metrics *m=&bus.timing;
        if(!mute(&bus)||!check_words(NULL,zero,zero)||!clock_open(&t.clock,false,m)){ok=false;break;}
        ok=run_score(&t);
        clock_close(&t.clock);
        if(!ok||bus.fault){ok=false;break;}
        if(!fence()||!check_words(NULL,expected_k,expected_t)){ok=false;break;}
        if(!groups||!m->count||!m->attacks||slow_count>=MAX_SLOW){
            snprintf(t.error,sizeof t.error,"No attacks or delay log full");
            ok=false;
            break;
        }
        for(unsigned j=0;j<slow_count;j++){
            SlowGroup *s=slow+j;
            printf("slow mode=%s at_ms=%.3f ch=%d first_op=%d count=%d group_ms=%.4f write_max_ms=%.4f read_max_ms=%.4f\n",
                   timed?"write-only":"poll",s->at,s->ch,s->op,s->n,s->duration,s->write,s->read);
        }
        printf("mode=%s duration_ms=%.2f mmcss=%d groups=%u writes=%u gates=%d "
               "max_group_ms=%.4f max_write_ms=%.4f max_read_ms=%.4f final_fence_ms=%.4f "
               "max_wake_ms=%.4f gate_delay_ms=%.4f gates_over5=%u gaps50=%u held=%u longest_gap_ms=%.4f double_check=PASS\n",
               timed?"write-only":"poll",t.position,m->mmcss,groups,m->count,m->attacks,
               max_group,m->writeMax,m->readMax,latest_fence,
               m->wake,m->gateMax,m->gateLate,m->gaps,m->heldGaps,m->gapMax);
    }
    if(t.wake)CloseHandle(t.wake);
    song_free(&t.song);
    if(!ok)fprintf(stderr,"Score test failed: %s\n",t.error);
    return ok;
}
int wmain(int argc,wchar_t **argv){
    setvbuf(stdout,NULL,_IONBF,0);
    offline();
    if(argc==1)return 0;
    if(VOICES!=4){
        fputs("Legacy R2 timed hardware bench disabled for R3. Use --silent-test.\n",stderr);
        return 2;
    }
    bool benchmark=argc==4&&!wcscmp(argv[3],L"compare");
    bool idle=argc==3&&!wcscmp(argv[2],L"idle");
    bool reverse=argc==6&&!wcscmp(argv[3],L"score-reverse");
    bool score=reverse||(argc==6&&!wcscmp(argv[3],L"score"));
    if((argc!=3&&!benchmark&&!score)||wcscmp(argv[1],L"--silent-r2-4mhz"))return 2;
    wchar_t *end=NULL;
    long pad=wcstol(argv[2],&end,10);
    if(idle||(!benchmark&&!score&&!wcscmp(argv[2],L"probe")))pad=0;
    else if(*end||pad<128||pad>PAD_MAX)return 2;
    codes_init();
    LARGE_INTEGER f;
    if(!QueryPerformanceFrequency(&f))return 2;
    freq=f.QuadPart;
    // The paused server may remain open with USB released. Neither this
    // diagnostic nor the server may take the other's live D2XX handle.
    HANDLE lock=CreateMutexW(NULL,FALSE,L"Local\\S11D-R2-TimedBench-26");
    if(!lock||GetLastError()==ERROR_ALREADY_EXISTS){
        fputs("Timed bench unavailable or already running\n",stderr);
        if(lock)CloseHandle(lock);
        return 1;
    }
    if(!bridge_open(&bus)){fprintf(stderr,"%s\n",bus.error);CloseHandle(lock);return 1;}
    bool ok=run((unsigned)pad,benchmark,idle);
    if(ok&&score)ok=replay(argv[4],argv[5],reverse);
    bool cleared=idle_confirmed&&!bus.fault&&mute(&bus)&&check_words(NULL,zero,zero);
    if(bus.error[0])fprintf(stderr,"%s\n",bus.error);
    printf("test=%s final_zero_K_and_tone=%s\n",ok?"PASS":"FAIL",cleared?"VERIFIED":"UNVERIFIED");
    bridge_close(&bus);
    CloseHandle(lock);
    return ok&&cleared?0:1;
}
