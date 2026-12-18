function(print_var variable)
    message(STATUS "${variable}=${${variable}}")
endfunction()

# There is a long outstanding issue with CMake where CMake does not support
# relative paths in CMAKE_PREFIX_PATH but does not report anything. Many hours
# have been wasted over this behavior. We are checking to save your this to
# save everyone some headache. :)
function(check_prefix_path)
    if(CMAKE_PREFIX_PATH)
        foreach(path ${CMAKE_PREFIX_PATH})
            if(NOT IS_ABSOLUTE ${path})
                message(FATAL_ERROR "CMake does not support relative paths for CMAKE_PREFIX_PATH! [${path}]")
            endif()
        endforeach()
    endif()
endfunction()

# Fails the configure step if the interpreter the Python targets run with
# cannot import the package.
function(find_python_library python_lib)
    execute_process(
        COMMAND
            "${Python_EXECUTABLE}" -c
            "import ${python_lib}; print(${python_lib}.__version__)"
        RESULT_VARIABLE status
        OUTPUT_VARIABLE version
        ERROR_QUIET
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    if(NOT status EQUAL 0)
        message(FATAL_ERROR "Did not find package ${python_lib} in ${Python_EXECUTABLE}")
    endif()
    message(STATUS "Found ${python_lib} ${version}")
endfunction()

# Sets <out_var> to the version a clang tool reports, or to "" if it reports none.
function(_clang_tool_version tool out_var)
    execute_process(
        COMMAND "${tool}" --version
        OUTPUT_VARIABLE version_string
        ERROR_QUIET
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    set(version "")
    if(version_string MATCHES "version ([0-9]+(\\.[0-9]+)*)")
        set(version "${CMAKE_MATCH_1}")
    endif()
    set(${out_var} "${version}" PARENT_SCOPE)
endfunction()

# find_program() validator: accepts only a candidate of the major version in
# _clang_tool_major, so that the search goes on past other versions.
function(_clang_tool_validator result_var candidate)
    _clang_tool_version("${candidate}" version)
    if(NOT version MATCHES "^${_clang_tool_major}\\.")
        set(${result_var} FALSE PARENT_SCOPE)
    endif()
endfunction()

# Finds the clang tool <name> (clang-format, clang-tidy) of LLVM <major> and
# stores its path in <out_var>. An environment variable named <out_var> gives the
# path directly; otherwise the first <name>-<major> or <name> on the PATH that
# reports this major version is taken. Fails if there is none.
function(find_clang_tool out_var name major)
    if(DEFINED ENV{${out_var}})
        set(tool "$ENV{${out_var}}")
        if(NOT EXISTS "${tool}")
            message(FATAL_ERROR "${out_var} environment variable points to non-existent path: ${tool}")
        endif()
    else()
        set(_clang_tool_major ${major})
        find_program(${out_var}
            NAMES ${name}-${major} ${name}
            VALIDATOR _clang_tool_validator
        )
        if(NOT ${out_var})
            message(FATAL_ERROR "Could not find ${name} ${major}: no ${name}-${major} or ${name} of that version on the PATH. Set the ${out_var} environment variable to its path.")
        endif()
        set(tool "${${out_var}}")
    endif()
    _clang_tool_version("${tool}" version)
    if(NOT version MATCHES "^${major}\\.")
        message(FATAL_ERROR "${name} ${major} is required, but ${tool} reports version '${version}'")
    endif()
    message(STATUS "Found ${name} ${version}: ${tool}")
    set(${out_var} "${tool}" PARENT_SCOPE)
endfunction()
