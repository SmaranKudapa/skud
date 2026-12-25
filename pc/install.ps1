# Puts Skud on this computer. In PowerShell:  irm https://raw.githubusercontent.com/SmaranKudapa/skud/main/pc/install.ps1 | iex
# Everything goes into one folder, %LOCALAPPDATA%\Skud. Needs no administrator. To remove it: Quit in Skud, untick "Start when I sign in", delete that folder and the Start menu entry.
& {
  $ErrorActionPreference = 'Stop'
  $home_ = Join-Path $env:LOCALAPPDATA 'Skud'; $code = Join-Path $home_ 'code'
  function Again { $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path }
  function Need($exe, $id) {
    if (Get-Command $exe -ErrorAction SilentlyContinue) { return }
    Write-Host "Installing $exe ..."
    winget install --id $id -e --source winget --accept-source-agreements --accept-package-agreements --silent | Out-Null
    Again
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { throw "$exe could not be installed. Close this window, open a new one and try again." }
  }
  function Ran($what) { if ($LASTEXITCODE -ne 0) { throw "$what did not work" } }
  Need git Git.Git
  Need uv astral-sh.uv
  New-Item -ItemType Directory -Force $home_ | Out-Null
  if (-not (Test-Path (Join-Path $code '.git'))) {
    Write-Host 'Getting Skud ...'
    git clone -q -c core.autocrlf=false https://github.com/SmaranKudapa/skud.git $code; Ran 'Getting the code'
  } else { git -C $code fetch -q origin main; Ran 'Getting the code'; git -C $code reset -q --hard origin/main }
  Write-Host 'Getting Python and its packages. This takes a few minutes ...'
  $py = Join-Path $home_ 'python'
  if (-not (Test-Path $py)) { uv venv -q --python 3.13 --managed-python $py; Ran 'Getting Python' }
  uv pip install -q --python "$py\Scripts\python.exe" -r "$code\requirements.txt" keyring pystray pillow; Ran 'Getting the packages'
  if (-not $env:SKUD_TEST) {
    Write-Host 'Checking your GitHub sign-in. If a browser opens, sign in there ...'
    git -C $code push -q --dry-run origin HEAD:refs/heads/hello; Ran 'Signing in to GitHub'
  }
  $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Skud.lnk'))
  $s.TargetPath = "$py\Scripts\pythonw.exe"; $s.Arguments = '-m pc'; $s.WorkingDirectory = $code; $s.IconLocation = "$code\pc\skud.ico"; $s.Save()
  if (-not $env:SKUD_TEST) { Start-Process "$py\Scripts\pythonw.exe" -ArgumentList '-m','pc' -WorkingDirectory $code }
  Write-Host 'Done. Skud is open, and it is in your Start menu from now on.'
}
