#include <assert.h>
#include <stdio.h>
#include "sequence516.h"
struct stub {int supply,fail,light,busy,saved,count,drop,bad;};
static int cb(enum op516 op, void *ctx){
 struct stub *s=ctx;
 if(op==SUP_MV){s->count++;return s->count==s->drop?3050:s->supply;}
 if(s->fail==(int)op)return -1;
 switch(op){
 case LCD_DARK:s->light=0;break;
 case LCD_LOW:assert(s->busy);s->light=1;break;
 case PAUSE_LIVE:case QUIESCE:s->busy=0;break;
 case CAPTURE:case RESUME_LIVE:assert(!s->light&&!s->busy);s->busy=1;break;
 case ENCODE:case COMMIT:assert(!s->light&&!s->busy);if(op==COMMIT)s->saved++;break;
 default:break;
 }
 return 0;
}
int main(void){
 for(int take=0;take<=1;take++){
 struct stub t={.supply=3600,.fail=-1};
 assert(cycle516(cb,&t,take)==OK516&&t.saved==take&&t.light);
 for(int n=1;n<=t.count;n++){
 struct stub v={.supply=3600,.fail=-1,.drop=n};
 int rc=cycle516(cb,&v,take);
 assert(rc==(v.saved?SAVED_STOP516:LOW516)&&!v.light&&!v.busy);
 if(take&&n<=9)assert(!v.saved);
 }
 printf("take=%d normal + %d brownout samples PASS\n",take,t.count);
 }
 for(int f=LCD_DARK;f<=RELEASE_FRAME;f++){
 struct stub s={.supply=3600,.fail=f};if(f==SUP_MV)s.supply=-1;
 int r=cycle516(cb,&s,1);assert(r==IO516||r==SAVED_STOP516);
 }
 puts("11 adapter faults incl invalid ADC PASS");
}
