#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "buffer_pool.h"

// ./sim <trace_file> <frames> <policy>   policy = lru|clock|lru2|arc
// Prints exactly one line:
// <policy>,<frames>,<hits>,<misses>,<evictions>,<writebacks>,<hit_ratio>
int main(int argc, char* argv[]) {
    if (argc != 4) {
        std::cerr << "usage: ./sim <trace_file> <frames> <lru|clock|lru2|arc>\n";
        return 1;
    }
    std::ifstream in(argv[1]);
    if (!in) {
        std::cerr << "cannot open trace file: " << argv[1] << '\n';
        return 1;
    }
    int frames = std::stoi(argv[2]);
    BufferPool pool(frames, argv[3]);

    std::string line;
    while (std::getline(in, line)) {
        std::istringstream ss(line);
        std::string first;
        if (!(ss >> first)) continue;      // blank line
        if (first[0] == '#') continue;     // comment
        char rw = 'R';
        ss >> rw;
        pool.Access(std::stoi(first), rw == 'W' || rw == 'w');
    }
    std::cout << pool.SummaryLine() << '\n';
    return 0;
}
