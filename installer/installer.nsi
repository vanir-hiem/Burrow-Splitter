; Windows installer for Burrow Splitter. Build: makensis /DVERSION=0.2.0 installer\installer.nsi (run from the repo root, after PyInstaller has made dist\Burrow Splitter).
Unicode true
!include "MUI2.nsh"
!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!define APPNAME "Burrow Splitter"
!define EXE "Burrow Splitter.exe"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\BurrowSplitter"
Name "${APPNAME}"
OutFile "..\dist\Burrow-Splitter-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Burrow Splitter"
InstallDirRegKey HKCU "Software\BurrowSplitter" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define MUI_ICON "..\launcher\icon.ico"
!define MUI_UNICON "..\launcher\icon.ico"
!define MUI_WELCOMEPAGE_TITLE "Burrow Splitter ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Split any song into Vocals, Drums, Bass, Guitar, Piano and Other, on your own computer.$\r$\n$\r$\nNo admin rights needed. The first time you open it, it downloads what it needs (about 3 GB, 5 to 15 minutes). After that it opens straight away."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Open Burrow Splitter now"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Install"
  ; An update leaves the desktop alone: only a first install adds the icon, so one that was moved or deleted stays that way.
  StrCpy $R9 "first"
  IfFileExists "$INSTDIR\${EXE}" 0 +2
  StrCpy $R9 "update"
  nsExec::Exec 'taskkill /IM "${EXE}" /F'
  Sleep 500
  ; The window runs in Python, not in ${EXE}: when it updates itself it may need a few seconds to close and let go of these files.
  StrCpy $0 0
  again:
  RMDir /r "$INSTDIR\_internal"
  IfFileExists "$INSTDIR\_internal\*.*" 0 gone
  IntOp $0 $0 + 1
  IntCmp $0 40 gone
  Sleep 500
  Goto again
  gone:
  SetOutPath "$INSTDIR"
  File /r "..\dist\Burrow Splitter\*.*"
  File "..\launcher\icon.ico"
  WriteUninstaller "$INSTDIR\Uninstall Burrow Splitter.exe"
  CreateDirectory "$SMPROGRAMS\Burrow Splitter"
  CreateShortcut "$SMPROGRAMS\Burrow Splitter\Burrow Splitter.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico"
  CreateShortcut "$SMPROGRAMS\Burrow Splitter\Uninstall Burrow Splitter.lnk" "$INSTDIR\Uninstall Burrow Splitter.exe"
  StrCmp $R9 "update" +2
  CreateShortcut "$DESKTOP\Burrow Splitter.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\icon.ico"
  WriteRegStr HKCU "Software\BurrowSplitter" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTKEY}" "Publisher" "vanir-hiem"
  WriteRegStr HKCU "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\icon.ico"
  WriteRegStr HKCU "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Uninstall Burrow Splitter.exe"'
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTKEY}" "NoRepair" 1
  ; Silent installs come from the app's own updater: open it again when done.
  IfSilent 0 +2
  Exec '"$INSTDIR\${EXE}"'
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /IM "${EXE}" /F'
  Sleep 500
  Delete "$DESKTOP\Burrow Splitter.lnk"
  RMDir /r "$SMPROGRAMS\Burrow Splitter"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UNINSTKEY}"
  DeleteRegKey HKCU "Software\BurrowSplitter"
  ; the downloaded engine and models (about 3 GB) and your settings live in %LOCALAPPDATA%\Burrow Splitter; ask before removing them
  IfSilent done
  MessageBox MB_YESNO|MB_ICONQUESTION "Also delete the downloaded engine, models and settings (about 3 GB)?$\r$\n$\r$\nYour split music is not touched." IDNO done
  RMDir /r "$LOCALAPPDATA\Burrow Splitter"
  done:
SectionEnd
