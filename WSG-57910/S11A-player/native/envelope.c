/* S11D R3 carrier envelope, velocity distribution and final 4-bit board mapping.
   The editor and the live scheduler use the same envelope and calibration. */
#include "player.h"
#include <limits.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { ATTACK, DECAY, SUSTAIN, RELEASE, DAMP };
static const double eg_hz = 3579545.0 / 72.0;
static double amplitudes[128];

static bool fail(char *err, const char *message) {
    snprintf(err, 256, "%s", message);
    return false;
}

static const cJSON *field(const cJSON *obj, const char *name) {
    return cJSON_GetObjectItemCaseSensitive(obj, name);
}

static bool number(const cJSON *v, double lo, double hi) {
    return cJSON_IsNumber(v) && v->valuedouble >= lo && v->valuedouble <= hi;
}

static bool integer(const cJSON *v, int lo, int hi) {
    return number(v, lo, hi) && v->valuedouble == v->valueint;
}

static bool parse_env(const cJSON *obj, int slots, Env *e, char *err) {
    *e = (Env){.ar=15, .rr=15, .eg=true, .period=16.667, .waves={-1,-1,-1,-1,-1}};
    if (!obj) return true;
    const cJSON *mode = field(obj, "mode");
    if (!cJSON_IsObject(obj) || !cJSON_IsString(mode) ||
        (strcmp(mode->valuestring, "adsr") && strcmp(mode->valuestring, "draw")))
        return fail(err, "Choose ADSR or Draw");
    e->draw = !strcmp(mode->valuestring, "draw");
    const cJSON *period = field(obj, "period");
    if (period) {
        if (!number(period, 4, 250)) return fail(err, "Update must be between 4 and 250 ms");
        e->period = period->valuedouble;
    }
    const cJSON *waves = field(obj, "waves");
    if (waves) {
        if (!cJSON_IsArray(waves) || cJSON_GetArraySize(waves) != 5)
            return fail(err, "Expected five stage waveforms");
        for (int i=0; i<5; ++i) {
            const cJSON *v = cJSON_GetArrayItem(waves, i);
            if (!integer(v, -1, slots-1)) return fail(err, "Invalid stage waveform");
            e->waves[i] = v->valueint;
        }
    }
    if (e->draw) {
        const cJSON *rows = field(obj, "curves");
        if (!cJSON_IsArray(rows) || cJSON_GetArraySize(rows) != 5)
            return fail(err, "Draw requires five stages");
        for (int i=0; i<5; ++i) {
            const cJSON *row = cJSON_GetArrayItem(rows,i);
            int n = cJSON_GetArraySize(row);
            if (!cJSON_IsArray(row) || n < 1 || n > 32)
                return fail(err, "Each stage needs 1 to 32 levels");
            e->lengths[i] = n;
            for (int j=0; j<n; ++j) {
                const cJSON *v = cJSON_GetArrayItem(row,j);
                if (!integer(v, 0, 15)) return fail(err, "Draw levels must be 0 to 15");
                e->curves[i][j] = v->valueint;
            }
        }
        return true;
    }
    if (field(obj,"attack") || field(obj,"decay") || field(obj,"sustain") || field(obj,"release"))
        return fail(err, "Reload the editor to use YM2413 rate parameters");
    const char *names[] = {"ar","dr","sl","rr","vol","ksl","eg","sus","ksr","am"};
    int *ints[] = {&e->ar,&e->dr,&e->sl,&e->rr,&e->vol,&e->ksl};
    bool *flags[] = {&e->eg,&e->sus,&e->ksr,&e->am};
    for (int i=0; i<10; ++i) {
        const cJSON *v = field(obj,names[i]);
        if (!v) continue;
        if (i < 6) {
            if (!integer(v,0,i==5 ? 3 : 15)) return fail(err, "Invalid YM2413 parameter");
            *ints[i] = v->valueint;
        } else {
            if (!cJSON_IsBool(v)) return fail(err, "Invalid YM2413 flag");
            *flags[i-6] = cJSON_IsTrue(v);
        }
    }
    return true;
}

static bool parse_config(const cJSON *obj, const cJSON *env, bool editor, Config *cfg, char *err) {
    if (!cJSON_IsObject(obj)) return fail(err,"Invalid instrument configuration");
    *cfg = (Config){.clockHz=4000000,.tail=-1,.decay=1,.speed=1};
    const cJSON *clock = field(obj,"clockHz"), *name = field(obj,"instrument");
    if (clock) {
        if (!integer(clock,4000000,6000000) || clock->valueint%1000000)
            return fail(err,"Select a 4, 5 or 6 MHz board clock");
        cfg->clockHz = clock->valueint;
    }
    if (name) {
        if (!cJSON_IsString(name)) return fail(err,"Invalid instrument name");
        const char *p = name->valuestring;
        p += strspn(p," \t\n\r");
        size_t n = strlen(p);
        while (n && strchr(" \t\n\r",p[n-1])) --n;
        int chars = 0;
        for (size_t i=0; i<n; ++i) if ((p[i]&0xc0)!=0x80) ++chars;
        if (chars < 1 || chars > 48) return fail(err,"Invalid instrument name");
    }
    cfg->pianoRom = cJSON_IsTrue(field(obj,"pianoRom"));
    cfg->ymRom = cfg->pianoRom || cJSON_IsTrue(field(obj,"ymRom"));
    cfg->drums = cJSON_IsTrue(field(obj,"drums"));
    cfg->calibrated = !cJSON_IsFalse(field(obj,"calibrated"));
    cfg->pianoPriority = !field(obj,"pianoPriority") || cJSON_IsTrue(field(obj,"pianoPriority"));
    int slots = cfg->ymRom ? 16 : 8;
    const cJSON *wave = field(obj,"wave"), *volume = field(obj,"volume");
    if (!integer(wave,0,slots-1) || !integer(volume,1,15))
        return fail(err,"Invalid waveform or volume");
    cfg->wave = wave->valueint;
    cfg->volume = volume->valueint;
    const cJSON *lift=field(obj,"lift");
    if(lift){
        if(!integer(lift,0,MAX_LIFT))return fail(err,"Attack lift must be an integer from 0 to 5");
        cfg->lift=lift->valueint;
    }
    if (!editor) {
        const cJSON *tail = field(obj,"tail"), *decay = field(obj,"decay"), *speed = field(obj,"speed");
        if (!integer(tail,-1,slots-1) || !number(decay,.25,3) || !number(speed,.5,2))
            return fail(err,"Invalid tail, decay or playback speed");
        cfg->tail = tail->valueint;
        cfg->decay = decay->valuedouble;
        cfg->speed = speed->valuedouble;
    }
    return parse_env(env,slots,&cfg->env,err);
}

bool config_parse(const cJSON *obj, Config *cfg, char *err) {
    return parse_config(obj,field(obj,"env"),false,cfg,err);
}

typedef struct {
    double amp[16], threshold[15];
    int codes[16], last;
} Curve;
static Curve curves[16], reference;

/* Retain measured amplitudes for preview, but never encode a reversed step. */
static void thresholds(Curve *c, bool measured) {
    int n = 0;
    c->codes[0] = 0;
    for (int i=1; i<=15; ++i) {
        double last = c->amp[c->codes[n]];
        if (measured && i<15 && (c->amp[i]<=last || c->amp[i]>=1)) continue;
        c->threshold[n] = .5*(last+c->amp[i]);
        c->codes[++n] = i;
    }
    c->last = n;
}

bool calibration_init(char *err) {
    cJSON *root = read_json(L"inst16-volume.json");
    bool ok = cJSON_IsArray(root) && cJSON_GetArraySize(root)==16;
    reference = (Curve){0};
    for (int w=0; w<16 && ok; ++w) {
        const cJSON *row = cJSON_GetArrayItem(root,w), *db = field(row,"relative_db");
        ok = integer(field(row,"wave"),w,w) && cJSON_IsArray(db) && cJSON_GetArraySize(db)==16;
        Curve *c = &curves[w];
        for (int i=1; i<16 && ok; ++i) {
            const cJSON *v = cJSON_GetArrayItem(db,i);
            if (!cJSON_IsNumber(v)) { ok=false; break; }
            c->amp[i] = pow(10.0,v->valuedouble/20.0);
            ok = c->amp[i]>0 && c->amp[i]<=1 && (i!=15 || c->amp[i]==1);
            reference.amp[i] += c->amp[i]/16;
        }
        if (ok) thresholds(c,true);
    }
    cJSON_Delete(root);
    if (!ok) return fail(err,"Invalid or missing inst16-volume.json");
    thresholds(&reference,false);
    for (int i=0; i<128; ++i) amplitudes[i] = i<124 ? pow(10.0,-.375*i/20) : 0;
    return true;
}

static const Curve *curve_for(const Config *cfg, int wave) {
    if (!cfg->calibrated || (!cfg->ymRom && wave!=0 && wave!=1 && wave!=2 && wave!=4))
        return NULL;
    return cfg->pianoRom && wave==8 ? &reference : &curves[wave];
}

static int bound(const double *sorted, int n, double value, bool right) {
    int lo=0, hi=n;
    while (lo<hi) {
        int mid = lo + (hi-lo)/2;
        if (sorted[mid]<value || (right && sorted[mid]==value)) lo=mid+1;
        else hi=mid;
    }
    return lo;
}

double peak_level(const Stats *stats, const double *sorted, const Config *cfg, double vel) {
    const double peak = cfg->volume/15.0;
    if (vel<=0) return 0;
    if (!stats || stats->count<=0) return peak;
    const double *v = stats->effective;
    if (vel>=v[2]) return peak;
    /* Lift only the strike, with half of the remaining headroom as a
       ceiling. At zero keep even the original rounding at code boundaries. */
    double q=0;
    if (vel>v[0]) {
        double span = vel<v[1] ? v[1]-v[0] : v[2]-v[1];
        double linear = .5 + .5*(vel-v[1])/span;
        double rank = stats->meanRank;
        if (sorted)
            rank = (bound(sorted,stats->count,vel,false)+bound(sorted,stats->count,vel,true)) /
                   (2.0*stats->count);
        q=.9*rank+.1*linear;
    }
    if(!cfg->lift)return 1.0/15+q*(peak-1.0/15);
    double strike=1+q*(cfg->volume-1);
    double lift=fmin(cfg->lift*peak,.5*(cfg->volume-strike));
    return (strike+lift)/15;
}

typedef struct {
    const Config *cfg;
    EgMemory *mem;
    Events *out;
    cJSON *preview;
    char *err;
    bool raw, damping;
    double origin, gate, limit, peak, previous;
    int key, step, last;
} Render;

static bool append(Render *r, Event event) {
    Events *out = r->out;
    if (out->count == out->capacity) {
        if (out->capacity > INT_MAX/2) return fail(r->err,"Envelope is too long");
        int n = out->capacity ? 2*out->capacity : 32;
        if ((size_t)n > SIZE_MAX/sizeof(Event)) return fail(r->err,"Envelope is too long");
        Event *data = realloc(out->data,(size_t)n*sizeof(*data));
        if (!data) return fail(r->err,"Out of memory for envelope");
        out->data = data;
        out->capacity = n;
    }
    out->data[out->count++] = event;
    r->mem->carrier = event;
    r->mem->has_carrier = true;
    return true;
}

static bool emit(Render *r, double ms, double gain, int stage) {
    const Config *cfg = r->cfg;
    int wave = cfg->env.waves[stage];
    if (wave<0) wave = cfg->wave;
    const Curve *c = curve_for(cfg,wave);
    double target = (stage==DAMP ? r->previous : r->peak)*gain;
    int code;
    if (c) {
        /* Interpolate before applying the inverse of the active wave's DAC curve. */
        double pos = fmax(0,fmin(15,target*15));
        int i = pos>=15 ? 14 : (int)pos;
        target = reference.amp[i] + (pos-i)*(reference.amp[i+1]-reference.amp[i]);
        code = c->codes[bound(c->threshold,c->last,target,false)];
    } else {
        code = (int)nearbyint(15*target);
    }
    if (code > cfg->volume) code = cfg->volume;
    if (r->preview) {
        double row[] = {ms,r->raw ? gain : target,stage,wave,code,c ? c->amp[code] : code/15.0};
        cJSON *entry = cJSON_CreateDoubleArray(row,r->raw ? 3 : 6);
        if (!entry || !cJSON_AddItemToArray(r->preview,entry)) {
            cJSON_Delete(entry);
            return fail(r->err,"Out of memory for preview");
        }
        return true;
    }
    /* A stolen voice damps the old carrier. Never sound its tail at the new pitch. */
    if (r->damping && (stage==DAMP || stage==RELEASE)) {
        if (!r->mem->has_carrier) return true;
        Event old = r->mem->carrier;
        if (code >= (old.tone&15)) return true;
        old.ms = r->origin+ms;
        old.tone = code ? (old.tone&240)|code : 0;
        old.attack = false;
        return append(r,old);
    }
    r->damping = false;
    int tone = code ? wave*16+code : 0;
    if (tone==r->last) return true;
    Event current = {r->origin+ms,r->key,r->step,tone,r->last<0};
    r->last = tone;
    return append(r,current);
}

static bool draw(Render *r) {
    static const int stages[] = {DAMP,ATTACK,DECAY,SUSTAIN};
    const Env *e = &r->cfg->env;
    double old = r->mem->draw_gain, gain = old;
    int pos = 0;
    for (int j=0; j<4; ++j) {
        int s = stages[j];
        if (s==DAMP && (!old || (e->lengths[s]==1 && !e->curves[s][0]))) continue;
        for (int i=0; i<e->lengths[s]; ++i) {
            double ms = pos*e->period;
            if (ms>=r->gate || ms>=r->limit) break;
            gain = (s==DAMP ? old : 1.0)*e->curves[s][i]/15;
            if (!emit(r,ms,gain,s)) return false;
            ++pos;
        }
    }
    double held = gain;
    for (int i=0; i<=e->lengths[RELEASE]; ++i) {
        double ms = r->gate+i*e->period;
        if (ms>=r->limit) break;
        gain = i==e->lengths[RELEASE] ? 0 : held*e->curves[RELEASE][i]/15;
        if (!emit(r,ms,gain,RELEASE)) return false;
    }
    r->mem->draw_gain = gain;
    return true;
}

/* YM2413 melodic carrier, as in opll.py. The EG prescaler is shared in time
   across keys, while attenuation and retrigger state belong to each lane. */
typedef struct { int64_t tick; int state, level; } Change;
#define NEVER_TICK (INT64_MAX/4)

static int key_scale(const Env *e, int key, int *attenuation) {
    static const double kl[] = {0,9,12,13.875,15,16.125,16.875,17.625,18,18.75,
                                19.125,19.5,19.875,20.25,20.625,21};
    int block = key/12-1;
    if (block<0) block=0;
    if (block>7) block=7;
    int f = (int)nearbyint(440*exp2((key-69)/12.0)*(1<<(19-block))/eg_hz);
    if (f>511) f=511;
    int k = 2*block+(f>>8);
    int v = (int)fmax(0,2*kl[f>>5]-6*(7-block));
    *attenuation = 8*e->vol + (e->ksl ? (int)((v>>(3-e->ksl))/.375) : 0);
    return e->ksr ? k : k>>2;
}

static int rate(int n, int k) {
    if (!n) return 0;
    n += k>>2;
    return n>15 ? 15 : n;
}

/* Locate the next eligible increment without walking inactive EG ticks. */
static int64_t next_change(int64_t tick, int h, int k, bool attack, int *delta) {
    static const int masks[] = {0xaa,0xba,0xee,0xfe};
    if (!h) return NEVER_TICK;
    int mask = masks[k&3];
    ++tick;
    if (h < (attack ? 12 : 13)) {
        int unit = 1<<(13-h);
        *delta = attack ? 4 : 1;
        for (int64_t g=tick/unit; ; ++g) {
            if (!((mask>>(g&7))&1)) continue;
            int64_t first = g*unit;
            if (first>=tick) return first;
            if (attack && tick<first+4) return tick;
        }
    }
    for (;; ++tick) {
        int i = (int)((tick&12)>>1);
        if (attack) *delta=16-h-((mask>>i)&1);
        else if (h==15) *delta=2;
        else if (h==14) *delta=1+((mask>>i)&1);
        else if ((mask>>(i|(tick&1)))&1) *delta=1;
        else continue;
        return tick;
    }
}

static int trace(const Env *e, int k, int64_t base, int64_t off, int64_t end,
                 int a, Change *rows) {
    int speeds[] = {e->ar,e->dr,e->eg ? 0 : e->rr,e->sus ? 5 : (e->eg ? e->rr : 7),12};
    int64_t t = base;
    int state = DAMP, n = 0;
    rows[n++] = (Change){0,state,a};
    while (t<end) {
        if (t==off) {
            state = RELEASE;
            rows[n++] = (Change){t-base+1,state,a};
        }
        int64_t until = state==RELEASE || end<off ? end : off;
        int h = rate(speeds[state],k);
        int64_t check = NEVER_TICK;
        if (state==DAMP && a>=123) check=h==12 ? (t+2)&~INT64_C(1) : t+1;
        if (state==DECAY && (a>>3)==e->sl) check=t+1;
        for (;;) {
            if (a==127 && state!=ATTACK && check==NEVER_TICK) { t=until; break; }
            int delta = 0;
            int64_t next = next_change(t,h,k,state==ATTACK,&delta);
            if (check<next) { next=check; delta=0; }
            if (next>until || next==NEVER_TICK) { t=until; break; }
            t = next;
            int old = state;
            if (state==ATTACK) {
                a -= (a>>delta)+1;
                if (a<=0) { a=0; state=DECAY; }
            } else {
                a += delta;
                if (a>127) a=127;
                if (state==DAMP && a>=123) {
                    state=ATTACK;
                    if (rate(e->ar,k)==15) { state=DECAY; a=0; }
                } else if (state==DECAY && (a>>3)==e->sl) state=SUSTAIN;
            }
            rows[n++] = (Change){t-base,state,a};
            if (old!=state || t==until) break;
        }
    }
    return n;
}

static int by_time(const void *pa, const void *pb) {
    double a = *(const double *)pa, b = *(const double *)pb;
    return (a>b)-(a<b);
}

static bool adsr(Render *r) {
    const Env *e = &r->cfg->env;
    int offset, k = key_scale(e,r->key,&offset);
    int64_t base = (int64_t)nearbyint(r->origin*eg_hz/1000);
    int64_t off = (int64_t)nearbyint((r->origin+r->gate)*eg_hz/1000);
    int64_t stop = isfinite(r->limit) ?
        (int64_t)nearbyint((r->origin+r->limit)*eg_hz/1000) : NEVER_TICK;
    /* At most 127 increments each for damp, attack, and the combined
       decay/sustain/release path, plus the initial and comparator edges. */
    Change rows[3*128+8];
    double times[2*(3*128+8)];
    int n = trace(e,k,base,off,stop,r->mem->level,rows);
    r->mem->level = rows[n-1].level;
    int count = 0;
    for (int i=0; i<n; ++i) {
        double t = (double)rows[i].tick*1000/eg_hz;
        if (!i || rows[i].state!=rows[i-1].state) times[count++]=t;
        times[count++] = ceil(t/e->period)*e->period;
    }
    qsort(times,(size_t)count,sizeof(double),by_time);
    /* Merge AM samples with the host update grid and exact transition times. */
    double end = fmin(r->limit,(double)rows[n-1].tick*1000/eg_hz);
    int64_t am_count = e->am ? (int64_t)(end/e->period) : 0, am_index = 1;
    int index = 0, cursor = 0;
    while (cursor<count || am_index<=am_count) {
        double am = am_index<=am_count ? (double)am_index*e->period : INFINITY;
        double t = cursor<count ? fmin(times[cursor],am) : am;
        if (t>=r->limit) break;
        if (t==am) ++am_index;
        while (cursor<count && times[cursor]==t) ++cursor;
        int64_t tick = (int64_t)(t*eg_hz/1000+1e-7);
        while (index+1<n && rows[index+1].tick<=tick) ++index;
        int a = rows[index].level + offset;
        if (e->am) {
            int phase = (int)(((base+tick)/64)%210);
            a += (phase<105 ? phase : 210-phase)/8;
        }
        if (!emit(r,t,amplitudes[a>127 ? 127 : a],rows[index].state)) return false;
    }
    return true;
}

bool render_note(const Note *note, double limit, const Config *cfg, const Song *song,
                 EgMemory *mem, Events *out, char *err) {
    out->count = 0;
    if (note->key<0 || note->key>127 || !(note->start>=0 && note->off>=note->start) ||
        note->off>1.e12 || !(limit>=note->start) || (isfinite(limit) && limit>1.e12))
        return fail(err,"Invalid note timing");
    double peak = peak_level(&song->stats,song->sorted,cfg,note->vel);
    double hz = 440.0*exp2((note->key-69)/12.0);
    Render r = {.cfg=cfg,.mem=mem,.out=out,.err=err,.origin=note->start,
        .gate=note->off-note->start,.limit=limit-note->start,.key=note->key,
        .step=(int)nearbyint(hz*1048576.0/((double)cfg->clockHz/FRAME_TICKS)),.last=-1,
        .peak=peak,.previous=mem->has_peak ? mem->peak : peak,
        .damping=!cfg->env.draw && mem->has_peak};
    if (cfg->ymRom && r.step >= (1<<19))
        return fail(err,"Inst16 requires pitches below half the per-voice rate");
    mem->has_peak = true;
    mem->peak = peak;
    return cfg->env.draw ? draw(&r) : adsr(&r);
}

cJSON *preview(const cJSON *obj, const Stats *stats, char *err) {
    const cJSON *env=field(obj,"env"), *curve=field(obj,"curve");
    const cJSON *key=field(obj,"key"), *gate=field(obj,"gate"), *pos=field(obj,"position");
    if (!env || (key && !integer(key,0,127)) || (gate && !integer(gate,1,10000)) ||
        (curve && pos && !integer(pos,0,2))) {
        fail(err,"Invalid preview parameters");
        return NULL;
    }
    Config cfg = {.volume=15};
    if (curve) {
        if (!parse_config(curve,env,true,&cfg,err)) return NULL;
    } else if (!parse_env(env,16,&cfg.env,err)) return NULL;
    bool retrigger = cJSON_IsTrue(field(obj,"retrigger"));
    EgMemory memory = {.level=retrigger ? 0 : 127,.draw_gain=retrigger ? 1 : 0};
    double peak = cfg.volume/15.0;
    if (curve && stats && stats->count>0)
        peak = peak_level(stats,NULL,&cfg,stats->effective[pos ? pos->valueint : 2]);
    Render r = {.cfg=&cfg,.mem=&memory,.err=err,.raw=!curve,.preview=cJSON_CreateArray(),
        .key=key ? key->valueint : 60,.gate=gate ? gate->valueint : 600,
        .peak=peak,.previous=retrigger ? cfg.volume/15.0 : peak};
    if (!r.preview) { fail(err,"Out of memory for preview"); return NULL; }
    r.limit = r.gate+fmax(6000,33*cfg.env.period);
    if (!(cfg.env.draw ? draw(&r) : adsr(&r))) {
        cJSON_Delete(r.preview);
        return NULL;
    }
    return r.preview;
}
