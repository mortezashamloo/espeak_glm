@echo off
setlocal EnableExtensions EnableDelayedExpansion
title eSpeak NG SAPI5 - install

rem  Usage:
rem    install-sapi.bat                 -> shows a menu, you choose the voices
rem    install-sapi.bat fa en-us de     -> installs exactly these voices without asking
rem  Voices that can be chosen are listed in the CAT line below (eSpeak name : Windows language id in hex : display name).

net session >nul 2>&1
if errorlevel 1 (
  echo Please close this window, right-click install-sapi.bat and choose "Run as administrator".
  pause
  exit /b 1
)

set "SRC=%~dp0"
set "DEST=%ProgramFiles%\eSpeak NG SAPI"
set "IS64="
if defined ProgramFiles(x86) set "IS64=1"
if defined ProgramW6432 set "DEST=%ProgramW6432%\eSpeak NG SAPI"
set "CLSID={61D23633-CE59-4101-8158-569FC6B51B49}"
set "R32="
if defined IS64 set "R32=/reg:32"
set "CAT=fa:429:Persian en-us:409:English-US en-gb:809:English-UK ar:401:Arabic tr:41F:Turkish de:407:German fr-fr:40C:French es:40A:Spanish ru:419:Russian hi:439:Hindi ur:420:Urdu"

set "MODE=menu"
if not "%~1"=="" set "MODE=args"

if "%MODE%"=="menu" (
  echo.
  echo Choose the voices to install:
  set "N=0"
  for %%E in (%CAT%) do (
    set /a N+=1
    for /f "tokens=1-3 delims=:" %%a in ("%%E") do echo   !N! - %%c  [eSpeak name: %%a]
  )
  echo.
  set "SEL=1 2"
  set /p "SEL=Type the numbers separated by spaces, A for all, or press Enter for [1 2]: "
  if /i "!SEL!"=="A" set "SEL=1 2 3 4 5 6 7 8 9 10 11"
  set "CUS="
  set /p "CUS=Extra voice (for example fa+f3), or press Enter to skip: "
  set "CL=429"
  if defined CUS set /p "CL=Windows language id in hex [429]: "
)

echo.
echo Close JAWS / NVDA / any program that is using eSpeak NG first, then press a key.
if "%MODE%"=="menu" pause

echo Copying files to "%DEST%" ...
if exist "%DEST%" rd /s /q "%DEST%" >nul 2>&1
mkdir "%DEST%" >nul 2>&1
xcopy "%SRC%espeak-ng-data" "%DEST%\espeak-ng-data\" /E /I /Y /Q >nul
if errorlevel 1 goto :copyfail
if exist "%SRC%x86\libespeak-ng.dll" (
  mkdir "%DEST%\x86" >nul 2>&1
  copy /Y "%SRC%x86\libespeak-ng.dll" "%DEST%\x86\" >nul
  if errorlevel 1 goto :copyfail
)
if defined IS64 if exist "%SRC%x64\libespeak-ng.dll" (
  mkdir "%DEST%\x64" >nul 2>&1
  copy /Y "%SRC%x64\libespeak-ng.dll" "%DEST%\x64\" >nul
  if errorlevel 1 goto :copyfail
)

echo Registering the SAPI5 engine ...
call :clsid "%R32%" "%DEST%\x86\libespeak-ng.dll"
if defined IS64 call :clsid /reg:64 "%DEST%\x64\libespeak-ng.dll"

echo Removing old eSpeak NG voices ...
call :cleantokens "%R32%"
if defined IS64 call :cleantokens /reg:64

echo Registering voices ...
if "%MODE%"=="args" (
  for %%A in (%*) do call :byname %%A
) else (
  for %%S in (!SEL!) do call :pick %%S
  if defined CUS call :voice "!CUS!" !CL! "!CUS!"
)

echo.
echo Done. In JAWS / NVDA / Windows choose a voice whose name starts with "eSpeak NG".
if "%MODE%"=="menu" pause
exit /b 0

:copyfail
echo Copying failed. Close every program that uses eSpeak NG (JAWS, NVDA) and run this file again.
pause
exit /b 1

:pick
set "FOUND=0"
set "I=0"
for %%E in (%CAT%) do (
  set /a I+=1
  if "!I!"=="%~1" (
    set "FOUND=1"
    for /f "tokens=1-3 delims=:" %%a in ("%%E") do call :voice %%a %%b %%c
  )
)
if "!FOUND!"=="0" echo Skipping "%~1" - there is no voice with this number.
exit /b 0

:byname
set "FOUND=0"
for %%E in (%CAT%) do for /f "tokens=1-3 delims=:" %%a in ("%%E") do if /i "%%a"=="%~1" (
  set "FOUND=1"
  call :voice %%a %%b %%c
)
if "!FOUND!"=="0" echo Unknown voice "%~1" - skipped.
exit /b 0

:cleantokens
for /f "tokens=*" %%K in ('reg query "HKLM\SOFTWARE\Microsoft\Speech\Voices\Tokens" %~1 2^>nul ^| findstr /i "eSpeakNG_"') do reg delete "%%K" /f %~1 >nul 2>&1
exit /b 0

:clsid
reg add "HKLM\SOFTWARE\Classes\CLSID\%CLSID%" /ve /d "eSpeakNG.TtsEngine" /f %~1 >nul
reg add "HKLM\SOFTWARE\Classes\CLSID\%CLSID%\InprocServer32" /ve /d "%~2" /f %~1 >nul
reg add "HKLM\SOFTWARE\Classes\CLSID\%CLSID%\InprocServer32" /v ThreadingModel /d Both /f %~1 >nul
exit /b 0

:voice
echo   voice %~1
call :voicev "%R32%" %1 %2 %3
if defined IS64 call :voicev /reg:64 %1 %2 %3
exit /b 0

:voicev
set "K=HKLM\SOFTWARE\Microsoft\Speech\Voices\Tokens\eSpeakNG_%~2"
reg add "%K%" /ve /d "eSpeak NG %~4" /f %~1 >nul
reg add "%K%" /v CLSID /d "%CLSID%" /f %~1 >nul
reg add "%K%" /v Path /d "%DEST%" /f %~1 >nul
reg add "%K%" /v VoiceName /d "%~2" /f %~1 >nul
reg add "%K%\Attributes" /v Name /d "eSpeak NG %~4" /f %~1 >nul
reg add "%K%\Attributes" /v Language /d "%~3" /f %~1 >nul
reg add "%K%\Attributes" /v Gender /d Male /f %~1 >nul
reg add "%K%\Attributes" /v Age /d Adult /f %~1 >nul
reg add "%K%\Attributes" /v Vendor /d "eSpeak NG" /f %~1 >nul
exit /b 0
