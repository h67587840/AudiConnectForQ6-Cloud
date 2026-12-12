@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
set "APP_VERSION="
if not exist "VERSION.txt" (echo ERROR: Missing VERSION.txt.& goto fail)
set /p "APP_VERSION=" < "VERSION.txt"
if not defined APP_VERSION (echo ERROR: Empty VERSION.txt.& goto fail)
set "FLAVOR=%~2"
if not defined FLAVOR set "FLAVOR=Full"
if /I "%FLAVOR%"=="Full" goto full
if /I "%FLAVOR%"=="Lite" goto lite
echo ERROR: Unknown build mode. Use Full or Lite.
goto fail
:full
set "FLAVOR=Full"
set "STAGE_NAME=stage-full"
set "SELF_CONTAINED=true"
set "ISCC_DEFINE="
goto mode_ready
:lite
set "FLAVOR=Lite"
set "STAGE_NAME=stage-lite"
set "SELF_CONTAINED=false"
set "ISCC_DEFINE=/DLiteBuild=1"
:mode_ready
set "SETUP_NAME=AudiConnect_V%APP_VERSION%_%FLAVOR%_Setup.exe"
echo Building AudiConnect V%APP_VERSION% %FLAVOR%...
rem Build on Windows using .NET 8 SDK and Inno Setup 6.
rem No execution policy changes. Review source and obtain approval before distribution.
where dotnet.exe >nul 2>&1
if errorlevel 1 (echo ERROR: Install .NET 8 SDK first.& goto fail)
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (echo ERROR: Install Inno Setup 6 first. https://jrsoftware.org/isdl.php& goto fail)
set "CURLROOT=%~1"
if not defined CURLROOT if exist "%CD%\AudiConnect.Web\tools\curl\bin\curl.exe" set "CURLROOT=%CD%\AudiConnect.Web\tools\curl"
if not defined CURLROOT if exist "%CD%\tools\curl\bin\curl.exe" set "CURLROOT=%CD%\tools\curl"
if not defined CURLROOT if exist "C:\tools\curl\bin\curl.exe" set "CURLROOT=C:\tools\curl"
if not defined CURLROOT (echo ERROR: Portable OpenSSL curl is required for Windows 10 support.& echo Usage: Build-Setup.cmd "C:\tools\curl" Full or Lite& goto fail)
if not exist "%CURLROOT%\bin\curl.exe" (echo ERROR: Missing curl.exe.& goto fail)
"%CURLROOT%\bin\curl.exe" -q --version
if errorlevel 1 goto fail
"%CURLROOT%\bin\curl.exe" -q --version | findstr /I /C:"OpenSSL/" /C:"LibreSSL/" >nul
if errorlevel 1 (echo ERROR: OpenSSL or LibreSSL curl is required.& goto fail)
"%CURLROOT%\bin\curl.exe" -q --version | findstr /I /C:"Schannel" >nul
if not errorlevel 1 (echo ERROR: Schannel curl is not supported for this package.& goto fail)
set "STAGE=%CD%\installer\%STAGE_NAME%"
if exist "%STAGE%" (echo ERROR: installer\%STAGE_NAME% already exists. Rename that build folder and retry.& goto fail)
if exist "%CD%\installer\output\%SETUP_NAME%" (echo ERROR: Setup already exists. Move the previous EXE before rebuilding.& goto fail)
echo [1/3] Publishing Web Server...
dotnet publish AudiConnect.Web\AudiConnect.Web.csproj -c Release -r win-x64 --self-contained %SELF_CONTAINED% -p:PublishSingleFile=false -p:PublishTrimmed=false -o "%STAGE%\Web"
if errorlevel 1 goto fail
echo [2/3] Publishing Launcher...
dotnet publish AudiConnect.Launcher\AudiConnect.Launcher.csproj -c Release -r win-x64 --self-contained %SELF_CONTAINED% -p:PublishSingleFile=false -p:PublishTrimmed=false -o "%STAGE%"
if errorlevel 1 goto fail
robocopy "%CURLROOT%" "%STAGE%\Web\tools\curl" /E /R:1 /W:1 /NFL /NDL /NJH /NJS
if errorlevel 8 goto fail
copy /Y "LICENSE" "%STAGE%\LICENSE" >nul
if errorlevel 1 goto fail
copy /Y "THIRD_PARTY_NOTICES.md" "%STAGE%\THIRD_PARTY_NOTICES.md" >nul
if errorlevel 1 goto fail
robocopy "LICENSES" "%STAGE%\LICENSES" /E /R:1 /W:1 /NFL /NDL /NJH /NJS
if errorlevel 8 goto fail
for %%F in ("AudiConnect.exe" "Web\AudiConnect.Web.exe" "Web\wwwroot\index.html" "Web\appsettings.json" "Web\Services\vehicle-fields.json" "Web\tools\curl\bin\curl.exe") do if not exist "%STAGE%\%%~F" (echo ERROR: Missing %%~F& goto fail)
rem Verify publish layout, including framework-dependent runtime config files.
for %%F in ("AudiConnect.runtimeconfig.json" "Web\AudiConnect.Web.runtimeconfig.json") do if not exist "%STAGE%\%%~F" (echo ERROR: Missing %%~F& goto fail)
if /I "%FLAVOR%"=="Full" (
    if not exist "%STAGE%\coreclr.dll" (echo ERROR: Launcher runtime is missing.& goto fail)
    if not exist "%STAGE%\Web\coreclr.dll" (echo ERROR: Web runtime is missing.& goto fail)
) else (
    if exist "%STAGE%\coreclr.dll" (echo ERROR: Lite unexpectedly includes the Launcher runtime.& goto fail)
    if exist "%STAGE%\Web\coreclr.dll" (echo ERROR: Lite unexpectedly includes the Web runtime.& goto fail)
)
echo [3/3] Creating installer with LZMA2 ultra64 compression...
"%ISCC%" %ISCC_DEFINE% "%CD%\installer\AudiConnect.iss"
if errorlevel 1 goto fail
if not exist "%CD%\installer\output\%SETUP_NAME%" goto fail
echo SUCCESS: "%CD%\installer\output\%SETUP_NAME%"
explorer "%CD%\installer\output"
exit /b 0
:fail
echo Build failed. Review the error above. No new installer is confirmed.
pause
exit /b 1
