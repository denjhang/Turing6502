// Standalone, no device discovery. Replace the driver's function pointers so
// identical fake data on ACK-high and ACK-low cannot mask the wrong edge.
#include <assert.h>
#include "bus.c"
static BYTE last,request_up;
static DWORD writes,reads;
static bool stale_first=true;
static ULONG WINAPI mock_write(Dev h,void *raw,DWORD n,DWORD *done){
    (void)h;
    BYTE *p=raw;
    *done=n;
    assert(n>=SAMPLES+1 && p[n-1]==0x87);
    for(int i=0;i<SAMPLES;i++)assert(p[n-2-i]==0x83);
    n-=SAMPLES-1;
    assert(n==20||n==5||n==2);
    if(n==20){
        assert(!request_up);
        assert(p[0]==0x80&&p[2]==255);
        last=p[1];
        assert((last&192)==0);
        for(int i=3;i<15;i+=3){
            assert(p[i]==0x82&&p[i+2]==63&&p[i+1]==p[4]);
        }
        assert(p[15]==0x80&&p[16]==(last|64)&&p[17]==255);
        if((last&31)<6)assert(!(p[4]&15)); // silent test
        request_up=1;
    }else if(n==5){
        assert(request_up&&p[0]==0x80&&p[1]==last&&p[2]==255);
        request_up=0;
    }
    writes++;
    return 0;
}
static ULONG WINAPI mock_read(Dev h,void *raw,DWORD n,DWORD *done){
    (void)h;
    assert(n==SAMPLES);
    BYTE stale=stale_first&&reads%2==0;
    reads++;
    memset(raw,(request_up^stale?64:0)|(request_up?0:128),n);
    ((BYTE*)raw)[1]^=192; // transient C6/C7 glitch
    *done=n;
    return 0;
}
int main(void){
    codes_init();
    assert(r3_address(6,5,0)<0 && r3_address(0,0,120)<0 && r3_address(2,4,1)<0);
    for(int c=0;c<VOICES;c++){
        for(int v=0;v<128;v++){
            assert(r3_address(c,5,v)==c+32*(v/64));
            for(int j=0;j<5;j++){
                int addr=r3_address(c,j,v);
                assert(addr==((v>=64)==(j>=3)?(2+j%3)*6+c+32*(v/64):-1));
            }
        }
        assert(r3_address(c,7,127)==56+c);
    }
    for(int key=21;key<=108;key++){
        Cmd plan[5];
        int k=(int)nearbyint(440*exp2((key-69)/12.)*1048576*FRAME_TICKS/4000000.);
        assert(pitch_plan(0,k,plan)==1 && plan[0].op==6);
        assert(plan[0].v==(key<66?key-21:key-2));
    }
    FT_Read=mock_read;
    FT_Write=mock_write;
    Bus b={.silent=true};
    for(int ch=0;ch<VOICES;ch++){
        assert(request(&b,ch,5,127)==1);
        for(int j=0;j<6;j++)assert(byte_at(&b,ch,j)==255);
    }
    assert(!b.fault&&writes==reads&&reads==VOICES*49*4);
    assert(!b.timing.polls); // do not count initialization or final readback
    LARGE_INTEGER f;
    QueryPerformanceFrequency(&f);
    b.freq=f.QuadPart;
    b.origin=qpc();
    assert(transmit(&b,1,5,127));
    assert(b.timing.polls==2&&b.timing.highPolls==1&&b.timing.lowPolls==1);
    assert(b.last.end>=b.last.start&&b.last.high>=0&&b.last.low>=0);
    stale_first=false;
    reads=writes=0;
    RequestTime trace[5]={0};
    b.log=trace;
    b.capacity=5;
    b.timing=(Metrics){0};
    for(int i=0;i<5;i++){
        assert(transmit(&b,0,i,i<3?37:101));
        assert(trace[i].op==i&&trace[i].level==-1&&trace[i].end>=trace[i].start);
    }
    assert(reads==10&&writes==10&&!b.timing.polls&&b.timing.pitchWrites==5);
    puts("5 writes without retries: 10 FT_Write and 10 FT_Read calls.");
    b.log=NULL;
    b.capacity=0;
    b.offline=true;
    assert(mute(&b)&&check_muted(&b));
    cJSON *snap=snapshot(&b,4000000,"offline",true);
    assert(snap && !b.fault);
    cJSON *packed=cJSON_GetObjectItem(snap,"addresses");
    cJSON *physical=cJSON_GetObjectItem(snap,"sramAddresses");
    assert(cJSON_GetArraySize(packed)==36 && cJSON_GetArraySize(physical)==36);
    for(int j=0;j<6;j++)for(int ch=0;ch<6;ch++){
        int offset=4*j+ch%3, i=6*j+ch;
        assert(cJSON_GetArrayItem(packed,i)->valueint==offset+(ch<3?0:32));
        assert(cJSON_GetArrayItem(physical,i)->valueint==offset+(ch<3?0:0x4000));
    }
    cJSON_Delete(snap);
    Cmd cmd[5];
    unsigned rng=12345;
    for(int old=-1;old<1048576;old+=31){
        rng=1664525U*rng+1013904223U;
        int target=rng&1048575;
        int n=pitch_plan(old,target,cmd);
        assert(n>=0&&n<=5);
        int k=old<0?1048575:old;
        for(int i=0;i<n;i++){
            assert(r3_address(5,cmd[i].op,cmd[i].v)>=0 && (cmd[i].v&63)<56);
            k=apply_code(k,cmd[i].op,cmd[i].v);
        }
        assert(k==target);
    }
    puts("R3 packet, ACK, data edge, mute and pitch tests passed.");
    return 0;
}
