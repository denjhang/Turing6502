#include "bus.h"
#include <avrt.h>
#include <wchar.h>

int64_t qpc(void){
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    return now.QuadPart;
}

// This profile was measured on one 16C/32T desktop. Only enable explicitly.
// Leave CPU 0..7 free of our workloads, desktop+new children on 8..23,
// player on 24..31. Do not change any other processes or existing custom masks.
#define ALL_CPUS ((DWORD_PTR)0xffffffff)
#define DESKTOP_CPUS ((DWORD_PTR)0x00ffff00)
#define PLAY_CPUS ((DWORD_PTR)0xff000000)
static DWORD_PTR allowed(HANDLE h){
    DWORD_PTR a,s;
    return GetProcessAffinityMask(h,&a,&s)&&s==ALL_CPUS?a:0;
}
static BOOL CALLBACK desktop_window(HWND hwnd,LPARAM ctx){
    if(!IsWindowVisible(hwnd)||GetWindow(hwnd,GW_OWNER))return TRUE;
    DWORD pid=0;
    GetWindowThreadProcessId(hwnd,&pid);
    if(!pid||pid==GetCurrentProcessId())return TRUE;
    HANDLE h=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|PROCESS_SET_INFORMATION,FALSE,pid);
    if(!h)return TRUE;
    wchar_t actual[1024],expected[1024];
    DWORD n=1024;
    DWORD len=GetEnvironmentVariableW(L"LOCALAPPDATA",expected,900);
    if(len&&len<900&&QueryFullProcessImageNameW(h,0,actual,&n)&&
       !_wcsicmp(actual,wcscat(expected,L"\\Programs\\Codex\\Codex.exe"))&&allowed(h)==ALL_CPUS){
        *(HANDLE*)ctx=h;
        return FALSE;
    }
    CloseHandle(h);
    return TRUE;
}
static void isolate_desktop(Clock *t,Metrics *stats){
    HANDLE self=GetCurrentProcess();
    if(allowed(self)!=ALL_CPUS)return;
    EnumWindows(desktop_window,(LPARAM)&t->desktop);
    if(!SetProcessAffinityMask(self,PLAY_CPUS))return;
    t->old_cpu=ALL_CPUS;
    if(t->desktop&&allowed(t->desktop)==ALL_CPUS&&SetProcessAffinityMask(t->desktop,DESKTOP_CPUS)){
        t->old_desktop=ALL_CPUS;
        stats->isolated=allowed(t->desktop)==DESKTOP_CPUS&&allowed(self)==PLAY_CPUS;
    }
}
bool clock_open(Clock *t,bool isolate,Metrics *stats){
    LARGE_INTEGER freq;
    if(!QueryPerformanceFrequency(&freq))return false;
    t->freq=freq.QuadPart;
    t->timer=CreateWaitableTimerExW(NULL,NULL,CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
                                   TIMER_MODIFY_STATE|SYNCHRONIZE);
    if(!t->timer)t->timer=CreateWaitableTimerW(NULL,FALSE,NULL);
    if(!t->timer)return false;
    if(isolate)isolate_desktop(t,stats);
    DWORD task=0;
    t->mmcss=AvSetMmThreadCharacteristicsW(L"Pro Audio",&task);
    stats->mmcss=t->mmcss!=NULL;
    if(t->mmcss)AvSetMmThreadPriority(t->mmcss,AVRT_PRIORITY_HIGH);
    else SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_ABOVE_NORMAL);
    return true;
}
void clock_close(Clock *t){
    if(t->mmcss)AvRevertMmThreadCharacteristics(t->mmcss);
    if(t->timer)CloseHandle(t->timer);
    if(t->desktop){
        if(t->old_desktop&&allowed(t->desktop)==DESKTOP_CPUS)
            SetProcessAffinityMask(t->desktop,t->old_desktop);
        CloseHandle(t->desktop);
    }
    if(t->old_cpu&&allowed(GetCurrentProcess())==PLAY_CPUS)
        SetProcessAffinityMask(GetCurrentProcess(),t->old_cpu);
}
// Absolute QPC timeline. As in DMPlayer, wall time continues during writes.
// The high-resolution timer covers long intervals. Only spin the final 0.30 ms.
void clock_wait(Clock *t,double ms,HANDLE cancel,Metrics *stats){
    int64_t target=t->base+llround(ms*t->freq/1000.),now=qpc();
    if(now>=target)return;
    int64_t remaining=target-now-t->freq*3/10000;
    if(remaining>t->freq/20000){
        LARGE_INTEGER due={.QuadPart=-(remaining*10000000/t->freq)};
        HANDLE events[]={cancel,t->timer};
        if(SetWaitableTimer(t->timer,&due,0,NULL,NULL,FALSE)&&
           WaitForMultipleObjects(2,events,FALSE,30)==WAIT_OBJECT_0)return;
    }
    while((now=qpc())<target)YieldProcessor();
    double late=(now-target)*1000./t->freq;
    if(late>stats->wake)stats->wake=late;
}
