################################################################################
# Project setup
################################################################################
cmake_minimum_required(VERSION 3.22 FATAL_ERROR)
project(JuPedSim VERSION 2.0.0 LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_MODULE_PATH "${PROJECT_SOURCE_DIR}/cmake_modules")

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

include(helper_functions)

print_var(PROJECT_VERSION)

set(default_build_type "Release")
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  message(STATUS "Setting build type to '${default_build_type}' as none was specified.")
  set(CMAKE_BUILD_TYPE "${default_build_type}" CACHE
      STRING "Choose the type of build." FORCE)
endif()

set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${PROJECT_BINARY_DIR}/lib)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${PROJECT_BINARY_DIR}/lib)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${PROJECT_BINARY_DIR}/bin)

check_prefix_path()

################################################################################
# Optional features
################################################################################
set(WERROR OFF CACHE BOOL "Build with -Werror enabled. Not supported on Windows")
print_var(WERROR)

set(BUILD_TESTS OFF CACHE BOOL "Build tests")
print_var(BUILD_TESTS)

set(BUILD_WITH_SANITIZERS OFF CACHE BOOL
  "Build with address and undefined-behavior sanitizers. Linux / macOS only.")
print_var(BUILD_WITH_SANITIZERS)
if(BUILD_WITH_SANITIZERS AND WIN32)
    message(FATAL_ERROR "Sanitizer builds are not supported on Windows")
endif()

set(BUILD_BENCHMARKS OFF CACHE BOOL "Build micro benchmark")
print_var(BUILD_BENCHMARKS)

set(BUILD_TOOLS OFF CACHE BOOL "Build CLI tools")
print_var(BUILD_TOOLS)

set(USE_IPO ON CACHE BOOL "Build with interprocedural optimization (LTO) where supported")
print_var(USE_IPO)

set(BUILD_WEBSITE OFF CACHE BOOL "Build the website (jupedsim.org/) with Sphinx")
if(DEFINED BUILD_SITE)
    message(WARNING "BUILD_SITE was renamed to BUILD_WEBSITE; the website targets are off until you configure with -DBUILD_WEBSITE=ON (and -UBUILD_SITE)")
endif()
print_var(BUILD_WEBSITE)

set(WITH_FORMAT OFF CACHE BOOL "Create format tools")
print_var(WITH_FORMAT)
if(WITH_FORMAT AND WIN32)
    message(FATAL_ERROR "Format target not supported on Windows")
endif()

set(WITH_TIDY OFF CACHE BOOL "Create clang-tidy targets (check-tidy, tidy-fix, check-includes, includes-fix)")
print_var(WITH_TIDY)
if(WITH_TIDY AND WIN32)
    message(FATAL_ERROR "clang-tidy targets not supported on Windows")
endif()
# clang-tidy only sees translation units in the compile database: tests, tools and
# benchmarks must be configured, or check-tidy skips them and tidy-fix leaves them behind.
# Normal variables shadow the cache, so turning WITH_TIDY off restores the cached choice.
if(WITH_TIDY)
    foreach(tidy-option BUILD_TESTS BUILD_TOOLS BUILD_BENCHMARKS)
        if(NOT ${tidy-option})
            message(STATUS "WITH_TIDY=ON enables ${tidy-option} so its sources are checked")
            set(${tidy-option} ON)
        endif()
    endforeach()
endif()

################################################################################
# Compilation flags
################################################################################
# Note: Setting global compile flags via CMAKE_CXX_FLAGS has the drawback that
#       generator expressions cannot be used. This leads to all kind of
#       conditional adding of flags. It is generally preferable to use generator
#       expressions.
#
# WARNING: Do not break the lines, each option has to be on its own line or
#          CMake will enclose multiple flags in '' which the compiler then
#          treats as a single flag and does not understand.
add_library(project_options INTERFACE)
target_compile_options(project_options INTERFACE
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>,$<BOOL:${WERROR}>>:-Werror>
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-Wall>
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-Wextra>
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-fdiagnostics-color=always>
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-fPIC>
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-fno-omit-frame-pointer>
     # No fused multiply-add: contracting a*b+c caused CGAL's shortest paths algorithm to take
    # a wrong route at least on arm64 (Apple M processors) with all compilers. Disabling FMA
    # does not show any efficiency difference on either arm64 or x86 in our limited tests.
    $<$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>:-ffp-contract=off>
    $<$<CXX_COMPILER_ID:MSVC>:/W2>
    $<$<CXX_COMPILER_ID:MSVC>:/EHsc>
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-fsanitize=address,undefined>
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-fno-optimize-sibling-calls>
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>,$<CXX_COMPILER_ID:GNU>>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-fno-sanitize-recover=all>
    # CGAL casts the records of its arrangements to derived classes that were never constructed,
    # which the vptr check reports. Clang leaves out the checks in CGAL's headers at compile time.
    # GCC cannot: there the check is recoverable, so that the suppressions file leaves out CGAL's
    # types at runtime, and the unittests target makes every other error fatal (halt_on_error).
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-fsanitize-ignorelist=${PROJECT_SOURCE_DIR}/libsimulator/test/ubsan-ignorelist.txt>
    $<$<AND:$<CXX_COMPILER_ID:GNU>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-fsanitize-recover=vptr>
    $<$<AND:$<OR:$<CXX_COMPILER_ID:Clang>,$<CXX_COMPILER_ID:AppleClang>>,$<BOOL:${BUILD_WITH_SANITIZERS}>>:-shared-libasan>
)

# Compile the sources of each target in parallel with MSVC, for all targets
# including the vendored dependencies. Visual Studio builds the targets
# themselves one after another unless the build is started with -j.
add_compile_options($<$<COMPILE_LANG_AND_ID:CXX,MSVC>:/MP> $<$<COMPILE_LANG_AND_ID:C,MSVC>:/MP>)

################################################################################
# Dependencies
################################################################################
add_subdirectory(third-party)

################################################################################
# Interprocedural optimization
################################################################################
# Note: Placed after add_subdirectory(third-party) so that these variables
# do not put the vendored dependencies under LTO as well.
if(USE_IPO)
    include(CheckIPOSupported)
    # LANGUAGES CXX is required: vendored dependencies enable C, and checking
    # every enabled language would report IPO as unsupported for this project.
    check_ipo_supported(RESULT IPO_SUPPORTED OUTPUT IPO_NOT_SUPPORTED_REASON LANGUAGES CXX)
    if(NOT IPO_SUPPORTED)
        message(STATUS "IPO unavailable: ${IPO_NOT_SUPPORTED_REASON}")
    endif()
    set(CMAKE_INTERPROCEDURAL_OPTIMIZATION ${IPO_SUPPORTED})
    set(CMAKE_INTERPROCEDURAL_OPTIMIZATION_DEBUG OFF)
endif()

################################################################################
# VCS info
################################################################################
find_package(Git QUIET)
find_program(GIT_SCM git DOC "Git version control")
mark_as_advanced(GIT_SCM)
find_file(GITDIR NAMES .git PATHS ${PROJECT_SOURCE_DIR} NO_DEFAULT_PATH)
if (GIT_SCM AND GITDIR)
    # the commit's SHA1, and whether the building workspace was dirty or not
    execute_process(COMMAND
        "${GIT_EXECUTABLE}" --no-pager describe --match=Nevermatch --tags --always --dirty
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_VARIABLE GIT_SHA1
    ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)
    execute_process(
    COMMAND "${GIT_EXECUTABLE}" rev-parse --abbrev-ref HEAD
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_VARIABLE GIT_BRANCH
    OUTPUT_STRIP_TRAILING_WHITESPACE
    )

    execute_process(COMMAND
    "${GIT_EXECUTABLE}" log -1 --format=%ad --date=local
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_VARIABLE GIT_DATE
    ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)

  execute_process(COMMAND
    "${GIT_EXECUTABLE}" describe --tags --abbrev=0
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_VARIABLE GIT_TAG
    ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)

    execute_process(COMMAND
    "${GIT_EXECUTABLE}" log -1 --format=%s
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_VARIABLE GIT_COMMIT_SUBJECT
    ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)
    # remove # from subject
    string(REGEX REPLACE "[\#\"]+"
       "" GIT_COMMIT_SUBJECT
       ${GIT_COMMIT_SUBJECT})
else()
    message(STATUS "Not in a git repo")
    set(GIT_SHA1 "UNKNOWN")
    set(GIT_DATE "UNKNOWN")
    set(GIT_COMMIT_SUBJECT "UNKNOWN")
    set(GIT_BRANCH "UNKNOWN")
    set(GIT_TAG "UNKNOWN")
endif()

add_library(git-info INTERFACE)
target_compile_definitions(git-info INTERFACE
    GIT_COMMIT_HASH="${GIT_SHA1}"
    GIT_COMMIT_DATE="${GIT_DATE}"
    GIT_TAG="${GIT_TAG}"
    GIT_COMMIT_SUBJECT="${GIT_COMMIT_SUBJECT}"
    GIT_BRANCH="${GIT_BRANCH}"
)
configure_file(cmake_templates/build_info.hpp.in ${PROJECT_BINARY_DIR}/generated/build_info/build_info.hpp @ONLY)
add_library(build_info INTERFACE)
target_include_directories(build_info INTERFACE
    ${PROJECT_BINARY_DIR}/generated/build_info
)
if(UNIX)
    configure_file(cmake_templates/unix_env.in ${PROJECT_BINARY_DIR}/environment @ONLY)
endif()

################################################################################
# Testing
################################################################################
if(BUILD_TESTS)
    if(UNIX)
        set(pytest-wrapper-in ${PROJECT_SOURCE_DIR}/cmake_templates/run-pythontests.unix.in)
        set(pytest-wrapper-out ${PROJECT_BINARY_DIR}/run-pythontests)
    else()
        set(pytest-wrapper-in ${PROJECT_SOURCE_DIR}/cmake_templates/run-pythontests.windows.in)
        set(pytest-wrapper-out ${PROJECT_BINARY_DIR}/run-pythontests.cmd)
    endif()
    configure_file(
        ${pytest-wrapper-in}
        ${pytest-wrapper-out}
        @ONLY
    )
    set(tests_dependency_list pythontests unittests scripttests)
    if(UNIX)
        # The tooling tests shell out to git and rsync and create symlinks.
        list(APPEND tests_dependency_list websitetoolingtests)
    endif()
    add_custom_target(tests
        DEPENDS ${tests_dependency_list}
    )
    add_custom_target(pythontests
        COMMENT "Running system tests"
        COMMAND ${pytest-wrapper-out} -vv -s
                --basetemp=${PROJECT_BINARY_DIR}/pythontests-out
                --junit-xml=result-pythontests.xml
        DEPENDS pyjupedsim pyjupedsim_stubs
        USES_TERMINAL
    )
    # jps_website_tooling (jupedsim.org/tools) does not import jupedsim: no
    # dependency on the bindings. pytest reads jupedsim.org/tools/pyproject.toml
    # (pythonpath = ["."]), so the package needs no install.
    add_custom_target(websitetoolingtests
        COMMENT "Running jps_website_tooling tests"
        COMMAND ${Python_EXECUTABLE} -m pytest ${PROJECT_SOURCE_DIR}/jupedsim.org/tools/tests
                -q --basetemp=${PROJECT_BINARY_DIR}/websitetoolingtests-out
                --junit-xml=result-websitetoolingtests.xml
        USES_TERMINAL
    )
    add_custom_target(scripttests
        COMMENT "Running script self-tests"
        COMMAND ${Python_EXECUTABLE} ${PROJECT_SOURCE_DIR}/scripts/dxf2wkt.py --selftest
        USES_TERMINAL
    )
    set(unittests_dependency_list libsimulator-unittests libfloorfield-unittests)
    add_custom_target(unittests
        DEPENDS ${unittests_dependency_list}
    )
    add_custom_target(libsimulator-unittests
        COMMENT "Running unit tests"
        # Only takes effect in sanitizer builds with GCC, see -fsanitize-recover=vptr.
        COMMAND ${CMAKE_COMMAND} -E env
                "UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1:suppressions=${CMAKE_CURRENT_SOURCE_DIR}/libsimulator/test/ubsan-suppressions.txt"
                $<TARGET_FILE:libsimulator-tests>
                --gtest_output=xml:result-libsimulator-unittests.xml
        DEPENDS libsimulator-tests
    )
    # Note: we explicitly set RUSTC here to be the same rustc that corrosion found.
    # For some unknown reason cargo picks up the rustc in the ubuntu-latest image and
    # not the one we installed with rustup. Corrosion finds both without issue.
    add_custom_target(libfloorfield-unittests
        COMMENT "Running libfloorfield tests (Rust)"
        COMMAND ${CMAKE_COMMAND} -E env RUSTC=$<TARGET_FILE:Rust::Rustc>
                $<TARGET_FILE:Rust::Cargo> test
                --manifest-path ${CMAKE_CURRENT_SOURCE_DIR}/libfloorfield/Cargo.toml
                --target-dir ${CMAKE_BINARY_DIR}/cargo/floorfield-tests
                --locked
        USES_TERMINAL
    )
endif()

################################################################################
# Add libraries / executables
################################################################################
add_subdirectory(libcommon)
add_subdirectory(libfloorfield)
add_subdirectory(libsimulator)
add_subdirectory(python_bindings_jupedsim)
if(BUILD_TOOLS)
    add_subdirectory(tools)
endif()

################################################################################
# Website
################################################################################
if(BUILD_WEBSITE AND UNIX)
    configure_file(
        ${PROJECT_SOURCE_DIR}/cmake_templates/build-website.unix.in
        ${PROJECT_BINARY_DIR}/build-website
        @ONLY
    )
    add_custom_target(website
        COMMENT "Building website (www + docs, notebooks executed)"
        COMMAND ${PROJECT_BINARY_DIR}/build-website
        DEPENDS pyjupedsim pyjupedsim_stubs
        USES_TERMINAL
    )
    add_custom_target(website-fast
        COMMENT "Building website (www + docs, notebooks not executed)"
        COMMAND ${PROJECT_BINARY_DIR}/build-website --no-notebooks
        DEPENDS pyjupedsim pyjupedsim_stubs
        USES_TERMINAL
    )
    # The V+V report (jupedsim.org/vv) is not part of `website`: website-vv
    # runs every V+V notebook first (hours), website-vv-fast renders the
    # report without results (every row "Not run"). Both write
    # <build>/website/vv/<version>/. Error rows are rendered like any other
    # outcome. The comparison with the expected outcomes is not part of the
    # report; run it on the results with
    #   python -m jupedsim.validation_verification --compare <build>/vv-run/website
    set(vv-results ${PROJECT_BINARY_DIR}/vv-run/website)
    add_custom_target(website-vv
        COMMENT "Building the V+V report (all V+V notebooks executed)"
        COMMAND ${CMAKE_COMMAND} -E env PYTHONPATH=${PROJECT_BINARY_DIR}/stage
            ${Python_EXECUTABLE} -m jupedsim.validation_verification
            --out ${vv-results} --jobs 8
            --version v${PROJECT_VERSION}
        COMMAND ${PROJECT_BINARY_DIR}/build-website --target vv
            --vv-results ${vv-results}
        DEPENDS pyjupedsim pyjupedsim_stubs
        USES_TERMINAL
    )
    add_custom_target(website-vv-fast
        COMMENT "Building the V+V report (no V+V results, notebooks not executed)"
        COMMAND ${PROJECT_BINARY_DIR}/build-website --target vv
        DEPENDS pyjupedsim pyjupedsim_stubs
        USES_TERMINAL
    )
endif()

################################################################################
# Code formatting
################################################################################
if(UNIX AND WITH_FORMAT)
    set(clang-format-version 23)
    if(DEFINED ENV{CLANG_FORMAT})
        set(CLANG_FORMAT "$ENV{CLANG_FORMAT}")
        if(NOT EXISTS "${CLANG_FORMAT}")
            message(FATAL_ERROR "CLANG_FORMAT environment variable points to non-existent path: ${CLANG_FORMAT}")
        endif()
        message(STATUS "Using clang-format from CLANG_FORMAT env: ${CLANG_FORMAT}")
    else()
        find_program(CLANG_FORMAT
            NAMES
                clang-format-${clang-format-version}
                clang-format
            REQUIRED
        )
    endif()
    if(CLANG_FORMAT)
        execute_process(
            COMMAND ${CLANG_FORMAT} --version
            OUTPUT_VARIABLE version_string
            ERROR_QUIET
            OUTPUT_STRIP_TRAILING_WHITESPACE
        )
        if(version_string MATCHES "^.*clang-format version .*")
            string(REGEX REPLACE
                "^.*clang-format version ([.0-9]+).*"
                "\\1"
                version
                "${version_string}"
            )
            if(version MATCHES "^${clang-format-version}.*")
                message(STATUS "Found clang-format ${version}, add format-check and reformat targets")
                set(folders libcommon libsimulator python_bindings_jupedsim tools)
                add_custom_target(check-format
                    COMMENT "Checking format with clang-format"
                    COMMAND find ${folders}
                        -name '*.cpp'
                        -o -name '*.c'
                        -o -name '*.h'
                        -o -name '*.hpp' | xargs ${CLANG_FORMAT}
                        -n -Werror --style=file
                    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
                )
                add_custom_target(reformat
                    COMMENT "Reformatting code with clang-format"
                    COMMAND find ${folders}
                        -name '*.cpp'
                        -o -name '*.c'
                        -o -name '*.h'
                        -o -name '*.hpp' | xargs ${CLANG_FORMAT}
                        -i --style=file
                    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
                )
            else ()
                message(FATAL_ERROR "Could not create formatting target, clang-format version ${version} found, but ${clang-format-version} required")
            endif()
        else ()
            message(FATAL_ERROR "Could not create formatting target, clang-format ${version_string} does not yield a version number")
        endif()
    endif()
endif()

################################################################################
# clang-tidy (naming convention and the checks listed in .clang-tidy)
################################################################################
# Generated headers live in the build dir (build_info.hpp, corrosion cxxbridge); a config
# with no checks there keeps them silent whatever filter a caller uses.
file(WRITE ${PROJECT_BINARY_DIR}/.clang-tidy "---\n# Generated code is never checked.\nChecks: '-*'\n")
if(UNIX AND WITH_TIDY)
    set(clang-tidy-version 23)
    if(DEFINED ENV{CLANG_TIDY})
        set(CLANG_TIDY "$ENV{CLANG_TIDY}")
        if(NOT EXISTS "${CLANG_TIDY}")
            message(FATAL_ERROR "CLANG_TIDY environment variable points to non-existent path: ${CLANG_TIDY}")
        endif()
        message(STATUS "Using clang-tidy from CLANG_TIDY env: ${CLANG_TIDY}")
    else()
        find_program(CLANG_TIDY
            NAMES
                clang-tidy-${clang-tidy-version}
                clang-tidy
            REQUIRED
        )
    endif()
    execute_process(
        COMMAND ${CLANG_TIDY} --version
        OUTPUT_VARIABLE version_string
        ERROR_QUIET
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    if(NOT version_string MATCHES "LLVM version ([.0-9]+)")
        message(FATAL_ERROR "Could not create clang-tidy targets, clang-tidy ${version_string} does not yield a version number")
    endif()
    set(version ${CMAKE_MATCH_1})
    if(NOT version MATCHES "^${clang-tidy-version}\\.")
        message(FATAL_ERROR "Could not create clang-tidy targets, clang-tidy version ${version} found, but ${clang-tidy-version} required")
    endif()
    get_filename_component(clang-tidy-bindir "${CLANG_TIDY}" DIRECTORY)
    # The clang-tidy wheel from PyPI names it run-clang-tidy.py. NAMES_PER_DIR so that the one
    # next to clang-tidy wins over a plain run-clang-tidy of another LLVM version on the PATH.
    find_program(RUN_CLANG_TIDY
        NAMES run-clang-tidy-${clang-tidy-version} run-clang-tidy run-clang-tidy.py
        NAMES_PER_DIR
        HINTS ${clang-tidy-bindir}
        REQUIRED
    )
    find_program(CLANG_APPLY_REPLACEMENTS
        NAMES clang-apply-replacements-${clang-tidy-version} clang-apply-replacements
        HINTS ${clang-tidy-bindir}
        REQUIRED
    )
    message(STATUS "Found clang-tidy ${version}, add check-tidy and tidy-fix targets")
    # Only our own translation units and headers. third-party/ and generated code are
    # excluded by the source regex and the header filter (plus the .clang-tidy files in
    # third-party/ and the build dir).
    set(tidy-dirs "(libsimulator|libcommon|python_bindings_jupedsim|tools)")
    set(tidy-filter "^${PROJECT_SOURCE_DIR}/${tidy-dirs}/")
    set(tidy-common
        ${RUN_CLANG_TIDY}
        -clang-tidy-binary ${CLANG_TIDY}
        -clang-apply-replacements-binary ${CLANG_APPLY_REPLACEMENTS}
        -p ${PROJECT_BINARY_DIR}
        -quiet
        -header-filter ${tidy-filter}
    )
    # A non-Apple clang-tidy (e.g. Homebrew LLVM) does not find the macOS SDK when the
    # compile database names the system compiler, which finds it implicitly. An SDK newer
    # than the clang-tidy can need an older one (LLVM 21 could not parse NAN/INFINITY from
    # the macOS 27 SDK's math.h in -std=c++20); CLANG_TIDY_SYSROOT then selects an older SDK.
    if(APPLE)
        set(CLANG_TIDY_SYSROOT "" CACHE PATH
            "macOS SDK clang-tidy parses against (default: CMAKE_OSX_SYSROOT, else xcrun's SDK)")
        set(tidy-sysroot "${CLANG_TIDY_SYSROOT}")
        if(NOT tidy-sysroot AND IS_DIRECTORY "${CMAKE_OSX_SYSROOT}")
            set(tidy-sysroot "${CMAKE_OSX_SYSROOT}")
        endif()
        if(NOT tidy-sysroot)
            # CMAKE_OSX_SYSROOT may hold an SDK name (e.g. macosx) instead of a path.
            set(tidy-xcrun-sdk)
            if(CMAKE_OSX_SYSROOT)
                set(tidy-xcrun-sdk --sdk ${CMAKE_OSX_SYSROOT})
            endif()
            execute_process(
                COMMAND xcrun ${tidy-xcrun-sdk} --show-sdk-path
                OUTPUT_VARIABLE tidy-sysroot
                ERROR_QUIET
                OUTPUT_STRIP_TRAILING_WHITESPACE
            )
        endif()
        if(tidy-sysroot)
            list(APPEND tidy-common -extra-arg=-isysroot${tidy-sysroot})
        endif()
        message(STATUS "clang-tidy sysroot: ${tidy-sysroot} (override with CLANG_TIDY_SYSROOT)")
    endif()
    # No check list on this command line or any other: .clang-tidy decides what is checked.
    add_custom_target(check-tidy
        COMMENT "Checking naming and the checks listed in .clang-tidy"
        COMMAND ${tidy-common} "-warnings-as-errors=*" ${tidy-filter}
        DEPENDS floorfield_cxx
        WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
        USES_TERMINAL
        VERBATIM
    )
    # Fixes apply to warnings only, so this target must not turn them into errors.
    add_custom_target(tidy-fix
        COMMENT "Applying clang-tidy fixes (run reformat afterwards)"
        COMMAND ${tidy-common} -fix ${tidy-filter}
        DEPENDS floorfield_cxx
        WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
        USES_TERMINAL
        VERBATIM
    )
    # misc-include-cleaner only analyzes translation units; these targets cover the headers.
    find_program(CLANG_INCLUDE_CLEANER
        NAMES clang-include-cleaner-${clang-tidy-version} clang-include-cleaner
        HINTS ${clang-tidy-bindir}
        REQUIRED
    )
    set(include-cleaner-extra-arg "")
    if(tidy-sysroot)
        set(include-cleaner-extra-arg "-isysroot${tidy-sysroot}")
    endif()
    # Keep the ignore regex in step with .clang-tidy and .clangd.
    foreach(mode check fix)
        if(mode STREQUAL "check")
            set(target check-includes)
        else()
            set(target includes-fix)
        endif()
        add_custom_target(${target}
            COMMENT "Running clang-include-cleaner on headers (${mode})"
            COMMAND sh ${PROJECT_SOURCE_DIR}/scripts/include_cleaner.sh ${mode}
                ${CLANG_INCLUDE_CLEANER} ${PROJECT_BINARY_DIR} "third-party/.*"
                "${include-cleaner-extra-arg}"
                libcommon libsimulator python_bindings_jupedsim tools
            DEPENDS floorfield_cxx
            WORKING_DIRECTORY ${PROJECT_SOURCE_DIR}
            USES_TERMINAL
            VERBATIM
        )
    endforeach()
endif()

################################################################################
# Integration tests
################################################################################
if (BUILD_TESTS)
  # Find libraries needed by python tests
  find_python_library(pytest)
endif (BUILD_TESTS)
