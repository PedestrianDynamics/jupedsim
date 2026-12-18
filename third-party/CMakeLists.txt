# The vendored projects are added as SYSTEM, so that warnings from their headers
# do not count in project code, and with EXCLUDE_FROM_ALL, so that only the
# targets the project links are built.

################################################################################
# libfmt
################################################################################
set(FMT_INSTALL OFF)
add_subdirectory(fmt SYSTEM EXCLUDE_FROM_ALL)

################################################################################
# boost
################################################################################
# GLOBAL: CGAL and the project link Boost::boost from other directories.
find_package(Boost 1.91
    REQUIRED
    CONFIG
    GLOBAL
    NO_DEFAULT_PATH
    PATHS
    ${CMAKE_CURRENT_SOURCE_DIR}/boost-1.91.0
)

################################################################################
# CGAL
################################################################################
# Silence CGAL CMake warning. No example data for CGAL will be loaded anyways
set(CGAL_DATA_DIR "none")
set(WITH_CGAL_ImageIO OFF)
set(WITH_CGAL_Qt5 OFF)
set(CGAL_DISABLE_GMP ON)
find_package(CGAL 6.1.2
    REQUIRED
    CONFIG
    NO_DEFAULT_PATH
    PATHS
    ${CMAKE_CURRENT_SOURCE_DIR}/cgal
)

################################################################################
# pybind11 (uses the Python found by the top-level CMakeLists.txt)
################################################################################
set(PYBIND11_SIMPLE_GIL_MANAGEMENT ON)
add_subdirectory(pybind11 SYSTEM EXCLUDE_FROM_ALL)

################################################################################
# Googletest
################################################################################
if(BUILD_TESTS)
    add_subdirectory(googletest SYSTEM EXCLUDE_FROM_ALL)
endif()

################################################################################
# Googlebenchmarks
################################################################################
if(BUILD_BENCHMARKS)
    set(BENCHMARK_ENABLE_TESTING OFF)
    set(BENCHMARK_ENABLE_INSTALL OFF)
    set(BENCHMARK_ENABLE_WERROR OFF)
    set(BENCHMARK_INSTALL_DOCS OFF)
    add_subdirectory(benchmark SYSTEM EXCLUDE_FROM_ALL)
endif()

################################################################################
# Perfetto SDK
################################################################################

add_library(perfetto STATIC perfetto/perfetto.cc)
target_include_directories(perfetto SYSTEM PUBLIC perfetto)
target_compile_features(perfetto PUBLIC cxx_std_17)

if(MSVC)
    # The perfetto library contains many symbols, so it needs the big object
    # format.
    target_compile_options(perfetto PRIVATE /bigobj)
endif()
if(WIN32)
    # Winsock symbols (e.g. accept) are provided by ws2_32 on Windows.
    target_link_libraries(perfetto PUBLIC ws2_32)
    # Disable legacy features in windows.h.
    target_compile_definitions(perfetto PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX)
endif()


################################################################################
# Corrosion (Rust/CMake integration)
################################################################################
if(APPLE AND CMAKE_OSX_ARCHITECTURES)
    list(LENGTH CMAKE_OSX_ARCHITECTURES _cnt)
    if(_cnt GREATER 1)
        message(FATAL_ERROR
            "Multi-arch builds are not supprted by rust, "
            "please set a single architecture target. "
            "Currently set: CMAKE_OSX_ARCHITECTURES=\"${CMAKE_OSX_ARCHITECTURES}\""
        )
    endif()
    if(CMAKE_OSX_ARCHITECTURES STREQUAL "x86_64")
        set(Rust_CARGO_TARGET "x86_64-apple-darwin")
    elseif(CMAKE_OSX_ARCHITECTURES STREQUAL "arm64")
        set(Rust_CARGO_TARGET "aarch64-apple-darwin")
    else()
        message(
            FATAL_ERROR
            "Unknown architecture provided: "
            "CMAKE_OSX_ARCHITECTURES=\"${CMAKE_OSX_ARCHITECTURES}\"")
    endif()
endif()
add_subdirectory(corrosion)

