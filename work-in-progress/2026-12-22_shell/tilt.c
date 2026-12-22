// 差し違えの調べ: カード A を母板のスロット B に、任意の向き・位置で当てたとき、
// ピンが接点の入口(SOCK_H)に届くのに必要な傾きの最小値を対ごとに出す。
// 筒の縁が載る所(輪・突起・ソケット上面, 高さはどれも約 8.5)の凸包の外に接点があると、その距離だけてこで下がれる。
// LEAD は輪の上面 8.50 を基準にした 2.11（ソケットの上面なら 2.12）。距離はピンの実際の位置から凸包まで（向き 48 で粗く、最良の近くを 0.06° 刻みで詰める）。
// atan(LEAD/距離) が必要な傾き。載る所が無ければ 0 度(=水平のまま届く=不合格)。
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <omp.h>
#define MAXR 16
typedef struct{char name[16];float n0,n1;int n;int nr;float rx[MAXR];int rs[MAXR];float L;}T;
static T t[32];int nt;
static float LEAD,SIx,SIf,SIb,SOx,SOf,SOb,RIx,RIf,RIb,ROf,ROb,RW,SW,H1X,H2X;
#define EL 13.4f
#define OFF 0.5f
static inline int hit(const T*b,float x,float y){
  float L=b->L;
  if(x>=-1.27f&&x<=L+1.27f&&y<=1.27f&&y>=-3.81f)return 1;
#ifdef POCKET   // screwed.py の輪は、ナットの入る丸いくぼみ（半径 PIT_R）が上に開いている。支えにならないものとして数える。-DPOCKET=3.8f
  if(hypotf(x-H1X,y+1.27f)<POCKET||hypotf(x-L-H2X,y+1.27f)<POCKET)return 0;
#endif
  if(x>=-EL&&x<=L+10.85f&&y<=ROf&&y>=ROb){
    if(!(x>-RIx&&x<L+RIx&&y<RIf&&y>RIb)&&!(y<=RIb&&x>b->n0&&x<b->n1))return 1;
    for(int i=0;i<b->nr;i++)if(fabsf(x-b->rx[i])<=RW/2){
      if(b->rs[i]>0){if(y>=SIf+0.2f)return 1;}else if(y<=SIb-0.2f)return 1;}
  }
  return 0;}
static int rim(const T*a,float*px,float*py,float st){int n=0;float L=a->L;
  for(int w=0;w<3;w++){float f=w*0.5f;float ex=SIx+(SOx-SIx)*f,yf=SIf+(SOf-SIf)*f,yb=SIb+(SOb-SIb)*f;
    float x0=-ex,x1=L+ex;int m=(int)((x1-x0)/st)+1;
    for(int i=0;i<=m;i++){float x=x0+(x1-x0)*i/m;
      for(int s=0;s<2;s++){int cut=0;for(int k=0;k<a->nr;k++)if((a->rs[k]>0)==(s==0)&&fabsf(x-a->rx[k])<SW/2)cut=1;
        if(!cut){px[n]=x;py[n]=s==0?yf:yb;n++;}}}
    m=(int)((yf-yb)/st)+1;for(int i=1;i<m;i++){float y=yb+(yf-yb)*i/m;px[n]=x0;py[n++]=y;px[n]=x1;py[n++]=y;}}
  return n;}
int main(int c,char**v){int fine=c>1?atoi(v[1]):1;unsigned mask=c>2?strtoul(v[2],0,0):~0u;
  if(scanf("%f %f %f %f %f %f %f %f %f %f %f %f %f %f %f %f",&LEAD,&SIx,&SIf,&SIb,&SOx,&SOf,&SOb,&RIx,&RIf,&RIb,&ROf,&ROb,&RW,&SW,&H1X,&H2X)!=16)return 1;
  scanf("%d",&nt);for(int i=0;i<nt;i++){scanf("%15s %d %d %f %f",t[i].name,&t[i].n,&t[i].nr,&t[i].n0,&t[i].n1);t[i].L=2.54f*(t[i].n/2-1);for(int k=0;k<t[i].nr;k++)scanf("%f %d",&t[i].rx[k],&t[i].rs[k]);}
  float ux[48],uy[48];for(int i=0;i<48;i++){ux[i]=cosf(i*M_PI/24);uy[i]=sinf(i*M_PI/24);}
  float ph[400];int nph=0,nearp[400];
  if(fine!=2)for(int b=0;b<360;b+=180)for(int d=-3*(fine>0);d<=3*(fine>0);d++){ph[nph]=b+d;nearp[nph++]=1;}
  if(fine==2)for(int d=4;d<=176;d+=2)for(int b=0;b<360;b+=180){ph[nph]=b+d;nearp[nph++]=0;}
  #pragma omp parallel for collapse(2) schedule(dynamic)
  for(int A=0;A<nt;A++)for(int B=0;B<nt;B++){if(!((mask>>A|mask>>B)&1))continue;
    float px[4000],py[4000],ox[4000],oy[4000];int n=rim(&t[A],px,py,fine?0.6f:1.0f);
    float best=90,bd=0;float bi[6]={0};
    for(int p=0;p<nph;p++){float a=ph[p]*M_PI/180,cs=cosf(a),sn=sinf(a);int nn=nearp[p];
      for(int i=0;i<t[A].n;i++){float ax=2.54f*(i/2),ay=(i&1)?-2.54f:0;float X=cs*ax-sn*ay,Y=sn*ax+cs*ay;
       for(int j=0;j<t[B].n;j++){float bx=2.54f*(j/2),by=(j&1)?-2.54f:0;
        float dd=fmodf(ph[p]+360,360);if(A==B&&i==j&&(dd<6||dd>354))continue;
        for(int q=0;q<(nn?9:1);q++){float dx=bx-X+(nn?(q%3-1)*OFF:0),dy=by-Y+(nn?(q/3-1)*OFF:0);
          int m=0;for(int k=0;k<n;k++){float x=cs*px[k]-sn*py[k]+dx,y=sn*px[k]+cs*py[k]+dy;if(hit(&t[B],x,y)){ox[m]=x-X-dx;oy[m++]=y-Y-dy;}}
          float dist=-1e9;int bu=0;if(!m)dist=1e9;else{for(int u=0;u<48;u++){float mn=1e9;for(int k=0;k<m;k++){float s=ux[u]*ox[k]+uy[u]*oy[k];mn=s<mn?s:mn;}if(mn>dist){dist=mn;bu=u;}}
            if(dist>bd*0.99f&&dist>0){for(int v=-64;v<=64;v++){float an=(bu*7.5f+v*0.06f)*M_PI/180,cx=cosf(an),cy=sinf(an),mn=1e9;for(int k=0;k<m;k++){float s=cx*ox[k]+cy*oy[k];mn=s<mn?s:mn;}if(mn>dist)dist=mn;}}
            if(dist>bd)bd=dist;}
          float th=dist<=0?90:(dist>1e8?0:atanf(LEAD/dist)*180/M_PI);
          if(th<best){best=th;bi[0]=ph[p];bi[1]=i+1;bi[2]=j+1;bi[3]=dx;bi[4]=dy;bi[5]=m;}
        }}}}
    #pragma omp critical
    printf("%s %s %.2f %g %g %g %.2f %.2f %g\n",t[A].name,t[B].name,best,bi[0],bi[1],bi[2],bi[3],bi[4],bi[5]);
  }}
