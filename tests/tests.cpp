// Unit and integration tests for PageForge Lite.
// Uses GoogleTest when built with GTest (PAGEFORGE_USE_GTEST=1), and
// provides a lightweight C++17 STL test shim so standalone/offline builds
// execute the exact same TEST(...) cases without changing test code.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "../src/buffer_pool.h"
#include "../src/indexes.h"

#ifdef PAGEFORGE_USE_GTEST
#include <gtest/gtest.h>
#else
namespace pageforge_test_shim {
struct TestCase {
    std::string suite;
    std::string name;
    std::function<void()> fn;
};
inline std::vector<TestCase>& Registry() {
    static std::vector<TestCase> cases;
    return cases;
}
struct Registrar {
    Registrar(const char* suite, const char* name, std::function<void()> fn) {
        Registry().push_back({suite, name, std::move(fn)});
    }
};
inline int& CurrentFailures() {
    static int failures = 0;
    return failures;
}
struct AssertionFatal : public std::runtime_error {
    using std::runtime_error::runtime_error;
};
template <typename T, typename = void>
struct HasOstream : std::false_type {};
template <typename T>
struct HasOstream<T, std::void_t<decltype(std::declval<std::ostream&>()
                                          << std::declval<const T&>())>>
    : std::true_type {};

template <typename T>
void PrintVal(std::ostream& os, const T& val) {
    if constexpr (HasOstream<T>::value) {
        os << val;
    } else {
        os << "<value>";
    }
}

struct AssertionResult {
    bool ok;
    explicit AssertionResult(bool ok_val) : ok(ok_val) {}
    template <typename T>
    AssertionResult& operator<<(const T& msg) {
        if (!ok) std::cerr << msg;
        return *this;
    }
    ~AssertionResult() {
        if (!ok) std::cerr << '\n';
    }
};

template <typename A, typename B>
AssertionResult CheckEq(const A& a, const B& b, const char* ea, const char* eb,
                        int line, bool fatal) {
    if (!(a == b)) {
        ++CurrentFailures();
        std::cerr << "  line " << line << ": expected (" << ea << ") == (" << eb
                  << "), got [";
        PrintVal(std::cerr, a);
        std::cerr << "] vs [";
        PrintVal(std::cerr, b);
        std::cerr << "] ";
        if (fatal) throw AssertionFatal("fatal assertion failed");
        return AssertionResult(false);
    }
    return AssertionResult(true);
}
template <typename A, typename B>
AssertionResult CheckNe(const A& a, const B& b, const char* ea, const char* eb,
                        int line) {
    if (!(a != b)) {
        ++CurrentFailures();
        std::cerr << "  line " << line << ": expected (" << ea << ") != (" << eb
                  << ") ";
        return AssertionResult(false);
    }
    return AssertionResult(true);
}
inline AssertionResult CheckBool(bool cond, bool want, const char* expr,
                                 int line, bool fatal) {
    if (cond != want) {
        ++CurrentFailures();
        std::cerr << "  line " << line << ": expected "
                  << (want ? "true" : "false") << " for (" << expr << ") ";
        if (fatal) throw AssertionFatal("fatal assertion failed");
        return AssertionResult(false);
    }
    return AssertionResult(true);
}
inline AssertionResult CheckNear(double a, double b, double eps, const char* ea,
                                 const char* eb, int line) {
    if (std::fabs(a - b) > eps) {
        ++CurrentFailures();
        std::cerr << "  line " << line << ": expected |" << ea << " - " << eb
                  << "| <= " << eps << ", got " << a << " vs " << b << ' ';
        return AssertionResult(false);
    }
    return AssertionResult(true);
}
}  // namespace pageforge_test_shim

#define PF_CONCAT_IMPL(a, b) a##b
#define PF_CONCAT(a, b) PF_CONCAT_IMPL(a, b)
#define TEST(suite, name)                                                      \
    static void PF_CONCAT(TestFn_, PF_CONCAT(suite, _##name))();               \
    static ::pageforge_test_shim::Registrar PF_CONCAT(                         \
        Reg_, PF_CONCAT(suite, _##name))(                                      \
        #suite, #name, PF_CONCAT(TestFn_, PF_CONCAT(suite, _##name)));         \
    static void PF_CONCAT(TestFn_, PF_CONCAT(suite, _##name))()

#define EXPECT_EQ(a, b)                                                        \
    ::pageforge_test_shim::CheckEq((a), (b), #a, #b, __LINE__, false)
#define ASSERT_EQ(a, b)                                                        \
    ::pageforge_test_shim::CheckEq((a), (b), #a, #b, __LINE__, true)
#define EXPECT_NE(a, b)                                                        \
    ::pageforge_test_shim::CheckNe((a), (b), #a, #b, __LINE__)
#define EXPECT_TRUE(c)                                                         \
    ::pageforge_test_shim::CheckBool(static_cast<bool>(c), true, #c, __LINE__, false)
#define ASSERT_TRUE(c)                                                         \
    ::pageforge_test_shim::CheckBool(static_cast<bool>(c), true, #c, __LINE__, true)
#define EXPECT_FALSE(c)                                                        \
    ::pageforge_test_shim::CheckBool(static_cast<bool>(c), false, #c, __LINE__, false)
#define EXPECT_NEAR(a, b, eps)                                                 \
    ::pageforge_test_shim::CheckNear((a), (b), (eps), #a, #b, __LINE__)
#define EXPECT_THROW(stmt, ex_type)                                            \
    do {                                                                       \
        bool caught = false;                                                   \
        try {                                                                  \
            stmt;                                                              \
        } catch (const ex_type&) {                                             \
            caught = true;                                                     \
        } catch (...) {                                                        \
        }                                                                      \
        if (!caught) {                                                         \
            ++::pageforge_test_shim::CurrentFailures();                        \
            std::cerr << "  line " << __LINE__ << ": expected " #ex_type       \
                      << " from (" #stmt ")\n";                                \
        }                                                                      \
    } while (false)

int main() {
    int passed = 0, failed = 0;
    for (const auto& tc : ::pageforge_test_shim::Registry()) {
        int before = ::pageforge_test_shim::CurrentFailures();
        try {
            tc.fn();
        } catch (const ::pageforge_test_shim::AssertionFatal&) {
        } catch (const std::exception& e) {
            ++::pageforge_test_shim::CurrentFailures();
            std::cerr << "  unhandled exception: " << e.what() << '\n';
        }
        if (::pageforge_test_shim::CurrentFailures() == before) {
            std::cout << "[  OK  ] " << tc.suite << '.' << tc.name << '\n';
            ++passed;
        } else {
            std::cout << "[FAILED] " << tc.suite << '.' << tc.name << '\n';
            ++failed;
        }
    }
    std::cout << passed << " passed, " << failed << " failed\n";
    return failed == 0 ? 0 : 1;
}
#endif  // PAGEFORGE_USE_GTEST

namespace {

std::string RepoPath(const std::string& rel) {
#ifdef PAGEFORGE_SOURCE_DIR
    std::string candidate = std::string(PAGEFORGE_SOURCE_DIR) + "/" + rel;
    std::ifstream f(candidate);
    if (f.good()) return candidate;
#endif
    return rel;
}

std::vector<std::string> ReadExpectedAccesses(const std::string& rel_path) {
    std::ifstream in(RepoPath(rel_path));
    std::vector<std::string> lines;
    std::string line;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty() || line[0] == '#') continue;
        lines.push_back(line);
    }
    return lines;
}

template <typename Index>
void RunOpsFile(const std::string& rel_path, Index& index) {
    std::ifstream in(RepoPath(rel_path));
    ASSERT_TRUE(in.good());
    std::string line;
    while (std::getline(in, line)) {
        std::istringstream ss(line);
        char op;
        if (!(ss >> op) || op == '#') continue;
        if (op == 'I') {
            int k;
            ASSERT_TRUE(static_cast<bool>(ss >> k));
            index.Insert(k);
        } else if (op == 'G') {
            int k;
            ASSERT_TRUE(static_cast<bool>(ss >> k));
            index.Get(k);
        } else if (op == 'D') {
            int k;
            ASSERT_TRUE(static_cast<bool>(ss >> k));
            index.Delete(k);
        }
    }
}

void RunBtreeOpsFile(const std::string& rel_path, BPlusTree& index) {
    std::ifstream in(RepoPath(rel_path));
    ASSERT_TRUE(in.good());
    std::string line;
    while (std::getline(in, line)) {
        std::istringstream ss(line);
        char op;
        if (!(ss >> op) || op == '#') continue;
        if (op == 'S') {
            int lo, hi;
            ASSERT_TRUE(static_cast<bool>(ss >> lo >> hi));
            index.RangeScan(lo, hi);
        } else {
            int k;
            ASSERT_TRUE(static_cast<bool>(ss >> k));
            if (op == 'I') index.Insert(k);
            else if (op == 'G') index.Get(k);
            else if (op == 'D') index.Delete(k);
        }
    }
}

}  // namespace

// ------------------------------------------------------------------ BufferPool

TEST(BufferPoolTest, EmptyTraceReturnsZeroRatio) {
    BufferPool pool(4, "lru");
    EXPECT_EQ(pool.SummaryLine(), "lru,4,0,0,0,0,0.0000");
}

TEST(BufferPoolTest, InvalidFramesAndPolicyThrow) {
    EXPECT_THROW(BufferPool(0, "lru"), std::invalid_argument);
    EXPECT_THROW(BufferPool(-3, "arc"), std::invalid_argument);
    EXPECT_THROW(BufferPool(4, "fifo"), std::invalid_argument);
}

TEST(BufferPoolTest, SingleFramePoolTracksWritebacksWithoutFinalFlush) {
    for (const char* pol : {"lru", "clock", "lru2", "arc"}) {
        BufferPool pool(1, pol);
        pool.Access(10, true);   // miss, load dirty
        pool.Access(10, false);  // hit, still dirty
        pool.Access(20, false);  // miss, evict 10 (dirty -> wb=1), load 20 clean
        pool.Access(30, true);   // miss, evict 20 (clean -> wb=1), load 30 dirty
        // Page 30 stays dirty in pool at end: NOT flushed or counted.
        EXPECT_EQ(pool.hits(), 1);
        EXPECT_EQ(pool.misses(), 3);
        EXPECT_EQ(pool.evictions(), 2);
        EXPECT_EQ(pool.writebacks(), 1);
    }
}

TEST(BufferPoolTest, DirtyFlagSetOnHitCountsWritebackOnEviction) {
    BufferPool pool(2, "lru");
    pool.Access(1, false);  // miss, clean
    pool.Access(2, false);  // miss, clean
    pool.Access(1, true);   // hit, becomes dirty (and MRU)
    pool.Access(2, false);  // hit, clean (now MRU; 1 is LRU and dirty)
    pool.Access(3, false);  // miss, evicts 1 (dirty -> wb=1)
    EXPECT_EQ(pool.SummaryLine(), "lru,2,2,3,1,1,0.4000");
}

TEST(BufferPoolTest, TinyTraceMatchesBriefTable5ForAllPolicies) {
    const std::vector<std::pair<int, bool>> trace = {
        {1, false}, {2, false}, {3, true},  {1, false}, {4, false},
        {2, false}, {5, true},  {1, false}, {2, false}, {3, false},
        {4, true},  {5, false}, {1, false}, {6, false}, {2, false},
        {1, true},  {3, false}, {7, false}, {1, false}, {2, false},
        {3, false}, {4, false}, {5, false}, {1, false}};
    const std::vector<std::pair<std::string, std::string>> expected = {
        {"lru", "lru,3,4,20,17,4,0.1667"},
        {"clock", "clock,3,3,21,18,4,0.1250"},
        {"lru2", "lru2,3,9,15,12,3,0.3750"},
        {"arc", "arc,3,6,18,15,4,0.2500"}};
    for (const auto& [policy, want] : expected) {
        BufferPool pool(3, policy);
        for (const auto& [page, write] : trace) pool.Access(page, write);
        EXPECT_EQ(pool.SummaryLine(), want);
    }
}

// ------------------------------------------------------------------ Policies

TEST(PolicyUnitTest, LruInterfaceAndEvictionOrder) {
    LruPolicy p;
    p.RecordAccess(1);
    p.RecordAccess(2);
    p.RecordAccess(3);
    p.RecordAccess(1);  // order now 2, 3, 1
    EXPECT_EQ(p.Size(), std::size_t{3});
    EXPECT_EQ(p.Evict(), 2);
    p.Remove(2);
    EXPECT_EQ(p.Size(), std::size_t{2});
    EXPECT_EQ(p.Evict(), 3);
}

TEST(PolicyUnitTest, ClockRingSecondChanceAndHandAdvance) {
    ClockPolicy c(3);
    c.RecordAccess(10);  // frame 0, ref=1
    c.RecordAccess(20);  // frame 1, ref=1
    c.RecordAccess(30);  // frame 2, ref=1
    c.RecordAccess(10);  // hit -> frame 0 stays ref=1
    // Hand at 0: sweeps 0(->0), 1(->0), 2(->0), evicts 0 (page 10), hand -> 1.
    int v1 = c.Evict();
    EXPECT_EQ(v1, 10);
    c.Remove(v1);
    c.RecordAccess(40);  // takes frame 0, ref=1
    // Hand is at 1 (page 20, ref=0): immediately evicts 20, hand -> 2.
    int v2 = c.Evict();
    EXPECT_EQ(v2, 20);
    c.Remove(v2);
    EXPECT_EQ(c.Size(), std::size_t{2});
}

TEST(PolicyUnitTest, Lru2SingleAccessFirstAndHistoryDeletedOnEvict) {
    Lru2Policy p;
    p.RecordAccess(1);  // t=0: [0]
    p.RecordAccess(2);  // t=1: [1]
    p.RecordAccess(1);  // t=2: [0, 2]
    p.RecordAccess(3);  // t=3: [3]
    // Resident: 1 (2 accesses, k=0), 2 (1 access, k=1), 3 (1 access, k=3).
    // Single-access pages evicted first, earliest first access -> page 2.
    int v1 = p.Evict();
    EXPECT_EQ(v1, 2);
    p.Remove(v1);
    // Load 2 back at t=4: history was deleted, so 2 has 1 access [4].
    p.RecordAccess(2);
    p.RecordAccess(3);  // 3 now has 2 accesses: [3, 5]
    p.RecordAccess(4);  // t=6: [6] (if pool grew); let's check current victim:
    // Resident: 1 ([0,2]), 3 ([3,5]), 2 ([4]), 4 ([6]). Single-access -> 2.
    EXPECT_EQ(p.Evict(), 2);
    p.Remove(2);
    p.Remove(4);
    // Remaining: 1 ([0,2]) and 3 ([3,5]). Both have >=2 accesses; oldest 2nd recent is 1 (0 < 3).
    EXPECT_EQ(p.Evict(), 1);
}

TEST(PolicyUnitTest, ArcCasesAndPAdaptation) {
    // c=2: test Case IV drop (|T1|=c, B1 empty), Case I (T1->T2), Case II (B1 hit),
    // Case III (B2 hit), and |T1|==p tie-break on B2 hit.
    ArcPolicy arc(2);
    // Load 1, 2 into T1
    arc.OnMiss(1); arc.RecordAccess(1);
    arc.OnMiss(2); arc.RecordAccess(2);
    EXPECT_EQ(arc.t1_size(), std::size_t{2});
    EXPECT_EQ(arc.b1_size(), std::size_t{0});

    // Miss 3: |T1|=2=c and B1 empty -> drops 1 from T1 (no ghost!), T1={2,3}.
    arc.OnMiss(3);
    int v = arc.Evict();
    EXPECT_EQ(v, 1);
    arc.Remove(v);
    arc.RecordAccess(3);
    EXPECT_EQ(arc.t1_size(), std::size_t{2});
    EXPECT_EQ(arc.b1_size(), std::size_t{0});

    // Hit 3 (Case I): moves 3 from T1 to T2 -> T1={2}, T2={3}.
    arc.RecordAccess(3);
    EXPECT_EQ(arc.t1_size(), std::size_t{1});
    EXPECT_EQ(arc.t2_size(), std::size_t{1});

    // Miss 4 (Case IV, |L1|=1 < 2, total=2 >= 2): p=0, |T1|=1 > p -> evict 2 to B1.
    arc.OnMiss(4);
    v = arc.Evict();
    EXPECT_EQ(v, 2);
    arc.Remove(v);
    arc.RecordAccess(4);
    EXPECT_EQ(arc.t1_size(), std::size_t{1});  // {4}
    EXPECT_EQ(arc.t2_size(), std::size_t{1});  // {3}
    EXPECT_EQ(arc.b1_size(), std::size_t{1});  // {2}

    // Miss 2 (Case II, hit in B1): |B1|=1, |B2|=0 -> delta=max(0/1, 1)=1 -> p=1.
    // REPLACE: |T1|=1 == p (and 2 not in B2) -> evict 3 from T2 to B2!
    arc.OnMiss(2);
    EXPECT_NEAR(arc.p(), 1.0, 1e-9);
    v = arc.Evict();
    EXPECT_EQ(v, 3);
    arc.Remove(v);
    arc.RecordAccess(2);
    EXPECT_EQ(arc.t1_size(), std::size_t{1});  // {4}
    EXPECT_EQ(arc.t2_size(), std::size_t{1});  // {2}
    EXPECT_EQ(arc.b1_size(), std::size_t{0});
    EXPECT_EQ(arc.b2_size(), std::size_t{1});  // {3}

    // Miss 3 (Case III, hit in B2): |B1|=0, |B2|=1 -> delta=max(0/1, 1)=1 -> p=0.
    // REPLACE: |T1|=1 > p -> evict 4 from T1 to B1.
    arc.OnMiss(3);
    EXPECT_NEAR(arc.p(), 0.0, 1e-9);
    v = arc.Evict();
    EXPECT_EQ(v, 4);
    arc.Remove(v);
    arc.RecordAccess(3);
    EXPECT_EQ(arc.t2_size(), std::size_t{2});  // {2, 3}
    EXPECT_EQ(arc.b1_size(), std::size_t{1});  // {4}
}

// ------------------------------------------------------------ ExtendibleHash

TEST(ExtendibleHashTest, InitialStateAndTinyHashMatchesExpected) {
    std::vector<std::string> got_accesses;
    ExtendibleHash index([&](int page, bool write) {
        got_accesses.push_back(std::to_string(page) + (write ? " W" : " R"));
    });
    EXPECT_EQ(got_accesses.size(), std::size_t{0});  // startup pages not counted
    EXPECT_EQ(index.global_depth(), 1);
    EXPECT_EQ(index.bucket_count(), std::size_t{2});

    for (int k : {4, 8, 12, 16, 20, 1, 3}) index.Insert(k);
    index.Get(12);
    index.Get(5);
    index.Delete(8);
    index.Get(8);

    std::string err;
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
    std::string struct_line =
        "hash," + std::to_string(index.global_depth()) + "," +
        std::to_string(index.bucket_count()) + "," +
        std::to_string(index.splits()) + "," +
        std::to_string(index.doublings()) + "," +
        std::to_string(index.gets_found()) + "," +
        std::to_string(got_accesses.size());
    EXPECT_EQ(struct_line, "hash,3,4,2,2,1,30");

    std::vector<std::string> want_accesses =
        ReadExpectedAccesses("expected/idx_tiny_hash_page_accesses.txt");
    ASSERT_EQ(want_accesses.size(), std::size_t{30});
    EXPECT_EQ(got_accesses, want_accesses);
}

TEST(ExtendibleHashTest, DuplicateInsertDeleteAndCascadingSplits) {
    long long accesses = 0;
    ExtendibleHash index([&](int, bool) { ++accesses; });
    // Keys 0, 32, 64, 128 share low 5 bits (0..4); 5th insert (256) splits
    // through bit 5 (32 moves out), reaching global_depth=6 with 5 doublings.
    for (int k : {0, 32, 64, 128, 256}) index.Insert(k);
    EXPECT_EQ(index.global_depth(), 6);
    EXPECT_EQ(index.doublings(), 5);
    long long before_dup = accesses;
    index.Insert(64);  // duplicate: R directory + W bucket = 2 accesses, no split
    EXPECT_EQ(accesses - before_dup, 2);
    EXPECT_EQ(index.splits(), 5);

    // Negative keys use low bits cleanly
    for (int k : {-4, -8, -12, -16, -20}) index.Insert(k);
    index.Get(-12);
    index.Delete(-12);
    index.Get(-12);
    index.Delete(99999);  // missing key: still R dir + R bucket
    EXPECT_EQ(index.gets_found(), 1);
    std::string err;
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
}

TEST(ExtendibleHashTest, LargeIdxPointInvariants) {
    long long accesses = 0;
    ExtendibleHash index([&](int, bool) { ++accesses; });
    RunOpsFile("traces/idx_point.ops", index);
    std::string err;
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
    std::string struct_line =
        "hash," + std::to_string(index.global_depth()) + "," +
        std::to_string(index.bucket_count()) + "," +
        std::to_string(index.splits()) + "," +
        std::to_string(index.doublings()) + "," +
        std::to_string(index.gets_found()) + "," +
        std::to_string(accesses);
    EXPECT_EQ(struct_line, "hash,12,710,708,11,3620,14832");
}

// ------------------------------------------------------------------ BPlusTree

TEST(BPlusTreeTest, InitialStateAndTinyBtreeMatchesExpected) {
    std::vector<std::string> got_accesses;
    BPlusTree index([&](int page, bool write) {
        got_accesses.push_back(std::to_string(page) + (write ? " W" : " R"));
    });
    EXPECT_EQ(got_accesses.size(), std::size_t{0});
    EXPECT_EQ(index.height(), 1);
    EXPECT_EQ(index.node_count(), std::size_t{1});

    for (int k = 1; k <= 17; ++k) index.Insert(k);
    index.Get(9);
    index.RangeScan(5, 12);
    index.Delete(6);
    index.Get(6);

    std::string err;
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
    std::string struct_line =
        "btree," + std::to_string(index.height()) + "," +
        std::to_string(index.node_count()) + "," +
        std::to_string(index.leaf_splits()) + "," +
        std::to_string(index.internal_splits()) + "," +
        std::to_string(index.gets_found()) + "," +
        std::to_string(index.range_keys()) + "," +
        std::to_string(got_accesses.size());
    EXPECT_EQ(struct_line, "btree,3,9,5,1,1,8,56");

    std::vector<std::string> want_accesses =
        ReadExpectedAccesses("expected/idx_tiny_btree_page_accesses.txt");
    ASSERT_EQ(want_accesses.size(), std::size_t{56});
    EXPECT_EQ(got_accesses, want_accesses);
}

TEST(BPlusTreeTest, ReverseInsertsDuplicatesAndLazyDeleteEmptyLeafRangeScan) {
    long long accesses = 0;
    BPlusTree index([&](int, bool) { ++accesses; });
    for (int k = 60; k >= 1; --k) index.Insert(k);
    std::string err;
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;

    long long before_dup = accesses;
    long long splits_before = index.leaf_splits();
    index.Insert(30);  // duplicate
    EXPECT_EQ(index.leaf_splits(), splits_before);
    EXPECT_EQ(accesses - before_dup, index.height());

    // Delete a contiguous chunk so at least one leaf becomes completely empty.
    for (int k = 10; k <= 25; ++k) index.Delete(k);
    EXPECT_TRUE(index.VerifyInvariants(&err)) << err;

    index.RangeScan(5, 30);
    // Keys in [5..30] minus [10..25] = {5..9} (5) + {26..30} (5) = 10 keys.
    EXPECT_EQ(index.range_keys(), 10);
    index.Get(15);
    index.Get(28);
    EXPECT_EQ(index.gets_found(), 1);
}

TEST(BPlusTreeTest, LargeIdxPointAndIdxRangeInvariants) {
    {
        long long accesses = 0;
        BPlusTree index([&](int, bool) { ++accesses; });
        RunBtreeOpsFile("traces/idx_point.ops", index);
        std::string err;
        EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
        std::string struct_line =
            "btree," + std::to_string(index.height()) + "," +
            std::to_string(index.node_count()) + "," +
            std::to_string(index.leaf_splits()) + "," +
            std::to_string(index.internal_splits()) + "," +
            std::to_string(index.gets_found()) + "," +
            std::to_string(index.range_keys()) + "," +
            std::to_string(accesses);
        EXPECT_EQ(struct_line, "btree,6,936,681,249,3620,0,36659");
    }
    {
        long long accesses = 0;
        BPlusTree index([&](int, bool) { ++accesses; });
        RunBtreeOpsFile("traces/idx_range.ops", index);
        std::string err;
        EXPECT_TRUE(index.VerifyInvariants(&err)) << err;
        std::string struct_line =
            "btree," + std::to_string(index.height()) + "," +
            std::to_string(index.node_count()) + "," +
            std::to_string(index.leaf_splits()) + "," +
            std::to_string(index.internal_splits()) + "," +
            std::to_string(index.gets_found()) + "," +
            std::to_string(index.range_keys()) + "," +
            std::to_string(accesses);
        EXPECT_EQ(struct_line, "btree,6,936,681,249,2000,4112,26205");
    }
}
