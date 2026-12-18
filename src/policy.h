#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <list>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

// Common replacement-policy interface (brief, Table 1). The buffer pool's
// main loop only ever talks to this interface, so policies are swappable
// without changing the loop.
//
// OnMiss() is an optional hook (default: do nothing). ARC needs it because
// its REPLACE decision and its p adaptation depend on the incoming page
// (whether it is a B1/B2 ghost hit or brand new), and Evict() takes no
// argument. The pool calls OnMiss(page) on every miss, before Evict().
class ReplacementPolicy {
public:
    virtual ~ReplacementPolicy() = default;

    // Called on every access to a resident page, and when a page is loaded.
    virtual void RecordAccess(int page) = 0;
    // Returns the page to remove (the pool is full).
    virtual int Evict() = 0;
    // Forgets a page that was evicted.
    virtual void Remove(int page) = 0;
    // Number of pages the policy tracks as resident.
    virtual std::size_t Size() const = 0;

    // Optional: notified of a miss for `page` before any eviction.
    virtual void OnMiss(int /*page*/) {}
};

// ---------------------------------------------------------------- LRU
// Evict the least recently used page; every access makes a page most recent.
class LruPolicy : public ReplacementPolicy {
public:
    void RecordAccess(int page) override {
        auto it = pos_.find(page);
        if (it != pos_.end()) {
            order_.erase(it->second);
        }
        order_.push_back(page);  // back = most recent
        pos_[page] = std::prev(order_.end());
    }
    int Evict() override {
        if (order_.empty()) throw std::runtime_error("LruPolicy::Evict on empty pool");
        return order_.front();
    }
    void Remove(int page) override {
        auto it = pos_.find(page);
        if (it != pos_.end()) {
            order_.erase(it->second);
            pos_.erase(it);
        }
    }
    std::size_t Size() const override { return order_.size(); }

private:
    std::list<int> order_;  // front = LRU, back = MRU
    std::unordered_map<int, std::list<int>::iterator> pos_;
};

// ---------------------------------------------------------------- Clock
// N frames in a ring, each with a reference bit. A hit sets the bit to 1;
// a loaded page gets bit 1. The hand starts at frame 0 and free frames are
// filled in order 0,1,2,... To evict, move the hand: bit 1 -> clear and
// advance; bit 0 -> that page is the victim. The new page takes that frame
// and the hand moves one step past it.
class ClockPolicy : public ReplacementPolicy {
public:
    explicit ClockPolicy(int frames)
        : frames_(frames), ring_(frames, -1), ref_(frames, 0) {}

    void RecordAccess(int page) override {
        auto it = frame_of_.find(page);
        if (it != frame_of_.end()) {  // hit
            ref_[it->second] = 1;
            return;
        }
        int frame = -1;
        if (pending_frame_ != -1 && ring_[pending_frame_] == -1) {  // frame freed by the last eviction
            frame = pending_frame_;
            pending_frame_ = -1;
        } else {  // fill free frames in order
            pending_frame_ = -1;
            for (int i = 0; i < frames_; ++i) {
                if (ring_[i] == -1) {
                    frame = i;
                    break;
                }
            }
        }
        if (frame == -1) throw std::runtime_error("ClockPolicy::RecordAccess on full pool");
        ring_[frame] = page;
        ref_[frame] = 1;
        frame_of_[page] = frame;
        ++size_;
    }

    int Evict() override {
        if (size_ == 0) throw std::runtime_error("ClockPolicy::Evict on empty pool");
        while (true) {
            if (ref_[hand_] == 1) {
                ref_[hand_] = 0;
                hand_ = (hand_ + 1) % frames_;
            } else {
                int victim = ring_[hand_];
                pending_frame_ = hand_;
                hand_ = (hand_ + 1) % frames_;  // hand moves past the new page
                return victim;
            }
        }
    }

    void Remove(int page) override {
        auto it = frame_of_.find(page);
        if (it != frame_of_.end()) {
            ring_[it->second] = -1;
            ref_[it->second] = 0;
            frame_of_.erase(it);
            --size_;
        }
    }

    std::size_t Size() const override { return size_; }

private:
    int frames_;
    std::vector<int> ring_;
    std::vector<int> ref_;
    std::unordered_map<int, int> frame_of_;
    int hand_ = 0;
    int pending_frame_ = -1;
    std::size_t size_ = 0;
};

// ---------------------------------------------------------------- LRU-2
// Keep the last 2 access times of each resident page. Time is the 0-based
// line number in the trace; because RecordAccess is called exactly once per
// access, an internal counter reproduces that numbering. Pages with fewer
// than 2 accesses are evicted first, earliest first access first. Otherwise
// evict the page whose second most recent access is the oldest. History is
// deleted when a page is evicted (Remove).
class Lru2Policy : public ReplacementPolicy {
public:
    void RecordAccess(int page) override {
        History& h = history_[page];
        h.times.push_back(now_++);
        if (h.times.size() > 2) h.times.erase(h.times.begin());
        if (h.count < 2) ++h.count;
    }

    int Evict() override {
        if (history_.empty()) throw std::runtime_error("Lru2Policy::Evict on empty pool");
        int victim = -1;
        long long best_key = 0;
        bool best_single = false;
        for (const auto& [page, h] : history_) {
            bool single = h.count < 2;
            // For single-access pages this is the first access time; for
            // others it is the second most recent access time.
            long long key = h.times.front();
            if (victim == -1 || (single && !best_single) ||
                (single == best_single && key < best_key)) {
                victim = page;
                best_key = key;
                best_single = single;
            }
        }
        return victim;
    }

    void Remove(int page) override { history_.erase(page); }
    std::size_t Size() const override { return history_.size(); }

private:
    struct History {
        std::vector<long long> times;  // last (up to) 2 access times
        int count = 0;                 // capped at 2
    };
    std::unordered_map<int, History> history_;
    long long now_ = 0;
};

// ---------------------------------------------------------------- ARC
// Megiddo & Modha's Adaptive Replacement Cache with c = frames, p = 0 at
// the start, resident lists T1/T2 and ghost lists B1/B2 (page IDs only).
// Lists are kept LRU (front) -> MRU (back). p is a decimal (double).
//
// Case I   (hit in T1/T2): move page to MRU of T2.        [RecordAccess]
// Case II  (hit in B1): p += max(|B2|/|B1|, 1), cap c; REPLACE; page -> MRU T2.
// Case III (hit in B2): p -= max(|B1|/|B2|, 1), floor 0; REPLACE; page -> MRU T2.
// Case IV  (nowhere): ghost-list housekeeping, REPLACE if needed, page -> MRU T1.
//
// p adaptation and ghost housekeeping happen in OnMiss (they must precede
// REPLACE); REPLACE itself is Evict(); the final list move is RecordAccess.
// A page leaving T1/T2 into a ghost list, and a page dropped when
// |T1| = c with B1 empty, each count as the one eviction the pool records
// for that miss. Deleting a ghost entry is not an eviction.
class ArcPolicy : public ReplacementPolicy {
public:
    explicit ArcPolicy(int frames) : c_(frames) {}

    void OnMiss(int page) override {
        incoming_ = page;
        if (In(B1, page)) {  // Case II
            double delta = std::max(
                static_cast<double>(B2.size()) / static_cast<double>(B1.size()), 1.0);
            p_ = std::min(static_cast<double>(c_), p_ + delta);
        } else if (In(B2, page)) {  // Case III
            double delta = std::max(
                static_cast<double>(B1.size()) / static_cast<double>(B2.size()), 1.0);
            p_ = std::max(0.0, p_ - delta);
        } else {  // Case IV housekeeping (paper, step IV.i / IV.ii)
            std::size_t l1 = T1.size() + B1.size();
            std::size_t total = l1 + T2.size() + B2.size();
            if (l1 == static_cast<std::size_t>(c_)) {
                if (T1.size() < static_cast<std::size_t>(c_) && !B1.empty()) {
                    Erase(B1, B1.front());  // delete LRU page of B1
                }
                // else |T1| = c and B1 empty: Evict() drops LRU of T1.
            } else if (l1 < static_cast<std::size_t>(c_) &&
                       total >= static_cast<std::size_t>(c_)) {
                if (total == static_cast<std::size_t>(2 * c_) && !B2.empty()) {
                    Erase(B2, B2.front());  // delete LRU page of B2
                }
            }
        }
    }

    int Evict() override {
        if (T1.empty() && T2.empty()) {
            throw std::runtime_error("ArcPolicy::Evict on empty pool");
        }
        bool ghost_hit = In(B1, incoming_) || In(B2, incoming_);
        // Case IV drop: |T1| = c and B1 empty -> LRU of T1 is dropped
        // outright (not moved to a ghost list). Counts as an eviction.
        if (!ghost_hit && T1.size() == static_cast<std::size_t>(c_) && B1.empty()) {
            int victim = T1.front();
            Erase(T1, victim);
            return victim;
        }
        // REPLACE(incoming): evict LRU of T1 to MRU of B1 if |T1| >= 1 and
        // (|T1| > p, or incoming is in B2 and |T1| == p); otherwise evict
        // LRU of T2 to MRU of B2.
        bool from_t1 = !T1.empty() &&
                       (static_cast<double>(T1.size()) > p_ ||
                        (In(B2, incoming_) &&
                         std::fabs(static_cast<double>(T1.size()) - p_) < 1e-9));
        if (from_t1 || T2.empty()) {
            int victim = T1.front();
            Erase(T1, victim);
            PushMru(B1, victim);
            return victim;
        }
        int victim = T2.front();
        Erase(T2, victim);
        PushMru(B2, victim);
        return victim;
    }

    void RecordAccess(int page) override {
        if (In(T1, page) || In(T2, page)) {  // Case I
            Erase(T1, page);
            Erase(T2, page);
            PushMru(T2, page);
        } else if (In(B1, page) || In(B2, page)) {  // Case II / III fetch
            Erase(B1, page);
            Erase(B2, page);
            PushMru(T2, page);
        } else {  // Case IV: brand-new page enters at MRU of T1
            PushMru(T1, page);
        }
    }

    void Remove(int page) override {
        // Evict() has already moved the victim to a ghost list (or dropped
        // it), so there is normally nothing resident left to forget. Erase
        // defensively in case Remove is ever called on a resident page.
        Erase(T1, page);
        Erase(T2, page);
    }

    std::size_t Size() const override { return T1.size() + T2.size(); }

    double p() const { return p_; }
    std::size_t t1_size() const { return T1.size(); }
    std::size_t t2_size() const { return T2.size(); }
    std::size_t b1_size() const { return B1.size(); }
    std::size_t b2_size() const { return B2.size(); }

private:
    using List = std::list<int>;
    List T1, T2, B1, B2;
    int c_;
    double p_ = 0.0;
    int incoming_ = -1;
    std::unordered_map<int, List::iterator> pos_;  // page -> node in its list
    std::unordered_map<int, List*> owner_;         // page -> which list

    bool In(List& list, int page) const {
        auto it = owner_.find(page);
        return it != owner_.end() && it->second == &list;
    }
    void PushMru(List& list, int page) {
        list.push_back(page);
        pos_[page] = std::prev(list.end());
        owner_[page] = &list;
    }
    void Erase(List& list, int page) {
        if (!In(list, page)) return;
        list.erase(pos_[page]);
        pos_.erase(page);
        owner_.erase(page);
    }
};

inline std::unique_ptr<ReplacementPolicy> MakePolicy(const std::string& name,
                                                     int frames) {
    if (frames < 1) throw std::invalid_argument("frames must be >= 1");
    if (name == "lru") return std::make_unique<LruPolicy>();
    if (name == "clock") return std::make_unique<ClockPolicy>(frames);
    if (name == "lru2") return std::make_unique<Lru2Policy>();
    if (name == "arc") return std::make_unique<ArcPolicy>(frames);
    throw std::invalid_argument("unknown policy: " + name);
}
