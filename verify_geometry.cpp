// Independent raster replay for verify.py. No matching code or descriptors.
// The Python boundary verifies array shapes, ids, orientations and edge validity.
#include <algorithm>
#include <cstdint>
#include <numeric>
#include <vector>

namespace {
struct Run {
    int64_t y, left, right;  // inclusive, in component coordinates
    int32_t id;
};

uint64_t pair_key(int32_t a, int32_t b) {
    return (uint64_t(std::min(a, b)) << 32) | uint32_t(std::max(a, b));
}

int32_t root(std::vector<int32_t>& parent, int32_t id) {
    while (parent[id] != id) {
        parent[id] = parent[parent[id]];
        id = parent[id];
    }
    return id;
}

// Read rows of the rotated mask directly. A run contains original pixels only.
bool append_runs(const uint8_t* scan, int64_t s, int32_t id, const int32_t* pose,
                 std::vector<Run>& runs) {
    const int64_t first[] = {0, s-1, s*s-1, (s-1)*s};
    const int64_t step_x[] = {1, s, -1, -s};
    const int64_t step_y[] = {s, -1, -s, 1};
    const int turn = pose[3];
    const size_t before = runs.size();
    for (int64_t y = 0; y < s; ++y) {
        const int64_t row = first[turn] + y * step_y[turn];
        int64_t start = -1;
        for (int64_t x = 0; x < s; ++x) {
            const auto bit = scan[(row + x * step_x[turn]) * 3];
            if (bit > 1) return false;
            if (bit && start < 0) start = x;
            if (!bit && start >= 0) {
                runs.push_back({pose[2]+y, pose[1]+start, pose[1]+x-1, id});
                start = -1;
            }
        }
        if (start >= 0) runs.push_back({pose[2]+y, pose[1]+start, pose[1]+s-1, id});
    }
    return runs.size() > before;
}

// A row sweep catches collisions even between pieces with no declared join.
// Visit each adjacent row pair with a moving cursor to find vertical contacts.
bool replay(std::vector<Run>& runs, std::vector<uint64_t>& contacts, int32_t* at) {
    std::sort(runs.begin(), runs.end(), [](const Run& a, const Run& b) {
        return a.y != b.y ? a.y < b.y : a.left < b.left;
    });
    size_t prev = 0, line = 0;
    for (size_t i = 0; i < runs.size(); ++i) {
        const Run& r = runs[i];
        if (r.y != runs[line].y) {
            prev = (r.y == runs[line].y+1) ? line : i;
            line = i;
        }
        if (i > line) {
            const Run& last = runs[i-1];
            if (last.right >= r.left) {
                at[0] = last.id;
                at[1] = r.id;
                return false;
            }
            if (last.right+1 == r.left) contacts.push_back(pair_key(last.id, r.id));
        }
        while (prev < line && runs[prev].right < r.left) ++prev;
        for (size_t k = prev; k < line && runs[k].left <= r.right; ++k) {
            if (runs[k].id != r.id) contacts.push_back(pair_key(runs[k].id, r.id));
        }
    }
    std::sort(contacts.begin(), contacts.end());
    contacts.erase(std::unique(contacts.begin(), contacts.end()), contacts.end());
    return true;
}
}  // namespace

// poses: N x 4, edges: M x 2. Both endpoints belong to the same group.
// Truth can be disconnected due to missing pieces. Its neighbors must be
// exhaustive. Proposals may omit weak edges but must have a connected graph.
extern "C" int check_geometry(int32_t n, int32_t s, const uint8_t* scans,
                              const int32_t* poses, int64_t m, const int32_t* edges,
                              bool truth, int32_t* at) noexcept try {
    std::vector<int32_t> order(n), parent(n);
    std::iota(order.begin(), order.end(), 0);
    std::iota(parent.begin(), parent.end(), 0);
    auto group = [&](int32_t id) { return poses[int64_t(id)*4]; };
    std::sort(order.begin(), order.end(), [&](auto a, auto b){return group(a) < group(b);});
    std::vector<int64_t> edge_order(m);
    std::iota(edge_order.begin(), edge_order.end(), 0);
    std::sort(edge_order.begin(), edge_order.end(), [&](auto a, auto b){
        return group(edges[2*a]) < group(edges[2*b]);
    });

    std::vector<Run> runs;
    std::vector<uint64_t> contacts;
    int64_t next_edge = 0;
    const int64_t stride = 3LL * s * s;
    for (int32_t first = 0; first < n;) {
        const auto key = group(order[first]);
        runs.clear();
        contacts.clear();
        int32_t end = first;
        while (end < n && group(order[end]) == key) {
            auto id = order[end++];
            if (!append_runs(scans+id*stride, s, id, poses+4LL*id, runs)) {
                at[0] = id;
                return 1;
            }
        }
        if (!replay(runs, contacts, at)) return 2;
        const auto start_edge = next_edge;
        while (next_edge < m && group(edges[2*edge_order[next_edge]]) == key) {
            auto edge = edges+2*edge_order[next_edge++];
            auto a = edge[0], b = edge[1];
            if (!std::binary_search(contacts.begin(), contacts.end(), pair_key(a, b))) {
                at[0] = a;
                at[1] = b;
                return 3;
            }
            if (!truth) parent[root(parent, a)] = root(parent, b);
        }
        if (truth && size_t(next_edge-start_edge) != contacts.size()) {
            at[0] = key;
            return 4;
        }
        if (!truth) {
            const int32_t leader = root(parent, order[first]);
            for (int32_t i = first+1; i < end; ++i) {
                if (root(parent, order[i]) != leader) {
                    at[0] = key;
                    return 5;
                }
            }
        }
        first = end;
    }
    return 0;
} catch (...) {
    return 6;
}
