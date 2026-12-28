# Local build for the native hostemu port (golden/bench driver).
# The host app build uses patch 0036's aehostemu target in
# shared/cpp/CMakeLists.txt instead.
cmake_minimum_required(VERSION 3.16)
project(hostemu_native CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_library(hostemu STATIC x86_64.cpp pe_pf.cpp)
target_compile_options(hostemu PRIVATE -O2 -Wall)
add_executable(hostemu_cli hostemu_cli.cpp)
target_link_libraries(hostemu_cli PRIVATE hostemu)
