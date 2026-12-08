#--------------------------------------------------------------------------
#
#   Name: cmake/PtermMacPackage.cmake
#
#   Description:
#       Script mode helper for the pterm-kit target and for CPack's External
#       generator (macOS).  It makes the kit the Makefile's pterm-kit makes:
#
#         1. Pterm.app (with the SDL framework) under <outdir>/mac-root
#         2. sign: each nested framework, then the app (inside out, no --deep),
#            and verify the result
#         3. pkgbuild  -> component package
#         4. productbuild with pterm-distribution.plist -> pterm.pkg
#            (signed with the installer identity, if one is given)
#         5. pterm-<version>.dmg holding pterm.pkg and CHANGES-pterm.txt
#         6. sign the disk image, then notarize and staple it, if a notary
#            profile is given
#
#       Signing is done only with identities that Gatekeeper accepts:
#       "Developer ID Application" for the app and disk image, and
#       "Developer ID Installer" for the package.  Development certificates
#       ("Mac Developer", "Apple Development") are refused by Gatekeeper,
#       so they are warned about.  Notarization needs a keychain profile
#       created with "xcrun notarytool store-credentials".
#
#       Invoked as (pterm-kit):
#         cmake -DPTERM_MAC_BINDIR=<build dir> -DPTERM_MAC_SRCDIR=<source dir>
#               -DPTERM_MAC_OUTDIR=<output dir> -DPTERM_MAC_VERSION=<ver>
#               -DPTERM_MAC_PKGBUILD=<pterm-pkgbuild.plist>
#               -DPTERM_MAC_DISTRIBUTION=<distribution plist>
#               [-DPTERM_MAC_CODESIGN=<Developer ID Application identity>]
#               [-DPTERM_MAC_INSTALLER_IDENTITY=<Developer ID Installer identity>]
#               [-DPTERM_MAC_NOTARY_PROFILE=<notarytool keychain profile>]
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

# Identities may be names or 40-character hashes (as "security" lists them).
set (_sign OFF)
if (PTERM_MAC_CODESIGN)
    set (_sign ON)
    if (NOT PTERM_MAC_CODESIGN MATCHES "Developer ID Application|^[0-9A-Fa-f]+$")
        message (WARNING "\"${PTERM_MAC_CODESIGN}\" is not a Developer ID Application "
                         "identity.  Gatekeeper (spctl) will reject the kit.")
    endif ()
endif ()
set (_pkgsign OFF)
if (PTERM_MAC_INSTALLER_IDENTITY)
    set (_pkgsign ON)
    if (NOT PTERM_MAC_INSTALLER_IDENTITY MATCHES "Developer ID Installer|^[0-9A-Fa-f]+$")
        message (WARNING "\"${PTERM_MAC_INSTALLER_IDENTITY}\" is not a Developer ID "
                         "Installer identity.  Gatekeeper will reject the package.")
    endif ()
endif ()
set (_notary OFF)
if (PTERM_MAC_NOTARY_PROFILE)
    set (_notary ON)
endif ()

# Run one command; stop the whole kit build if it fails.
function (pt_run)
    execute_process (COMMAND ${ARGN} RESULT_VARIABLE _rc)
    if (NOT _rc EQUAL 0)
        message (FATAL_ERROR "command failed (${_rc}): ${ARGN}")
    endif ()
endfunction ()

# Sign one bundle or disk image.  Code (the app and its frameworks) gets
# the hardened runtime, which notarization requires.  Each signature has a
# secure timestamp, as Apple requires for distribution.
function (pt_sign_code path)
    pt_run (codesign --force --timestamp --options runtime
                     -s "${PTERM_MAC_CODESIGN}" "${path}")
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
pt_run (xattr -cr "${_app}")

# 2. Sign inside out: nested frameworks first, then the app.  Nothing may
#    change in the app after this, or the seal breaks.  Check the result.
if (_sign)
    file (GLOB _frameworks "${_app}/Contents/Frameworks/*.framework")
    foreach (_fw IN LISTS _frameworks)
        pt_sign_code ("${_fw}")
    endforeach ()
    pt_sign_code ("${_app}")
    pt_run (codesign --verify --deep --strict "${_app}")
endif ()

# 3. Component package.  Its payload is the Applications tree.
pt_run (pkgbuild --root "${_root}"
                 --component-plist "${PTERM_MAC_PKGBUILD}"
                 "${_comp}/pterm.pkg")

# 4. Product package (the installer), with the same distribution file.
#    A package is signed by productbuild, not codesign.
set (_productbuild_sign "")
if (_pkgsign)
    set (_productbuild_sign --sign "${PTERM_MAC_INSTALLER_IDENTITY}")
endif ()
pt_run (productbuild --distribution "${PTERM_MAC_DISTRIBUTION}"
                     --package-path "${_comp}"
                     --resources "${PTERM_MAC_SRCDIR}"
                     ${_productbuild_sign}
                     "${_pkg}")
if (_pkgsign)
    pt_run (pkgutil --check-signature "${_pkg}")
endif ()

# 5. Disk image holding pterm.pkg (as the Makefile does), plus the release
#    history beside it, so it is visible as soon as the image opens.
file (COPY "${_pkg}" DESTINATION "${_dmgdir}")
file (COPY "${PTERM_MAC_SRCDIR}/CHANGES-pterm.txt" DESTINATION "${_dmgdir}")
pt_run (hdiutil create -volname Pterm -srcfolder "${_dmgdir}" -ov "${_tmpdmg}")
pt_run (hdiutil convert -format UDZO -imagekey zlib-level=9 -o "${_dmg}" "${_tmpdmg}")
file (REMOVE "${_tmpdmg}")

# 6. Sign the disk image, notarize it with Apple, and staple the ticket so
#    it verifies offline.  Notarization uploads the image to Apple.
if (_sign)
    pt_run (codesign --force --timestamp -s "${PTERM_MAC_CODESIGN}" "${_dmg}")
    pt_run (codesign --verify --verbose=2 "${_dmg}")
endif ()
if (_notary)
    pt_run (xcrun notarytool submit "${_dmg}"
            --keychain-profile "${PTERM_MAC_NOTARY_PROFILE}" --wait)
    pt_run (xcrun stapler staple "${_dmg}")
    pt_run (xcrun stapler validate "${_dmg}")
endif ()

message (STATUS "Wrote ${_dmg}")
