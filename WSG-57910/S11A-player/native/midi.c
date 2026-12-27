/* SMF 0/1 reader and six-lane allocator. File time stays in seconds through
   chord selection. Only the exported lanes use speed-adjusted milliseconds. */
#include "player.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { MIDI_BYTES = 16*1024*1024, MIDI_NOTES = 250000 };
typedef unsigned char Byte;
typedef struct {
    const Byte *p, *end;
    uint64_t tick;
    unsigned running;
} Track;

static bool fail(char *err, const char *msg) {
    snprintf(err, 256, "%s", msg);
    return false;
}

void song_free(Song *song) {
    if (!song) return;
    for (int i=0; i<VOICES; ++i) free(song->lanes[i].note);
    free(song->sorted);
    *song = (Song){0};
}

static unsigned be16(const Byte *p) { return (p[0]<<8) | p[1]; }
static unsigned be32(const Byte *p) { return (be16(p)<<16) | be16(p+2); }

static bool vlq(Track *t, unsigned *out) {
    unsigned v=0;
    for (int i=0; i<4 && t->p<t->end; ++i) {
        unsigned b=*t->p++;
        v=(v<<7) | (b&127);
        if (b<128) { *out=v; return true; }
    }
    return false;
}

static bool next_tick(Track *t) {
    unsigned d;
    if (!vlq(t, &d) || t->p==t->end) return false;
    t->tick+=d;
    return true;
}

/* One cursor per track. Equal timestamps follow file track order, then the
   order in that track, including tempo and controller messages. */
static bool earlier(const Track *a, const Track *b) {
    return a->tick < b->tick || (a->tick==b->tick && a<b);
}

static void sift(Track **heap, int size, int i) {
    while (2*i+1<size) {
        int child=2*i+1;
        if (child+1<size && earlier(heap[child+1],heap[child])) ++child;
        if (!earlier(heap[child],heap[i])) break;
        Track *tmp=heap[i]; heap[i]=heap[child]; heap[child]=tmp;
        i=child;
    }
}

typedef struct {
    int first[16][128], last[16][128]; /* one-based indices, zero is empty */
    int *next;
    int cc7[16], cc11[16];
    int count, capacity;
    Note *notes;
    unsigned tempo;
    double raw[3];
} Reader;

static bool read_event(Track *t, Reader *r, double now, bool drums) {
    unsigned status=*t->p;
    if (status>=128) {
        ++t->p;
        if (status!=0xff) t->running=status<0xf0 ? status : 0;
    } else {
        status=t->running;
        if (!status) return false;
    }

    if (status==0xff || status==0xf0 || status==0xf7) {
        unsigned type=0, size;
        if (status==0xff) {
            if (t->p==t->end) return false;
            type=*t->p++;
        }
        if (!vlq(t,&size) || size>(size_t)(t->end-t->p)) return false;
        if (type==0x51) {
            if (size!=3) return false;
            r->tempo=((unsigned)t->p[0]<<16) | be16(t->p+1);
        }
        t->p+=size;
        return true;
    }
    int kind=status>>4, ch=status&15;
    int len=(kind==12 || kind==13) ? 1 : 2;
    if (status>=0xf0) {
        switch (status) {
        case 0xf1: case 0xf3: len=1; break;
        case 0xf2: len=2; break;
        case 0xf6: case 0xf8: case 0xfa: case 0xfb: case 0xfc: case 0xfe: return true;
        default: return false;
        }
    }
    if (t->end-t->p<len) return false;
    int k=t->p[0], v=len==2 ? t->p[1] : 0;
    t->p+=len;
    if (k>127) k=127; /* match mido clip=True */
    if (v>127) v=127;
    if (kind==11) {
        if (k==7) r->cc7[ch]=v;
        if (k==11) r->cc11[ch]=v;
        return true;
    }
    if ((kind!=8 && kind!=9) || (!drums && ch==9)) return true;

    /* FIFO pairing matters for overlapping strikes on the same MIDI key.
       A CC-muted onset still consumes its corresponding note-off. */
    int *first=&r->first[ch][k], *last=&r->last[ch][k];
    if (kind==9 && v) {
        if (r->count>=r->capacity) return false;
        int index=r->count++;
        double vel=(v*r->cc7[ch]*r->cc11[ch])/(127.*127.);
        r->notes[index]=(Note){now,-1.,k,vel};
        if (*first) r->next[*last-1]=index+1;
        else *first=index+1;
        *last=index+1;
        r->next[index]=0;
        r->raw[0]=fmin(r->raw[0],v);
        r->raw[1]+=v;
        r->raw[2]=fmax(r->raw[2],v);
    } else if (*first) {
        int index=*first-1;
        r->notes[index].off=now;
        *first=r->next[index];
    }
    return true;
}

static int compare_double(const void *x, const void *y) {
    double a=*(const double *)x, b=*(const double *)y;
    return (a>b)-(a<b);
}

static int compare_note(const void *x, const void *y) {
    const Note *a=x, *b=y;
    if (a->start!=b->start) return a->start<b->start ? -1 : 1;
    if (a->off!=b->off) return a->off<b->off ? -1 : 1;
    if (a->key!=b->key) return a->key-b->key;
    return compare_double(&a->vel,&b->vel);
}

static bool summarize(Reader *r, double now, Song *out, char *err) {
    if (!r->count) return fail(err,"No playable notes. Try including channel 10.");
    Stats *s=&out->stats;
    memcpy(s->raw,r->raw,sizeof(s->raw));
    s->raw[1]/=r->count;
    for (int i=0; i<r->count; ++i) {
        Note note=r->notes[i];
        if (note.off<0) note.off=fmax(note.start+.12,now);
        if (note.vel>0) r->notes[s->count++]=note;
        else ++s->muted;
    }
    if (!s->count) return fail(err,"All note attacks are muted by CC7 or CC11.");
    double *values=out->sorted=malloc((size_t)s->count*sizeof(*values));
    if (!values) return fail(err,"Out of memory reading MIDI.");
    for (int i=0; i<s->count; ++i) values[i]=r->notes[i].vel;
    qsort(values,s->count,sizeof(*values),compare_double);
    /* Compensate summation before comparing the mean with repeated levels. */
    double total=0, correction=0;
    for (int i=0; i<s->count; ++i) {
        double v=values[i], sum=total+v;
        correction+=total>=v ? (total-sum)+v : (v-sum)+total;
        total=sum;
    }
    s->effective[0]=values[0];
    s->effective[1]=(total+correction)/s->count;
    s->effective[2]=values[s->count-1];
    int below=0, through=0;
    while (below<s->count && values[below]<s->effective[1]) ++below;
    through=below;
    while (through<s->count && values[through]==s->effective[1]) ++through;
    s->meanRank=(below+through)/(2.*s->count);
    qsort(r->notes,s->count,sizeof(Note),compare_note);
    return true;
}

static bool decode(const Byte *data, size_t size, bool drums, Reader *r,
                   Song *out, volatile LONG *cancel, char *err) {
    if (size<14 || memcmp(data,"MThd",4)!=0)
        return fail(err,"Missing MIDI header.");
    unsigned header=be32(data+4), nt=be16(data+10), ppqn=be16(data+12);
    if (header<6 || header>size-8 || be16(data+8)>1 || !nt || !ppqn || ppqn>=32768)
        return fail(err,"Expected a type 0/1 MIDI file with ticks per beat.");
    const Byte *p=data+8+header, *end=data+size;
    Track *tracks=calloc(nt,sizeof(*tracks));
    Track **heap=malloc(nt*sizeof(*heap));
    bool ok=false;
    if (!tracks || !heap) { fail(err,"Out of memory reading MIDI."); goto done; }
    int n=0;
    for (unsigned i=0; i<nt; ++i) {
        if (end-p<8 || memcmp(p,"MTrk",4) || be32(p+4)>(size_t)(end-p-8))
            goto invalid;
        unsigned bytes=be32(p+4);
        p+=8;
        Track *t=&tracks[i];
        t->p=p;
        p+=bytes;
        t->end=p;
        if (!bytes) continue;
        if (!next_tick(t)) goto invalid;
        heap[n++]=t;
    }
    for (int i=n/2-1;i>=0;--i) sift(heap,n,i);

    r->tempo=500000;
    r->raw[0]=127;
    for (int i=0;i<16;++i) r->cc7[i]=r->cc11[i]=127;
    uint64_t last=0, elapsed=0;
    double now=0;
    while (n) {
        if (cancel && *cancel) { fail(err,"Cancelled."); goto done; }
        Track *t=heap[0];
        elapsed+=(t->tick-last)*r->tempo;
        last=t->tick;
        now=(double)elapsed/(ppqn*1000000.);
        if (now>10800.) { fail(err,"MIDI exceeds 3 hours."); goto done; }
        if (!read_event(t,r,now,drums)) goto invalid;
        if (t->p==t->end) heap[0]=heap[--n];
        else if (!next_tick(t)) goto invalid;
        sift(heap,n,0);
    }
    ok=summarize(r,now,out,err);
    goto done;
invalid:
    fail(err, r->count>=MIDI_NOTES ? "MIDI exceeds 250000 notes." : "Malformed MIDI track.");
done:
    free(heap);
    free(tracks);
    return ok;
}

typedef struct {
    Song *out;
    int capacity[VOICES];
    double origin, scale;
} Allocation;

/* Preserve the old 60 Hz arithmetic until lane costs have been evaluated,
   including their one-millisecond minimum note length. */
static bool append(Allocation *a, int ch, Note note) {
    Lane *lane=&a->out->lanes[ch];
    if (lane->count==a->capacity[ch]) {
        int capacity=lane->count ? lane->count*2 : 128;
        Note *buf=realloc(lane->note,(size_t)capacity*sizeof(Note));
        if (!buf) return false;
        lane->note=buf;
        a->capacity[ch]=capacity;
    }
    note.start=(note.start-a->origin)*a->scale;
    note.off=fmax(note.start+.06,(note.off-a->origin)*a->scale);
    lane->note[lane->count++]=note;
    return true;
}

static int plain_lane(const Allocation *a, const Note *note) {
    double now=(note->start-a->origin)*a->scale, best=1e6;
    int index=-1;
    for (int i=0;i<VOICES;++i) {
        const Lane *lane=&a->out->lanes[i];
        if (!lane->count) return i;
        const Note *prev=&lane->note[lane->count-1];
        if (now==prev->start) continue;
        double cost=fmax(0,prev->off-now)*.4 + fmax(0,6-(now-prev->start))*5
                   + abs(note->key-prev->key)*.003 + fmax(0,fmin(8,prev->off+8-now))*.03;
        if (cost<best) { best=cost; index=i; }
    }
    return index;
}

typedef struct { double strength; int fresh, index, key; } Candidate;

static void consider(Candidate *best, int classes, double strength, int fresh, int index, int key) {
    if (classes & (1<<(key%12))) strength-=.25;
    if (strength!=best->strength ? strength>best->strength :
        fresh!=best->fresh ? fresh>best->fresh :
        key!=best->key ? key>best->key : index<best->index)
        *best=(Candidate){strength,fresh,index,key};
}

static int choose_lane(const Note *live[VOICES], const Note *next, int available) {
    int result=-1;
    double cost=INFINITY, penalty=INFINITY;
    for (int i=0;i<VOICES;++i) {
        if (!(available & (1<<i))) continue;
        const Note *prev=live[i];
        double c=prev ? fmax(0,prev->off-next->start) : 0;
        double p=prev ? fmax(0,prev->off+.12-next->start)+abs(next->key-prev->key)*.001 : 0;
        if (c<cost || (c==cost && p<penalty)) {
            result=i; cost=c; penalty=p;
        }
    }
    return result;
}

/* Keep the incoming high and low keys. The remaining four slots can go to
   new chord tones or to sustained notes, especially an exposed melody. */
static bool piano_lanes(Allocation *a, const Note *notes, int count, volatile LONG *cancel) {
    const Note *live[VOICES]={0};
    double lead_time=-1.;
    int lead_key=0;
    for (int base=0;base<count;) {
        if (cancel && *cancel) return false;
        double now=notes[base].start, end=now+.025;
        bool keys[128]={false};
        int high=base, low=base, limit=base;
        while (limit<count) {
            const Note *v=&notes[limit];
            if (v->start>now && (v->start>=end || keys[v->key])) break;
            keys[v->key]=true;
            end=fmin(end,v->off);
            if (v->key>notes[high].key || (v->key==notes[high].key && v->vel>notes[high].vel))
                high=limit;
            if (v->key<notes[low].key || (v->key==notes[low].key && v->vel>notes[low].vel))
                low=limit;
            ++limit;
        }
        int chosen[VOICES]={high,low}, n=(high==low ? 1 : 2);
        int classes=(1<<(notes[high].key%12)) | (1<<(notes[low].key%12));
        double last=notes[limit-1].start;
        int held=0, keep=0, lo=128, hi=-1;
        for (int i=0;i<VOICES;++i) {
            const Note *v=live[i];
            if (!v || v->off<=last || keys[v->key]) continue;
            held|=1<<i;
            if (v->key<lo) lo=v->key;
            if (v->key>hi) hi=v->key;
        }
        for (int used=n;used<VOICES;++used) {
            Candidate best={-INFINITY,0,-1,0};
            for (int j=base;j<limit;++j) {
                int p=0;
                while (p<n && chosen[p]!=j) ++p;
                if (p<n) continue;
                const Note *v=&notes[j];
                double cont=now-lead_time<.7 ? fmax(0,1-abs(v->key-lead_key)/7.) : 0;
                double s=v->vel/127 + .25*fmin(1,(v->off-v->start)/.25) + .28*cont;
                consider(&best,classes,s,1,j,v->key);
            }
            for (int i=0;i<VOICES;++i) {
                if (!(held & ~keep & (1<<i))) continue;
                const Note *v=live[i];
                bool outer=v->key>notes[high].key || v->key<notes[low].key;
                double age=now-v->start;
                double s=(v->vel/127+(outer ? .76 : .2))*fmin(1,(v->off-last)/.15)/(1+age/.45);
                if (age<.06 && (v->key==lo || v->key==hi)) s+=.45;
                consider(&best,classes,s,0,i,v->key);
            }
            if (best.index<0) break;
            if (best.fresh) chosen[n++]=best.index;
            else keep|=1<<best.index;
            classes|=1<<(best.key%12);
        }

        /* Sort by actual onset order. Reserve previously held keys for
           re-strikes before assigning other members of a rolled chord. */
        int available=((1<<VOICES)-1) & ~keep, reserved=0, repeat[VOICES];
        for(int j=0;j<VOICES;j++)repeat[j]=-1;
        bool new_lead=true;
        for (int j=0;j<n;++j) {
            for (int k=j+1;k<n;++k) {
                if (chosen[j]>chosen[k]) {
                    int tmp=chosen[j]; chosen[j]=chosen[k]; chosen[k]=tmp;
                }
            }
            for (int i=0;i<VOICES;++i) {
                if ((available & (1<<i)) && live[i] && live[i]->off>now &&
                    live[i]->key==notes[chosen[j]].key)
                    repeat[j]=i;
            }
            if (repeat[j]>=0) reserved|=1<<repeat[j];
        }
        for (int j=0;j<n;++j) {
            const Note *v=&notes[chosen[j]];
            int i=repeat[j];
            if (i<0 || !(available & (1<<i))) i=choose_lane(live,v,available & ~reserved);
            if (i<0 || !append(a,i,*v)) return false;
            available&=~(1<<i);
            reserved&=~(1<<i);
            live[i]=v;
        }
        for (int i=0;i<VOICES;++i)
            if ((keep & (1<<i)) && live[i]->key>notes[high].key) new_lead=false;
        if (new_lead) { lead_time=now; lead_key=notes[high].key; }
        base=limit;
    }
    return true;
}

static bool allocate_lanes(const Note *notes, const Config *cfg, Song *out,
                           volatile LONG *cancel, char *err) {
    int count=out->stats.count;
    Allocation a={out,{0},fmax(0,notes[0].start-1.),60./cfg->speed};
    if (cfg->pianoPriority) {
        if (!piano_lanes(&a,notes,count,cancel))
            return fail(err,cancel && *cancel ? "Cancelled." : "Cannot allocate piano voices.");
    } else {
        for (int j=0;j<count;++j) {
            if (cancel && *cancel) return fail(err,"Cancelled.");
            int i=plain_lane(&a,&notes[j]);
            if (i>=0 && !append(&a,i,notes[j])) return fail(err,"Cannot allocate voices.");
        }
    }
    out->omitted=count;
    for (int i=0;i<VOICES;++i) {
        Lane *lane=&out->lanes[i];
        out->omitted-=lane->count;
        for (int j=0;j<lane->count;++j) {
            Note *v=&lane->note[j];
            v->start/=.06;
            v->off/=.06;
            if (cfg->ymRom) {
                double hz=440.*exp2((v->key-69)/12.);
                if (round(hz*1048576./((double)cfg->clockHz/FRAME_TICKS))>=524288.)
                    return fail(err,"Inst16 requires pitches below half the per-voice rate.");
            }
        }
    }
    return true;
}

bool song_load(const wchar_t *path, const Config *cfg, Song *out,
               volatile LONG *cancel, char *err) {
    *out=(Song){0};
    err[0]=0;
    if (cancel && *cancel) return fail(err,"Cancelled.");
    if (!path || !cfg || !(cfg->speed>0) || !isfinite(cfg->speed) || cfg->clockHz<=0)
        return fail(err,"Invalid MIDI input or playback settings.");
    FILE *file=_wfopen(path,L"rb");
    if (!file) return fail(err,"Cannot open MIDI file.");
    bool ok=false;
    Reader r={0};
    Byte *data=NULL;
    long size;
    if (fseek(file,0,SEEK_END) || (size=ftell(file))<0 || fseek(file,0,SEEK_SET)) {
        fail(err,"Cannot measure MIDI file."); goto done;
    }
    if (size>MIDI_BYTES || size<14) {
        fail(err,"MIDI file is too short or exceeds 16 MiB."); goto done;
    }
    /* An attack needs at least three bytes including its delta, even with
       running status. This also bounds memory for files full of metadata. */
    r.capacity=size/3<MIDI_NOTES ? (int)(size/3) : MIDI_NOTES;
    data=malloc((size_t)size);
    r.notes=malloc((size_t)r.capacity*sizeof(Note));
    r.next=malloc((size_t)r.capacity*sizeof(int));
    if (!data || !r.notes || !r.next) { fail(err,"Out of memory reading MIDI."); goto done; }
    if (fread(data,1,(size_t)size,file)!=(size_t)size) {
        fail(err,"Incomplete MIDI file read."); goto done;
    }
    ok=decode(data,(size_t)size,cfg->drums,&r,out,cancel,err) &&
       allocate_lanes(r.notes,cfg,out,cancel,err);
done:
    fclose(file);
    free(data);
    free(r.notes);
    free(r.next);
    if (!ok) song_free(out);
    return ok;
}
