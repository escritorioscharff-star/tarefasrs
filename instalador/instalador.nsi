Unicode True
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!define NOME "Tarefas RS"
!ifndef VERSAO
  !error "Use instalador/gera.py"
!endif
!define CHAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\TarefasRS"
Name "${NOME}"
OutFile "Instalador-TarefasRS-${VERSAO}.exe"
; instala só para o usuário: não pede senha de administrador
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\TarefasRS"
SetCompressor /SOLID lzma
BrandingText "Ricardo Scharff Assessoria Contábil – CRC/RS 069487"
VIProductVersion "${VERSAO}.0"
VIAddVersionKey /LANG=1046 "ProductName" "${NOME}"
VIAddVersionKey /LANG=1046 "FileDescription" "Instalador do ${NOME}"
VIAddVersionKey /LANG=1046 "CompanyName" "Ricardo Scharff Assessoria Contábil"
VIAddVersionKey /LANG=1046 "LegalCopyright" "Ricardo Scharff Assessoria Contábil"
VIAddVersionKey /LANG=1046 "FileVersion" "${VERSAO}"
!define MUI_ICON "pacote\icone.ico"
!define MUI_UNICON "pacote\icone.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "lateral.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "lateral.bmp"
!define MUI_WELCOMEPAGE_TITLE "Instalar o ${NOME}"
!define MUI_WELCOMEPAGE_TEXT "O programa já vem completo: não precisa instalar o Python nem mais nada.$\r$\n$\r$\nEle cria um ícone na área de trabalho e no menu Iniciar.$\r$\n$\r$\nSe você já usa o ${NOME} neste computador, suas tarefas continuam como estão.$\r$\n$\r$\nClique em Instalar para continuar."
!define MUI_FINISHPAGE_TITLE "${NOME} instalado"
!define MUI_FINISHPAGE_TEXT "Para abrir, use o ícone ${NOME} na área de trabalho."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o ${NOME} agora"
!define MUI_FINISHPAGE_RUN_FUNCTION Abrir
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"

!macro FECHADO
  StrCpy $1 0
  confere:
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 livre
  ClearErrors
  FileOpen $0 "$INSTDIR\python\pythonw.exe" a
  IfErrors 0 fecha
  ; na atualização automática, espera o programa fechar (até 30 segundos)
  IfSilent 0 pergunta
  IntOp $1 $1 + 1
  IntCmp $1 60 pergunta 0 pergunta
  Sleep 500
  Goto confere
  pergunta:
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "O ${NOME} está aberto. Feche o programa e clique em Repetir." /SD IDCANCEL IDRETRY confere
  Abort
  fecha:
  FileClose $0
  livre:
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "O ${NOME} precisa do Windows 10 ou 11 de 64 bits." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Function Abrir
  SetOutPath "$INSTDIR"
  Exec '"$INSTDIR\python\pythonw.exe" "$INSTDIR\tarefas_rs.py"'
FunctionEnd

Section
  !insertmacro FECHADO
  SetOutPath "$INSTDIR"
  Delete "$INSTDIR\tarefas_iniciais.json"
  File /r "pacote\*"
  CreateShortcut "$DESKTOP\${NOME}.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\tarefas_rs.py"' "$INSTDIR\icone.ico"
  CreateShortcut "$SMPROGRAMS\${NOME}.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\tarefas_rs.py"' "$INSTDIR\icone.ico"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "${CHAVE}" "DisplayName" "${NOME}"
  WriteRegStr HKCU "${CHAVE}" "DisplayVersion" "${VERSAO}"
  WriteRegStr HKCU "${CHAVE}" "Publisher" "Ricardo Scharff Assessoria Contábil"
  WriteRegStr HKCU "${CHAVE}" "DisplayIcon" "$INSTDIR\icone.ico"
  WriteRegStr HKCU "${CHAVE}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${CHAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CHAVE}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${CHAVE}" "EstimatedSize" $0
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/ATUALIZA" $1
  IfErrors fim
  Call Abrir
  fim:
SectionEnd

; remove só o programa; as tarefas em %APPDATA%\TarefasRS ficam
Section "Uninstall"
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\TarefasRS"
  !insertmacro FECHADO
  Delete "$DESKTOP\${NOME}.lnk"
  Delete "$SMPROGRAMS\${NOME}.lnk"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\web"
  Delete "$INSTDIR\tarefas_rs.py"
  RMDir /r "$INSTDIR\__pycache__"
  Delete "$INSTDIR\icone.ico"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CHAVE}"
SectionEnd
