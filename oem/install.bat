@echo off
echo ============================================
echo  Exact Audio Copy - Automated Installation
echo ============================================

REM Install EAC silently if the installer is present
if exist "C:\OEM\EAC_Setup.exe" (
    echo Installing Exact Audio Copy...
    start /wait C:\OEM\EAC_Setup.exe /S
    echo EAC installation complete.
) else (
    echo WARNING: EAC_Setup.exe not found in C:\OEM\
    echo Please download the installer from exactaudiocopy.de
    echo and place it in the oem/ directory as EAC_Setup.exe
)
