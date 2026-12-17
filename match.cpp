// Shredfall matcher. All inputs are scanner pixels or acquisition dimensions.
// No page labels, generator state, page template or truth data enter this library.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {
using u8 = uint8_t;
using u32 = uint32_t;
using u64 = uint64_t;
using std::vector;

struct Point {
    int x, y;
    Point operator+(Point b) const { return {x+b.x, y+b.y}; }
    Point operator-(Point b) const { return {x-b.x, y-b.y}; }
    Point turn(int r, int end = 0) const {
        switch (r & 3) {
            case 1: return {y, end-x};
            case 2: return {end-x, end-y};
            case 3: return {end-y, x};
            default: return *this;
        }
    }
    bool operator==(Point b) const { return x == b.x && y == b.y; }
};

struct Pose {
    Point offset;
    int r;
    Pose then(Pose outer) const {
        return {outer.offset + offset.turn(outer.r), (r + outer.r) & 3};
    }
    Pose inverse() const { return {offset.turn(2-r), (-r)&3}; }
    bool operator==(Pose b) const { return offset == b.offset && r == b.r; }
};

struct Box {
    Point lo, hi;
    Box place(Pose p, int end) const {
        Point a = lo.turn(p.r, end) + p.offset;
        Point b = hi.turn(p.r, end) + p.offset;
        return {{std::min(a.x,b.x),std::min(a.y,b.y)},
                {std::max(a.x,b.x),std::max(a.y,b.y)}};
    }
};

struct Side {
    // Rotate scan by side id mod 4. This side now points right.
    Point top;
    int length = 0;
    u32 start = 0;
};

struct Sample {
    int16_t d; // displacement from chord; reverse and negate on facing side
    u8 tone[2], inside[2];
};

struct Choice {
    int score = -1, runner_up = -1, other = -1;
    bool saturated = false;
    void offer(int s, int id) {
        if (s > score) {
            runner_up = score;
            score = s;
            other = id;
        } else if (other != id) {
            runner_up = std::max(runner_up, s);
        }
    }
};

struct Arc {
    int a, b, score;
    Pose relative; // placement of b in a's unrotated frame
};

struct Matcher {
    const u8 *data;
    int n, size, mode, budget;
    vector<Box> bounds;
    vector<Side> edges;
    vector<Sample> samples;
    vector<Choice> best;
    long long *stats;

    Matcher(const u8 *data, int n, int size, int mode, int budget, long long *stats):
        data(data), n(n), size(size), mode(mode), budget(budget),
        bounds(n), edges(4*n), best(4*n), stats(stats) {}

    const u8 *pixel(int id, Point p, int r = 0) const {
        p = p.turn(-r, size-1);
        return data + ((size_t(id)*size+p.y)*size+p.x)*3;
    }

    void extract(int id) {
        Box box{{size,size},{-1,-1}};
        // Four extrema in diagonal directions. Ambiguous extrema are unsafe
        // anchors: retain the source, leave those sides for human review.
        int hi[4] = {-size,-size,-size,-size};
        Point corners[4]{};
        int ties[4]{};
        for (int y=0; y<size; ++y) {
            int left = size, right = -1;
            auto row = pixel(id, {0,y});
            for (int x=0; x<size; ++x) {
                if (!row[3*x]) continue;
                left = std::min(left,x);
                right = x;
            }
            if (right < 0) continue;
            box.lo.x = std::min(box.lo.x,left);
            box.hi.x = std::max(box.hi.x,right);
            box.lo.y = std::min(box.lo.y,y);
            box.hi.y = y;
            for (int r=0; r<4; ++r) {
                Point p = Point{r<2 ? right : left,y}.turn(r,size-1);
                int value = p.x-p.y;
                if (value > hi[r]) {
                    hi[r] = value;
                    corners[r] = p;
                    ties[r] = 1;
                } else if (value == hi[r]) ++ties[r];
            }
        }
        bounds[id] = box;
        for (int r=0; r<4; ++r) {
            int next = (r+1)&3;
            Point a = corners[r], b = corners[next].turn(-1,size-1);
            int len = b.y-a.y+1;
            if (ties[r]!=1 || ties[next]!=1 || len<12 || a.x!=b.x) continue;
            if (samples.size()+len > UINT32_MAX) throw std::length_error("samples");
            u32 start = samples.size();
            int relief = 0;
            for (int y=a.y; y<=b.y; ++y) {
                int x = size-1;
                while (x>=0 && !pixel(id,{x,y},r)[0]) --x;
                if (x<=0) break;
                auto p = pixel(id,{x,y},r), q = pixel(id,{x-1,y},r);
                if (!q[0]) q=p;
                relief += std::abs(x-a.x);
                samples.push_back({int16_t(x-a.x),{p[1],p[2]},{q[1],q[2]}});
            }
            if (samples.size()!=start+len || relief<4) {
                samples.resize(start);
                continue;
            }
            edges[4*id+r] = {a,len,start};
            ++stats[0];
        }
    }

    // Untrained edge embedding: shape, local ink density on the two registered
    // faces, paper level and a high-pass texture proxy. No text inference.
    int similarity(int a, int b, int lost) const {
        int len = edges[a].length;
        double error = 0.085*lost;
        if (mode != 0) {
            int faces = mode==3 || mode==4 ? 2 : 1;
            double ink=0, texture=0;
            for (int i=0; i<len; ++i) {
                auto &p = samples[edges[a].start+i];
                auto &q = samples[edges[b].start+len-1-i];
                for (int j=0; j<faces; ++j) {
                    int x=p.tone[j], y=q.tone[j];
                    // Two-pixel strip response catches strokes crossing a tear.
                    double d = (3*(x-y) + int(p.inside[j])-q.inside[j]) / 4.;
                    ink += std::min(1.,std::abs(d)/128.);
                    if (std::min(x,y)>150) {
                        int hp = x-p.inside[j], hq = y-q.inside[j];
                        texture += std::min(1., std::abs(hp-hq)/48.)*.3 +
                                   std::min(1., std::abs(x-y)/45.)*.7;
                    }
                }
            }
            if (mode != 1) error += .48*ink/(len*faces);
            if (mode == 1 || mode == 4) error += .24*texture/(len*faces);
        }
        return std::max(0,1000000-int(std::round(1000000*error)));
    }

    void compare(int a, int b) {
        if (a/4 == b/4) return;
        ++stats[1];
        const auto &x=edges[a], &y=edges[b];
        if (x.length!=y.length) return;
        int lost = 0;
        for (int i=0; i<x.length; ++i) {
            int gap = -samples[x.start+i].d - samples[y.start+x.length-1-i].d;
            if (gap<0 || (lost+=gap)>budget) return;
        }
        ++stats[2];
        int score = similarity(a,b,lost);
        best[a].offer(score,b);
        best[b].offer(score,a);
    }

    u32 cluster(int id, int part, bool reverse) const {
        const Side &e = edges[id];
        u32 h = 2166136261u ^ e.length;
        for (int i=part; i<e.length; i+=budget+1) {
            int d = reverse ? -samples[e.start+e.length-1-i].d : samples[e.start+i].d;
            h = (h ^ u32(d)) * 16777619u;
        }
        return h;
    }

    void retrieve(bool dense) {
        if (dense) {
            for (int i=0; i<4*n; ++i) if (edges[i].length)
                for (int j=i+1; j<4*n; ++j) if (edges[j].length) compare(i,j);
            return;
        }
        // Length -> interleaved subprofile clusters -> exact directed gap test.
        // At most budget damaged pixels implies at least one untouched part.
        vector<u64> keys;
        keys.reserve(2*stats[0]);
        constexpr u32 reverse = 1u<<31;
        for (int k=0; k<=budget; ++k) {
            keys.clear();
            for (int i=0; i<4*n; ++i) if (edges[i].length) {
                keys.push_back((u64(cluster(i,k,false))<<32) | u32(i));
                keys.push_back((u64(cluster(i,k,true))<<32) | reverse | u32(i));
            }
            std::sort(keys.begin(),keys.end());
            for (size_t low=0, high; low<keys.size(); low=high) {
                size_t mid=low;
                while (mid<keys.size() && (keys[mid]>>32)==(keys[low]>>32)
                       && !(keys[mid]&reverse)) ++mid;
                high=mid;
                while (high<keys.size() && (keys[high]>>32)==(keys[low]>>32)) ++high;
                if (low==mid || mid==high) continue;
                if (high-low>256) {
                    ++stats[3];
                    for (size_t i=low; i<high; ++i) best[u32(keys[i])&~reverse].saturated=true;
                    continue;
                }
                for (size_t i=low; i<mid; ++i) {
                    int a = u32(keys[i]);
                    for (size_t j=mid; j<high; ++j) {
                        int b = u32(keys[j])&~reverse;
                        if (a>=b) continue;
                        bool seen=false;
                        for (int l=0; l<k; ++l)
                            if (cluster(a,l,false)==cluster(b,l,true)) {seen=true; break;}
                        if (!seen) compare(a,b);
                    }
                }
            }
        }
    }

    vector<Arc> graph() {
        vector<Arc> arcs;
        auto clear = [](const Choice &v){
            return !v.saturated && v.score>=660000 && v.score-v.runner_up>=18000;
        };
        for (int i=0; i<4*n; ++i) {
            if (best[i].saturated) ++stats[4];
            int j = best[i].other;
            if (j<=i || best[j].other!=i || !clear(best[i]) || !clear(best[j])) continue;
            const auto &a=edges[i], &b=edges[j];
            Point tl = Point{b.top.x,b.top.y+b.length-1}.turn(2,size-1);
            Point delta = a.top + Point{1,0} - tl;
            arcs.push_back({i/4,j/4,best[i].score,{delta.turn(-i), (j+2-i)&3}});
        }
        std::sort(arcs.begin(),arcs.end(),[](const Arc &a,const Arc &b){
            if (a.score!=b.score) return a.score>b.score;
            if (a.a!=b.a) return a.a<b.a;
            if (a.b!=b.b) return a.b<b.b;
            if (a.relative.r!=b.relative.r) return a.relative.r<b.relative.r;
            if (a.relative.offset.x!=b.relative.offset.x)
                return a.relative.offset.x<b.relative.offset.x;
            return a.relative.offset.y<b.relative.offset.y;
        });
        return arcs;
    }

    bool collision(int i, Pose pi, int j, Pose pj) const {
        Box a=bounds[i].place(pi,size-1), b=bounds[j].place(pj,size-1);
        int x0=std::max(a.lo.x,b.lo.x), x1=std::min(a.hi.x,b.hi.x);
        if (x0>x1) return false;
        for (int y=std::max(a.lo.y,b.lo.y); y<=std::min(a.hi.y,b.hi.y); ++y) {
            for (int x=x0; x<=x1; ++x) {
                Point p{x,y};
                if (*pixel(i,p-pi.offset,pi.r) && *pixel(j,p-pj.offset,pj.r)) return true;
            }
        }
        return false;
    }

    int assemble(int *placements, int *joins, bool global) {
        // Greedy approximation to weighted pose-consistent edge packing.
        // Maintain all members in the larger component's frame during a merge.
        vector<Pose> pose(n,Pose{{0,0},0});
        vector<int> root(n);
        vector<vector<int>> members(n);
        for (int i=0; i<n; ++i) members[root[i]=i].push_back(i);
        int count=0;
        auto arcs = graph();
        stats[5] = arcs.size();
        for (const auto &e:arcs) {
            int a=root[e.a], b=root[e.b];
            if (a==b) {
                if (!(e.relative.then(pose[e.a])==pose[e.b])) { ++stats[6]; continue; }
            } else {
                Pose move=pose[e.b].inverse().then(e.relative).then(pose[e.a]);
                if (members[a].size()<members[b].size()) {
                    std::swap(a,b);
                    move=move.inverse();
                }
                if ((!global && (members[a].size()>1 || members[b].size()>1))
                    || members[a].size()+members[b].size()>1024) { ++stats[7]; continue; }
                bool overlap=false;
                for (int i: members[b]) {
                    Pose p=pose[i].then(move);
                    for (int j: members[a]) {
                        if (collision(i,p,j,pose[j])) { overlap=true; break; }
                    }
                    if (overlap) break;
                }
                if (overlap) { ++stats[8]; continue; }
                for (int i:members[b]) {
                    root[i]=a;
                    pose[i]=pose[i].then(move);
                    members[a].push_back(i);
                }
                members[b].clear();
            }
            joins[3*count]=e.a;
            joins[3*count+1]=e.b;
            joins[3*count+2]=e.score;
            ++count;
        }
        for (const auto &group:members) if (!group.empty()) {
            int anchor=*std::min_element(group.begin(),group.end());
            Pose normalize=pose[anchor].inverse();
            for (int i:group) {
                Pose p=pose[i].then(normalize);
                placements[4*i]=anchor;
                placements[4*i+1]=p.offset.x;
                placements[4*i+2]=p.offset.y;
                placements[4*i+3]=p.r;
            }
        }
        return count;
    }
};
}

extern "C" int reconstruct(const u8 *data, int n, int size, int mode, int budget,
                           int dense, int global, int *placements, int *joins,
                           long long *stats) {
    try {
        Matcher engine(data,n,size,mode,budget,stats);
        for (int i=0; i<n; ++i) engine.extract(i);
        engine.retrieve(dense);
        return engine.assemble(placements,joins,global);
    } catch (const std::exception &) {
        return -1;
    }
}
