#--------------------------------------------------------------------------
#
#   Name: cmake/PtermWinDeps.cmake
#
#   Description:
#       Install-time helper for a Windows pterm built on a non-Windows host
#       (MinGW cross builds).  CMake's file(GET_RUNTIME_DEPENDENCIES) does
#       not resolve PE dependencies from such hosts, so this walks the
#       import tables with objdump and copies each DLL it finds in the
#       search directories.  DLLs that are not found there (the Windows
#       system DLLs and the api-ms-win-* shims) are left alone.
#
#       Variables: PTERM_WIN_EXE      program to start from
#                  PTERM_WIN_OBJDUMP  objdump for the target
#                  PTERM_WIN_DIRS     directories to search
#                  PTERM_WIN_DEST     directory to copy the DLLs into
#
#--------------------------------------------------------------------------

set (_queue "${PTERM_WIN_EXE}")
set (_seen "")
while (_queue)
    list (POP_FRONT _queue _file)
    execute_process (COMMAND "${PTERM_WIN_OBJDUMP}" -p "${_file}"
                     OUTPUT_VARIABLE _out RESULT_VARIABLE _rc)
    if (NOT _rc EQUAL 0)
        message (FATAL_ERROR "objdump failed on ${_file}")
    endif ()
    string (REGEX MATCHALL "DLL Name: [^\r\n]+" _names "${_out}")
    foreach (_entry IN LISTS _names)
        string (REGEX REPLACE "^DLL Name: " "" _dll "${_entry}")
        string (TOLOWER "${_dll}" _lower)
        if (_dll MATCHES "^(api-ms-|ext-ms-)")
            continue ()
        endif ()
        list (FIND _seen "${_lower}" _seen_index)
        if (NOT _seen_index EQUAL -1)
            continue ()
        endif ()
        list (APPEND _seen "${_lower}")
        set (_found "")
        foreach (_dir IN LISTS PTERM_WIN_DIRS)
            if (NOT _found AND EXISTS "${_dir}/${_dll}")
                set (_found "${_dir}/${_dll}")
            endif ()
        endforeach ()
        if (_found)
            file (INSTALL DESTINATION "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/${PTERM_WIN_DEST}"
                  TYPE SHARED_LIBRARY FILES "${_found}")
            message (STATUS "Installing DLL ${_dll}")
            list (APPEND _queue "${_found}")
        endif ()
    endforeach ()
endwhile ()
