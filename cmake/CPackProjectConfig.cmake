#--------------------------------------------------------------------------
#
#   Name: cmake/CPackProjectConfig.cmake
#
#   Description:
#       Windows installer (NSIS) details for the pterm package, set up to
#       match the Inno Setup script pterm.iss.  cpack reads this file
#       (CPACK_PROJECT_CONFIG_FILE) when it runs, after CPackConfig.cmake.
#       The NSIS code is in bracket arguments, which CMake does not
#       interpret, so the quotes and backslashes NSIS needs are safe here.
#
#       Inno Setup -> NSIS
#         DefaultDirName={pf}\Pterm            CPACK_NSIS_INSTALL_ROOT + install dir
#         WizardImageFile=magnavox.bmp          MUI_WELCOMEFINISHPAGE_BITMAP
#         LicenseFile=pterm-license.txt         CPACK_RESOURCE_FILE_LICENSE
#         Start menu group, Uninstall entry     CPACK_PACKAGE_EXECUTABLES (CPack)
#         desktopicon task (unchecked)          CPACK_CREATE_DESKTOP_LINKS (CPack)
#         isreadme CHANGES-pterm.txt            MUI_FINISHPAGE_SHOWREADME
#         postinstall Run checkbox              CPACK_NSIS_MUI_FINISHPAGE_RUN
#         [Registry] file associations          CPACK_NSIS_EXTRA_INSTALL_COMMANDS
#                                               and _UNINSTALL_COMMANDS
#         AppId upgrade                         remove the old Inno uninstaller
#                                               (CPACK_NSIS_EXTRA_PREINSTALL_COMMANDS)
#
#--------------------------------------------------------------------------

# Wizard artwork, as in pterm.iss (magnavox.bmp is 165 x 315, the MUI size).
# The README is shown on the last page, like Inno's "isreadme".
string (CONFIGURE [==[
!define MUI_WELCOMEFINISHPAGE_BITMAP "@CPACK_PTERM_SOURCE_DIR@/magnavox.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "@CPACK_PTERM_SOURCE_DIR@/magnavox.bmp"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\CHANGES-pterm.txt"
]==] CPACK_NSIS_DEFINES @ONLY)

# Before installing, remove an Inno Setup install of Pterm.  Inno registered
# its uninstaller under the AppId (pterm.iss), so look for that key.
set (CPACK_NSIS_EXTRA_PREINSTALL_COMMANDS [==[
  ; Remove an Inno Setup install of Pterm (AppId from pterm.iss)
  !define PTERM_INNO_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\{EA45D8D5-A8DE-4672-858A-208B223FBBAA}_is1"
  ReadRegStr $0 HKLM "${PTERM_INNO_KEY}" "UninstallString"
  ${If} $0 != ""
      ExecWait '$0 /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
  ${EndIf}
  ReadRegStr $0 HKCU "${PTERM_INNO_KEY}" "UninstallString"
  ${If} $0 != ""
      ExecWait '$0 /VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
  ${EndIf}
]==])

# File associations from pterm.iss ([Registry] section).
set (CPACK_NSIS_EXTRA_INSTALL_COMMANDS [==[
  WriteRegStr HKCR ".ppf" "" "PtermProfile"
  WriteRegStr HKCR "PtermProfile" "" "Pterm profile"
  WriteRegStr HKCR "PtermProfile\DefaultIcon" "" "$INSTDIR\bin\Pterm.exe,0"
  WriteRegStr HKCR "PtermProfile\shell\open\command" "" "$\"$INSTDIR\bin\Pterm.exe$\" $\"%1$\""
  WriteRegStr HKCR ".trc" "" "PtermTrace"
  WriteRegStr HKCR "PtermTrace" "" "Pterm trace file"
  WriteRegStr HKCR "PtermTrace\DefaultIcon" "" "$INSTDIR\bin\Pterm.exe,0"
  WriteRegStr HKCR "PtermTrace\shell\open\command" "" "$\"$INSTDIR\bin\Pterm.exe$\" $\"%1$\""
  WriteRegStr HKCR ".mte" "" "PtermFloppy"
  WriteRegStr HKCR "PtermFloppy" "" "Pterm floppy image"
  WriteRegStr HKCR "PtermFloppy\DefaultIcon" "" "$INSTDIR\bin\Pterm.exe,0"
  WriteRegStr HKCR "PtermFloppy\shell\open\command" "" "$\"$INSTDIR\bin\Pterm.exe$\" $\"%1$\""
  ; Tell the shell about the new associations (Inno: ChangesAssociations=True)
  System::Call 'Shell32::SHChangeNotify(i 0x8000000, i 0, i 0, i 0)'
]==])
set (CPACK_NSIS_EXTRA_UNINSTALL_COMMANDS [==[
  DeleteRegValue HKCR ".ppf" ""
  DeleteRegKey HKCR "PtermProfile"
  DeleteRegValue HKCR ".trc" ""
  DeleteRegKey HKCR "PtermTrace"
  DeleteRegValue HKCR ".mte" ""
  DeleteRegKey HKCR "PtermFloppy"
]==])
