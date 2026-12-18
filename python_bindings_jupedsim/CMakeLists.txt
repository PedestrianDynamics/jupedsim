add_library(pyjupedsim MODULE
    agent.cpp
    agent_view.cpp
    anticipation_velocity_model.cpp
    bindings_jupedsim.cpp
    build_info.cpp
    callback_views.cpp
    callback_views.hpp
    collision_free_speed_model_tordeux2016.cpp
    collision_free_speed_model.cpp
    motivation_collision_free_speed_model.cpp
    conversion.cpp
    conversion.hpp
    generalized_centrifugal_force_model.cpp
    geometry.cpp
    geometry_builder.cpp
    logging.cpp
    logging.hpp
    python_model.cpp
    python_model.hpp
    region.cpp
    region.hpp
    routing.cpp
    simulation.cpp
    social_force_model.cpp
    trace.cpp
    transition.cpp
    type_casters.hpp
    warp_driver_model.cpp
)

target_include_directories(pyjupedsim PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
)

target_link_libraries(pyjupedsim
    PRIVATE
        pybind11::module
        pybind11::windows_extras
        simulator
        fmt::fmt
        common
        perfetto
        project_options
)

pybind11_extension(pyjupedsim)

# Strip unnecessary sections of the binary on Linux/macOS. Multi-config
# generators have no build type at configure time and are not stripped.
string(TOUPPER "${CMAKE_BUILD_TYPE}" build_type_upper)
if(NOT MSVC AND NOT build_type_upper MATCHES "^(|DEBUG|RELWITHDEBINFO|NONE)$")
    pybind11_strip(pyjupedsim)
endif()

# staging location of jupedsim python package.
# Put this on your PYTHONPATH to use a dev version of
# jupedsim
set(STAGE ${PROJECT_BINARY_DIR}/stage)

# $<1:...> stops multi-config generators (Visual Studio) from appending a
# per-configuration folder, so the module always lands in the stage.
set_target_properties(pyjupedsim
    PROPERTIES
        CXX_VISIBILITY_PRESET "hidden"
        LIBRARY_OUTPUT_DIRECTORY $<1:${STAGE}/jupedsim>
)

set(PKG_SRC ${PROJECT_SOURCE_DIR}/python_modules/jupedsim/jupedsim)

# Mirror jupedsim python package to build tree
# Note: package folders are created in place and individual files are symlinked
# because we build the pyjupedsim.so into this tree. If we would link the whole folder
# pyjupedsim.so would end up in the source tree.
# Files are copied instead where symlinks cannot be created (Windows without
# developer mode); such copies are refreshed on the next configure only.
file(GLOB_RECURSE PKG_FILES CONFIGURE_DEPENDS RELATIVE ${PKG_SRC} ${PKG_SRC}/*)
list(FILTER PKG_FILES EXCLUDE REGEX "(^|/)__pycache__/")
# Drop links whose source file was deleted; the glob above re-runs this
# configure step when files are removed. Stale links would otherwise stay
# importable-looking and break tools that walk the stage (the docs build).
file(GLOB_RECURSE STAGE_FILES ${STAGE}/jupedsim/*)
foreach(f IN LISTS STAGE_FILES)
    if(IS_SYMLINK ${f} AND NOT EXISTS ${f})
        file(REMOVE ${f})
    endif()
endforeach()
foreach(f IN LISTS PKG_FILES)
    set(stage_file ${STAGE}/jupedsim/${f})
    cmake_path(GET stage_file PARENT_PATH d)
    file(MAKE_DIRECTORY ${d})
    file(CREATE_LINK ${PKG_SRC}/${f} ${STAGE}/jupedsim/${f} COPY_ON_ERROR SYMBOLIC)
endforeach()

# Stubs are generated directly into the stage. The module has no submodules, so
# pybind11-stubgen writes a single pyjupedsim.pyi; with submodules it would
# write a pyjupedsim/ package instead. Build directories created before that
# linked this folder to a separate stubs tree; drop the link.
set(STUB_DIR ${STAGE}/jupedsim/pyjupedsim)
if(IS_SYMLINK ${STUB_DIR})
    file(REMOVE ${STUB_DIR})
endif()

# Stub generation imports the built module, so the build has to be able to run
# it: wheels are built natively for each architecture, not cross-compiled.
set(STUB_FILES ${STAGE}/jupedsim/pyjupedsim.pyi)
# The module is found via the working directory (python -m puts it first on
# sys.path), not PYTHONPATH: pip's isolated build exposes the build requirements
# through PYTHONPATH, so overriding it would hide pybind11-stubgen and shapely.
# A stub package left by an older layout is removed first: it would shadow
# pyjupedsim.pyi for type checkers and the stubtest system test.
add_custom_command(
    OUTPUT ${STUB_FILES}
    COMMAND ${CMAKE_COMMAND} -E rm -rf ${STUB_DIR}
    COMMAND ${Python_EXECUTABLE} -m pybind11_stubgen jupedsim.pyjupedsim
            -o ${STAGE} --exit-code
    WORKING_DIRECTORY ${STAGE}
    DEPENDS pyjupedsim
    COMMENT "Generating stubs for jupedsim.pyjupedsim")
add_custom_target(pyjupedsim_stubs ALL DEPENDS ${STUB_FILES})

# Wheel contents. scikit-build-core installs only the "python" component; the
# pure Python package is added via wheel.packages in pyproject.toml.
install(TARGETS pyjupedsim LIBRARY DESTINATION jupedsim COMPONENT python)
install(FILES ${STUB_FILES} DESTINATION jupedsim COMPONENT python)
