#include "bus.h"

// S11D R2 U6 contains a fixed 4 MHz codebook even if the crystal changes.
static int words[120], digits[5][16];
void codes_init(void){
    words[0]=65535;
    for(int i=1;i<16;i++)words[i]=i<<16;
    for(int i=16;i<120;i++)
        words[i]=(int)nearbyint(440*exp2((i-69)/12.)*1048576/(4000000./168));
    for(int d=0;d<5;d++)
        for(int i=119;i>=0;i--)digits[d][(words[i]>>(4*d))&15]=i;
}
int apply_code(int old,int op,int code){
    if(op==6)return words[code];
    int m=15<<(op*4);
    return (old&~m)|(words[code]&m);
}
typedef struct {int worst,n,sum;Cmd cmd[5];} Plan;
static void choose(Plan *best,const Plan *p){
    if(p->worst<best->worst || (p->worst==best->worst &&
       (p->n<best->n || (p->n==best->n && p->sum<best->sum)))) *best=*p;
}
static void visit(int old,int target,Plan p,Plan *best,bool descending){
    if(old==target){choose(best,&p);return;}
    if(p.n>=5||p.worst>best->worst)return;
    for(int i=0;i<5;i++){
        int d=descending?4-i:i;
        if(!(((old^target)>>(4*d))&15))continue;
        int code=digits[d][(target>>(4*d))&15];
        int next=apply_code(old,d,code),e=abs(next-target);
        Plan child=p;
        child.cmd[child.n++]=(Cmd){d,code};
        if(e>child.worst)child.worst=e;
        child.sum+=e;
        visit(next,target,child,best,descending);
        if(descending)break;
    }
}
int pitch_plan(int old,int target,Cmd result[5]){
    if(old < -1||old>=1048576||target<0||target>=1048576)return -1;
    if(old==target)return 0;
    for(int i=0;i<120;i++)if(words[i]==target){result[0]=(Cmd){6,i};return 1;}
    Plan best={.worst=INT_MAX};
    if(old<0){
        best=(Plan){.n=5};
        int word=0;
        for(int i=0;i<5;i++){
            int d=4-i, code=digits[d][(target>>(4*d))&15];
            best.cmd[i]=(Cmd){d,code};
            word=apply_code(word,d,code);
            int e=abs(word-target);
            if(e>best.worst)best.worst=e;
            best.sum+=e;
        }
    }else visit(old,target,(Plan){0},&best,false);
    int n=best.n;
    for(int i=0;n>1&&i<120;i++){
        int e=abs(words[i]-target);
        if(e>best.worst||words[i]==old)continue;
        int count=1;
        for(int j=0;j<5;j++)count+=!!(((words[i]^target)>>(4*j))&15);
        if(count<=n)visit(words[i],target,(Plan){e,1,e,{{6,i}}},&best,true);
    }
    memcpy(result,best.cmd,sizeof(best.cmd));
    return best.n;
}
