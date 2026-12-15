$ErrorActionPreference='Stop'
$here = Split-Path -Parent $PSScriptRoot
Push-Location $here
try {
  $csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
  if (-not (Test-Path $csc)) { $csc = 'C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe' }
  if (-not (Test-Path $csc)) { throw '找不到 csc.exe（需要 .NET Framework 4）' }
  # 源码是 UTF-8 无 BOM，必须显式指定 codepage，否则中文路径会按 ANSI 编译成乱码
  & $csc /nologo /codepage:65001 /target:winexe /optimize+ /r:System.Management.dll /out:tools\OSLUpdater.exe 'tools\updater.cs' | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "编译更新器失败 exit=$LASTEXITCODE" }
  Get-Item 'tools\OSLUpdater.exe' | ForEach-Object { Write-Host ("[OK] {0}  {1:N0} 字节" -f $_.Name, $_.Length) }
}
finally { Pop-Location }
