#--------------------------------------------------------------------------
#
#   Copyright (c) 2005-2026, Paul Koning (see pterm-license.txt)
#
#   Name: CMakeLists.txt
#
#   Description:
#       CMake build for the pterm PLATO terminal emulator.  This is an
#       alternate to the Makefile build (Makefile.wxpterm); both are kept.
#
#       Builds on macOS, Linux, Windows (MSVC) and Windows (MinGW-w64,
#       native or cross-compiled).  Packaging is described in
#       README-cmake.txt.  SDL 3 is preferred; SDL 2 is used if SDL 3 is
#       not installed.
#
#--------------------------------------------------------------------------

cmake_minimum_required (VERSION 3.21)

#--------------------------------------------------------------------------
#   Settings that must be made before project()
#--------------------------------------------------------------------------

# Same deployment target as the Makefile (OSXMIN).
if (APPLE)
    set (CMAKE_OSX_DEPLOYMENT_TARGET "10.13" CACHE STRING
         "Minimum macOS version for pterm")
endif ()

# Version comes from ptermversion.h, the same source the Makefile uses.
file (STRINGS ${CMAKE_CURRENT_SOURCE_DIR}/ptermversion.h PTERM_VERSION_LINE
      REGEX "define[ \t]+STRFILEVER")
string (REGEX MATCH "\"([0-9]+\\.[0-9]+\\.[0-9]+)\"" _ignore "${PTERM_VERSION_LINE}")
set (PTERM_VERSION "${CMAKE_MATCH_1}")

project (pterm
         VERSION ${PTERM_VERSION}
         DESCRIPTION "PLATO terminal emulator"
         LANGUAGES C CXX)

if (APPLE)
    enable_language (OBJC)
endif ()

set (CMAKE_CXX_STANDARD 11)
set (CMAKE_CXX_STANDARD_REQUIRED ON)
set (CMAKE_CXX_EXTENSIONS ON)

if (NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set (CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif ()

#--------------------------------------------------------------------------
#   User options
#--------------------------------------------------------------------------

option (PTERM_WERROR "Treat warnings as errors in dtnetsubs.c (as the Makefile does)" OFF)
option (PTERM_TRANSLATIONS "Build message catalogs for the languages listed in 'languages'" ON)
set (PTERM_SDL_VERSION "AUTO" CACHE STRING "SDL major version: AUTO (SDL 3, then SDL 2), 3, or 2")
set_property (CACHE PTERM_SDL_VERSION PROPERTY STRINGS AUTO 3 2)
option (PTERM_SDL_FRAMEWORK "On macOS, use an SDL framework in /Library/Frameworks if present" ON)
option (PTERM_STATIC "Link wxWidgets, SDL and libsndfile statically (for distribution kits). MinGW-w64 builds are fully static, with no runtime DLLs." OFF)
option (PTERM_WINXP "Windows MinGW builds: target Windows XP (API level 5.1, PE OS version 5.1)" OFF)
set (PTERM_DLL_SEARCH_DIRS "" CACHE PATH
     "Windows: extra directories searched for runtime DLLs (wxWidgets, SDL, libsndfile) at install time")
set (PTERM_CODESIGN_IDENTITY "" CACHE STRING
     "macOS: Developer ID Application identity for Pterm.app and the DMG (empty = do not sign)")
set (PTERM_INSTALLER_IDENTITY "" CACHE STRING
     "macOS: Developer ID Installer identity for pterm.pkg (empty = do not sign the package)")
set (PTERM_NOTARY_PROFILE "" CACHE STRING
     "macOS: notarytool keychain profile; if set, the DMG is notarized and stapled")
set (PTERM_SIGNED_EXE "" CACHE FILEPATH
     "Windows: a signed Pterm.exe to install and package in place of the built one (two-step signing; empty = use the built one)")
set (PTERM_GPG_KEY "" CACHE STRING
     "Sign the kits with this PGP key (id or email) as detached .asc files, plus SHA256SUMS (empty = do not sign)")

#--------------------------------------------------------------------------
#   Dependencies
#--------------------------------------------------------------------------

# pkg-config (libsndfile's dependencies, PTERM_STATIC) must read the
# target's .pc files when cross-compiling.  Set here, not in the toolchain
# file: the toolchain is also read during compiler checks, without MINGW_PREFIX.
if (CMAKE_CROSSCOMPILING AND WIN32)
    set (ENV{PKG_CONFIG_LIBDIR} "${MINGW_PREFIX}/lib/pkgconfig")
endif ()

# wxWidgets.  On Unix this runs wx-config; for a MinGW cross build point
# wxWidgets_CONFIG_EXECUTABLE at the target wx-config (see the toolchain file).
# PTERM_STATIC asks wx-config for the static build (--static=yes), which
# must have been installed; FindwxWidgets fails if it is not there.
if (PTERM_STATIC)
    set (wxWidgets_USE_STATIC ON)
endif ()
find_package (wxWidgets 3.0 REQUIRED COMPONENTS core base adv)
include (${wxWidgets_USE_FILE})

# SDL.  Tries one major version: the framework on macOS, then the CMake
# package, then pkg-config.  On success sets PTERM_SDL_MAJOR_FOUND (and, for
# a framework, PTERM_SDL_FRAMEWORK_DIR) in the caller's scope and creates
# the interface target pterm_sdl.
function (pterm_try_sdl major)
    if (APPLE AND PTERM_SDL_FRAMEWORK AND NOT PTERM_STATIC)
        file (GLOB _xcf /Library/Frameworks/SDL${major}.xcframework/macos-*/SDL${major}.framework)
        set (_fw "")
        if (_xcf)
            list (GET _xcf 0 _fw)
        elseif (EXISTS /Library/Frameworks/SDL${major}.framework)
            set (_fw /Library/Frameworks/SDL${major}.framework)
        endif ()
        if (_fw)
            get_filename_component (_parent "${_fw}" DIRECTORY)
            add_library (pterm_sdl INTERFACE)
            target_compile_options (pterm_sdl INTERFACE "-F${_parent}")
            # SDL 2 headers are unprefixed (<SDL.h>), so use the Headers dir too.
            target_include_directories (pterm_sdl SYSTEM INTERFACE "${_fw}/Headers")
            target_link_options (pterm_sdl INTERFACE "-F${_parent}" -framework SDL${major})
            set (PTERM_SDL_MAJOR_FOUND ${major} PARENT_SCOPE)
            set (PTERM_SDL_FRAMEWORK_DIR "${_fw}" PARENT_SCOPE)
            message (STATUS "SDL${major}: framework ${_fw}")
            return ()
        endif ()
    endif ()

    # A static build takes only the static CMake target; the framework and
    # pkg-config routes are shared libraries, so they are skipped.
    find_package (SDL${major} CONFIG QUIET)
    if (PTERM_STATIC)
        if (TARGET SDL${major}::SDL${major}-static)
            add_library (pterm_sdl INTERFACE)
            target_link_libraries (pterm_sdl INTERFACE SDL${major}::SDL${major}-static)
            set (PTERM_SDL_MAJOR_FOUND ${major} PARENT_SCOPE)
            set (PTERM_SDL_FRAMEWORK_DIR "" PARENT_SCOPE)
            message (STATUS "SDL${major}: static CMake package ${SDL${major}_DIR}")
        endif ()
        return ()
    endif ()
    if (TARGET SDL${major}::SDL${major})
        add_library (pterm_sdl INTERFACE)
        target_link_libraries (pterm_sdl INTERFACE SDL${major}::SDL${major})
        set (PTERM_SDL_MAJOR_FOUND ${major} PARENT_SCOPE)
        # A framework's own CMake package lives inside the framework; bundle
        # the framework in that case, as for a framework found by path.
        string (REGEX MATCH "^(.*[.]framework)" _fwdir "${SDL${major}_DIR}")
        if (APPLE AND _fwdir)
            set (PTERM_SDL_FRAMEWORK_DIR "${_fwdir}" PARENT_SCOPE)
        else ()
            set (PTERM_SDL_FRAMEWORK_DIR "" PARENT_SCOPE)
        endif ()
        message (STATUS "SDL${major}: CMake package ${SDL${major}_DIR}")
        return ()
    endif ()

    find_package (PkgConfig QUIET)
    if (PkgConfig_FOUND)
        pkg_check_modules (PTERM_SDL_PC QUIET IMPORTED_TARGET sdl${major})
    endif ()
    if (TARGET PkgConfig::PTERM_SDL_PC)
        add_library (pterm_sdl INTERFACE)
        target_link_libraries (pterm_sdl INTERFACE PkgConfig::PTERM_SDL_PC)
        set (PTERM_SDL_MAJOR_FOUND ${major} PARENT_SCOPE)
        set (PTERM_SDL_FRAMEWORK_DIR "" PARENT_SCOPE)
        message (STATUS "SDL${major}: pkg-config")
        return ()
    endif ()
endfunction ()

set (PTERM_SDL_MAJOR_FOUND "")
set (PTERM_SDL_FRAMEWORK_DIR "")
if (PTERM_SDL_VERSION STREQUAL "AUTO")
    set (_sdl_candidates 3 2)
else ()
    set (_sdl_candidates ${PTERM_SDL_VERSION})
endif ()
foreach (_m IN LISTS _sdl_candidates)
    if (NOT PTERM_SDL_MAJOR_FOUND)
        pterm_try_sdl (${_m})
    endif ()
endforeach ()
if (NOT PTERM_SDL_MAJOR_FOUND)
    message (FATAL_ERROR "SDL not found (wanted ${PTERM_SDL_VERSION}). Install SDL 3 "
                         "(or SDL 2) development files, or set CMAKE_PREFIX_PATH / SDL3_DIR / SDL2_DIR.")
endif ()

# libsndfile
find_path (SNDFILE_INCLUDE_DIR sndfile.h)
if (PTERM_STATIC)
    # The static archive is found by its full file name; the shared
    # library name would otherwise be picked up.
    find_library (PTERM_SNDFILE_STATIC_LIBRARY NAMES libsndfile.a)
    set (SNDFILE_LIBRARY "${PTERM_SNDFILE_STATIC_LIBRARY}")
else ()
    # Prefer the shared library, as the Makefile's -lsndfile does.  A static
    # archive found first (for example in /usr/local) would need its codec
    # libraries linked too, which is handled below.
    set (_sndfile_suffixes ${CMAKE_FIND_LIBRARY_SUFFIXES})
    if (NOT WIN32 AND NOT APPLE)
        set (CMAKE_FIND_LIBRARY_SUFFIXES .so)
    endif ()
    find_library (SNDFILE_LIBRARY NAMES sndfile sndfile-1 libsndfile-1)
    set (CMAKE_FIND_LIBRARY_SUFFIXES ${_sndfile_suffixes})
    if (NOT SNDFILE_LIBRARY)
        find_library (SNDFILE_LIBRARY NAMES sndfile sndfile-1 libsndfile-1)
    endif ()
endif ()
if (NOT SNDFILE_INCLUDE_DIR OR NOT SNDFILE_LIBRARY)
    message (FATAL_ERROR "libsndfile not found (need sndfile.h and the library; "
                         "libsndfile.a when PTERM_STATIC is ON).")
endif ()

# A static libsndfile needs its own dependencies (FLAC, Ogg, Vorbis, Opus,
# mpg123) at link time.  They come from sndfile.pc --static.
set (PTERM_SNDFILE_DEPS "")
if (SNDFILE_LIBRARY MATCHES "[.]a$")
    find_package (PkgConfig QUIET)
    if (PKG_CONFIG_FOUND)
        pkg_check_modules (PTERM_SNDFILE_PC QUIET sndfile)
        foreach (_flag IN LISTS PTERM_SNDFILE_PC_STATIC_LDFLAGS)
            # -lm stays shared (no libm.a without glibc-static); it is
            # linked below with the other C library items.
            if (NOT _flag MATCHES "sndfile|@|^-lm$")
                list (APPEND PTERM_SNDFILE_DEPS "${_flag}")
            endif ()
        endforeach ()
    endif ()
endif ()

# Python 3 generates the help floppy header (ptermhelp.h).
find_package (Python3 3.6 REQUIRED COMPONENTS Interpreter)

if (NOT WIN32)
    find_package (Threads REQUIRED)
endif ()

# gettext msgfmt compiles the translation catalogs (optional).
find_program (PTERM_MSGFMT msgfmt)
if (PTERM_TRANSLATIONS AND NOT PTERM_MSGFMT)
    message (WARNING "msgfmt not found; translations will not be built")
endif ()

#--------------------------------------------------------------------------
#   Generated files (kept in the build tree, never in the source tree)
#--------------------------------------------------------------------------

set (PTERM_GEN_DIR ${CMAKE_CURRENT_BINARY_DIR}/generated)
file (MAKE_DIRECTORY ${PTERM_GEN_DIR})

# wxversion.h: same content as wxversion.py writes for the Makefile build.
string (TIMESTAMP _pterm_today "%d %B %Y")
string (REGEX REPLACE "^0" "" _pterm_today "${_pterm_today}")
execute_process (COMMAND git -C ${CMAKE_CURRENT_SOURCE_DIR} rev-parse --short HEAD
                 OUTPUT_VARIABLE _pterm_gitrev
                 ERROR_QUIET OUTPUT_STRIP_TRAILING_WHITESPACE
                 RESULT_VARIABLE _pterm_git_rc)
if (NOT _pterm_git_rc EQUAL 0)
    set (_pterm_gitrev "")
endif ()
set (_wxv "#define WXVERSION \"${wxWidgets_VERSION_STRING}\"\n")
string (APPEND _wxv "#define PTERMBUILDDATE \"${_pterm_today}\"\n")
if (_pterm_gitrev)
    string (APPEND _wxv "#define PTERMGITREV \"${_pterm_gitrev}\"\n")
endif ()
file (WRITE ${PTERM_GEN_DIR}/wxversion.h.new "${_wxv}")
# configure_file only rewrites the output when its content changes.
configure_file (${PTERM_GEN_DIR}/wxversion.h.new ${PTERM_GEN_DIR}/wxversion.h COPYONLY)
file (REMOVE ${PTERM_GEN_DIR}/wxversion.h.new)

# ptermhelp.h: floppy image of the help text, from ptermhelp.mte.
add_custom_command (
    OUTPUT ${PTERM_GEN_DIR}/ptermhelp.h
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/PtermHelpHeader.py
            ${CMAKE_CURRENT_SOURCE_DIR}/ptermhelp.mte ${PTERM_GEN_DIR}/ptermhelp.h
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/ptermhelp.mte
            ${CMAKE_CURRENT_SOURCE_DIR}/PtermHelpHeader.py
    COMMENT "Generating ptermhelp.h")

# Translation catalogs: nl/pterm.po -> <build>/locale/nl/pterm.mo
file (STRINGS ${CMAKE_CURRENT_SOURCE_DIR}/languages PTERM_LANGUAGES)
set (PTERM_MO_FILES "")
if (PTERM_TRANSLATIONS AND PTERM_MSGFMT)
    foreach (_lang IN LISTS PTERM_LANGUAGES)
        set (_mo ${CMAKE_CURRENT_BINARY_DIR}/locale/${_lang}/pterm.mo)
        add_custom_command (
            OUTPUT ${_mo}
            COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_CURRENT_BINARY_DIR}/locale/${_lang}
            COMMAND ${PTERM_MSGFMT} -o ${_mo} ${CMAKE_CURRENT_SOURCE_DIR}/${_lang}/pterm.po
            DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/${_lang}/pterm.po
            COMMENT "Compiling ${_lang} message catalog")
        list (APPEND PTERM_MO_FILES ${_mo})
        set (PTERM_MO_${_lang} ${_mo})
    endforeach ()
endif ()
if (PTERM_MO_FILES)
    add_custom_target (pterm-locale ALL DEPENDS ${PTERM_MO_FILES})
endif ()

#--------------------------------------------------------------------------
#   The pterm executable
#--------------------------------------------------------------------------

# Files that make up pterm.  The source tarball target uses the same list.
set (PTERM_C_SOURCES
    pterm_sdl.c
    dtnetsubs.c)
set (PTERM_CXX_SOURCES
    FrameCanvas.cpp
    MTFile.cpp
    PtermApp.cpp
    PtermConnDialog.cpp
    PtermConnFailDialog.cpp
    PtermConnection.cpp
    PtermPrefDialog.cpp
    PtermPrintout.cpp
    PtermProfile.cpp
    PtermTrace.cpp
    Z80.cpp)
set (PTERM_HEADERS
    CommonHeader.h DebugPterm.h MTFile.h PtermApp.h PtermCanvas.h
    PtermConnDialog.h PtermConnFailDialog.h PtermConnection.h PtermFrame.h
    PtermPrefDialog.h PtermPrintout.h PtermProfile.h PtermProfileList.h
    PtermTrace.h Z80.h Z80emu.h const.h dtnetsubs.h ppt.h ptermkeytabs.h
    ptermversion.h ptermx.h types.h z80config.h z80instructions.h
    z80macros.h z80tables.h z80user.h zextest.h resource.h)
set (PTERM_RESOURCES
    pterm_32.xpm pterm_32.ico pterm.ico pterm.icns pterm-info.plist
    ptermhelp.mte PtermHelpHeader.py)

# Relative paths of the files in the source tarball (the Makefile's
# tarball contents plus the CMake files).  Generated files live in the
# build tree, so they are not listed here.
set (PTERM_TARBALL_FILES
    ${PTERM_C_SOURCES} ${PTERM_CXX_SOURCES} ${PTERM_HEADERS}
    fixmac.m pterm.rc pterm_32.xpm pterm_32.ico pterm.ico pterm.icns
    pterm-info.plist ptermhelp.mte PtermHelpHeader.py magnavox.bmp
    languages nl/pterm.po
    README-build.txt README-cmake.txt CHANGES-pterm.txt
    license.txt pterm-license.txt pterm-license.rtf
    Makefile Makefile.common Makefile.wxpterm getkitver.py wxversion.py
    sourcefiles.py pterm.spec pterm.iss pterm-distribution.plist
    pterm-pkgbuild.plist
    CMakeLists.txt CMakePresets.json
    cmake/PtermSourceTarball.cmake cmake/PtermMacPackage.cmake
    cmake/PtermMacCPackExternal.cmake cmake/PtermWinDeps.cmake
    cmake/CPackProjectConfig.cmake
    cmake/toolchains/mingw-w64-x86_64.cmake)

set (PTERM_SOURCES ${PTERM_C_SOURCES} ${PTERM_CXX_SOURCES} ${PTERM_HEADERS})
if (APPLE)
    list (APPEND PTERM_SOURCES fixmac.m)
endif ()
if (WIN32)
    list (APPEND PTERM_SOURCES pterm.rc)
endif ()

set (_pterm_bundle "")
set (_pterm_win32 "")
if (APPLE)
    set (_pterm_bundle MACOSX_BUNDLE)
elseif (WIN32)
    set (_pterm_win32 WIN32)
endif ()

add_executable (pterm ${_pterm_bundle} ${_pterm_win32} ${PTERM_SOURCES}
                ${PTERM_RESOURCES} ${PTERM_GEN_DIR}/ptermhelp.h)
if (TARGET pterm-locale)
    add_dependencies (pterm pterm-locale)
endif ()

# The product is named Pterm (Pterm.app, Pterm.exe) on macOS and Windows,
# and pterm on Unix, matching the Makefile build.
if (APPLE OR WIN32)
    set_target_properties (pterm PROPERTIES OUTPUT_NAME Pterm)
endif ()

# The generated directory comes first so that <ptermhelp.h> and <wxversion.h>
# find the generated copies, not stale ones the Makefile left in the source tree.
target_include_directories (pterm PRIVATE
    ${PTERM_GEN_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${SNDFILE_INCLUDE_DIR})

# Windows XP: compile against the XP API level and mark the image as 5.1.
if (WIN32 AND PTERM_WINXP)
    target_compile_definitions (pterm PRIVATE _WIN32_WINNT=0x0501 WINVER=0x0501)
    # wxWidgets calls wcscpy_s and wcscat_s, which msvcrt.dll on XP lacks.
    target_sources (pterm PRIVATE pterm_winxp.c)
    target_link_options (pterm PRIVATE
        -Wl,--major-os-version,5 -Wl,--minor-os-version,1
        -Wl,--major-subsystem-version,5 -Wl,--minor-subsystem-version,1)
endif ()

# PTERM_SDL2 / PTERM_SDL3 tell pterm_sdl.c which SDL header to include.
target_compile_definitions (pterm PRIVATE
    PTERM_CMAKE_BUILD=1
    PTERM_SDL${PTERM_SDL_MAJOR_FOUND}=1
    HOST_${CMAKE_SYSTEM_NAME})

if (PTERM_STATIC AND NOT APPLE AND NOT WIN32)
    # wx-config --static=yes names the wxWidgets archives by full path, or
    # as -lwx... names, and it also names -lSDL2 (for wx's own SDL use).
    # Those go in a -Bstatic group, with SDL and libsndfile and their
    # dependencies (FLAC, Ogg, Vorbis, Opus, mpg123).  The other entries
    # (GTK, X11 and so on) stay shared.  The shared libraries exist under
    # the same -l names, so -Bstatic is needed to make the linker take
    # the archives.
    set (_pterm_wx_static "")
    set (_pterm_wx_shared "")
    foreach (_lib IN LISTS wxWidgets_LIBRARIES)
        if (_lib MATCHES "[.]a$" OR _lib MATCHES "^-l(wx|SDL)")
            list (APPEND _pterm_wx_static "${_lib}")
        else ()
            list (APPEND _pterm_wx_shared "${_lib}")
        endif ()
    endforeach ()
    target_link_libraries (pterm PRIVATE
        -Wl,-Bstatic ${_pterm_wx_static} pterm_sdl ${SNDFILE_LIBRARY}
        ${PTERM_SNDFILE_DEPS} -Wl,-Bdynamic ${_pterm_wx_shared})
elseif (PTERM_STATIC AND WIN32 AND CMAKE_C_COMPILER_ID MATCHES "GNU")
    # Static MinGW: wx-config lists libjpeg before libtiff, which needs it,
    # and static archives must follow their users.  A linker group
    # resolves such order problems.
    target_link_libraries (pterm PRIVATE
        -Wl,--start-group ${wxWidgets_LIBRARIES} pterm_sdl ${SNDFILE_LIBRARY}
        ${PTERM_SNDFILE_DEPS} -Wl,--end-group)
else ()
    target_link_libraries (pterm PRIVATE
        ${wxWidgets_LIBRARIES}
        pterm_sdl
        ${SNDFILE_LIBRARY}
        ${PTERM_SNDFILE_DEPS})
endif ()

if (NOT WIN32)
    target_link_libraries (pterm PRIVATE Threads::Threads m)
else ()
    target_link_libraries (pterm PRIVATE ws2_32)
endif ()

if (PTERM_STATIC)
    if (WIN32 AND CMAKE_C_COMPILER_ID MATCHES "GNU" AND CMAKE_CXX_COMPILER_ID MATCHES "GNU")
        # MinGW-w64: no runtime DLLs at all, the installer needs none.
        target_link_options (pterm PRIVATE -static)
    elseif (NOT APPLE AND NOT WIN32)
        # The C library stays dynamic; libgcc and libstdc++ are linked in.
        target_link_options (pterm PRIVATE -static-libgcc -static-libstdc++)
    endif ()
endif ()

if (CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options (pterm PRIVATE -Wall -Wno-sign-compare -fno-strict-aliasing)
    if (CMAKE_CXX_COMPILER_ID MATCHES "Clang" AND APPLE)
        target_compile_options (pterm PRIVATE -Wno-potentially-evaluated-expression)
    endif ()
    # dtnetsubs.c is built with the stricter flags the Makefile uses.
    set (_dtnet_flags -std=gnu99 -Wno-format -Wno-unused-result)
    if (PTERM_WERROR)
        list (APPEND _dtnet_flags -Wall -Werror)
    endif ()
    set_source_files_properties (dtnetsubs.c PROPERTIES COMPILE_OPTIONS "${_dtnet_flags}")
endif ()

if (APPLE)
    # Bundle layout: Pterm.app/Contents/{MacOS,Resources,Frameworks}
    set (_plist_src ${CMAKE_CURRENT_SOURCE_DIR}/pterm-info.plist)
    file (READ ${_plist_src} _plist)
    # The executable inside the bundle is Pterm (see OUTPUT_NAME above).
    string (REPLACE "<string>pterm</string>" "<string>Pterm</string>" _plist "${_plist}")
    file (WRITE ${CMAKE_CURRENT_BINARY_DIR}/Info.plist "${_plist}")
    # The plist names its icon Pterm.icns; copy the icon under that name.
    configure_file (${CMAKE_CURRENT_SOURCE_DIR}/pterm.icns
                    ${CMAKE_CURRENT_BINARY_DIR}/Pterm.icns COPYONLY)

    set_target_properties (pterm PROPERTIES
        MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_BINARY_DIR}/Info.plist)
    set_source_files_properties (${CMAKE_CURRENT_BINARY_DIR}/Pterm.icns PROPERTIES
        MACOSX_PACKAGE_LOCATION Resources)
    set_source_files_properties (${CMAKE_CURRENT_SOURCE_DIR}/ptermhelp.mte PROPERTIES
        MACOSX_PACKAGE_LOCATION Resources)
    target_sources (pterm PRIVATE
        ${CMAKE_CURRENT_BINARY_DIR}/Pterm.icns
        ${CMAKE_CURRENT_SOURCE_DIR}/ptermhelp.mte)
    foreach (_lang IN LISTS PTERM_LANGUAGES)
        if (PTERM_MO_${_lang})
            set_source_files_properties (${PTERM_MO_${_lang}} PROPERTIES
                MACOSX_PACKAGE_LOCATION Resources/${_lang}.lproj)
            target_sources (pterm PRIVATE ${PTERM_MO_${_lang}})
        endif ()
    endforeach ()

    # The SDL framework goes in the bundle; the rpath finds it there.
    set_target_properties (pterm PROPERTIES
        INSTALL_RPATH "@executable_path/../Frameworks")
    if (PTERM_SDL_FRAMEWORK_DIR)
        get_filename_component (_sdl_parent "${PTERM_SDL_FRAMEWORK_DIR}" DIRECTORY)
        set_target_properties (pterm PROPERTIES BUILD_RPATH "${_sdl_parent}")
    endif ()
endif ()

#--------------------------------------------------------------------------
#   Install
#--------------------------------------------------------------------------

if (APPLE)
    # Pterm.app goes to the install prefix.  The macOS kit (pterm-kit below)
    # installs with the prefix set to .../Applications.
    install (TARGETS pterm BUNDLE DESTINATION .)
    if (PTERM_SDL_FRAMEWORK_DIR)
        install (DIRECTORY ${PTERM_SDL_FRAMEWORK_DIR}
                 DESTINATION Pterm.app/Contents/Frameworks
                 USE_SOURCE_PERMISSIONS
                 PATTERN Headers EXCLUDE
                 PATTERN CMake EXCLUDE
                 PATTERN "*.md" EXCLUDE)
    endif ()
elseif (WIN32)
    # The program and its DLLs go in bin\ (CPack's convention for the
    # Start menu and Run entries); the documents go at the top, as in pterm.iss.
    set (CMAKE_INSTALL_SYSTEM_RUNTIME_DESTINATION bin)
    if (CMAKE_HOST_WIN32)
        install (TARGETS pterm
                 RUNTIME_DEPENDENCY_SET pterm_runtime_deps
                 RUNTIME DESTINATION bin)
        install (RUNTIME_DEPENDENCY_SET pterm_runtime_deps
                 DIRECTORIES ${PTERM_DLL_SEARCH_DIRS}
                 PRE_EXCLUDE_REGEXES "api-ms-.*" "ext-ms-.*"
                 POST_EXCLUDE_REGEXES ".*[Ww][Ii][Nn][Dd][Oo][Ww][Ss]/.*"
                 DESTINATION bin)
    else ()
        # Cross build from macOS or Linux: resolve the DLLs with objdump.
        # (The single-config path is used: cross builds are not multi-config.)
        install (TARGETS pterm RUNTIME DESTINATION bin)
        install (CODE "
            set (PTERM_WIN_EXE \"${CMAKE_CURRENT_BINARY_DIR}/Pterm.exe\")
            set (PTERM_WIN_OBJDUMP \"${CMAKE_OBJDUMP}\")
            set (PTERM_WIN_DIRS \"${PTERM_DLL_SEARCH_DIRS}\")
            set (PTERM_WIN_DEST bin)
            include (\"${CMAKE_CURRENT_SOURCE_DIR}/cmake/PtermWinDeps.cmake\")")
    endif ()
    if (MSVC)
        include (InstallRequiredSystemLibraries)
    endif ()
    if (PTERM_SIGNED_EXE)
        # Two-step signing: the build tree keeps the unsigned program, and
        # the signed copy replaces it at install time.  Install and CPack
        # (ZIP and NSIS) therefore package the signed program.
        if (NOT EXISTS "${PTERM_SIGNED_EXE}")
            message (FATAL_ERROR "PTERM_SIGNED_EXE does not exist: ${PTERM_SIGNED_EXE}")
        endif ()
        install (CODE "
            file (COPY_FILE \"${PTERM_SIGNED_EXE}\"
                  \"\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX}/bin/Pterm.exe\")
            message (STATUS \"Installed signed Pterm.exe from ${PTERM_SIGNED_EXE}\")")
    endif ()
    install (FILES CHANGES-pterm.txt pterm-license.txt DESTINATION .)
    # The help floppy is read from the program's own directory (the
    # resources dir, which on Windows is bin, next to Pterm.exe).
    install (FILES ptermhelp.mte DESTINATION bin)
else ()
    install (TARGETS pterm RUNTIME DESTINATION bin)
    foreach (_lang IN LISTS PTERM_LANGUAGES)
        if (PTERM_MO_${_lang})
            install (FILES ${PTERM_MO_${_lang}}
                     DESTINATION share/locale/${_lang}/LC_MESSAGES)
        endif ()
    endforeach ()
endif ()

#--------------------------------------------------------------------------
#   Source tarball (same contents as the Makefile's pterm-<ver>.tar.bz2)
#--------------------------------------------------------------------------

add_custom_target (pterm-source-tarball
    COMMAND ${CMAKE_COMMAND}
            -DPTERM_TARBALL_SRC=${CMAKE_CURRENT_SOURCE_DIR}
            -DPTERM_TARBALL_OUTDIR=${CMAKE_CURRENT_BINARY_DIR}
            -DPTERM_TARBALL_NAME=pterm-${PROJECT_VERSION}
            "-DPTERM_TARBALL_FILES=${PTERM_TARBALL_FILES}"
            -P ${CMAKE_CURRENT_SOURCE_DIR}/cmake/PtermSourceTarball.cmake
    COMMENT "Creating pterm-${PROJECT_VERSION}.tar.bz2"
    VERBATIM)

#--------------------------------------------------------------------------
#   macOS kit: pterm-kit makes pterm-<ver>.dmg, as the Makefile's pterm-kit
#   does: a DMG holding pterm.pkg (Pterm.app in /Applications).
#--------------------------------------------------------------------------

if (APPLE)
    # Distribution file with this version (the checked-in copy is 6.0.6).
    file (READ ${CMAKE_CURRENT_SOURCE_DIR}/pterm-distribution.plist _dist)
    string (REPLACE "6.0.6" "${PROJECT_VERSION}" _dist "${_dist}")
    file (WRITE ${CMAKE_CURRENT_BINARY_DIR}/pterm-distribution.plist "${_dist}")

    add_custom_target (pterm-kit
        COMMAND ${CMAKE_COMMAND}
            -DPTERM_MAC_BINDIR=${CMAKE_CURRENT_BINARY_DIR}
            -DPTERM_MAC_SRCDIR=${CMAKE_CURRENT_SOURCE_DIR}
            -DPTERM_MAC_OUTDIR=${CMAKE_CURRENT_BINARY_DIR}
            -DPTERM_MAC_VERSION=${PROJECT_VERSION}
            -DPTERM_MAC_PKGBUILD=${CMAKE_CURRENT_SOURCE_DIR}/pterm-pkgbuild.plist
            -DPTERM_MAC_DISTRIBUTION=${CMAKE_CURRENT_BINARY_DIR}/pterm-distribution.plist
            -DPTERM_MAC_CODESIGN=${PTERM_CODESIGN_IDENTITY}
            -DPTERM_MAC_INSTALLER_IDENTITY=${PTERM_INSTALLER_IDENTITY}
            -DPTERM_MAC_NOTARY_PROFILE=${PTERM_NOTARY_PROFILE}
            -P ${CMAKE_CURRENT_SOURCE_DIR}/cmake/PtermMacPackage.cmake
        COMMENT "Building pterm-${PROJECT_VERSION}.dmg"
        VERBATIM)
    add_dependencies (pterm-kit pterm)
endif ()

#--------------------------------------------------------------------------
#   Windows installer (NSIS) and Linux packages (CPack).  The NSIS settings
#   mirror pterm.iss, the Inno Setup script used by the Makefile/MSVC build.
#--------------------------------------------------------------------------

set (CPACK_PACKAGE_NAME "pterm")
set (CPACK_PACKAGE_VENDOR "Paul Koning")
set (CPACK_PACKAGE_CONTACT "Paul Koning <paul@cyber1.org>")
set (CPACK_PACKAGE_DESCRIPTION_SUMMARY "PLATO terminal emulator")
set (CPACK_PACKAGE_VERSION ${PROJECT_VERSION})
set (CPACK_PACKAGE_VERSION_MAJOR ${pterm_VERSION_MAJOR})
set (CPACK_PACKAGE_VERSION_MINOR ${pterm_VERSION_MINOR})
set (CPACK_PACKAGE_VERSION_PATCH ${pterm_VERSION_PATCH})
set (CPACK_PACKAGE_HOMEPAGE_URL "http://www.cyber1.org")
set (CPACK_PACKAGE_FILE_NAME "pterm-${PROJECT_VERSION}-${CMAKE_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}")
set (CPACK_RESOURCE_FILE_LICENSE ${CMAKE_CURRENT_SOURCE_DIR}/pterm-license.txt)
set (CPACK_RESOURCE_FILE_README ${CMAKE_CURRENT_SOURCE_DIR}/README-build.txt)

# Windows installer (Inno Setup AppId {EA45D8D5-A8DE-4672-858A-208B223FBBAA}
# in pterm.iss).  Install directory, Start menu entry, uninstaller, optional
# desktop shortcut, launch-on-finish, file associations and removal of an
# earlier Inno install are all set here.
set (CPACK_PACKAGE_INSTALL_DIRECTORY "Pterm")
set (CPACK_PACKAGE_INSTALL_REGISTRY_KEY "Pterm")
set (CPACK_NSIS_PACKAGE_NAME "Pterm")
set (CPACK_NSIS_DISPLAY_NAME "Pterm")
set (CPACK_NSIS_INSTALL_ROOT "$PROGRAMFILES64")
set (CPACK_NSIS_INSTALLED_ICON_NAME "bin/Pterm.exe")
set (CPACK_NSIS_MUI_ICON ${CMAKE_CURRENT_SOURCE_DIR}/pterm.ico)
set (CPACK_NSIS_MUI_UNIICON ${CMAKE_CURRENT_SOURCE_DIR}/pterm.ico)
set (CPACK_NSIS_URL_INFO_ABOUT "http://www.cyber1.org/")
set (CPACK_NSIS_ENABLE_UNINSTALL_BEFORE_INSTALL ON)
set (CPACK_NSIS_MODIFY_PATH OFF)
set (CPACK_PACKAGE_EXECUTABLES "Pterm;Pterm")   # Start menu entry
set (CPACK_CREATE_DESKTOP_LINKS "Pterm")        # optional desktop shortcut
set (CPACK_NSIS_MUI_FINISHPAGE_RUN "Pterm.exe") # "Launch Pterm" checkbox

# Windows installer details (wizard artwork, Inno-equivalent install steps,
# registry associations) are in cmake/CPackProjectConfig.cmake: CPACK_PROJECT_CONFIG_FILE
# is read by cpack, and its bracket strings avoid quoting problems.
set (CPACK_PTERM_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
set (CPACK_PROJECT_CONFIG_FILE "${CMAKE_CURRENT_SOURCE_DIR}/cmake/CPackProjectConfig.cmake")

if (APPLE)
    # macOS: "cpack -G External" stages the install and runs
    # cmake/PtermMacCPackExternal.cmake, which makes pterm.pkg and the DMG
    # (the same result as the pterm-kit target).
    set (CPACK_GENERATOR "External")
    set (CPACK_EXTERNAL_ENABLE_STAGING ON)
    set (CPACK_EXTERNAL_PACKAGE_SCRIPT "${CMAKE_CURRENT_SOURCE_DIR}/cmake/PtermMacCPackExternal.cmake")
    set (CPACK_PTERM_SRCDIR "${CMAKE_CURRENT_SOURCE_DIR}")
    set (CPACK_PTERM_PKGBUILD "${CMAKE_CURRENT_SOURCE_DIR}/pterm-pkgbuild.plist")
    set (CPACK_PTERM_DISTRIBUTION "${CMAKE_CURRENT_BINARY_DIR}/pterm-distribution.plist")
    set (CPACK_PTERM_CODESIGN "${PTERM_CODESIGN_IDENTITY}")
    set (CPACK_PTERM_INSTALLER_IDENTITY "${PTERM_INSTALLER_IDENTITY}")
    set (CPACK_PTERM_NOTARY_PROFILE "${PTERM_NOTARY_PROFILE}")
elseif (WIN32)
    # Native or MinGW cross build.  makensis runs on the build host, so the
    # cross build can make the installer too (CPACK_NSIS_EXECUTABLE if needed).
    set (CPACK_GENERATOR "NSIS;ZIP")
elseif (CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # Debian-family and RPM-family kits, matching pterm.spec.
    set (CPACK_GENERATOR "DEB;RPM")
    set (CPACK_DEBIAN_PACKAGE_MAINTAINER "Paul Koning <paul@cyber1.org>")
    set (CPACK_DEBIAN_PACKAGE_SECTION "misc")
    # Debian architecture name, set here so the kit does not depend on the
    # build host having dpkg (CPack otherwise leaves the field empty).
    if (CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64|amd64)$")
        set (_pterm_deb_arch amd64)
    elseif (CMAKE_SYSTEM_PROCESSOR MATCHES "^(i[3-6]86|x86)$")
        set (_pterm_deb_arch i386)
    elseif (CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
        set (_pterm_deb_arch arm64)
    else ()
        set (_pterm_deb_arch ${CMAKE_SYSTEM_PROCESSOR})
    endif ()
    set (CPACK_DEBIAN_PACKAGE_ARCHITECTURE ${_pterm_deb_arch})
    # Runtime dependencies come from the shared libraries the binary needs,
    # computed by CPack's SHLIBDEPS step.  That needs dpkg-shlibdeps and a
    # Debian package database, so build the DEB on a Debian host.
    set (CPACK_DEBIAN_PACKAGE_SHLIBDEPS ON)
    set (CPACK_RPM_PACKAGE_LICENSE "DtCyber")
    set (CPACK_RPM_PACKAGE_GROUP "User Interface/Desktops")
    set (CPACK_RPM_PACKAGE_AUTOREQ ON)
else ()
    set (CPACK_GENERATOR "TGZ")
endif ()

# Detached PGP signatures for the kits (see cmake/PtermGpgSign.cmake.in).
if (PTERM_GPG_KEY)
    configure_file (${CMAKE_CURRENT_SOURCE_DIR}/cmake/PtermGpgSign.cmake.in
                    ${CMAKE_CURRENT_BINARY_DIR}/PtermGpgSign.cmake @ONLY)
    set (CPACK_POST_BUILD_SCRIPTS "${CMAKE_CURRENT_BINARY_DIR}/PtermGpgSign.cmake")
endif ()

include (CPack)

#--------------------------------------------------------------------------
#   Build summary
#--------------------------------------------------------------------------

message (STATUS "pterm ${PROJECT_VERSION} configured for ${CMAKE_SYSTEM_NAME} ${CMAKE_SYSTEM_PROCESSOR}")
message (STATUS "  SDL ${PTERM_SDL_MAJOR_FOUND}, wxWidgets ${wxWidgets_VERSION_STRING} (${wxWidgets_CONFIG_EXECUTABLE})")
message (STATUS "  libsndfile ${SNDFILE_LIBRARY}")
message (STATUS "  translations: ${PTERM_LANGUAGES}")

#---------------------------  End Of File  --------------------------------
