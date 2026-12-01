@echo off
rem Double-click to install or update the OceanView OpenCode kit inside WSL.
echo Installing the OceanView OpenCode kit in WSL...
wsl.exe bash -lc "curl -fsSL https://raw.githubusercontent.com/chinnaraosatyam/oceanview-skills/main/install.sh | bash"
if errorlevel 1 (
  echo.
  echo Install failed. Check that WSL, curl and OpenCode are installed inside WSL.
) else (
  echo.
  echo Done. Open OpenCode in your oceanview_amazonconnect folder and run /mcps to sign in to atlassian.
)
pause
