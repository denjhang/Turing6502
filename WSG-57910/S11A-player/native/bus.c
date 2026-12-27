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
    int64_t start=b->measuring?qpc():0;
    if(FT_Write(dev,data,n,&sent)||sent!=n)return fail(b,"FT_Write failed or short transfer");
    if(b->measuring)b->last.write=fmax(b->last.write,(qpc()-start)*1000./b->freq);
    return true;
}
static bool read_bytes(Bus *b,void *data,DWORD n){
    DWORD got=0;
    int64_t start=b->measuring?qpc():0;
    if(FT_Read(dev,data,n,&got)||got!=n)return fail(b,"FT_Read failed or timed out");
    if(b->measuring)b->last.read=fmax(b->last.read,(qpc()-start)*1000./b->freq);
    return true;
}
// Read high byte (0x83) and send immediate (0x87) in the same USB packet
// as the outgoing REQ edge. Never advance to the next edge without ACK.
enum { SAMPLES=19, AGREE=16 };
static bool send_sampled(Bus *b,const BYTE *prefix,int len){
    BYTE buf[18+SAMPLES+1];
    if(len>18)return fail(b,"GPIO request too long");
    if(len)memcpy(buf,prefix,len);
    memset(buf+len,0x83,SAMPLES);
    buf[len+SAMPLES]=0x87;
    return write_bytes(b,buf,len+SAMPLES+1);
}
static int ack(Bus *b,bool expected){
    BYTE samples[SAMPLES];
    ULONGLONG start=GetTickCount64();
    for(;;){
        if(!read_bytes(b,samples,SAMPLES))return -1;
        int agree[2]={0};
        for(int i=0;i<SAMPLES;i++)
            if(!!(samples[i]&64)==expected)agree[samples[i]>>7]++;
        // Poll pins again on a split sample, never replay a write.
        if(expected&&agree[0]+agree[1]>=AGREE)return 0;
        if(!expected&&(agree[0]>=AGREE||agree[1]>=AGREE))return agree[1]>=AGREE;
        if(GetTickCount64()-start>=250){
            fail(b,expected?"C6 ACK high timeout":"C6 ACK low timeout");
            return -1;
        }
        if(b->measuring){
            if(expected)b->last.up++;
            else b->last.down++;
        }
        if(!send_sampled(b,NULL,0))return -1;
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
    BYTE sync[]={0xaa,0x87},answer[2],idle[]={0x80,128,255,0x82,0,63},select[]={0x80,0,255};
    if(FT_SetTimeouts(dev,100,100)||FT_SetBitMode(dev,0,0)||FT_SetBitMode(dev,0,2))goto error;
    Sleep(50);
    if(FT_SetUSBParameters(dev,65536,65536)||FT_Purge(dev,3)||
       !write_bytes(b,sync,sizeof(sync))||!read_bytes(b,answer,2)||answer[0]!=0xfa||answer[1]!=0xaa||
       FT_GetLatencyTimer(dev,&latency)||FT_SetLatencyTimer(dev,2))goto error;
    changed_latency=true;
    b->linked=true;
    // Drain the idle write before timing the guard. R3c has no U14.
    // Keep CS# high while stale command/ACK states clear. Only on open.
    if(!send_sampled(b,idle,sizeof(idle))||ack(b,false)<0)goto error;
    Sleep(2);
    if(!send_sampled(b,idle,sizeof(idle))||ack(b,false)<0||!write_bytes(b,select,sizeof(select)))goto error;
    return true;
error:
    fail(b,"FT232H MPSSE initialization failed");
    bridge_close(b);
    return false;
}
extern int apply_code(int old,int op,int code);
static int request(Bus *b,int ch,int op,int v){
    if(b->fault)return -1;
    int addr=r3_address(ch,op,v);
    if(addr<0){
        fail(b,"Invalid S11D R3 request");
        return -1;
    }
    if(b->silent&&op==5)v&=112;
    if(b->offline){
        int *m=b->memory[ch];
        if((v&63)>=56&&op!=5)return (m[op==7?5:op]>>(v&7))&1;
        if(op==5)m[5]=v;
        else{
            int old=0;
            for(int j=0;j<5;j++)old|=(m[j]>>4)<<(j*4);
            int k=apply_code(old,op,v);
            for(int j=0;j<5;j++)m[j]=(k>>(4*j)&15)<<4;
        }
        return 0;
    }
    BYTE d=(BYTE)addr,x=v&63;
    BYTE rise[]={0x80,d,255,0x82,x,63,0x82,x,63,0x82,x,63,0x82,x,63,0x80,d|64,255};
    BYTE fall[]={0x80,d,255};
    if(!send_sampled(b,rise,sizeof(rise)))return -1;
    if(ack(b,true)<0){
        DWORD sent;
        FT_Write(dev,fall,3,&sent);
        return -1;
    }
    if(b->measuring)b->last.high=(qpc()-b->origin)*1000./b->freq-b->last.start;
    if(!send_sampled(b,fall,sizeof(fall)))return -1;
    // RDATA is sampled after ACK returns LOW, as in bench_r3.py.
    return ack(b,false);
}
bool transmit(Bus *b,int ch,int op,int value){
    RequestTime *r=&b->last;
    Metrics *m=&b->timing;
    *r=(RequestTime){.ch=ch,.op=op,.level=op==5?value&15:-1,.due=NAN};
    b->measuring=!b->offline;
    int64_t t=b->offline?0:qpc();
    r->start=b->offline?b->songTime:(t-b->origin)*1000./b->freq;
    int result=request(b,ch,op,value);
    b->measuring=false;
    if(result<0)return false;
    r->end=b->offline?r->start:(qpc()-b->origin)*1000./b->freq;
    double ms=r->end-r->start;
    r->low=ms-r->high;
    m->highMax=fmax(m->highMax,r->high);
    m->lowMax=fmax(m->lowMax,r->low);
    m->readMax=fmax(m->readMax,r->read);
    m->writeMax=fmax(m->writeMax,r->write);
    m->highPolls+=r->up;
    m->lowPolls+=r->down;
    m->polls+=r->up+r->down;
    if(op!=5)m->pitchWrites++;
    if(m->count<b->capacity)b->log[m->count]=*r;
    b->timing.count++;
    if(ms>b->timing.worst)b->timing.worst=ms;
    b->timing.buckets[ms>=5?500:(int)(ms*100)]++;
    if(ms>=5){
        b->timing.slow++;
        b->timing.last_ms=ms;
        b->timing.last_ch=ch;
        b->timing.last_op=op;
        b->timing.last_at=r->start/1000;
    }
    return true;
}
static int byte_at(Bus *b,int ch,int j){
    int v=0;
    for(int bit=0;bit<8;bit++){
        int x=request(b,ch,j<5?j:7,(j<3?56:120)+bit);
        if(x<0)return -1;
        v|=x<<bit;
    }
    return v;
}
bool mute(Bus *b){
    for(int ch=0;ch<VOICES;ch++)if(request(b,ch,5,0)<0)return false;
    for(int ch=0;ch<VOICES;ch++){
        Cmd seq[5];
        int n=pitch_plan(-1,0,seq);
        for(int i=0;i<n;i++)if(request(b,ch,seq[i].op,seq[i].v)<0)return false;
    }
    return true;
}
bool check_muted(Bus *b){
    for(int ch=0;ch<VOICES;ch++)if(byte_at(b,ch,5)!=0)return fail(b,"Mute readback failed");
    if(b->silent||b->offline){
        // An all-zero result alone cannot detect stuck-low RDATA.
        const int words[]={0x12345,0x10000,0x04bb2,0xfffff,0x65321,0x321de};
        for(int ch=0;ch<VOICES;ch++){
            Cmd cmd[5];
            int count=pitch_plan(0,words[ch],cmd);
            for(int i=0;i<count;i++)if(request(b,ch,cmd[i].op,cmd[i].v)<0)return false;
            if(request(b,ch,5,(ch+1)<<4)<0)return false;
        }
        bool same=true;
        for(int ch=0;ch<VOICES;ch++){
            for(int j=0;j<5;j++){
                int byte=byte_at(b,ch,j);
                if(byte<0)return false;
                same&=(byte>>4)==((words[ch]>>(j*4))&15);
            }
            same&=byte_at(b,ch,5)==((ch+1)<<4);
            if(b->fault)return false;
        }
        if(!mute(b))return false;
        if(!same)return fail(b,"R3 pitch / wave self-check mismatch");
    }
    return true;
}
cJSON *snapshot(Bus *b,int hz,const char *kind,bool verify){
    int raw[2][WORK_BYTES],addresses[WORK_BYTES],sram[WORK_BYTES];
    for(int n=0;n<2;n++)for(int i=0;i<WORK_BYTES;i++){
        int c=i%VOICES,j=i/VOICES;
        addresses[i]=32*(c/3)+4*j+(c%3); // Legacy packed display index.
        sram[i]=0x4000*(c/3)+4*j+(c%3); // GROUP drives U2 A14.
        raw[n][i]=byte_at(b,c,j);
        if(raw[n][i]<0)return NULL;
    }
    bool same=!memcmp(raw[0],raw[1],sizeof(raw[0]));
    cJSON *s=cJSON_CreateObject(),*rows=cJSON_AddArrayToObject(s,"voices");
    cJSON_AddItemToObject(s,"raw",cJSON_CreateIntArray(raw[0],WORK_BYTES));
    cJSON_AddItemToObject(s,"second",cJSON_CreateIntArray(raw[1],WORK_BYTES));
    cJSON_AddItemToObject(s,"addresses",cJSON_CreateIntArray(addresses,WORK_BYTES));
    cJSON_AddItemToObject(s,"sramAddresses",cJSON_CreateIntArray(sram,WORK_BYTES));
    cJSON_AddNumberToObject(s,"clockHz",hz);
    cJSON_AddStringToObject(s,"kind",kind);
    cJSON_AddBoolToObject(s,"same",same);
    SYSTEMTIME now;
    GetLocalTime(&now);
    char stamp[32];
    snprintf(stamp,sizeof(stamp),"%02u:%02u:%02u",now.wHour,now.wMinute,now.wSecond);
    cJSON_AddStringToObject(s,"time",stamp);
    for(int ch=0;ch<VOICES;ch++){
        int k=0,phase=0,t=raw[1][5*VOICES+ch];
        bool stable=true;
        for(int i=0;i<5;i++){
            int j=ch+VOICES*i,v=raw[1][j];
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
