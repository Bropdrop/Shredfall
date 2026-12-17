// Synthetic raster acquisition for generate.py. No truth is used by the solver.
#include <algorithm>
#include <array>
#include <cstdint>
#include <numeric>
#include <vector>

namespace {
using Byte = std::uint8_t;
constexpr int cols = 4, cells = cols * cols;

// SplitMix64, fixed integer arithmetic and a specified shuffle to keep results
// independent of std::uniform_int_distribution and the C++ library version.
struct Random {
    uint64_t state;
    uint64_t next() {
        uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    int below(int n) { return static_cast<int>((uint64_t(uint32_t(next())) * n) >> 32); }
    int centered(int radius) { return below(2 * radius + 1) - radius; }
};

struct Tile {
    int id, width, height, rotation, left, top, light;
    int obscured_side, center, radius, depth;
};

// Start from a rectangular partition. Move ownership across each seam only
// once. At a junction, the taper keeps orthogonal displacement regions disjoint.
void tear(Byte* origin, int length, int step, int across, int id, int delta,
          int scale, Random& rng) {
    int drift = 0;
    for (int k = 0; k < length; ++k) {
        Byte* owner = origin + k*step;
        drift = std::clamp(drift + rng.centered(1), -4*scale, 4*scale);
        int limit = std::max(0, std::min({5*scale, k-1, length-k-2}));
        int d = std::clamp(drift + rng.centered(1), -limit, limit);
        for (int j = 0; j < d; ++j) owner[j * across] = id - delta;
        for (int j = -1; j >= d; --j) owner[j * across] = id;
    }
}

// Occlude part of a scan with the rounded edge of another fragment. It is
// excluded on both faces. Occluder pixels never become evidence for this tile.
bool hidden(const Tile& tile, int x, int y) {
    if (tile.obscured_side < 0) return false;
    int distance = tile.obscured_side % 2 ? x : y;
    int offset = tile.obscured_side % 2 ? y : x;
    if (tile.obscured_side == 2) distance = tile.height-1-y;
    if (tile.obscured_side == 3) distance = tile.width-1-x;
    int d = offset - tile.center;
    return d*d < tile.radius*tile.radius && distance < tile.depth - d*d/tile.radius;
}

void age_paper(std::vector<Byte>& paper, int w, int h, int scale, Random& rng) {
    // Low-frequency illumination/staining, sparse short fibrils and grain.
    // Both surfaces share these spatial variations. Neither carries a label.
    int tone = 203 + rng.below(37);
    int pitch = 8*scale, nx = w/pitch+2, ny = h/pitch+2;
    std::vector<int> knots(nx*ny);
    for (auto& knot : knots) knot = tone + rng.centered(14);
    for (int y = 0; y < h; ++y) {
        int f = y % pitch;
        for (int x = 0; x < w; ++x) {
            const int* row = &knots[(y/pitch)*nx+x/pitch];
            int g = x % pitch;
            int a = row[0]*(pitch-g) + row[1]*g;
            int b = row[nx]*(pitch-g) + row[nx+1]*g;
            int t = (a*(pitch-f) + b*f)/(pitch*pitch);
            paper[y*w+x] = std::clamp(t + rng.centered(4), 0, 255);
        }
    }
    for (int i = 0; i < w*h/(46*scale); ++i) {
        int x = rng.below(w), y = rng.below(h), slope = rng.centered(3);
        int n = (4 + rng.below(8))*scale, tint = rng.centered(14);
        bool vertical = rng.below(2);
        for (int j = 0; j < n; ++j) {
            int u = x + (vertical ? j*slope/4 : j);
            int v = y + (vertical ? j : j*slope/4);
            if (u < 0 || u >= w || v < 0 || v >= h) break;
            auto& t = paper[v*w+u];
            t = std::clamp(t+tint, 0, 255);
        }
    }
}

// Write the logical page pixel into a clockwise-rotated padded scan. Applying
// np.rot90(scan, rotation) therefore recovers the logical orientation exactly.
void acquire(Byte* dest, int side, int x, int y, const Tile& tile,
             Byte paper, Byte front, Byte back) {
    int u = x - tile.left, v = y - tile.top;
    if (tile.rotation == 1) { u = side-1-v; v = x-tile.left; }
    if (tile.rotation == 2) { u = side-1-u; v = side-1-v; }
    if (tile.rotation == 3) { v = side-1-u; u = y-tile.top; }
    auto p = dest + 3*((int64_t(tile.id)*side+v)*side+u);
    p[0] = 1;
    p[1] = std::clamp(paper*front/255 + tile.light, 0, 255);
    p[2] = std::clamp(paper*back/255 + tile.light, 0, 255);
}
}  // namespace

// The Python caller allocates zeroed buffers and validates all arguments.
// Per-page scratch space stays bounded independently of the batch length.
extern "C" int synthesize(int n, int pages, int side, uint64_t seed, int occlusion_ppm,
                          int discoloration, int stress, int historical, int repeat_cuts,
                          const Byte* plates, Byte* scans, int32_t* truth, int32_t* pairs) {
    const int scale = side/48, stride = 136*scale;
    constexpr Byte absent = cells;
    Random runs{seed};
    std::vector<int> ids(cells*pages, -1);
    std::iota(ids.begin(), ids.begin()+n, 0);
    for (int i = int(ids.size())-1; i > 0; --i)
        std::swap(ids[i], ids[runs.below(i+1)]);

    int joins = 0;
    std::vector<Byte> owner(stride*stride), paper(stride*stride);
    uint64_t shape_seed = 0;
    for (int page = 0; page < pages; ++page) {
        // The optional challenge simulates stacked sheets torn together.
        // Advance the run stream identically even when reusing a cut.
        uint64_t draw = runs.next();
        if (!repeat_cuts || page%2 == 0) shape_seed = draw;
        Random shape{shape_seed}, art{runs.next()}, pose{runs.next()}, damage{runs.next()};
        int xs[cols+1] = {}, ys[cols+1] = {};
        for (int i = 0; i < cols; ++i) {
            xs[i+1] = xs[i] + 28*scale + shape.below(6*scale+1);
            ys[i+1] = ys[i] + 28*scale + shape.below(6*scale+1);
        }
        int w = xs[cols], h = ys[cols];
        std::array<Tile, cells> tiles{};
        for (int i = 0; i < cells; ++i) {
            int row = i/cols, col = i%cols, x = xs[col], y = ys[row];
            Tile& tile = tiles[i];
            tile.width = xs[col+1]-x;
            tile.height = ys[row+1]-y;
            for (int yy = y; yy < ys[row+1]; ++yy)
                std::fill_n(owner.data()+yy*w+x, tile.width, i);
            tile.id = ids[page*cells+i];
            tile.rotation = pose.below(4);
            tile.left = x - (side-tile.width)/2 - pose.centered(scale);
            tile.top = y - (side-tile.height)/2 - pose.centered(scale);
            tile.light = pose.centered(discoloration);
            tile.obscured_side = -1;
            if (damage.below(1000000) < occlusion_ppm) {
                tile.obscured_side = damage.below(4);
                tile.radius = scale*(5 + damage.below(stress ? 9 : 4));
                tile.depth = scale*(5 + damage.below(stress ? 9 : 4));
                int extent = (tile.obscured_side%2) ? tile.height : tile.width;
                tile.center = stress ? damage.below(extent) : extent/2+damage.centered(3*scale);
            }
            if (tile.id >= 0) {
                int32_t* out = truth+4*tile.id;
                out[0] = page; out[1] = tile.left; out[2] = tile.top; out[3] = tile.rotation;
            }
        }
        for (int i = 0; i < cells; ++i) {
            Byte* origin = owner.data()+ys[i/cols]*w+xs[i%cols];
            if (i%cols) tear(origin, tiles[i].height, w, 1, i, 1, scale, shape);
            if (i/cols) tear(origin, tiles[i].width, 1, w, i, cols, scale, shape);
        }
        age_paper(paper, w, h, scale, art);
        int recto = historical && page%8 == 0 ? 8 : art.below(8);
        int verso = (recto+1+art.below(7))%8;
        const Byte* front = plates + recto*stride*stride;
        const Byte* back = plates + verso*stride*stride;

        // Sparse fibre loss. Remove 1 or 2 edge pixels per affected tile.
        // The challenge setting also abrades a dense sample of torn edges.
        for (int i = 0; i < cells; ++i) {
            if (damage.below(100) >= 4) continue;
            int row = i/cols, col = i%cols;
            int y = ys[row] + tiles[i].height/2 + damage.centered(4*scale);
            int step = damage.below(2) ? 1 : -1;
            int k = y*w + xs[col] + tiles[i].width/2;
            while ((k%w) != (step == 1 ? w-1 : 0) && owner[k+step] == i) k += step;
            owner[k] = absent;
            if (damage.below(2)) owner[k-step] = absent;
        }
        if (stress) {
            auto before = owner;
            for (int y = 1; y < h-1; ++y) for (int x = 1; x < w-1; ++x) {
                int k = y*w+x;
                Byte a = before[k];
                if ((before[k-1] != a || before[k+1] != a ||
                     before[k-w] != a || before[k+w] != a) && damage.below(100) < 14)
                    owner[k] = absent;
            }
        }

        // Enumerate contacts from the observed masks after loss and occlusion.
        bool touches[cells][cells] = {};
        for (int y = 0; y < h; ++y) for (int x = 0; x < w; ++x) {
            int k = y*w+x;
            Byte i = owner[k];
            if (i == absent) continue;
            const Tile& tile = tiles[i];
            if (tile.id < 0 || hidden(tile, x-xs[i%cols], y-ys[i/cols])) {
                owner[k] = absent;
                continue;
            }
            if (x && owner[k-1] != absent) touches[i][owner[k-1]] = true;
            if (y && owner[k-w] != absent) touches[i][owner[k-w]] = true;
            acquire(scans, side, x, y, tile, paper[k], front[y*stride+x], back[y*stride+w-1-x]);
        }
        for (int i = 0; i < cells; ++i) for (int j = 0; j < i; ++j) {
            if (!touches[i][j] && !touches[j][i]) continue;
            if (joins >= 2*n) return -1;
            pairs[2*joins] = std::min(tiles[i].id, tiles[j].id);
            pairs[2*joins+1] = std::max(tiles[i].id, tiles[j].id);
            ++joins;
        }
    }
    return joins;
}
