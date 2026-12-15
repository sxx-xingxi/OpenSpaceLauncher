$ErrorActionPreference='SilentlyContinue'
$exe = $args[0]
$log = Join-Path $env:TEMP 'osl-boot.log'
Remove-Item $log -Force
$t0 = Get-Date
Start-Process -FilePath $exe | Out-Null
$tProc = $null
for ($i=0; $i -lt 400; $i++) {
  $p = Get-Process -Name OSL -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($p) { $tProc = Get-Date; break }
  Start-Sleep -Milliseconds 25
}
$tMain = $null
for ($i=0; $i -lt 800; $i++) {
  if ((Test-Path $log) -and (Select-String -Path $log -Pattern 'main-shown' -Quiet)) { $tMain = Get-Date; break }
  Start-Sleep -Milliseconds 25
}
"--- boot log ---"
if (Test-Path $log) { Get-Content $log }
"--- timings ---"
if ($tProc) { "shell -> electron: {0} ms" -f [int]($tProc - $t0).TotalMilliseconds } else { "electron: NOT SEEN" }
if ($tMain) { "double-click -> main window: {0} ms" -f [int]($tMain - $t0).TotalMilliseconds } else { "main: NOT SEEN" }
