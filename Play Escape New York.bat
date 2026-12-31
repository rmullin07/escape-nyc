@echo off
rem Opens the newest packaged city that passed its tests (Tools\city\promote.ps1 puts it there), at street level on St Marks Place.
rem The build holds a camera drive for speed tests; the start commands remove it so you can look around yourself.
set W=%~dp0Saved\StagedBuilds_good\Windows
if not exist "%W%\Engine\Binaries\Win64\UnrealGame.exe" set W=%~dp0Saved\StagedBuilds\Windows
rem For tests of a new build: set ENY_BUILD to its folder.
if not "%ENY_BUILD%"=="" set W=%ENY_BUILD%
if not exist "%W%\Engine\Binaries\Win64\UnrealGame.exe" (
  echo There is no packaged build yet. Run Tools\city\package.ps1 first.
  pause
  exit /b 1
)
rem Use the size of the main screen.
set S=1920x1080
for /f %%a in ('powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; [string]$b.Width+[char]120+$b.Height"') do set S=%%a
start "" "%W%\Engine\Binaries\Win64\UnrealGame.exe" "%W%\EscapeNewYork\EscapeNewYork.uproject" /Game/Maps/EastVillage -fullscreen -NoSplash -ExecCmds="r.SetRes %S%wf,t.MaxFPS 60,DisableAllScreenMessages,DestroyAll LevelSequenceActor,ViewSelf"