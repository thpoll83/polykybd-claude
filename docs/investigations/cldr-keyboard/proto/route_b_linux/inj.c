#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <wayland-client.h>
#include "fi.h"
static struct org_kde_kwin_fake_input *f;
static void g(void*d,struct wl_registry*r,uint32_t n,const char*i,uint32_t v){ if(!strcmp(i,"org_kde_kwin_fake_input")) f=wl_registry_bind(r,n,&org_kde_kwin_fake_input_interface,v<4?v:4);}
static void x(void*d,struct wl_registry*r,uint32_t n){}
static const struct wl_registry_listener l={g,x};
/* args: tokens like 16  42+16  (evdev codes, modifiers first) */
int main(int c,char**a){ struct wl_display*d=wl_display_connect(0); if(!d) return 1; struct wl_registry*r=wl_display_get_registry(d); wl_registry_add_listener(r,&l,0); wl_display_roundtrip(d); if(!f){puts("no fake_input");return 2;}
 org_kde_kwin_fake_input_authenticate(f,"t","t"); wl_display_roundtrip(d);
 for(int i=1;i<c;i++){int k[4],n=0; for(char*p=strtok(a[i],"+");p&&n<4;p=strtok(0,"+"))k[n++]=atoi(p);
  for(int j=0;j<n;j++){org_kde_kwin_fake_input_keyboard_key(f,k[j],1);wl_display_roundtrip(d);usleep(8000);} for(int j=n-1;j>=0;j--){org_kde_kwin_fake_input_keyboard_key(f,k[j],0);wl_display_roundtrip(d);usleep(8000);} }
 return 0;}
