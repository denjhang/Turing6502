// Compile with v16's original spfm_lite.c and ftd2xx.h in the include path.
// Deliberately do not link D2XX: every recorded transfer stays in memory.
#include <windows.h>
#include "ftd2xx.h"
#include <assert.h>
#ifdef NDEBUG
#error This test requires assertions
#endif
static int calls,len;
static BYTE raw[400];
static FT_STATUS WINAPI save(FT_HANDLE h,LPVOID b,DWORD n,LPDWORD written){
    assert(h==raw&&n+len<=sizeof(raw));
    calls++;
    memcpy(raw+len,b,n);
    len+=n;
    *written=n;
    return FT_OK;
}
#define FT_Write save
#define FT_Open(...) FT_OTHER_ERROR
#define FT_Close(...) ((void)0)
#define FT_SetBaudRate(...) ((void)0)
#define FT_SetDataCharacteristics(...) ((void)0)
#define FT_SetFlowControl(...) ((void)0)
#define FT_SetTimeouts(...) ((void)0)
#define FT_SetLatencyTimer(...) ((void)0)
#define FT_SetUSBParameters(...) ((void)0)
#define FT_Purge(...) ((void)0)
#define FT_SetDtr(...) ((void)0)
#define FT_SetRts(...) ((void)0)
#define FT_ClrDtr(...) ((void)0)
#define FT_ClrRts(...) ((void)0)
#include "spfm_lite.c"
int main(void){
    spfm_set_handle(raw);
    for(int wait=0;wait<=1;wait++){
        calls=len=0;
        for(int i=0;i<5;i++){
            spfm_write_reg(1,0,0x30+i,i);
            if(wait)spfm_hw_wait(1);
        }
        assert(!calls);
        assert(spfm_flush()&&calls==1&&len==5*(4+wait));
        for(int i=0;i<5;i++){
            BYTE *p=raw+i*(4+wait);
            assert(p[0]==1&&!p[1]&&p[2]==0x30+i&&p[3]==i&&(!wait||p[4]==0x80));
        }
        printf("grouped count=5 wait=%d FT_Write=%d bytes=%d\n",wait,calls,len);
    }
    calls=len=0;
    for(int i=0;i<5;i++){
        spfm_write_reg(1,0,0x30+i,i);
        assert(spfm_flush());
    }
    printf("individual count=5 FT_Write=%d bytes=%d\n",calls,len);
    assert(calls==5&&len==20);
}
