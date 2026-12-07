#--------------------------------------------------------------------------
#
#   Name: cmake/PtermMacCPackExternal.cmake
#
#   Description:
#       CPack "External" package script for macOS.  cpack stages the install
#       tree (CPACK_TEMPORARY_DIRECTORY) and runs this script, which makes
#       the same pterm.pkg and DMG as the pterm-kit target, via
#       PtermMacPackage.cmake.  Run as:  cpack -G External
#
#--------------------------------------------------------------------------

set (PTERM_MAC_STAGE "${CPACK_TEMPORARY_DIRECTORY}")
set (PTERM_MAC_OUTDIR "${CPACK_PACKAGE_DIRECTORY}")
set (PTERM_MAC_VERSION "${CPACK_PACKAGE_VERSION}")
set (PTERM_MAC_SRCDIR "${CPACK_PTERM_SRCDIR}")
set (PTERM_MAC_PKGBUILD "${CPACK_PTERM_PKGBUILD}")
set (PTERM_MAC_DISTRIBUTION "${CPACK_PTERM_DISTRIBUTION}")
set (PTERM_MAC_CODESIGN "${CPACK_PTERM_CODESIGN}")
set (PTERM_MAC_INSTALLER_IDENTITY "${CPACK_PTERM_INSTALLER_IDENTITY}")
set (PTERM_MAC_NOTARY_PROFILE "${CPACK_PTERM_NOTARY_PROFILE}")
include (${CMAKE_CURRENT_LIST_DIR}/PtermMacPackage.cmake)
