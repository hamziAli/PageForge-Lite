#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "buffer_pool.h"
#include "indexes.h"

// ./index_sim <ops_file> <hash|btree> <frames> <policy> [--dump]
// Prints the structure line, then the buffer pool line. With --dump, every
// page access ("<page_id> <R|W>") is printed first.
int main(int argc, char* argv[]) {
    if (argc != 5 && argc != 6) {
        std::cerr << "usage: ./index_sim <ops_file> <hash|btree> <frames> "
                     "<lru|clock|lru2|arc> [--dump]\n";
        return 1;
    }
    std::string index_type = argv[2];
    int frames = std::stoi(argv[3]);
    bool dump = argc == 6 && std::string(argv[5]) == "--dump";

    std::ifstream in(argv[1]);
    if (!in) {
        std::cerr << "cannot open ops file: " << argv[1] << '\n';
        return 1;
    }

    BufferPool pool(frames, argv[4]);
    std::vector<std::pair<int, bool>> accesses;
    AccessSink sink = [&](int page, bool write) {
        accesses.emplace_back(page, write);
        pool.Access(page, write);
    };

    std::string structure_line;
    if (index_type == "hash") {
        ExtendibleHash index(sink);
        std::string line;
        while (std::getline(in, line)) {
            std::istringstream ss(line);
            char op;
            if (!(ss >> op) || op == '#') continue;
            int key;
            ss >> key;
            if (op == 'I') index.Insert(key);
            else if (op == 'G') index.Get(key);
            else if (op == 'D') index.Delete(key);
            else {
                std::cerr << "unsupported hash op: " << op << '\n';
                return 1;
            }
        }
        std::ostringstream out;
        out << "hash," << index.global_depth() << ',' << index.bucket_count()
            << ',' << index.splits() << ',' << index.doublings() << ','
            << index.gets_found() << ',' << accesses.size();
        structure_line = out.str();
    } else if (index_type == "btree") {
        BPlusTree index(sink);
        std::string line;
        while (std::getline(in, line)) {
            std::istringstream ss(line);
            char op;
            if (!(ss >> op) || op == '#') continue;
            if (op == 'S') {
                int lo, hi;
                ss >> lo >> hi;
                index.RangeScan(lo, hi);
                continue;
            }
            int key;
            ss >> key;
            if (op == 'I') index.Insert(key);
            else if (op == 'G') index.Get(key);
            else if (op == 'D') index.Delete(key);
            else {
                std::cerr << "unsupported btree op: " << op << '\n';
                return 1;
            }
        }
        std::ostringstream out;
        out << "btree," << index.height() << ',' << index.node_count() << ','
            << index.leaf_splits() << ',' << index.internal_splits() << ','
            << index.gets_found() << ',' << index.range_keys() << ','
            << accesses.size();
        structure_line = out.str();
    } else {
        std::cerr << "index type must be hash or btree\n";
        return 1;
    }

    if (dump) {
        for (const auto& [page, write] : accesses) {
            std::cout << page << ' ' << (write ? 'W' : 'R') << '\n';
        }
    }
    std::cout << structure_line << '\n';
    std::cout << pool.SummaryLine() << '\n';
    return 0;
}
