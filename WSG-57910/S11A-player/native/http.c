/* H5 adapter for the native player. Only the loopback address is served.
   Connections reuse a bounded Windows worker pool, separate from playback. */
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <shellapi.h>
#include <wchar.h>
#include <ctype.h>
#include "player.h"

#define PLAYER_HOST "127.0.0.1:18308"
#define PLAYER_URL "http://" PLAYER_HOST
#define IDENTITY "WSG-S11D-R3-Player"
#define STOP_EVENT L"Local\\WSG-S11D-R3-18308-Stop"
#define CLOSED_EVENT L"Local\\WSG-S11D-R3-18308-Closed"
enum { PATH_CAP=32768, MAX_CLIENTS=12, MAX_HEADER=16384, MAX_BODY=16384 };
static wchar_t library[PATH_CAP];
static char *init_text;
static HANDLE stopping, stopped;
static SRWLOCK clients_lock=SRWLOCK_INIT;
static SOCKET clients[MAX_CLIENTS];
static HANDLE drained;
static SRWLOCK parser_lock=SRWLOCK_INIT;

static char *utf8(const wchar_t *s) {
    int n=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,s,-1,NULL,0,NULL,NULL);
    char *p=n ? malloc(n) : NULL;
    if(p && !WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,s,-1,p,n,NULL,NULL)){
        free(p);
        return NULL;
    }
    return p;
}

/* Both the library record and the original session record use UTF-8. */
static bool path_record(const wchar_t *name,wchar_t *out) {
    FILE *f=_wfopen(name,L"rb");
    if(!f)return false;
    char line[PATH_CAP*3+4];
    bool found=false;
    while(fgets(line,sizeof line,f)){
        char *s=line;
        if(!strncmp(s,"\xef\xbb\xbf",3))s+=3;
        s[strcspn(s,"\r\n")]=0;
        if(isalpha((unsigned char)s[0]) && s[1]==':' && s[2]=='\\'){
            found=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,s,-1,out,PATH_CAP)>0;
            break;
        }
    }
    fclose(f);
    return found;
}

static bool set_paths(void) {
    wchar_t dir[PATH_CAP];
    DWORD len=GetModuleFileNameW(NULL,dir,PATH_CAP);
    if(!len || len>=PATH_CAP)return false;
    wchar_t *last=wcsrchr(dir,L'\\');
    if(!last)return false;
    last[1]=0;
    if(!SetCurrentDirectoryW(dir))return false;
    len=GetEnvironmentVariableW(L"WSG_MIDI_ROOT",dir,PATH_CAP);
    if(len>=PATH_CAP)return false;
    if(!len && !path_record(L"..\\..\\docs\\本地MIDI曲库.md",dir)){
        len=GetEnvironmentVariableW(L"USERPROFILE",dir,PATH_CAP);
        if(!len || len>=PATH_CAP-7)return false;
        wcscat(dir,L"\\Music");
    }
    len=GetFullPathNameW(dir,PATH_CAP,library,NULL);
    if(!len || len>=PATH_CAP-2)return false;
    while(len>3 && library[len-1]==L'\\')library[--len]=0;
    return true;
}

static bool midi_ext(const wchar_t *name) {
    const wchar_t *p=wcsrchr(name,L'.');
    return p && (!_wcsicmp(p,L".mid") || !_wcsicmp(p,L".midi") || !_wcsicmp(p,L".kar"));
}

/* Check each component before allowing access. In particular a directory
   junction below the library must not grant access to its target. */
static bool resolve_entry(const char *relative,wchar_t *out,bool folder) {
    const size_t base=wcslen(library);
    size_t pos=base;
    wcscpy(out,library);
    if(!relative || strpbrk(relative,"\\:*?<>\"|"))return false;
    if(!*relative){
        DWORD a=GetFileAttributesW(out);
        return folder && a!=INVALID_FILE_ATTRIBUTES && (a&FILE_ATTRIBUTE_DIRECTORY);
    }
    if(out[pos-1]!=L'\\')out[pos++]=L'\\';
    if(!MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,relative,-1,out+pos,(int)(PATH_CAP-pos)))return false;
    wchar_t *part=out+pos;
    for(wchar_t *p=part;;++p){
        if(*p && *p!=L'/'){
            if(*p<32)return false;
            continue;
        }
        bool more=*p!=0;
        if(p==part || p[-1]==L'.' || p[-1]==L' ')return false;
        *p=0;
        DWORD a=GetFileAttributesW(out);
        if(a==INVALID_FILE_ATTRIBUTES || (a&FILE_ATTRIBUTE_REPARSE_POINT) ||
           !!(a&FILE_ATTRIBUTE_DIRECTORY)!=(more || folder))return false;
        if(!more)return folder || midi_ext(part);
        *p=L'\\';
        part=p+1;
    }
}

bool resolve_midi(const char *relative,wchar_t *out,char *err) {
    if(resolve_entry(relative,out,false))return true;
    strcpy(err,"Select a MIDI file inside the music library.");
    return false;
}

static char *initial_track(void) {
    wchar_t file[PATH_CAP],checked[PATH_CAP];
    if(!path_record(L"..\\board\\20261223-222738-S11A-Hewitt883\\source.txt",file))return NULL;
    size_t n=wcslen(library);
    if(_wcsnicmp(file,library,n))return NULL;
    if(library[n-1]!=L'\\' && file[n++]!=L'\\')return NULL;
    for(wchar_t *p=file+n;*p;p++)if(*p==L'\\')*p=L'/';
    char *s=utf8(file+n);
    if(s && !resolve_entry(s,checked,false)){free(s);s=NULL;}
    return s;
}

static char *init_response(void) {
    cJSON *obj=cJSON_Parse("{\"eg\":\"emu2413\",\"egInit\":{"
        "\"ar\":15,\"dr\":0,\"sl\":0,\"rr\":15,\"eg\":true,\"sus\":false,"
        "\"ksr\":false,\"ksl\":0,\"am\":false,\"vol\":0},"
        "\"clocks\":[4000000,5000000,6000000],\"defaultClock\":4000000,"
        "\"phaseMod\":1048576,"
        "\"waves\":[\"Sine\",\"Triangle\",\"Saw up\",\"Saw down\","
        "\"Square\",\"Pulse 25%\",\"Pulse 12.5%\",\"Pulse 37.5%\"]}");
    if(!obj)return NULL;
    cJSON_AddNumberToObject(obj,"frameTicks",FRAME_TICKS);
    cJSON_AddNumberToObject(obj,"voiceCount",VOICES);
    const wchar_t *leaf=wcsrchr(library,L'\\');
    char *root=utf8(leaf && leaf[1] ? leaf+1 : library);
    char *initial=initial_track();
    cJSON_AddStringToObject(obj,"root",root?root:"Music");
    cJSON_AddStringToObject(obj,"initial",initial?initial:"");
    free(root);
    free(initial);
    cJSON *v2=read_json(L"..\\11D\\R2\\YM2163\\waves.json");
    cJSON *v3=read_json(L"..\\11D\\R2\\YM2163\\Inst16_v3\\waves.json");
    char *json=NULL;
    if(cJSON_GetArraySize(v2)==16 && cJSON_GetArraySize(v3)==16){
        cJSON_AddItemToObject(obj,"inst16",v2);
        cJSON_AddItemToObject(obj,"inst16v3",v3);
        json=cJSON_PrintUnformatted(obj);
    }else{
        cJSON_Delete(v2);
        cJSON_Delete(v3);
    }
    cJSON_Delete(obj);
    return json;
}

typedef struct { bool dir; wchar_t name[MAX_PATH]; } Entry;
static int order(const void *a,const void *b) {
    const Entry *l=a,*r=b;
    if(l->dir!=r->dir)return l->dir ? -1 : 1;
    return CompareStringOrdinal(l->name,-1,r->name,-1,TRUE)-CSTR_EQUAL;
}

static cJSON *browse(const char *relative,char *err) {
    wchar_t path[PATH_CAP];
    strcpy(err,"Cannot open this folder in the music library.");
    if(!resolve_entry(relative,path,true) || wcslen(path)>=PATH_CAP-2)return NULL;
    wcscat(path,path[wcslen(path)-1]==L'\\' ? L"*" : L"\\*");
    WIN32_FIND_DATAW data;
    HANDLE h=FindFirstFileW(path,&data);
    if(h==INVALID_HANDLE_VALUE)return GetLastError()==ERROR_FILE_NOT_FOUND?cJSON_CreateArray():NULL;
    Entry *rows=NULL;
    size_t count=0,capacity=0;
    bool ok=true;
    do{
        bool dir=!!(data.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY);
        if(data.cFileName[0]==L'.' || data.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT ||
           (!dir && !midi_ext(data.cFileName)))continue;
        if(count==capacity){
            capacity=capacity?2*capacity:64;
            Entry *p=realloc(rows,capacity*sizeof *rows);
            if(!p){ok=false;break;}
            rows=p;
        }
        rows[count].dir=dir;
        wcscpy(rows[count++].name,data.cFileName);
    }while(FindNextFileW(h,&data));
    ok=ok && GetLastError()==ERROR_NO_MORE_FILES;
    FindClose(h);
    if(!ok){free(rows);return NULL;}
    if(count>1)qsort(rows,count,sizeof *rows,order);
    cJSON *list=cJSON_CreateArray();
    for(size_t i=0;i<count;i++){
        char *s=utf8(rows[i].name);
        if(!s)continue;
        cJSON *row=cJSON_CreateArray();
        cJSON_AddItemToArray(row,cJSON_CreateBool(rows[i].dir));
        cJSON_AddItemToArray(row,cJSON_CreateString(s));
        cJSON_AddItemToArray(list,row);
        free(s);
    }
    free(rows);
    return list;
}

static bool send_all(SOCKET s,const char *data,int length) {
    while(length>0){
        int n=send(s,data,length,0);
        if(n<=0)return false;
        data+=n;
        length-=n;
    }
    return true;
}

static bool reply(SOCKET s,bool keep,int status,const char *mime,const char *data) {
    char header[512];
    int len=(int)strlen(data);
    int n=snprintf(header,sizeof header,
        "HTTP/1.1 %d %s\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %d\r\n"
        "Connection: %s\r\nCache-Control: no-store\r\nX-Frame-Options: DENY\r\n"
        "Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline';"
        " object-src 'none'; frame-ancestors 'none'\r\n\r\n",
        status,status==200?"OK":status==404?"Not Found":status==403?"Forbidden":"Bad Request",
        mime,len,keep?"keep-alive":"close");
    return n>0 && n<(int)sizeof header && send_all(s,header,n) && send_all(s,data,len);
}

static bool asset(SOCKET s,bool keep,const char *name,const char *mime) {
    FILE *f=fopen(name,"rb");
    if(!f)return reply(s,keep,404,"application/json","{}");
    long len=-1;
    if(!fseek(f,0,SEEK_END))len=ftell(f);
    rewind(f);
    char *data=len>=0 && len<4*1024*1024 ? malloc((size_t)len+1) : NULL;
    bool ok=data && fread(data,1,len,f)==(size_t)len;
    fclose(f);
    if(ok)data[len]=0;
    bool sent=ok?reply(s,keep,200,mime,data):reply(s,keep,400,"application/json","{}");
    free(data);
    return sent;
}

static bool decode(char *s) {
    char *out=s;
    for(;*s;s++){
        if(*s=='%'){
            if(!isxdigit((unsigned char)s[1]) || !isxdigit((unsigned char)s[2]))return false;
            char hex[]={s[1],s[2],0};
            char code=(char)strtol(hex,NULL,16);
            if(!code)return false;
            *out++=code;
            s+=2;
        }else *out++=*s=='+'?' ':*s;
    }
    *out=0;
    return true;
}

static bool dispatch(SOCKET s,bool keep,char *path,const char *payload) {
    char err[256]="";
    const char *mime="application/json";
    char *query=strchr(path,'?');
    if(query)*query++=0;
    cJSON *result=NULL;
    if(payload){
        if(!strstr(payload,"\\u0000") && MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,payload,-1,NULL,0)){
            /* cJSON's internal parse-error pointer is process-global. */
            AcquireSRWLockExclusive(&parser_lock);
            cJSON *body=cJSON_ParseWithOpts(payload,NULL,1);
            ReleaseSRWLockExclusive(&parser_lock);
            if(cJSON_IsObject(body) && !query)result=player_request(path,body,err);
            cJSON_Delete(body);
        }
    }else if(!strcmp(path,"/"))return asset(s,keep,"index.html","text/html");
    else if(!strcmp(path,"/app.js"))return asset(s,keep,"app.js","text/javascript");
    else if(!strcmp(path,"/style.css"))return asset(s,keep,"style.css","text/css");
    else if(!strcmp(path,"/S11D-R3-frequency.csv"))return asset(s,keep,"S11D-R3-frequency.csv","text/csv");
    else if(!strcmp(path,"/instance"))return reply(s,keep,200,"text/plain",IDENTITY);
    else if(!strcmp(path,"/init"))return reply(s,keep,200,mime,init_text);
    else if(!strcmp(path,"/state"))result=player_request(path,NULL,err);
    else if(!strcmp(path,"/folder")){
        if(!query || !*query)result=browse("",err);
        else if(!strncmp(query,"path=",5) && decode(query+5))result=browse(query+5,err);
    }else return reply(s,keep,404,mime,"{}");
    int status=result?200:400;
    if(!result){
        result=cJSON_CreateObject();
        cJSON_AddStringToObject(result,"error",*err?err:"Invalid request");
    }
    char *json=cJSON_PrintUnformatted(result);
    cJSON_Delete(result);
    bool ok=json && reply(s,keep,status,mime,json);
    cJSON_free(json);
    return ok;
}

/* Only the two methods and fixed-length JSON used by the local web app.
   Reject ambiguous framing, duplicate authority headers and pipelining. */
typedef struct {char *path; int length; bool keep;} Request;
static int headers(char *text,Request *req) {
    char *line=strstr(text,"\r\n");
    if(!line)return 400;
    *line=0;
    bool post=!strncmp(text,"POST ",5);
    if(!post && strncmp(text,"GET ",4))return 400;
    req->path=text+(post?5:4);
    char *version=strchr(req->path,' ');
    if(!version || *req->path!='/')return 400;
    *version++=0;
    req->keep=!strcmp(version,"HTTP/1.1");
    if(!req->keep && strcmp(version,"HTTP/1.0"))return 400;
    bool host=false,origin=false,json=false,has_length=false;
    req->length=0;
    for(line+=2;*line;){
        char *end=strstr(line,"\r\n");
        if(!end)return 400;
        *end=0;
        char *value=strchr(line,':');
        if(!value || value==line || strcspn(line," \t\r\n")<(size_t)(value-line))return 400;
        *value++=0;
        value+=strspn(value," \t");
        if(!_stricmp(line,"Host")){
            if(host || strcmp(value,PLAYER_HOST))return 403;
            host=true;
        }else if(!_stricmp(line,"Origin")){
            if(origin || strcmp(value,PLAYER_URL))return 403;
            origin=true;
        }else if(!_stricmp(line,"Content-Type")){
            if(post && (json || _stricmp(value,"application/json")))return 403;
            json=true;
        }else if(!_stricmp(line,"Transfer-Encoding"))return 400;
        else if(!_stricmp(line,"Content-Length")){
            if(has_length || !*value || value[strspn(value,"0123456789")])return 400;
            has_length=true;
            unsigned long n=strtoul(value,NULL,10);
            if(n>=MAX_BODY)return 400;
            req->length=(int)n;
        }else if(!_stricmp(line,"Connection") && !_stricmp(value,"close"))req->keep=false;
        line=end+2;
    }
    if(!host || (post && (!origin || !json)))return 403;
    return post==(req->length>0)?200:400;
}

static bool request(SOCKET s) {
    char buf[MAX_HEADER+MAX_BODY+1];
    int used=0;
    char *body=NULL;
    while(!body && used<MAX_HEADER){
        int chunk=recv(s,buf+used,MAX_HEADER-used,0);
        if(chunk<=0 || memchr(buf+used,0,chunk))return false;
        used+=chunk;
        buf[used]=0;
        body=strstr(buf,"\r\n\r\n");
    }
    if(!body)return false;
    body[2]=0;
    body+=4;
    Request req;
    int status=headers(buf,&req);
    if(status!=200){reply(s,false,status,"application/json","{}");return false;}
    int total=(int)(body-buf)+req.length;
    if(total<used)return false;
    while(used<total){
        int chunk=recv(s,buf+used,total-used,0);
        if(chunk<=0 || memchr(buf+used,0,chunk))return false;
        used+=chunk;
    }
    buf[used]=0;
    return dispatch(s,req.keep,req.path,req.length ? body : NULL) && req.keep;
}

static void close_client(SOCKET *slot) {
    AcquireSRWLockExclusive(&clients_lock);
    closesocket(*slot);
    *slot=INVALID_SOCKET;
    int i=0;
    while(i<MAX_CLIENTS && clients[i]==INVALID_SOCKET)i++;
    if(i==MAX_CLIENTS)SetEvent(drained);
    ReleaseSRWLockExclusive(&clients_lock);
}

static VOID CALLBACK client(PTP_CALLBACK_INSTANCE instance,void *context) {
    (void)instance;
    SOCKET *slot=context;
    while(WaitForSingleObject(stopping,0)==WAIT_TIMEOUT && request(*slot)){}
    close_client(slot);
}

static void timeouts(SOCKET s) {
    DWORD ms=2500;
    BOOL one=TRUE;
    setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,(char*)&ms,sizeof ms);
    setsockopt(s,SOL_SOCKET,SO_SNDTIMEO,(char*)&ms,sizeof ms);
    setsockopt(s,IPPROTO_TCP,TCP_NODELAY,(char*)&one,sizeof one);
}

static void enqueue(SOCKET s) {
    u_long blocking=0;
    if(WSAEventSelect(s,NULL,0) || ioctlsocket(s,FIONBIO,&blocking)){
        closesocket(s);
        return;
    }
    timeouts(s);
    SOCKET *slot=NULL;
    AcquireSRWLockExclusive(&clients_lock);
    for(int i=0;i<MAX_CLIENTS;i++)if(clients[i]==INVALID_SOCKET){
        slot=&clients[i];
        *slot=s;
        ResetEvent(drained);
        break;
    }
    ReleaseSRWLockExclusive(&clients_lock);
    if(!slot)closesocket(s);
    else if(!TrySubmitThreadpoolCallback(client,slot,NULL))close_client(slot);
}

static BOOL WINAPI stop_handler(DWORD event) {
    SetEvent(stopping);
    if(event==CTRL_CLOSE_EVENT || event==CTRL_SHUTDOWN_EVENT)WaitForSingleObject(stopped,4500);
    return TRUE;
}

static int serve(SOCKET listener) {
    for(int i=0;i<MAX_CLIENTS;i++)clients[i]=INVALID_SOCKET;
    HANDLE events[]={stopping,WSACreateEvent()};
    if(!events[1])return 1;
    int rc=1;
    if(!WSAEventSelect(listener,events[1],FD_ACCEPT)){
        while(true){
            DWORD ready=WaitForMultipleObjects(2,events,FALSE,INFINITE);
            if(ready==WAIT_OBJECT_0){rc=0;break;}
            WSANETWORKEVENTS ev;
            if(ready!=WAIT_OBJECT_0+1 || WSAEnumNetworkEvents(listener,events[1],&ev))break;
            SOCKET s=accept(listener,NULL,NULL);
            if(s!=INVALID_SOCKET)enqueue(s);
            else if(WSAGetLastError()!=WSAEWOULDBLOCK)break;
        }
    }
    SetEvent(stopping);
    WSAEventSelect(listener,NULL,0);
    WSACloseEvent(events[1]);
    AcquireSRWLockExclusive(&clients_lock);
    for(int i=0;i<MAX_CLIENTS;i++)if(clients[i]!=INVALID_SOCKET)shutdown(clients[i],SD_BOTH);
    ReleaseSRWLockExclusive(&clients_lock);
    WaitForSingleObject(drained,INFINITE);
    return rc;
}

static bool existing(const struct sockaddr_in *addr) {
    SOCKET s=socket(AF_INET,SOCK_STREAM,IPPROTO_TCP);
    if(s==INVALID_SOCKET)return false;
    timeouts(s);
    const char probe[]="GET /instance HTTP/1.1\r\nHost: " PLAYER_HOST "\r\nConnection: close\r\n\r\n";
    char answer[2048]={0};
    if(!connect(s,(const struct sockaddr*)addr,sizeof *addr) && send_all(s,probe,sizeof probe-1)){
        int used=0;
        while(used<(int)sizeof answer-1){
            int n=recv(s,answer+used,(int)sizeof answer-1-used,0);
            if(n<=0)break;
            used+=n;
        }
    }
    closesocket(s);
    const char *body=strstr(answer,"\r\n\r\n");
    return !strncmp(answer,"HTTP/1.",7) && !strncmp(answer+8," 200 ",5) &&
           body && !strcmp(body+4,IDENTITY);
}

static void open_page(void) {
    ShellExecuteW(NULL,L"open",L"http://127.0.0.1:18308/",NULL,NULL,SW_SHOWNORMAL);
}

/* A command-line client never opens the device or binds a second socket.
   Acknowledge shutdown only after both USB and the listening port are free. */
static int request_stop(void) {
    HANDLE quit=OpenEventW(EVENT_MODIFY_STATE,FALSE,STOP_EVENT);
    HANDLE done=OpenEventW(SYNCHRONIZE,FALSE,CLOSED_EVENT);
    int rc=1;
    if(!quit || !done || !SetEvent(quit)){
        fputs("No native player available in this session.\n",stderr);
    }else if(WaitForSingleObject(done,5000)==WAIT_OBJECT_0){
        puts("Native player stopped.");
        rc=0;
    }else fputs("Timed out waiting for native player shutdown.\n",stderr);
    if(quit)CloseHandle(quit);
    if(done)CloseHandle(done);
    return rc;
}

static HANDLE new_event(const wchar_t *name) {
    HANDLE event=CreateEventW(NULL,TRUE,FALSE,name);
    if(event && GetLastError()==ERROR_ALREADY_EXISTS){
        CloseHandle(event);
        return NULL;
    }
    return event;
}

int wmain(int argc,wchar_t **argv) {
    if(argc>1 && !wcscmp(argv[1],L"--shutdown"))return request_stop();
    bool test=argc>1 && (!wcscmp(argv[1],L"--silent-test") || !wcscmp(argv[1],L"--offline-test"));
    bool open=false;
    for(int i=1;i<argc;i++)if(!wcscmp(argv[i],L"--open"))open=true;
    if(!set_paths()){fputs("Cannot resolve the music library.\n",stderr);return 1;}
    WSADATA wsa;
    if(WSAStartup(MAKEWORD(2,2),&wsa))return 1;
    int rc=1;
    SOCKET listener=socket(AF_INET,SOCK_STREAM,IPPROTO_TCP);
    struct sockaddr_in addr={0};
    addr.sin_family=AF_INET;
    addr.sin_port=htons(18308);
    addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    BOOL exclusive=TRUE;
    if(listener==INVALID_SOCKET || setsockopt(listener,SOL_SOCKET,SO_EXCLUSIVEADDRUSE,
                                             (char*)&exclusive,sizeof exclusive))goto done;
    if(bind(listener,(struct sockaddr*)&addr,sizeof addr)){
        if(!test && existing(&addr)){
            puts("Using existing player " PLAYER_URL);
            if(open)open_page();
            rc=0;
        }else fputs("Cannot reserve " PLAYER_URL ". No device opened.\n",stderr);
        goto done;
    }
    char err[256]="";
    if(!player_init(argc,argv,err)){fprintf(stderr,"%s\n",err);goto done;}
    if(test)rc=diagnostic(argc,argv);
    else if((init_text=init_response()) &&
            (drained=CreateEventW(NULL,TRUE,TRUE,NULL)) &&
            (stopped=new_event(CLOSED_EVENT)) &&
            (stopping=new_event(STOP_EVENT)) && !listen(listener,SOMAXCONN)){
        SetConsoleCtrlHandler(stop_handler,TRUE);
        puts(PLAYER_URL);
        fflush(stdout);
        if(open)open_page();
        rc=serve(listener);
    }else fputs("Cannot load wave tables or start local player.\n",stderr);
    player_close();
done:
    cJSON_free(init_text);
    if(drained)CloseHandle(drained);
    if(listener!=INVALID_SOCKET)closesocket(listener);
    WSACleanup();
    if(stopping){
        SetConsoleCtrlHandler(stop_handler,FALSE);
        CloseHandle(stopping);
    }
    if(stopped){
        SetEvent(stopped);
        CloseHandle(stopped);
    }
    return rc;
}
