@echo off
rem Opens the newest packaged city at street level on St Marks Place.
rem The build holds a camera drive for speed tests; the start commands remove it so you can look around yourself.
set W=%~dp0Saved\StagedBuilds\Windows
if not exist "%W%\Engine\Binaries\Win64\UnrealGame.exe" (
  echo There is no packaged build yet. Run Tools\city\package.ps1 first.
  pause
  exit /b 1
)
start "" "%W%\Engine\Binaries\Win64\UnrealGame.exe" "%W%\EscapeNewYork\EscapeNewYork.uproject" /Game/Maps/EastVillage -fullscreen -NoSplash -ExecCmds="r.SetRes 1920x1080wf,t.MaxFPS 60,DisableAllScreenMessages,DestroyAll LevelSequenceActor,ViewSelf"