// Batched evaluator for the existing contact_fit.bout exercise, no map or game engine.
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <limits>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

using Word = std::uint32_t;
using Weights = std::array<std::int32_t,10>;
using Input = std::array<Word,9>;
using Trace = std::array<Word,5>;

// Tables are built by the original Python rules, indexed by the two current HP values.
struct Quote {
    int kill, loss, delta, valid, hit[12], counter[12];
};
static_assert(sizeof(Quote)==28*4);
static Quote quotes[100][100];

static Trace run(const Input &s, const Weights &first, const Weights &second) {
    int hp[2][2]={{int(s[0]),int(s[1])},{int(s[2]),int(s[3])}};
    Trace trace{};
    trace[4]=1; // positive result 2, neutral 1, negative 0
    for(int side=0;side<2;side++) {
        const auto &w=side ? second : first;
        int *our=hp[side], *their=hp[1-side];
        int used=-1;
        for(int step=0;step<2;step++) {
            auto present=[&](int i,int j) {
                return used!=i && int(s[4])!=1+(side ? 2*j+i : 2*i+j);
            };
            int a=-1,b=-1, best=std::numeric_limits<int>::min();
            for(int i=0;i<2;i++) for(int j=0;j<2;j++) {
                if(!present(i,j)) continue;
                const Quote &q=quotes[our[i]-1][their[j]-1];
                if(!q.valid) continue;
                bool ally=present(1-i,j), other=present(i,1-j);
                int score=w[0]*q.kill+w[1]*q.loss+w[2]*our[i]*10+w[3]*their[j]*10+w[4]*q.delta*100;
                if(ally) score+=w[5]*1000+w[6]*our[1-i]*10;
                if(other) score+=w[7]*1000+w[8]*their[1-j]*10+w[9]*quotes[our[i]-1][their[1-j]-1].kill;
                if(score>best) {best=score; a=i; b=j;}
            }
            if(a<0) break;
            used=a;
            const Quote &q=quotes[our[a]-1][their[b]-1];
            int index=2*side+step;
            Word roll=s[5+index], reply=1103515245u*roll+12345u;
            int x=our[a]-q.counter[((reply>>16)*12)>>16];
            int y=their[b]-q.hit[((roll>>16)*12)>>16];
            if(x<=0 && y<=0) {
                if(x>=y) x=1; else y=1;
            }
            our[a]=x>0 ? x : 0;
            their[b]=y>0 ? y : 0;
            trace[index]=Word((1+2*a+b)*65536+our[a]*256+their[b]);
            if(x<=0 || y<=0) {
                trace[4]=Word(1+(1-2*side)*(y<=0 ? 1 : -1));
                return trace;
            }
        }
    }
    return trace;
}

static int evaluate(const Weights &a) {
    Weights b{};
    Word n=0;
    if(std::fread(&b,sizeof b,1,stdin)!=1 || std::fread(&n,4,1,stdin)!=1 || n==0 || n>1000000) return 2;
    for(auto w:{a,b}) for(int x:w) if(x < -2048 || x>2048) return 3;
    using Clock=std::chrono::steady_clock;
    Clock::duration elapsed{};
    static Input batch[4096];
    static Trace traces[8192];
    while(n) {
        Word size=n>4096 ? 4096 : n;
        if(std::fread(batch,sizeof(Input),size,stdin)!=size) return 5;
        for(Word i=0;i<size;i++){
            for(int j=0;j<4;j++) if(batch[i][j]<1 || batch[i][j]>100) return 6;
            if(batch[i][4]>4) return 6;
        }
        auto start=Clock::now();
        for(Word i=0;i<size;i++){
            traces[2*i]=run(batch[i],a,b);
            traces[2*i+1]=run(batch[i],b,a);
        }
        elapsed+=Clock::now()-start;
        if(std::fwrite(traces,sizeof(Trace),2*size,stdout)!=2*size) return 7;
        n-=size;
    }
    std::fprintf(stderr,"%lld\n",static_cast<long long>(std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()));
    return std::fflush(stdout)==0 ? 0 : 8;
}

int main() {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if(std::fread(quotes,sizeof quotes,1,stdin)!=1) return 2;
    for(auto &row:quotes) for(auto &q:row) {
        if(q.kill<0 || q.kill>1000 || q.loss<0 || q.loss>1000 || q.delta < -10 || q.delta>10) return 4;
        for(int j=0;j<12;j++) if(q.hit[j]<1 || q.hit[j]>100 || q.counter[j]<1 || q.counter[j]>100) return 4;
    }
    Weights a{};
    while(true) {
        auto len=std::fread(&a,1,sizeof a,stdin);
        if(len==0 && std::feof(stdin)) return 0;
        if(len!=sizeof a) return 2;
        if(int rc=evaluate(a)) return rc;
    }
}
