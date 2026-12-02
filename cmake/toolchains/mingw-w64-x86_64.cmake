#--------------------------------------------------------------------------
#
#   Name: cmake/toolchains/mingw-w64-x86_64.cmake
#
#   Description:
#       Toolchain file for cross-building pterm.exe from Linux or macOS
#       with the MinGW-w64 compilers (x86_64-w64-mingw32).
#
#       Usage (from a build directory outside the source tree):
#         cmake -DCMAKE_TOOLCHAIN_FILE=<src>/cmake/toolchains/mingw-w64-x86_64.cmake \
#               -DMINGW_PREFIX=/path/to/mingw-prefix \
#               -DwxWidgets_CONFIG_EXECUTABLE=<prefix>/bin/x86_64-w64-mingw32-wx-config \
#               <src>
#
#       MINGW_PREFIX is the prefix where the Windows builds of wxWidgets,
#       SDL3 and libsndfile are installed (it is searched for libraries and
#       headers; programs are always taken from the host).
#
#--------------------------------------------------------------------------

set (CMAKE_SYSTEM_NAME Windows)
# MINGW_ARCH selects the target: x86_64 (default) or i686 for 32-bit.
if (NOT DEFINED MINGW_ARCH)
    set (MINGW_ARCH x86_64 CACHE STRING "MinGW-w64 target architecture: x86_64 or i686")
endif ()
set (CMAKE_SYSTEM_PROCESSOR ${MINGW_ARCH})

set (_mingw_triple ${MINGW_ARCH}-w64-mingw32)
if (NOT DEFINED MINGW_PREFIX)
    set (MINGW_PREFIX "/usr/${_mingw_triple}" CACHE PATH "MinGW-w64 target prefix")
endif ()

find_program (CMAKE_C_COMPILER   NAMES ${_mingw_triple}-gcc)
find_program (CMAKE_CXX_COMPILER NAMES ${_mingw_triple}-g++)
find_program (CMAKE_RC_COMPILER  NAMES ${_mingw_triple}-windres)
# Used by install(RUNTIME_DEPENDENCY_SET) to find the DLLs pterm needs.
find_program (CMAKE_OBJDUMP NAMES ${_mingw_triple}-objdump)
if (NOT CMAKE_C_COMPILER OR NOT CMAKE_CXX_COMPILER)
    message (FATAL_ERROR "MinGW-w64 compilers (${_mingw_triple}-gcc/g++) not found in PATH")
endif ()

# Target libraries and headers come only from the MinGW prefix; programs
# (wx-config, python, msgfmt) come from the host.
set (CMAKE_FIND_ROOT_PATH "${MINGW_PREFIX}")
set (CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set (CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set (CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set (CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)

# wx-config for the target, as built by wxWidgets' own configure
# (--host=x86_64-w64-mingw32 installs <prefix>/bin/<triple>-wx-config).
if (NOT DEFINED wxWidgets_CONFIG_EXECUTABLE)
    find_program (wxWidgets_CONFIG_EXECUTABLE NAMES ${_mingw_triple}-wx-config
                  HINTS ${MINGW_PREFIX}/bin NO_CMAKE_FIND_ROOT_PATH)
endif ()

# DLLs (wxWidgets, SDL, libsndfile, MinGW runtime) are taken from the
# target prefix when the installer is made.  Users may add directories.
# The MinGW runtime DLLs (libstdc++, libgcc, libwinpthread) are in the
# compiler's own directories; gcc reports where they are.
set (_mingw_runtime_dirs "")
foreach (_dll libstdc++-6.dll libgcc_s_seh-1.dll libgcc_s_dw2-1.dll libwinpthread-1.dll)
    execute_process (COMMAND ${CMAKE_C_COMPILER} -print-file-name=${_dll}
                     OUTPUT_VARIABLE _path OUTPUT_STRIP_TRAILING_WHITESPACE)
    if (IS_ABSOLUTE "${_path}")
        get_filename_component (_dir "${_path}" DIRECTORY)
        list (APPEND _mingw_runtime_dirs "${_dir}")
    endif ()
endforeach ()
# libwinpthread is in the toolchain's bin/, next to its lib/ directory.
foreach (_dir IN LISTS _mingw_runtime_dirs)
    get_filename_component (_sibling "${_dir}/../bin" ABSOLUTE)
    if (EXISTS "${_sibling}")
        list (APPEND _mingw_runtime_dirs "${_sibling}")
    endif ()
endforeach ()
list (REMOVE_DUPLICATES _mingw_runtime_dirs)
set (PTERM_DLL_SEARCH_DIRS "${MINGW_PREFIX}/bin;${_mingw_runtime_dirs}" CACHE PATH
     "Windows: directories searched for runtime DLLs at install time")
