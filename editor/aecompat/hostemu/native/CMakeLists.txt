# Local build for the native hostemu port (golden/bench driver) and
# standalone iOS static-library preparation.
#
# Host app integration is NOT this file: patch 0036 adds the Android
# aehostemu SHARED target to shared/cpp/CMakeLists.txt, and patch
# 0042 compiles ae_hostemu/{x86_64,pe_pf}.cpp + ae_hostemu_jni.cpp
# into the iOS AmEngine framework (per-source -fexceptions/-frtti,
# because AmEngine globally uses -fno-exceptions/-fno-rtti) and adds
# _Java_app_absentmotion_aecompat_* to ios/native/exports.txt.
# This file mirrors those flags so the same sources can also be
# built as a standalone static library, e.g.:
#   cmake -S . -B build-ios -DCMAKE_SYSTEM_NAME=iOS \
#         -DCMAKE_OSX_ARCHITECTURES=arm64 \
#         -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0
# Pure interpreter: guest bytes are data only, no JIT / W+X pages.
cmake_minimum_required(VERSION 3.16)
project(hostemu_native CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(hostemu STATIC x86_64.cpp pe_pf.cpp)
target_include_directories(hostemu PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
# Exceptions/RTTI are required (UnsupportedOpcode/Trap are C++
# exceptions); hidden visibility matches the host targets.
target_compile_options(hostemu PRIVATE
    -O2 -Wall -fexceptions -frtti -fvisibility=hidden)
set_target_properties(hostemu PROPERTIES
    OUTPUT_NAME aehostemu
    POSITION_INDEPENDENT_CODE ON)

if(CMAKE_SYSTEM_NAME STREQUAL "iOS")
    # Static archive for linking into AmEngine / the app binary.
    # No JNI bridge here: on iOS the Kotlin/Native side reaches the
    # Java_* symbols through the host's jni_shim (patch 0042).
    if(NOT CMAKE_OSX_ARCHITECTURES)
        set_target_properties(hostemu PROPERTIES
            OSX_ARCHITECTURES arm64)
    endif()
    if(NOT CMAKE_OSX_DEPLOYMENT_TARGET)
        set_target_properties(hostemu PROPERTIES
            OSX_DEPLOYMENT_TARGET 14.0)
    endif()
else()
    add_executable(hostemu_cli hostemu_cli.cpp)
    target_link_libraries(hostemu_cli PRIVATE hostemu)
endif()
