@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || goto project_missing
if not exist "scripts\local.py" goto download_project
if not exist "frontend\package.json" goto download_project
set "PATH=%USERPROFILE%\.local\bin;%LOCALAPPDATA%\Microsoft\WinGet\Links;%LOCALAPPDATA%\Programs\Ollama;%PATH%"
where uv >nul 2>&1 || (
    call :install astral-sh.uv || goto failed
)
call :node_ready || (
    call :install OpenJS.NodeJS || goto failed
    set "PATH=%ProgramFiles%\nodejs;%LOCALAPPDATA%\Programs\nodejs;%PATH%"
)
call :node_ready || goto failed
where ollama >nul 2>&1 || (
    call :install Ollama.Ollama || echo Ollama installation failed. Foliotrace will still start.
)

uv run --no-project --python 3.14 python "scripts\local.py" start --open-browser --check-model
if not errorlevel 1 exit /b 0
goto failed

:download_project
powershell.exe -NoProfile -STA -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$parent = $env:FOLIOTRACE_INSTALL_DIR;" ^
    "if (-not $parent) { Add-Type -AssemblyName System.Windows.Forms; $picker = New-Object System.Windows.Forms.FolderBrowserDialog; $picker.Description = 'Choose where to save Foliotrace'; if ($picker.ShowDialog() -ne 'OK') { Write-Host 'No installation folder was selected.'; exit 0 }; $parent = $picker.SelectedPath; $picker.Dispose() };" ^
    "$parent = (Get-Item -LiteralPath $parent).FullName; $project = Join-Path $parent 'Foliotrace'; if (Test-Path -LiteralPath $project) { throw 'Foliotrace already exists there. Open its launcher or choose another folder.' };" ^
    "$temp = Join-Path $parent ('.foliotrace-download-' + [guid]::NewGuid()); New-Item -Path $temp -ItemType Directory | Out-Null;" ^
    "try { $archive = Join-Path $temp 'source.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/costinEEST/foliotrace/archive/refs/heads/main.zip' -OutFile $archive; if (Get-Command Expand-Archive -ErrorAction SilentlyContinue) { Expand-Archive -LiteralPath $archive -DestinationPath $temp } elseif (Get-Command tar.exe -ErrorAction SilentlyContinue) { tar.exe -xf $archive -C $temp; if ($LASTEXITCODE) { throw 'Could not extract the project ZIP.' } } else { throw 'Expand-Archive and tar.exe are unavailable.' }; $source = Join-Path $temp 'foliotrace-main'; if (-not (Test-Path -LiteralPath (Join-Path $source 'scripts/local.py')) -or -not (Test-Path -LiteralPath (Join-Path $source 'frontend/package.json'))) { throw 'The downloaded project is incomplete.' }; Move-Item -LiteralPath $source -Destination $project } finally { Remove-Item -LiteralPath $temp -Recurse -Force };" ^
    "& (Join-Path $project 'Start Foliotrace.cmd'); exit $LASTEXITCODE"
if not errorlevel 1 exit /b 0
echo Could not finish the download or setup. Check access to GitHub. For a private repository, extract the ZIP downloaded while signed in.
goto failed

:node_ready
node -e "process.exit(Number(process.versions.node.split('.')[0]) < 26)" >nul 2>&1 || exit /b 1
where npm >nul 2>&1 || exit /b 1
where npx >nul 2>&1
exit /b %errorlevel%

:install
where winget >nul 2>&1 || (
    echo Winget is missing. Install or update App Installer from the Microsoft Store.
    exit /b 1
)
winget install --id %1 --exact --source winget
exit /b %errorlevel%

:project_missing
echo Extract the entire project to a folder on your local drive before running setup.

:failed
echo.
echo Setup did not finish. Check the message above, then reopen Start Foliotrace.cmd.
pause
exit /b 1
