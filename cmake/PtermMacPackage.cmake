#--------------------------------------------------------------------------
#
#   Name: cmake/PtermMacPackage.cmake
#
#   Description:
#       Script mode helper for the pterm-kit target (macOS).  It makes the
#       same kit as the Makefile's pterm-kit target:
#
#         1. install Pterm.app into <outdir>/mac-root/Applications
#         2. (optional) code sign Pterm.app
#         3. pkgbuild  -> component package
#         4. productbuild with pterm-distribution.plist -> pterm.pkg
#         5. put pterm.pkg in a folder and make a UDZO disk image:
#            pterm-<version>.dmg
#
#       Signing happens only when PTERM_MAC_CODESIGN names an identity,
#       as "Paul Koning" does in the Makefile.
#
#       Invoked as (pterm-kit):
#         cmake -DPTERM_MAC_BINDIR=<build dir> -DPTERM_MAC_SRCDIR=<source dir>
#               -DPTERM_MAC_OUTDIR=<output dir> -DPTERM_MAC_VERSION=<ver>
#               -DPTERM_MAC_PKGBUILD=<pterm-pkgbuild.plist>
#               -DPTERM_MAC_DISTRIBUTION=<distribution plist>
#               [-DPTERM_MAC_CODESIGN=<identity>]
#               -P cmake/PtermMacPackage.cmake
#
#--------------------------------------------------------------------------

# Either PTERM_MAC_BINDIR (install it here with cmake --install) or
# PTERM_MAC_STAGE (a tree already staged by CPack, holding Pterm.app).
if (NOT DEFINED PTERM_MAC_BINDIR AND NOT DEFINED PTERM_MAC_STAGE)
    message (FATAL_ERROR "PTERM_MAC_BINDIR or PTERM_MAC_STAGE must be set")
endif ()
foreach (_var PTERM_MAC_SRCDIR PTERM_MAC_OUTDIR PTERM_MAC_VERSION
              PTERM_MAC_PKGBUILD PTERM_MAC_DISTRIBUTION)
    if (NOT DEFINED ${_var})
        message (FATAL_ERROR "${_var} is not set")
    endif ()
endforeach ()

set (_sign OFF)
if (PTERM_MAC_CODESIGN)
    set (_sign ON)
endif ()

# Run one command; stop the whole kit build if it fails.
function (pt_run)
    execute_process (COMMAND ${ARGN} RESULT_VARIABLE _rc)
    if (NOT _rc EQUAL 0)
        message (FATAL_ERROR "command failed (${_rc}): ${ARGN}")
    endif ()
endfunction ()

set (_root "${PTERM_MAC_OUTDIR}/mac-root")
set (_comp "${PTERM_MAC_OUTDIR}/mac-component")
set (_dmgdir "${PTERM_MAC_OUTDIR}/mac-dmg")
set (_app "${_root}/Applications/Pterm.app")
set (_pkg "${PTERM_MAC_OUTDIR}/pterm.pkg")
set (_dmg "${PTERM_MAC_OUTDIR}/pterm-${PTERM_MAC_VERSION}.dmg")
set (_tmpdmg "${PTERM_MAC_OUTDIR}/pterm-tmp.dmg")

# 1. Pterm.app (with the SDL framework) under .../Applications
file (REMOVE_RECURSE "${_root}" "${_comp}" "${_dmgdir}" "${_tmpdmg}" "${_dmg}" "${_pkg}")
file (MAKE_DIRECTORY "${_root}/Applications" "${_comp}" "${_dmgdir}")
if (DEFINED PTERM_MAC_STAGE)
    # ditto keeps the framework's symlinks and does not add ._ files
    pt_run (ditto "${PTERM_MAC_STAGE}/Pterm.app" "${_app}")
else ()
    pt_run (${CMAKE_COMMAND} --install "${PTERM_MAC_BINDIR}" --prefix "${_root}/Applications")
endif ()

# 2. Clear extended attributes (as the Makefile does), then sign if an
#    identity was given
pt_run (xattr -cr "${_app}")
if (_sign)
    pt_run (codesign --deep -s "${PTERM_MAC_CODESIGN}" "${_app}")
endif ()

# 3. Component package.  Its payload is the Applications tree.
pt_run (pkgbuild --root "${_root}"
                 --component-plist "${PTERM_MAC_PKGBUILD}"
                 "${_comp}/pterm.pkg")

# 4. Product package (the installer), with the same distribution file
pt_run (productbuild --distribution "${PTERM_MAC_DISTRIBUTION}"
                     --package-path "${_comp}"
                     --resources "${PTERM_MAC_SRCDIR}"
                     "${_pkg}")
if (_sign)
    pt_run (xattr -cr "${_pkg}")
    pt_run (codesign --deep -s "${PTERM_MAC_CODESIGN}" "${_pkg}")
endif ()

# 5. Disk image holding pterm.pkg (as the Makefile does)
file (COPY "${_pkg}" DESTINATION "${_dmgdir}")
pt_run (hdiutil create -volname Pterm -srcfolder "${_dmgdir}" -ov "${_tmpdmg}")
pt_run (hdiutil convert -format UDZO -imagekey zlib-level=9 -o "${_dmg}" "${_tmpdmg}")
file (REMOVE "${_tmpdmg}")
if (_sign)
    pt_run (xattr -cr "${_dmg}")
    pt_run (codesign --deep -s "${PTERM_MAC_CODESIGN}" "${_dmg}")
endif ()

message (STATUS "Wrote ${_dmg}")
