#--------------------------------------------------------------------------
#
#   Name: cmake/PtermSourceTarball.cmake
#
#   Description:
#       Script mode helper for the pterm-source-tarball target.  Copies the
#       listed files into <outdir>/<name>/ and writes <name>.tar.bz2, the
#       same kind of kit the Makefile's pterm-tar target produces.
#
#       Invoked as:
#         cmake -DPTERM_TARBALL_SRC=<source dir>
#               -DPTERM_TARBALL_OUTDIR=<output dir>
#               -DPTERM_TARBALL_NAME=pterm-<version>
#               "-DPTERM_TARBALL_FILES=<relative paths; ...>"
#               -P cmake/PtermSourceTarball.cmake
#
#--------------------------------------------------------------------------

foreach (_var PTERM_TARBALL_SRC PTERM_TARBALL_OUTDIR PTERM_TARBALL_NAME PTERM_TARBALL_FILES)
    if (NOT DEFINED ${_var})
        message (FATAL_ERROR "${_var} is not set")
    endif ()
endforeach ()

set (_stage "${PTERM_TARBALL_OUTDIR}/${PTERM_TARBALL_NAME}")
file (REMOVE_RECURSE "${_stage}")
file (MAKE_DIRECTORY "${_stage}")

foreach (_f IN LISTS PTERM_TARBALL_FILES)
    if (NOT EXISTS "${PTERM_TARBALL_SRC}/${_f}")
        message (FATAL_ERROR "Source tarball: missing file ${_f}")
    endif ()
    get_filename_component (_dir "${_stage}/${_f}" DIRECTORY)
    file (COPY "${PTERM_TARBALL_SRC}/${_f}" DESTINATION "${_dir}")
endforeach ()

set (_tarball "${PTERM_TARBALL_NAME}.tar.bz2")
execute_process (
    COMMAND ${CMAKE_COMMAND} -E tar cjf "${_tarball}" "${PTERM_TARBALL_NAME}"
    WORKING_DIRECTORY "${PTERM_TARBALL_OUTDIR}"
    RESULT_VARIABLE _rc)
if (NOT _rc EQUAL 0)
    message (FATAL_ERROR "tar failed (${_rc})")
endif ()

file (REMOVE_RECURSE "${_stage}")
message (STATUS "Wrote ${PTERM_TARBALL_OUTDIR}/${_tarball}")
