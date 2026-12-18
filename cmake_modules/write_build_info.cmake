# Writes build_info.hpp from its template. Run at build time (cmake -P), so that
# the git metadata follows the checkout without a reconfigure. The header is
# only rewritten when its content changes.
#
# Expects SOURCE_DIR, OUTPUT, GIT_EXECUTABLE (may be empty), PROJECT_VERSION,
# CMAKE_CXX_COMPILER_ID and CMAKE_CXX_COMPILER_VERSION.
# This runs with every build: never take the index lock (git describe --dirty
# would refresh the index), a git command of the developer could fail on it.
set(ENV{GIT_OPTIONAL_LOCKS} 0)

set(GIT_SHA1 "UNKNOWN")
set(GIT_DATE "UNKNOWN")
set(GIT_BRANCH "UNKNOWN")

set(in_git_repo FALSE)
if(GIT_EXECUTABLE)
    # Fails outside a work tree, e.g. when building from an sdist.
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" rev-parse --is-inside-work-tree
        WORKING_DIRECTORY "${SOURCE_DIR}"
        RESULT_VARIABLE git_status
        OUTPUT_QUIET ERROR_QUIET)
    if(git_status EQUAL 0)
        set(in_git_repo TRUE)
    endif()
endif()

if(in_git_repo)
    # the commit's SHA1, and whether the building workspace was dirty or not
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" --no-pager describe --match=Nevermatch --tags --always --dirty
        WORKING_DIRECTORY "${SOURCE_DIR}"
        OUTPUT_VARIABLE GIT_SHA1
        ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" rev-parse --abbrev-ref HEAD
        WORKING_DIRECTORY "${SOURCE_DIR}"
        OUTPUT_VARIABLE GIT_BRANCH
        ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" log -1 --format=%ad --date=local
        WORKING_DIRECTORY "${SOURCE_DIR}"
        OUTPUT_VARIABLE GIT_DATE
        ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE)
endif()

configure_file("${SOURCE_DIR}/cmake_templates/build_info.hpp.in" "${OUTPUT}" @ONLY)
