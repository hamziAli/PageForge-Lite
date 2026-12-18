#pragma once

#include <iomanip>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>

#include "policy.h"

// Simulated buffer pool: only page IDs and dirty flags are tracked.
// The main loop is identical for every policy.
class BufferPool {
public:
    BufferPool(int frames, const std::string& policy_name)
        : frames_(frames),
          policy_name_(policy_name),
          policy_(MakePolicy(policy_name, frames)) {}

    // One page access. `write` marks the page dirty, on a hit or on load.
    void Access(int page, bool write) {
        if (resident_.count(page)) {
            ++hits_;
            if (write) dirty_[page] = true;
            policy_->RecordAccess(page);
            return;
        }
        ++misses_;
        policy_->OnMiss(page);  // ARC adaptation; no-op for other policies
        if (static_cast<int>(policy_->Size()) >= frames_) {
            int victim = policy_->Evict();
            ++evictions_;
            auto dit = dirty_.find(victim);
            if (dit != dirty_.end()) {
                if (dit->second) ++writebacks_;  // dirty victim flushed
                dirty_.erase(dit);
            }
            resident_.erase(victim);
            policy_->Remove(victim);
        }
        resident_.insert(page);
        dirty_[page] = write;
        policy_->RecordAccess(page);
    }

    int frames() const { return frames_; }
    long long hits() const { return hits_; }
    long long misses() const { return misses_; }
    long long evictions() const { return evictions_; }
    long long writebacks() const { return writebacks_; }
    std::size_t resident_count() const { return resident_.size(); }
    double hit_ratio() const {
        return (hits_ + misses_) == 0
                   ? 0.0
                   : static_cast<double>(hits_) / (hits_ + misses_);
    }

    // "<policy>,<frames>,<hits>,<misses>,<evictions>,<writebacks>,<hit_ratio>"
    // Pages left in the pool at the end are not flushed or counted.
    std::string SummaryLine() const {
        std::ostringstream out;
        out << policy_name_ << ',' << frames_ << ',' << hits_ << ',' << misses_
            << ',' << evictions_ << ',' << writebacks_ << ',' << std::fixed
            << std::setprecision(4) << hit_ratio();
        return out.str();
    }

private:
    int frames_;
    std::string policy_name_;
    std::unique_ptr<ReplacementPolicy> policy_;
    std::unordered_set<int> resident_;
    std::unordered_map<int, bool> dirty_;
    long long hits_ = 0, misses_ = 0, evictions_ = 0, writebacks_ = 0;
};
