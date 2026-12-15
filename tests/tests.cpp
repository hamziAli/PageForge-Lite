// Plain-assert tests (GoogleTest is not installed in this environment;
// the brief allows STL + GoogleTest, and these checks need neither).
// Expected values are from the brief: Table 5 (tiny.trace, 3 frames) and
// the tiny index structure lines.
#include <cassert>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

#include "../src/buffer_pool.h"
#include "../src/indexes.h"

namespace {

void CheckEq(const std::string& got, const std::string& want,
             const std::string& what) {
    if (got != want) {
        std::cerr << "FAIL " << what << ": got " << got << ", want " << want
                  << '\n';
        std::exit(1);
    }
    std::cout << "ok " << what << " = " << got << '\n';
}

void TestTinyTrace() {
    // 1R 2R 3W 1R 4R 2R 5W 1R 2R 3R 4W 5R 1R 6R 2R 1W 3R 7R 1R 2R 3R 4R 5R 1R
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
        CheckEq(pool.SummaryLine(), want, "tiny.trace " + policy);
    }
}

void TestTinyHash() {
    // Real instructor ops: I 4,8,12,16,20,1,3  G 12  G 5  D 8  G 8
    long long accesses = 0;
    ExtendibleHash index([&](int, bool) { ++accesses; });
    for (int k : {4, 8, 12, 16, 20, 1, 3}) index.Insert(k);
    index.Get(12);
    index.Get(5);
    index.Delete(8);
    index.Get(8);
    std::string got = "hash," + std::to_string(index.global_depth()) + "," +
                      std::to_string(index.bucket_count()) + "," +
                      std::to_string(index.splits()) + "," +
                      std::to_string(index.doublings()) + "," +
                      std::to_string(index.gets_found()) + "," +
                      std::to_string(accesses);
    CheckEq(got, "hash,3,4,2,2,1,30", "idx_tiny_hash structure");
}

void TestTinyBtree() {
    // Real instructor ops: I 1..17, G 9, S 5 12, D 6, G 6
    long long accesses = 0;
    BPlusTree index([&](int, bool) { ++accesses; });
    for (int k = 1; k <= 17; ++k) index.Insert(k);
    index.Get(9);
    index.RangeScan(5, 12);
    index.Delete(6);
    index.Get(6);
    std::string got = "btree," + std::to_string(index.height()) + "," +
                      std::to_string(index.node_count()) + "," +
                      std::to_string(index.leaf_splits()) + "," +
                      std::to_string(index.internal_splits()) + "," +
                      std::to_string(index.gets_found()) + "," +
                      std::to_string(index.range_keys()) + "," +
                      std::to_string(accesses);
    CheckEq(got, "btree,3,9,5,1,1,8,56", "idx_tiny_btree structure");
}

}  // namespace

int main() {
    TestTinyTrace();
    TestTinyHash();
    TestTinyBtree();
    std::cout << "all tests passed\n";
    return 0;
}
