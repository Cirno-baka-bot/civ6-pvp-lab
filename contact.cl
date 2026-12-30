// Fixed input tables from fast_contact.tables. Each lane plays one seating.
inline int present(int i,int j,int side,int used,int absent) {
    return i!=used && absent!=1+(side ? 2*j+i : 2*i+j);
}
__kernel void contact(__global const int *quotes, __global const uint *states,
                      __global const int *policy, __global uint *out) {
    uint lane=get_global_id(0);
    __global const uint *s=states+9*(lane/2);
    __global uint *trace=out+5*lane;
    int hp[4]={(int)s[0],(int)s[1],(int)s[2],(int)s[3]};
    trace[0]=trace[1]=trace[2]=trace[3]=0;
    trace[4]=1;
    for(int side=0;side<2;side++) {
        __global const int *w=policy+10*((lane&1)^side);
        int us=2*side,them=2-us,used=-1;
        for(int step=0;step<2;step++) {
            int best=-2147483647,a=-1,b=-1;
            for(int i=0;i<2;i++) for(int j=0;j<2;j++) {
                if(!present(i,j,side,used,s[4])) continue;
                int h=hp[us+i],e=hp[them+j];
                __global const int *q=quotes+28*(100*(h-1)+e-1);
                if(!q[3]) continue;
                int value=w[0]*q[0]+w[1]*q[1]+w[2]*h*10+w[3]*e*10+w[4]*q[2]*100;
                if(present(1-i,j,side,used,s[4])) value+=w[5]*1000+w[6]*hp[us+1-i]*10;
                if(present(i,1-j,side,used,s[4])) {
                    int alt=hp[them+1-j];
                    value+=w[7]*1000+w[8]*alt*10+w[9]*quotes[28*(100*(h-1)+alt-1)];
                }
                if(value>best) { best=value; a=i; b=j; }
            }
            if(a<0) break;
            used=a;
            int k=2*side+step;
            int x=hp[us+a],y=hp[them+b];
            __global const int *q=quotes+28*(100*(x-1)+y-1);
            uint roll=s[5+k],reply=1103515245u*roll+12345u;
            x-=q[16+(((reply>>16)*12)>>16)];
            y-=q[4+(((roll>>16)*12)>>16)];
            if(x<=0 && y<=0) { if(x>=y) x=1; else y=1; }
            hp[us+a]=max(x,0);
            hp[them+b]=max(y,0);
            trace[k]=(1+2*a+b)*65536+hp[us+a]*256+hp[them+b];
            if(x<=0 || y<=0) {
                trace[4]=1+(1-2*side)*(y<=0 ? 1 : -1);
                return;
            }
        }
    }
}
