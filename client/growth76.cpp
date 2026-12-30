// Batch evaluation of the ten-step city food predictor. No game access.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

using Int = std::int32_t;
using Trace = std::array<Int,20>;
using Tiles = std::vector<std::array<Int,2>>;
struct City {
    Int pop, stock, when, settler, bonus, net;
    std::array<Int,21> before, after;
};
struct Input {
    City c;
    Tiles vacant, worked;
};
static_assert(sizeof(City)==48*sizeof(Int) && sizeof(Trace)==20*sizeof(Int));
constexpr Int Q=256;
static std::array<Int,76> required;

static bool read_tiles(Tiles &out) {
    Int n;
    if (std::fread(&n,sizeof(n),1,stdin)!=1 || n<0 || n>1600) return false;
    out.resize(n);
    if (std::fread(out.data(),sizeof(out[0]),n,stdin)!=out.size()) return false;
    for (const auto &p:out) for (Int v:p) if (v<0 || v>100) return false;
    return true;
}

static bool read_city(Input &row) {
    auto &c=row.c;
    if (std::fread(&c,sizeof(c),1,stdin)!=1 || c.pop<1 || c.pop>64 ||
        c.stock<0 || c.stock>10000000 || c.when<1 || c.when>11 ||
        c.settler<0 || c.settler>1 || c.bonus<0 || c.bonus>4*Q ||
        c.net < -100000 || c.net>100000) return false;
    for (Int v:c.before) if (v<0 || v>1024) return false;
    for (Int v:c.after) if (v<0 || v>1024) return false;
    return read_tiles(row.vacant) && read_tiles(row.worked);
}

static void trace(const City &c,const std::array<Int,21> &food,Trace &out) {
    Int pop=c.pop,stock=c.stock;
    for (Int t=1;t<=10;t++) {
        const Int net=food[10+pop-c.pop]+(t>=c.when ? c.bonus : 0);
        if (t==c.when && c.settler && pop>1) --pop;
        const Int mod=(t>=c.when ? c.after : c.before)[10+pop-c.pop];
        const Int change=net>0 ? (net*mod)/Q : net;
        stock+=change;
        if (stock>=required[pop]) {
            stock-=required[pop++];
            if (stock>required[pop]) stock=required[pop]-Q;
        } else if (stock<0) {
            stock=pop==1 ? 0 : std::max(0,required[--pop]+change);
        }
        out[2*t-2]=pop;
        out[2*t-1]=stock;
    }
}

static void evaluate(const Input &row,Trace *output) {
    Tiles up=row.vacant,down=row.worked;
    for (Int priority=0;priority<=8;priority++) {
        auto less=[priority](const auto &a,const auto &b) {
            Int cmp=4*(a[0]-b[0])+priority*(a[1]-b[1]);
            return cmp ? cmp<0 : a[0]<b[0];
        };
        std::sort(up.rbegin(),up.rend(),less);
        std::sort(down.begin(),down.end(),less);
        std::array<Int,21> food{};
        food[10]=row.c.net;
        for (Int empty=0;empty<=2;empty++) {
            for (size_t j=0;j<10;j++) {
                Int chosen=j<up.size() ? up[j][0] : empty;
                food[11+j]=food[10+j]+(chosen-2)*Q;
            }
            for (Int loss=0;loss<=2;loss++) {
                for (size_t j=0;j<10;j++) {
                    Int gone=loss==2 ? 2 : (loss==1 && j<down.size() ? down[j][0] : 0);
                    food[9-j]=food[10-j]+(2-gone)*Q;
                }
                trace(row.c,food,*output++);
            }
        }
    }
}

using Label = std::array<Int,2>;
using Metrics = std::array<std::int64_t,3>;
using Scores = std::array<Metrics,81>;

static void grade(const Trace *paths,const Label &truth,Scores &scores) {
    for (int k=0;k<81;k++) {
        Int pop=paths[k][18]-truth[0],stock=paths[k][19]-truth[1];
        scores[k][0]+=pop<0 ? -pop : pop;
        scores[k][1]+=pop==0 && stock==0;
        scores[k][2]+=stock<0 ? -stock : stock;
    }
}

int main(int argc,char **argv) {
    bool score=argc==2 && std::strcmp(argv[1],"--scores")==0;
    if (argc!=1 && !score) return 7;
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    std::array<Int,3> header{};
    if (std::fread(header.data(),sizeof(Int),3,stdin)!=3) return 1;
    auto [n,threads,repeats]=header;
    if (n<1 || n>8192 || threads<1 || threads>32 || threads>n || repeats<1 || repeats>100) return 2;
    if (std::fread(required.data(),sizeof(Int),76,stdin)!=76 || required[0]!=0) return 3;
    for (size_t i=1;i<required.size();i++)
        if (required[i]<=required[i-1] || required[i]>10000000) return 3;
    std::vector<Input> rows(n);
    for (auto &row:rows) if (!read_city(row)) return 4;
    std::vector<Label> labels;
    if (score) {
        labels.resize(n);
        if (std::fread(labels.data(),sizeof(Label),n,stdin)!=labels.size()) return 8;
        for (const Label &x:labels)
            if (x[0]<1 || x[0]>100 || x[1]<0 || x[1]>10000000) return 8;
    }
    if (std::getc(stdin)!=EOF) return 5;
    std::vector<Trace> result(score ? 0 : n*81);
    Scores total{};
    for (Int rep=0;rep<repeats;rep++) {
        std::vector<Scores> parts(threads,Scores{});
        auto start=std::chrono::steady_clock::now();
        auto work=[&](Int id) {
            std::array<Trace,81> scratch{};
            for (Int j=n*id/threads;j<n*(id+1)/threads;j++) {
                auto paths=score ? scratch.data() : &result[j*81];
                evaluate(rows[j],paths);
                if (score) grade(paths,labels[j],parts[id]);
            }
        };
        std::vector<std::thread> pool;
        for (Int id=1;id<threads;id++) pool.emplace_back(work,id);
        work(0);
        for (auto &t:pool) t.join();
        if (score) {
            total={};
            for (const auto &part:parts) for (size_t k=0;k<total.size();k++)
                for (size_t j=0;j<3;j++) total[k][j]+=part[k][j];
        }
        auto elapsed=std::chrono::steady_clock::now()-start;
        std::fprintf(stderr,"%lld\n",static_cast<long long>(
            std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()));
    }
    if (score) return std::fwrite(&total,sizeof(total),1,stdout)==1 ? 0 : 6;
    return std::fwrite(result.data(),sizeof(Trace),result.size(),stdout)==result.size() ? 0 : 6;
}
