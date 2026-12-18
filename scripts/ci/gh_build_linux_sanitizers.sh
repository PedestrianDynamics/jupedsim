#!/bin/bash
# SPDX-License-Identifier: LGPL-3.0-or-later
# Runs the C++ and Rust unit tests with the address and undefined behavior
# sanitizers. A debug build, so that assert() is checked as well.
set -ex
# Clang links the shared sanitizer runtime (-shared-libasan), which is not on the loader's path.
if [[ "${CC}" == clang* ]]; then
    runtime_dir=$(dirname "$("${CC}" --rtlib=compiler-rt -print-libgcc-file-name)")
    export LD_LIBRARY_PATH="${runtime_dir}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
fi
cmake -S . -B build -DBUILD_TESTS=ON -DBUILD_WITH_SANITIZERS=ON -DUSE_IPO=OFF -DCMAKE_BUILD_TYPE=Debug
cmake --build build --target unittests --parallel "$(nproc)"
