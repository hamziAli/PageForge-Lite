#pragma once

#include <algorithm>
#include <cstdint>
#include <functional>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

// Every index page touch is reported through this sink as one buffer-pool
// access: sink(page_id, is_write). Real keys live in the structures below;
// the buffer pool only decides which pages count as resident.
using AccessSink = std::function<void(int page, bool write)>;

// ---------------------------------------------------------- Extendible hash
// Bucket holds 4 keys. hash(k) = k; the low global_depth bits pick the
// bucket. Directory is page 0; start at global depth 1 with buckets on
// pages 1 and 2 (local depth 1); next new page ID is 3. Creating the
// starting pages is not counted as accesses.
class ExtendibleHash {
public:
    explicit ExtendibleHash(AccessSink sink) : sink_(std::move(sink)) {
        buckets_[1] = Bucket{{}, 1};
        buckets_[2] = Bucket{{}, 1};
        directory_ = {1, 2};  // index = low 1 bit of the key
    }

    // R directory, R bucket.
    void Get(int key) {
        sink_(0, false);
        int page = BucketPage(key);
        sink_(page, false);
        if (Contains(buckets_[page], key)) ++gets_found_;
    }

    // R directory. If the key exists, W bucket and stop. If there is room,
    // W bucket and stop. Otherwise split and retry from R directory.
    void Insert(int key) {
        while (true) {
            sink_(0, false);  // R directory
            int page = BucketPage(key);
            Bucket& bucket = buckets_[page];
            if (Contains(bucket, key)) {
                sink_(page, true);  // W bucket, nothing changes
                return;
            }
            if (bucket.keys.size() < kBucketCapacity) {
                bucket.keys.push_back(key);
                sink_(page, true);  // W bucket
                return;
            }
            Split(page);  // then retry from R directory
        }
    }

    // R directory. Found: W bucket and remove. Otherwise R bucket.
    // Buckets never merge and the directory never shrinks.
    void Delete(int key) {
        sink_(0, false);
        int page = BucketPage(key);
        Bucket& bucket = buckets_[page];
        auto it = std::find(bucket.keys.begin(), bucket.keys.end(), key);
        if (it != bucket.keys.end()) {
            bucket.keys.erase(it);
            sink_(page, true);
        } else {
            sink_(page, false);
        }
    }

    int global_depth() const { return global_depth_; }
    std::size_t bucket_count() const { return buckets_.size(); }
    long long splits() const { return splits_; }
    long long doublings() const { return doublings_; }
    long long gets_found() const { return gets_found_; }

    // Read-only invariant check for testing (emits no page accesses).
    bool VerifyInvariants(std::string* err = nullptr) const {
        auto fail = [&](const std::string& msg) {
            if (err) *err = msg;
            return false;
        };
        if (global_depth_ < 1 || global_depth_ >= 31) {
            return fail("invalid global_depth");
        }
        std::size_t expected_dir = std::size_t{1} << global_depth_;
        if (directory_.size() != expected_dir) {
            return fail("directory size mismatch");
        }
        std::map<int, std::size_t> ref_counts;
        for (std::size_t i = 0; i < directory_.size(); ++i) {
            int p = directory_[i];
            auto it = buckets_.find(p);
            if (it == buckets_.end()) return fail("dangling directory pointer");
            ++ref_counts[p];
            const Bucket& b = it->second;
            if (b.local_depth < 1 || b.local_depth > global_depth_) {
                return fail("invalid bucket local_depth");
            }
            unsigned mask = (1u << b.local_depth) - 1u;
            for (int key : b.keys) {
                if ((static_cast<unsigned>(key) & mask) != (static_cast<unsigned>(i) & mask)) {
                    return fail("key low bits do not match directory index");
                }
            }
        }
        for (const auto& [page, b] : buckets_) {
            if (b.keys.size() > kBucketCapacity) return fail("bucket overflow");
            std::size_t expected_refs = std::size_t{1} << (global_depth_ - b.local_depth);
            if (ref_counts[page] != expected_refs) {
                return fail("bucket directory reference count mismatch");
            }
        }
        return true;
    }

private:
    static constexpr std::size_t kBucketCapacity = 4;
    struct Bucket {
        std::vector<int> keys;
        int local_depth;
    };

    int BucketPage(int key) const {
        unsigned mask = (global_depth_ >= 32) ? ~0u : ((1u << global_depth_) - 1u);
        return directory_[static_cast<unsigned>(key) & mask];
    }
    static bool Contains(const Bucket& bucket, int key) {
        return std::find(bucket.keys.begin(), bucket.keys.end(), key) !=
               bucket.keys.end();
    }

    // If local depth == global depth, double the directory first (new half
    // copies the old half). New bucket takes the next page ID. Keys whose
    // bit number local_depth (from 0) is 1 move to the new bucket, and
    // directory entries that pointed to the full bucket with that bit set
    // now point to the new bucket. Both buckets get local depth + 1.
    // Access W old bucket, W new bucket, W directory, in that order.
    void Split(int old_page) {
        Bucket& old_bucket = buckets_[old_page];
        int local = old_bucket.local_depth;
        if (local == global_depth_) {
            std::vector<int> doubled = directory_;
            doubled.insert(doubled.end(), directory_.begin(), directory_.end());
            directory_ = std::move(doubled);
            ++global_depth_;
            ++doublings_;
        }
        int new_page = next_page_id_++;
        Bucket new_bucket{{}, local + 1};
        auto bit_set = [&](unsigned value) -> bool {
            return local >= 0 && local < 32 && (((value >> local) & 1u) != 0u);
        };
        std::vector<int> staying;
        for (int key : old_bucket.keys) {
            if (bit_set(static_cast<unsigned>(key))) {
                new_bucket.keys.push_back(key);
            } else {
                staying.push_back(key);
            }
        }
        old_bucket.keys = std::move(staying);
        old_bucket.local_depth = local + 1;
        buckets_[new_page] = std::move(new_bucket);
        for (std::size_t i = 0; i < directory_.size(); ++i) {
            if (directory_[i] == old_page && bit_set(static_cast<unsigned>(i))) {
                directory_[i] = new_page;
            }
        }
        ++splits_;
        sink_(old_page, true);  // W old bucket
        sink_(new_page, true);  // W new bucket
        sink_(0, true);         // W directory
    }

    AccessSink sink_;
    std::map<int, Bucket> buckets_;   // page id -> bucket
    std::vector<int> directory_;      // low-bits index -> bucket page id
    int global_depth_ = 1;
    int next_page_id_ = 3;
    long long splits_ = 0, doublings_ = 0, gets_found_ = 0;
};

// ---------------------------------------------------------- B+tree
// Node holds at most 4 keys. A child is chosen by counting keys <= k
// (separators are copies of the first key of the right leaf, so an equal
// key goes right). Root is an empty leaf on page 1; next new page ID is 2.
// Deletes are lazy: no borrowing or merging.
class BPlusTree {
public:
    explicit BPlusTree(AccessSink sink) : sink_(std::move(sink)) {
        nodes_[1] = Node{true, {}, {}, -1};
    }

    // R every node from the root down to the leaf.
    void Get(int key) {
        int leaf = Descend(key, /*write_leaf=*/false);
        if (Contains(nodes_[leaf], key)) ++gets_found_;
    }

    // R each internal node on the path, W the leaf. If the key exists,
    // stop. If the leaf now has 5 keys, split.
    void Insert(int key) {
        std::vector<int> path;  // internal pages, root first
        int page = root_page_;
        while (!nodes_[page].leaf) {
            sink_(page, false);  // R internal node
            path.push_back(page);
            page = ChildFor(nodes_[page], key);
        }
        sink_(page, true);  // W leaf
        Node& leaf = nodes_[page];
        if (Contains(leaf, key)) return;
        InsertSorted(leaf.keys, key);
        if (leaf.keys.size() < 5) return;

        // Leaf split: left keeps first 3 keys, new right leaf takes the
        // last 2 and the old next-leaf pointer. First key of the right
        // leaf is copied up as the separator. Access W new leaf.
        int new_leaf_page = next_page_id_++;
        Node right{true,
                   {leaf.keys[3], leaf.keys[4]},
                   {},
                   leaf.next_leaf};
        leaf.keys.resize(3);
        leaf.next_leaf = new_leaf_page;
        nodes_[new_leaf_page] = right;
        ++leaf_splits_;
        sink_(new_leaf_page, true);  // W new leaf

        int separator = right.keys[0];
        int left_child = page;
        int right_child = new_leaf_page;

        // Internal steps, bottom-up.
        for (int level = static_cast<int>(path.size()) - 1; level >= 0; --level) {
            int parent_page = path[level];
            sink_(parent_page, true);  // W parent
            Node& parent = nodes_[parent_page];
            int child_index = IndexOf(parent.children, left_child);
            parent.keys.insert(parent.keys.begin() + child_index, separator);
            parent.children.insert(parent.children.begin() + child_index + 1,
                                   right_child);
            if (parent.keys.size() < 5) return;
            // Internal split: left keeps first 2 keys, middle key moves
            // up, new right node takes last 2 keys and matching children.
            // Access W new node, repeat one level up.
            int new_node_page = next_page_id_++;
            Node new_right{false,
                           {parent.keys[3], parent.keys[4]},
                           {parent.children[3], parent.children[4],
                            parent.children[5]},
                           -1};
            separator = parent.keys[2];
            parent.keys.resize(2);
            parent.children.resize(3);
            nodes_[new_node_page] = new_right;
            ++internal_splits_;
            sink_(new_node_page, true);  // W new node
            left_child = parent_page;
            right_child = new_node_page;
        }

        // The root split (or the root was the leaf): create a new root with
        // one key. Its page ID comes last. Access W new root.
        int new_root_page = next_page_id_++;
        nodes_[new_root_page] =
            Node{false, {separator}, {left_child, right_child}, -1};
        root_page_ = new_root_page;
        sink_(new_root_page, true);  // W new root
    }

    // R each internal node, then W the leaf if the key is found, else R.
    void Delete(int key) {
        int page = root_page_;
        while (!nodes_[page].leaf) {
            sink_(page, false);
            page = ChildFor(nodes_[page], key);
        }
        Node& leaf = nodes_[page];
        auto it = std::find(leaf.keys.begin(), leaf.keys.end(), key);
        if (it != leaf.keys.end()) {
            leaf.keys.erase(it);
            sink_(page, true);
        } else {
            sink_(page, false);
        }
    }

    // Go to the leaf for lo like a Get. Count keys from lo to hi inclusive.
    // If every key in the leaf is at most hi and there is a next leaf,
    // R the next leaf and continue. Stop at the first key above hi.
    void RangeScan(int lo, int hi) {
        int page = Descend(lo, /*write_leaf=*/false);
        while (true) {
            const Node& leaf = nodes_[page];
            for (int key : leaf.keys) {
                if (key > hi) return;  // stop at first key above hi
                if (key >= lo) ++range_keys_;
            }
            // Every key in this leaf is at most hi.
            if (leaf.next_leaf == -1) return;
            page = leaf.next_leaf;
            sink_(page, false);  // R next leaf
        }
    }

    int height() const {  // levels; a lone root leaf has height 1
        int h = 1;
        int page = root_page_;
        while (!nodes_.at(page).leaf) {
            page = nodes_.at(page).children[0];
            ++h;
        }
        return h;
    }
    std::size_t node_count() const { return nodes_.size(); }
    long long leaf_splits() const { return leaf_splits_; }
    long long internal_splits() const { return internal_splits_; }
    long long gets_found() const { return gets_found_; }
    long long range_keys() const { return range_keys_; }

    // Read-only invariant check for testing (emits no page accesses).
    bool VerifyInvariants(std::string* err = nullptr) const {
        auto fail = [&](const std::string& msg) {
            if (err) *err = msg;
            return false;
        };
        if (nodes_.find(root_page_) == nodes_.end()) return fail("missing root");
        int leaf_depth = -1;
        std::set<int> reachable_leaves;
        std::function<bool(int, int, bool, int, bool, int)> dfs =
            [&](int page, int depth, bool has_lo, int lo, bool has_hi, int hi) -> bool {
            auto it = nodes_.find(page);
            if (it == nodes_.end()) return fail("missing node page");
            const Node& n = it->second;
            if (n.keys.size() > 4) return fail("node overflow (>4 keys)");
            for (std::size_t i = 1; i < n.keys.size(); ++i) {
                if (n.keys[i - 1] >= n.keys[i]) return fail("unsorted or duplicate keys in node");
            }
            for (int k : n.keys) {
                if (has_lo && k < lo) return fail("key below separator lower bound");
                if (has_hi && k >= hi) return fail("key at/above separator upper bound");
            }
            if (n.leaf) {
                if (!n.children.empty()) return fail("leaf has children");
                if (leaf_depth == -1) leaf_depth = depth;
                else if (leaf_depth != depth) return fail("unbalanced leaf depth");
                reachable_leaves.insert(page);
                return true;
            }
            if (n.children.size() != n.keys.size() + 1) {
                return fail("internal children count != keys + 1");
            }
            for (std::size_t i = 0; i < n.children.size(); ++i) {
                bool child_has_lo = has_lo || (i > 0);
                int child_lo = (i > 0) ? (has_lo ? std::max(lo, n.keys[i - 1]) : n.keys[i - 1]) : lo;
                bool child_has_hi = has_hi || (i < n.keys.size());
                int child_hi = (i < n.keys.size()) ? (has_hi ? std::min(hi, n.keys[i]) : n.keys[i]) : hi;
                if (!dfs(n.children[i], depth + 1, child_has_lo, child_lo, child_has_hi, child_hi)) {
                    return false;
                }
            }
            return true;
        };
        if (!dfs(root_page_, 1, false, 0, false, 0)) return false;
        if (leaf_depth != height()) return fail("height() mismatch");

        // Walk leaf linked list from leftmost leaf and confirm it matches all leaves.
        int cur = root_page_;
        while (!nodes_.at(cur).leaf) cur = nodes_.at(cur).children[0];
        std::set<int> chained_leaves;
        bool has_prev_key = false;
        int prev_key = 0;
        while (cur != -1) {
            if (!chained_leaves.insert(cur).second) return fail("cycle in next_leaf chain");
            const Node& leaf = nodes_.at(cur);
            if (!leaf.leaf) return fail("next_leaf points to non-leaf");
            for (int k : leaf.keys) {
                if (has_prev_key && k <= prev_key) return fail("leaf chain keys not strictly ascending");
                prev_key = k;
                has_prev_key = true;
            }
            cur = leaf.next_leaf;
        }
        if (chained_leaves != reachable_leaves) return fail("next_leaf chain skips leaves");
        return true;
    }

private:
    struct Node {
        bool leaf;
        std::vector<int> keys;
        std::vector<int> children;  // internal only: keys.size() + 1 pages
        int next_leaf;              // leaf only: next leaf page or -1
    };

    static bool Contains(const Node& node, int key) {
        return std::find(node.keys.begin(), node.keys.end(), key) !=
               node.keys.end();
    }
    static void InsertSorted(std::vector<int>& keys, int key) {
        keys.insert(std::lower_bound(keys.begin(), keys.end(), key), key);
    }
    static int IndexOf(const std::vector<int>& pages, int page) {
        return static_cast<int>(
            std::find(pages.begin(), pages.end(), page) - pages.begin());
    }
    // Child chosen by counting keys <= k.
    static int ChildFor(const Node& node, int key) {
        int index = 0;
        for (int k : node.keys) {
            if (k <= key) ++index;
        }
        return node.children[index];
    }
    // R root..leaf (leaf R unless write_leaf). Returns the leaf page.
    int Descend(int key, bool write_leaf) {
        int page = root_page_;
        while (!nodes_[page].leaf) {
            sink_(page, false);
            page = ChildFor(nodes_[page], key);
        }
        sink_(page, write_leaf);
        return page;
    }

    AccessSink sink_;
    std::map<int, Node> nodes_;  // page id -> node
    int root_page_ = 1;
    int next_page_id_ = 2;
    long long leaf_splits_ = 0, internal_splits_ = 0;
    long long gets_found_ = 0, range_keys_ = 0;
};
