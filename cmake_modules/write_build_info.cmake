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

# Only a .git of its own counts (clone, worktree, submodule). Otherwise git
# would report the repository around the sources, e.g. that of a project
# which embeds JuPedSim as a plain copy, or a checkout an sdist was unpacked in.
if(GIT_EXECUTABLE AND EXISTS "${SOURCE_DIR}/.git")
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
