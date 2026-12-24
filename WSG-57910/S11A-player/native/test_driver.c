// Standalone, no device discovery. Replace the driver's function pointers so
// identical fake data on ACK-high and ACK-low cannot mask the wrong edge.
#include <assert.h>
#include "bus.c"
static BYTE last,request_up;
static DWORD writes,reads;
static ULONG WINAPI mock_write(Dev h,void *raw,DWORD n,DWORD *done){
    (void)h;
    BYTE *p=raw;
    assert(n==20||n==5||n==2);
    assert(p[n-2]==0x83&&p[n-1]==0x87);
    if(n==20){
        assert(!request_up);
        assert(p[0]==0x80&&p[2]==255);
        last=p[1];
        assert((last&192)==0);
        for(int i=3;i<15;i+=3){
            assert(p[i]==0x82&&p[i+2]==63&&p[i+1]==p[4]);
        }
        assert(p[15]==0x80&&p[16]==(last|64)&&p[17]==255);
        if(((last>>2)&7)==5)assert(!(p[4]&15)); // silent test
        request_up=1;
    }else if(n==5){
        assert(request_up&&p[0]==0x80&&p[1]==last&&p[2]==255);
        request_up=0;
    }
    writes++;
    *done=n;
    return 0;
}
static ULONG WINAPI mock_read(Dev h,void *raw,DWORD n,DWORD *done){
    (void)h;
    assert(n==1);
    BYTE stale=reads++%2==0;
    *(BYTE*)raw=(request_up^stale?64:0)|(request_up?0:128);
    *done=n;
    return 0;
}
int main(void){
    codes_init();
    FT_Read=mock_read;
    FT_Write=mock_write;
    Bus b={.silent=true};
    for(int ch=0;ch<4;ch++){
        assert(request(&b,ch,5,127)==1);
        for(int j=0;j<6;j++)assert(byte_at(&b,ch,j)==255);
    }
    assert(!b.fault&&writes==reads&&reads==4*49*4);
    assert(b.timing.polls==4*49*2);
    b.offline=true;
    assert(mute(&b)&&check_muted(&b));
    Cmd cmd[5];
    unsigned rng=12345;
    for(int old=-1;old<1048576;old+=31){
        rng=1664525U*rng+1013904223U;
        int target=rng&1048575;
        int n=pitch_plan(old,target,cmd);
        assert(n>=0&&n<=5);
        int k=old<0?1048575:old;
        for(int i=0;i<n;i++)k=apply_code(k,cmd[i].op,cmd[i].v);
        assert(k==target);
    }
    puts("R2 packet, ACK, data edge, mute and pitch tests passed.");
    return 0;
}
