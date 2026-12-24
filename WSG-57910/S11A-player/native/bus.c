#include "bus.h"

// FTDI D2XX is supplied by the installed driver. Never load a DLL from the MIDI directory.
typedef void *Dev;
typedef ULONG FT;
#define IMPORT(name,...) static FT (WINAPI *name)(__VA_ARGS__)
IMPORT(FT_CreateDeviceInfoList,DWORD*);
IMPORT(FT_GetDeviceInfoDetail,DWORD,DWORD*,DWORD*,DWORD*,DWORD*,char*,char*,Dev*);
IMPORT(FT_Open,int,Dev*);
IMPORT(FT_Close,Dev);
IMPORT(FT_SetTimeouts,Dev,DWORD,DWORD);
IMPORT(FT_GetLatencyTimer,Dev,UCHAR*);
IMPORT(FT_GetQueueStatus,Dev,DWORD*);
IMPORT(FT_SetLatencyTimer,Dev,UCHAR);
IMPORT(FT_SetUSBParameters,Dev,DWORD,DWORD);
IMPORT(FT_SetBitMode,Dev,UCHAR,UCHAR);
IMPORT(FT_Purge,Dev,ULONG);
IMPORT(FT_Read,Dev,void*,DWORD,DWORD*);
IMPORT(FT_Write,Dev,void*,DWORD,DWORD*);
static Dev dev;
static UCHAR latency;
static bool changed_latency;
static bool driver(void){
    static HMODULE dll;
    if(dll)return true;
    HMODULE h=LoadLibraryExW(L"ftd2xx.dll",NULL,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!h)return false;
#define LOAD(f) do{f=(void*)GetProcAddress(h,#f);if(!f){FreeLibrary(h);return false;}}while(0)
    LOAD(FT_CreateDeviceInfoList); LOAD(FT_GetDeviceInfoDetail);
    LOAD(FT_Open);LOAD(FT_Close);LOAD(FT_SetTimeouts);LOAD(FT_GetQueueStatus);
    LOAD(FT_GetLatencyTimer);LOAD(FT_SetLatencyTimer);LOAD(FT_SetUSBParameters);
    LOAD(FT_SetBitMode);LOAD(FT_Purge);LOAD(FT_Write);LOAD(FT_Read);
    dll=h;
    return true;
}
static int index26(void){
    DWORD n;
    if(!driver()||FT_CreateDeviceInfoList(&n))return -1;
    int index=-1;
    for(DWORD i=0;i<n;i++){
        DWORD flags,type,id,loc;
        Dev handle=NULL;
        char serial[32],desc[128];
        if(FT_GetDeviceInfoDetail(i,&flags,&type,&id,&loc,serial,desc,&handle))continue;
        if(type==8&&id==0x04036014&&loc==26){
            if(index!=-1 || flags&1)return -1;
            index=(int)i;
        }
    }
    return index;
}
bool bridge_present(void){
    DWORD waiting;
    return dev?FT_GetQueueStatus(dev,&waiting)==0:index26()>=0;
}
static bool fail(Bus *b,const char *why){
    if(!b->fault)snprintf(b->error,256,"%s",why);
    b->fault=true;
    return false;
}
static bool write_bytes(Bus *b,void *data,DWORD n){
    DWORD sent=0;
    if(FT_Write(dev,data,n,&sent)||sent!=n)return fail(b,"FT_Write failed or short transfer");
    return true;
}
static bool read_bytes(Bus *b,void *data,DWORD n){
    DWORD got=0;
    if(FT_Read(dev,data,n,&got)||got!=n)return fail(b,"FT_Read failed or timed out");
    return true;
}
// Read high byte (0x83) and send immediate (0x87) in the same USB packet
// as the outgoing REQ edge. Never advance to the next edge without ACK.
static int ack(Bus *b,bool expected){
    BYTE sample,read_now[]={0x83,0x87};
    ULONGLONG start=GetTickCount64();
    for(;;){
        if(!read_bytes(b,&sample,1))return -1;
        if(!!(sample&64)==expected)return sample>>7;
        if(GetTickCount64()-start>=250){
            fail(b,expected?"C6 ACK high timeout":"C6 ACK low timeout");
            return -1;
        }
        b->timing.polls++;
        if(!write_bytes(b,read_now,sizeof(read_now)))return -1;
    }
}
void bridge_close(Bus *b){
    if(dev){
        if(b->fault&&b->linked){
            BYTE idle[]={0x80,128,255};
            DWORD sent;
            FT_Write(dev,idle,sizeof(idle),&sent);
        }
        if(changed_latency)FT_SetLatencyTimer(dev,latency);
        FT_Close(dev);
    }
    changed_latency=false;
    dev=NULL;
    b->linked=false;
}
bool bridge_open(Bus *b){
    if(b->linked)return !b->fault;
    b->error[0]=0;
    b->fault=false;
    if(b->offline)return true;
    int idx=index26();
    Dev handle=NULL;
    if(idx<0||FT_Open(idx,&handle))return fail(b,"FT232H at location 26 is unavailable");
    dev=handle;
    BYTE sync[]={0xaa,0x87},answer[2],idle[]={0x80,128,255,0x82,0,63,0x83,0x87},select[]={0x80,0,255};
    if(FT_SetTimeouts(dev,100,100)||FT_SetBitMode(dev,0,0)||FT_SetBitMode(dev,0,2))goto error;
    Sleep(50);
    if(FT_SetUSBParameters(dev,65536,65536)||FT_Purge(dev,3)||
       !write_bytes(b,sync,sizeof(sync))||!read_bytes(b,answer,2)||answer[0]!=0xfa||answer[1]!=0xaa||
       FT_GetLatencyTimer(dev,&latency)||FT_SetLatencyTimer(dev,2))goto error;
    changed_latency=true;
    b->linked=true;
    if(!write_bytes(b,idle,sizeof(idle))||ack(b,false)<0||!write_bytes(b,select,sizeof(select)))goto error;
    return true;
error:
    fail(b,"FT232H MPSSE initialization failed");
    bridge_close(b);
    return false;
}
extern int apply_code(int old,int op,int code);
static int request(Bus *b,int ch,int op,int v){
    if(b->fault)return -1;
    if((unsigned)ch>=4||(unsigned)op>=8||(unsigned)v>=128||(op==6&&v>=120)||(op==7&&v<120)){
        fail(b,"Invalid S11D R2 request");
        return -1;
    }
    if(b->silent&&op==5)v&=112;
    if(b->offline){
        int *m=b->memory[ch];
        if(v>=120&&op!=5)return (m[op==7?5:op]>>(v-120))&1;
        if(op==5)m[5]=v;
        else{
            int old=0;
            for(int j=0;j<5;j++)old|=(m[j]>>4)<<(j*4);
            int k=apply_code(old,op,v);
            for(int j=0;j<5;j++)m[j]=(k>>(4*j)&15)<<4;
        }
        return 0;
    }
    BYTE d=ch|(op<<2)|((v&64)>>1),x=v&63;
    BYTE rise[]={0x80,d,255,0x82,x,63,0x82,x,63,0x82,x,63,0x82,x,63,0x80,d|64,255,0x83,0x87};
    BYTE fall[]={0x80,d,255,0x83,0x87};
    if(!write_bytes(b,rise,sizeof(rise)))return -1;
    if(ack(b,true)<0){
        DWORD sent;
        FT_Write(dev,fall,3,&sent);
        return -1;
    }
    if(!write_bytes(b,fall,sizeof(fall)))return -1;
    // RDATA is sampled after ACK returns LOW, as in port_r2.py.
    return ack(b,false);
}
bool transmit(Bus *b,int ch,int op,int value){
    static LARGE_INTEGER fq;
    if(!fq.QuadPart)QueryPerformanceFrequency(&fq);
    int64_t t=qpc();
    if(request(b,ch,op,value)<0)return false;
    double ms=(qpc()-t)*1000./fq.QuadPart;
    b->timing.count++;
    if(ms>b->timing.worst)b->timing.worst=ms;
    b->timing.buckets[ms>=5?500:(int)(ms*100)]++;
    if(ms>=5){
        b->timing.slow++;
        b->timing.last_ms=ms;
        b->timing.last_ch=ch;
        b->timing.last_op=op;
        b->timing.last_at=t/(double)fq.QuadPart;
    }
    return true;
}
static int byte_at(Bus *b,int ch,int j){
    int v=0;
    for(int bit=0;bit<8;bit++){
        int x=request(b,ch,j<5?j:7,120+bit);
        if(x<0)return -1;
        v|=x<<bit;
    }
    return v;
}
bool mute(Bus *b){
    for(int ch=0;ch<4;ch++)if(request(b,ch,5,0)<0)return false;
    for(int ch=0;ch<4;ch++){
        Cmd seq[5];
        int n=pitch_plan(-1,0,seq);
        for(int i=0;i<n;i++)if(request(b,ch,seq[i].op,seq[i].v)<0)return false;
    }
    return true;
}
bool check_muted(Bus *b){
    for(int ch=0;ch<4;ch++)if(byte_at(b,ch,5)!=0)return fail(b,"Mute readback failed");
    if(b->silent||b->offline){
        // An all-zero result alone cannot detect stuck-low RDATA.
        const int words[]={0x12345,0x10000,0x04bb2,0xfffff};
        for(int ch=0;ch<4;ch++){
            Cmd cmd[5];
            int count=pitch_plan(0,words[ch],cmd);
            for(int i=0;i<count;i++)if(request(b,ch,cmd[i].op,cmd[i].v)<0)return false;
            if(request(b,ch,5,(ch+1)<<4)<0)return false;
        }
        bool same=true;
        for(int ch=0;ch<4;ch++){
            for(int j=0;j<5;j++){
                int byte=byte_at(b,ch,j);
                if(byte<0)return false;
                same&=(byte>>4)==((words[ch]>>(j*4))&15);
            }
            same&=byte_at(b,ch,5)==((ch+1)<<4);
            if(b->fault)return false;
        }
        if(!mute(b))return false;
        if(!same)return fail(b,"R2 pitch / wave self-check mismatch");
    }
    return true;
}
cJSON *snapshot(Bus *b,int hz,const char *kind,bool verify){
    int raw[2][24];
    for(int n=0;n<2;n++)for(int i=0;i<24;i++){
        raw[n][i]=byte_at(b,i%4,i/4);
        if(raw[n][i]<0)return NULL;
    }
    bool same=!memcmp(raw[0],raw[1],sizeof(raw[0]));
    cJSON *s=cJSON_CreateObject(),*rows=cJSON_AddArrayToObject(s,"voices");
    cJSON_AddItemToObject(s,"raw",cJSON_CreateIntArray(raw[0],24));
    cJSON_AddItemToObject(s,"second",cJSON_CreateIntArray(raw[1],24));
    cJSON_AddNumberToObject(s,"clockHz",hz);
    cJSON_AddStringToObject(s,"kind",kind);
    cJSON_AddBoolToObject(s,"same",same);
    SYSTEMTIME now;
    GetLocalTime(&now);
    char stamp[32];
    snprintf(stamp,sizeof(stamp),"%02u:%02u:%02u",now.wHour,now.wMinute,now.wSecond);
    cJSON_AddStringToObject(s,"time",stamp);
    for(int ch=0;ch<4;ch++){
        int k=0,phase=0,t=raw[1][20+ch];
        bool stable=true;
        for(int i=0;i<5;i++){
            int j=ch+4*i,v=raw[1][j];
            k|=(v>>4)<<(4*i);
            phase|=(v&15)<<(4*i);
            stable&=raw[0][j]==v;
        }
        if(verify&&(k||t||!same))fail(b,"Final silent readback mismatch");
        int values[]={k,phase,t>>4,t&15};
        cJSON *row=cJSON_CreateIntArray(values,4);
        if(k||!stable)cJSON_ReplaceItemInArray(row,1,cJSON_CreateNull());
        cJSON_AddItemToArray(rows,row);
    }
    return s;
}
