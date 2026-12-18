#include <exception>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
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
    try {
        std::size_t pos = 0;
        std::string frames_arg(argv[2]);
        int frames = std::stoi(frames_arg, &pos);
        if (pos != frames_arg.size()) {
            throw std::invalid_argument("invalid frames count: " + frames_arg);
        }
        BufferPool pool(frames, argv[3]);

        std::string line;
        long long line_no = 0;
        while (std::getline(in, line)) {
            ++line_no;
            std::istringstream ss(line);
            std::string first;
            if (!(ss >> first)) continue;      // blank line
            if (first[0] == '#') continue;     // comment
            std::size_t id_pos = 0;
            int page = std::stoi(first, &id_pos);
            if (id_pos != first.size()) {
                throw std::invalid_argument("invalid page id on line " +
                                            std::to_string(line_no));
            }
            char rw = 'R';
            if (ss >> rw) {
                if (rw != 'R' && rw != 'r' && rw != 'W' && rw != 'w') {
                    throw std::invalid_argument("invalid access mode on line " +
                                                std::to_string(line_no));
                }
            }
            pool.Access(page, rw == 'W' || rw == 'w');
        }
        std::cout << pool.SummaryLine() << '\n';
    } catch (const std::exception& e) {
        std::cerr << "error: " << e.what() << '\n';
        return 1;
    }
    return 0;
}
