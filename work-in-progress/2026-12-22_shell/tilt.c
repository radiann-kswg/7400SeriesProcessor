// 差し違えの調べ: カード A を母板のスロット B に、任意の向き・位置で当てたとき、
// ピンが接点の入口(SOCK_H)に届くのに必要な傾きの最小値を対ごとに出す。
// 筒の縁が載る所(輪・突起・ソケット上面, 高さはどれも約 8.5)の凸包の外に接点があると、その距離だけてこで下がれる。
// LEAD は輪の上面 8.50 を基準にした 2.11（ソケットの上面なら 2.12）。距離はピンの実際の位置から凸包まで（凸包を作って正確に測る。2026-12-27 より前は 48 方向と近くの詰めで測り、支えが長いときに短く出ていた）。計算は倍精度。
// atan(LEAD/距離) が必要な傾き。載る所が無ければ 0 度(=水平のまま届く=不合格)。
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <omp.h>
#define MAXR 16
typedef struct{char name[16];double n0,n1;int n;int nr;double rx[MAXR];int rs[MAXR];double L;}T;
static T t[32];int nt;
static double LEAD,SIx,SIf,SIb,SOx,SOf,SOb,RIx,RIf,RIb,ROf,ROb,RW,SW,H1X,H2X;
#define EL 13.4
#define OFF 0.5
#define E 0.001   // 境目ちょうどの点は、支えに数えない（丸め方で答えが変わらないように、支えを 0.001 mm だけ小さく見る）
static inline int hit(const T*b,double x,double y){
  double L=b->L;
  if(x>=-1.27+E&&x<=L+1.27-E&&y<=1.27-E&&y>=-3.81+E)return 1;
#ifdef POCKET   // screwed.py の輪は、ナットの入る丸いくぼみ（半径 PIT_R）が上に開いている。支えにならないものとして数える。-DPOCKET=3.8f
  if(hypot(x-H1X,y+1.27)<POCKET+E||hypot(x-L-H2X,y+1.27)<POCKET+E)return 0;
#endif
  if(x>=-EL+E&&x<=L+10.85-E&&y<=ROf-E&&y>=ROb+E){
    if(!(x>-RIx-E&&x<L+RIx+E&&y<RIf+E&&y>RIb-E)&&!(y<=RIb+E&&x>b->n0-E&&x<b->n1+E))return 1;
    for(int i=0;i<b->nr;i++)if(fabs(x-b->rx[i])<=RW/2-E){
      if(b->rs[i]>0){if(y>=SIf+0.2+E)return 1;}else if(y<=SIb-0.2-E)return 1;}
  }
  return 0;}
static int rim(const T*a,double*px,double*py,double st){int n=0;double L=a->L;
  for(int w=0;w<3;w++){double f=w*0.5;double ex=SIx+(SOx-SIx)*f,yf=SIf+(SOf-SIf)*f,yb=SIb+(SOb-SIb)*f;
    double x0=-ex,x1=L+ex;int m=(int)((x1-x0)/st)+1;
    for(int i=0;i<=m;i++){double x=x0+(x1-x0)*i/m;
      for(int s=0;s<2;s++){int cut=0;for(int k=0;k<a->nr;k++)if((a->rs[k]>0)==(s==0)&&fabs(x-a->rx[k])<SW/2+E)cut=1;
        if(!cut){px[n]=x;py[n]=s==0?yf:yb;n++;}}}
    m=(int)((yf-yb)/st)+1;for(int i=1;i<m;i++){double y=yb+(yf-yb)*i/m;px[n]=x0;py[n++]=y;px[n]=x1;py[n++]=y;}}
  return n;}
typedef struct{double x,y;}V;
static int cmp(const void*a,const void*b){const V*p=a,*q=b;return p->x<q->x?-1:p->x>q->x?1:p->y<q->y?-1:p->y>q->y;}
// 原点（ピン）から、支えになる点の凸包までの距離。中にあれば負
static double hull(const double*x,const double*y,int m){
  static __thread V v[4000],h[8002];int k=0;for(int i=0;i<m;i++)v[i]=(V){x[i],y[i]};
  qsort(v,m,sizeof(V),cmp);
#define TURN(a,b,c) (((b).x-(a).x)*((c).y-(a).y)-((b).y-(a).y)*((c).x-(a).x))
  for(int i=0;i<m;i++){while(k>1&&TURN(h[k-2],h[k-1],v[i])<=0)k--;h[k++]=v[i];}
  for(int i=m-2,lo=k+1;i>=0;i--){while(k>=lo&&TURN(h[k-2],h[k-1],v[i])<=0)k--;h[k++]=v[i];}
  int in=k>3;double best=1e18;V o={0,0};if(k==1)return hypot(h[0].x,h[0].y);
  for(int i=0;i+1<k;i++){double dx=h[i+1].x-h[i].x,dy=h[i+1].y-h[i].y,l=dx*dx+dy*dy,s=l>0?-(h[i].x*dx+h[i].y*dy)/l:0;s=s<0?0:s>1?1:s;
    double d=hypot(h[i].x+s*dx,h[i].y+s*dy);if(d<best)best=d;if(TURN(h[i],h[i+1],o)<=0)in=0;}
  return in?-1:best;}
int main(int c,char**v){int fine=c>1?atoi(v[1]):1;unsigned mask=c>2?strtoul(v[2],0,0):~0u;
  if(scanf("%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf",&LEAD,&SIx,&SIf,&SIb,&SOx,&SOf,&SOb,&RIx,&RIf,&RIb,&ROf,&ROb,&RW,&SW,&H1X,&H2X)!=16)return 1;
  scanf("%d",&nt);for(int i=0;i<nt;i++){scanf("%15s %d %d %lf %lf",t[i].name,&t[i].n,&t[i].nr,&t[i].n0,&t[i].n1);t[i].L=2.54*(t[i].n/2-1);for(int k=0;k<t[i].nr;k++)scanf("%lf %d",&t[i].rx[k],&t[i].rs[k]);}
  double ph[400];int nph=0,nearp[400];
  if(fine!=2)for(int b=0;b<360;b+=180)for(int d=-3*(fine>0);d<=3*(fine>0);d++){ph[nph]=b+d;nearp[nph++]=1;}
  if(fine==2)for(int d=4;d<=176;d+=2)for(int b=0;b<360;b+=180){ph[nph]=b+d;nearp[nph++]=0;}
  #pragma omp parallel for collapse(2) schedule(dynamic)
  for(int A=0;A<nt;A++)for(int B=0;B<nt;B++){if(!((mask>>A|mask>>B)&1))continue;
    double px[4000],py[4000],ox[4000],oy[4000];int n=rim(&t[A],px,py,fine?0.6:1.0);
    double best=90,bd=0;double bi[6]={0};
    for(int p=0;p<nph;p++){double a=ph[p]*M_PI/180,cs=cos(a),sn=sin(a);int nn=nearp[p];
      for(int i=0;i<t[A].n;i++){double ax=2.54*(i/2),ay=(i&1)?-2.54:0;double X=cs*ax-sn*ay,Y=sn*ax+cs*ay;
       for(int j=0;j<t[B].n;j++){double bx=2.54*(j/2),by=(j&1)?-2.54:0;
        double dd=fmod(ph[p]+360,360);if(A==B&&i==j&&(dd<6||dd>354))continue;
        for(int q=0;q<(nn?9:1);q++){double dx=bx-X+(nn?(q%3-1)*OFF:0),dy=by-Y+(nn?(q/3-1)*OFF:0);
          int m=0;for(int k=0;k<n;k++){double x=cs*px[k]-sn*py[k]+dx,y=sn*px[k]+cs*py[k]+dy;if(hit(&t[B],x,y)){ox[m]=x-X-dx;oy[m++]=y-Y-dy;}}
          double dist=m?hull(ox,oy,m):1e9;if(m&&dist>bd)bd=dist;
          double th=dist<=0?90:(dist>1e8?0:atan(LEAD/dist)*180/M_PI);
          if(th<best){best=th;bi[0]=ph[p];bi[1]=i+1;bi[2]=j+1;bi[3]=dx;bi[4]=dy;bi[5]=m;}
        }}}}
    #pragma omp critical
    printf("%s %s %.2f %g %g %g %.2f %.2f %g\n",t[A].name,t[B].name,best,bi[0],bi[1],bi[2],bi[3],bi[4],bi[5]);
  }}
