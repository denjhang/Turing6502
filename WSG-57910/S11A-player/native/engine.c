#include "engine.h"

// A voice owns its current EG history and the next deadline, never PCM.
typedef struct {
    int next,index,checked,k;
    EgMemory before,after;
    Events events;
    Event target;
    bool rising;
    double due;
} Voice;

static double at(const Lane *l,int n){return n<l->count?l->note[n].start:INFINITY;}
static bool render(Track *t,int ch,Voice *v){
    Lane *l=&t->song.lanes[ch];
    v->after=v->before;
    v->index=0;
    return render_note(&l->note[v->next-1],at(l,v->next),&t->cfg,
                       &t->song,&v->after,&v->events,t->error);
}
static bool refresh(Track *t,Voice *voices,Events *tmp,double pos,bool seek){
    // Seek once before arming the clock. A live edit only replaces the six
    // current envelopes. Completed notes do not restart.
    double finish=0,sw=pos;
    for(int ch=0;ch<VOICES;ch++){
        Voice *v=voices+ch;
        Lane *l=t->song.lanes+ch;
        v->checked=-1;
        if(!l->count)continue;
        Note *last=l->note+l->count-1;
        EgMemory empty={.level=127};
        if(!render_note(last,INFINITY,&t->cfg,&t->song,&empty,tmp,t->error))return false;
        finish=fmax(finish,last->off);
        if(tmp->count)finish=fmax(finish,tmp->data[tmp->count-1].ms);
    }
    t->finish=finish;
    if(seek&&pos>=finish)pos=t->start=t->position=sw=0;
    for(int ch=0;ch<VOICES;ch++){
        Voice *v=voices+ch;
        Lane *l=t->song.lanes+ch;
        if(seek){
            v->due=INFINITY;
            v->after.level=127;
            while(at(l,v->next)<=pos){
                if(t->cancel)return false;
                v->before=v->after;
                v->next++;
                if(!render(t,ch,v))return false;
            }
        }else{
            if(!v->next || (v->index>=v->events.count&&!t->voices[ch].tone&&!isfinite(v->due)))continue;
            if(!render(t,ch,v))return false;
        }
        if(!v->next||!v->events.count)continue;
        Event *ev=v->events.data;
        while(v->index+1<v->events.count&&ev[v->index+1].ms<=pos)v->index++;
        Event *e=ev+v->index;
        if(e->ms<=pos){
            e->ms=pos;
            if(seek&&v->index==v->events.count-1&&!e->tone)v->index++;
            if(!seek&&e->tone&&t->voices[ch].tone&&((e->tone^t->voices[ch].tone)&240)){
                double when=fmin(sw,fmax(pos,l->note[v->next-1].off));
                while(v->index+1<v->events.count&&ev[v->index+1].ms<=when)v->index++;
                ev[v->index].ms=when;
                sw+=6.5;
            }
        }
    }
    return true;
}
static int pitch(Event e){return e.tone&128?1048576-e.step:e.step;}
static bool send_group(Track *t,int ch,const Cmd *cmd,int count){
    if(t->send_group)return t->send_group(t->bus,ch,cmd,count);
    for(int i=0;i<count;i++)if(!transmit(t->bus,ch,cmd[i].op,cmd[i].v))return false;
    return true;
}
static bool set_pitch(Track *t,int ch,Voice *v,int k,bool prepare){
    if(v->k==k)return true;
    Cmd cmd[5];
    int n=pitch_plan(v->k,k,cmd);
    if(n<0||t->voices[ch].tone){
        snprintf(t->error,256,"Unsafe pitch change on voice %d",ch);
        return false;
    }
    if(prepare){
        if(n<2)return true;
        t->bus->timing.prepared++;
    }
    if(!send_group(t,ch,cmd,n))return false;
    v->k=k;
    return true;
}
static bool prepare_rest(Track *t,Voice *voices,Events *tmp,double now){
    if(!t->cfg.ymRom)return true;
    int first=-1;
    double best=INFINITY;
    for(int ch=0;ch<VOICES;ch++){
        Voice *v=voices+ch;
        double start=at(&t->song.lanes[ch],v->next);
        if(start<best&&start<=now+50 && v->next!=v->checked &&
           v->index>=v->events.count&&!isfinite(v->due)&&!t->voices[ch].tone){
            best=start;
            first=ch;
        }
    }
    if(first<0)return true;
    Lane *l=t->song.lanes+first;
    Voice *v=voices+first;
    v->checked=v->next;
    Note *note=l->note+v->next;
    EgMemory copy=v->after;
    if(!render_note(note,at(l,v->next+1),&t->cfg,&t->song,&copy,tmp,t->error))return false;
    for(int j=0;j<tmp->count;j++){
        Event e=tmp->data[j];
        if(e.tone)return e.key!=note->key||set_pitch(t,first,v,pitch(e),true);
    }
    return true;
}
// Check only the most recent note per lane. A stolen note can still have a
// future Note Off in the file, but is no longer assigned to this channel.
static bool key_down(const Song *song,double ms){
    for(int i=0;i<VOICES;i++){
        const Lane *l=&song->lanes[i];
        int a=0,b=l->count;
        while(a<b){
            int mid=a+(b-a)/2;
            if(l->note[mid].start<=ms)a=mid+1;
            else b=mid;
        }
        if(a&&l->note[a-1].off>ms)return true;
    }
    return false;
}
// Observe completed volume writes, never the DAC. Ignore the lead-in and
// trailing silence. Only a subsequent gate can close an all-zero interval.
static void observe_gate(Track *t,int ch,int level,double due){
    Bus *b=t->bus;
    Metrics *m=&b->timing;
    bool alone=true;
    for(int i=0;i<VOICES;i++)if(i!=ch&&(t->voices[i].tone&15))alone=false;
    if(!level){
        if(alone)m->gapStart=b->last.end;
        return;
    }
    if(alone&&m->attacks){
        double ms=b->last.end-m->gapStart;
        if(ms>=50){
            m->gaps++;
            if(key_down(&t->song,m->gapStart+ms*.5))m->heldGaps++;
        }else if(ms>=5)m->shortGaps++;
        if(ms>m->gapMax){
            m->gapMax=ms;
            m->gapAt=m->gapStart;
        }
    }
    m->attacks++;
    // Includes queuing, pitch writes, ramps and the final ACK-low read.
    double delay=b->last.end-due;
    if(delay>m->gateMax){m->gateMax=delay;m->gateAt=due;}
    if(delay>=5)m->gateLate++;
    if(m->count&&m->count<=b->capacity)b->log[m->count-1].due=due;
}
static bool advance_voice(Track *t,int ch,Voice *v,double now){
    Event e=v->target,old=t->voices[ch];
    int level=old.tone&15;
    int k=!e.tone&&t->cfg.ymRom?v->k:pitch(e);
    v->due=INFINITY;
    if(level&&(!e.tone||((old.tone^e.tone)&240)||v->k!=k)){
        e=old;
        e.attack=false;
        e.tone=level>3?old.tone-3:0;
        v->rising=v->target.tone!=0;
        if(e.tone||v->rising)v->due=now+.65;
    }else{
        if(k!=v->k){
            if(!set_pitch(t,ch,v,k,false))return false;
            if(e.tone){
                // Reconsider the target after the final ACK, even on a one-word hit.
                v->due=now;
                return true;
            }
        }
        if(v->rising&&(e.tone&15)>level+3){
            e.tone=(e.tone&240)|(level+3);
            v->due=now+.65;
        }else v->rising=false;
    }
    if((old.tone&127)!=(e.tone&127)&&!send_group(t,ch,&(Cmd){5,e.tone&127},1))return false;
    if((level==0)!=((e.tone&15)==0))observe_gate(t,ch,e.tone&15,v->target.ms);
    t->voices[ch]=e;
    return true;
}
static double next_event(Voice *v,Lane *l){
    return fmin(at(l,v->next),v->index<v->events.count?v->events.data[v->index].ms:INFINITY);
}
static bool collect(Track *t,Voice *v,int ch,double now){
    Lane *l=t->song.lanes+ch;
    while(next_event(v,l)<=now){
        if(t->cancel)return false;
        if(at(l,v->next)<=next_event(v,l)){
            v->before=v->after;
            v->next++;
            if(!render(t,ch,v))return false;
        }else{
            if(isfinite(v->due))t->bus->timing.merged++;
            v->target=v->events.data[v->index++];
            v->due=fmin(v->due,v->target.ms);
        }
    }
    return true;
}
bool run_score(Track *t){
    Voice v[VOICES]={0};
    Events tmp={0};
    bool ok=false;
    Bus *bus=t->bus;
    Metrics *m=&bus->timing;
    double now=t->position=t->start;
    if(!refresh(t,v,&tmp,now,true))goto done;
    const double origin=t->start-1000./60.;
    now=origin;
    t->clock.base=qpc();
    bus->freq=t->clock.freq;
    bus->origin=t->clock.base-llround(origin*t->clock.freq/1000.);
    publish_track(t,true);
    while(!t->cancel){
        if(!bus->offline)
            now=origin+(qpc()-t->clock.base)*1000./t->clock.freq;
        t->position=fmax(now,t->start);
        bus->songTime=now;
        if(now>=t->start&&t->edited&&take_patch(t)){
            if(!refresh(t,v,&tmp,now,false))goto done;
            publish_track(t,true);
            continue;
        }
        double due=INFINITY;
        for(int i=0;i<VOICES;i++)
            due=fmin(due,fmin(next_event(&v[i],&t->song.lanes[i]),v[i].due));
        double target=isfinite(due)?due:t->finish;
        if(now<target){
            publish_track(t,false);
            unsigned n=m->count;
            if(target-now>2.5&&!prepare_rest(t,v,&tmp,now))goto done;
            if(m->count!=n)continue;
            if(bus->offline)now=target;
            else clock_wait(&t->clock,fmin(now+10.,target)-origin,t->wake,m);
            continue;
        }
        if(!isfinite(due))break;
        m->late=fmax(m->late,now-due);
        int ch=-1;
        for(int i=0;i<VOICES;i++){
            if(!collect(t,v+i,i,now))goto done;
            if(v[i].due<=now&&(ch<0||v[i].due<v[ch].due))ch=i;
        }
        if(ch>=0&&!advance_voice(t,ch,v+ch,now))goto done;
        publish_track(t,false);
    }
    ok=true;
done:
    free(tmp.data);
    for(int i=0;i<VOICES;i++)free(v[i].events.data);
    return ok;
}
