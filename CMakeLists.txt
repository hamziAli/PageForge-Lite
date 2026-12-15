cmake_minimum_required(VERSION 3.16)
project(PageForgeLite CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_compile_options(-Wall -Wextra)

option(PAGEFORGE_ASAN "Build with AddressSanitizer" OFF)
if(PAGEFORGE_ASAN)
  add_compile_options(-fsanitize=address -fno-omit-frame-pointer -g)
  add_link_options(-fsanitize=address)
endif()

add_executable(sim src/sim.cpp)
add_executable(index_sim src/index_sim.cpp)
add_executable(pageforge_tests tests/tests.cpp)

enable_testing()
add_test(NAME pageforge_tests COMMAND pageforge_tests)
