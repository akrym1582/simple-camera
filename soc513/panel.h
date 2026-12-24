#pragma once
#include <stddef.h>
int panel_permitted(void);
int panel_start(void);
int panel_send(const unsigned char *,size_t);
int panel_sample(unsigned long long *,int *,int *);
int panel_stop(void);
int panel_now(unsigned long long *ms);
