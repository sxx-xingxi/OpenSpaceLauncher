$ErrorActionPreference='Stop'
$here = Split-Path -Parent $PSScriptRoot
Push-Location $here
try {
  $csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
  if (-not (Test-Path $csc)) { $csc = 'C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe' }
  if (-not (Test-Path $csc)) { throw '找不到 csc.exe（需要 .NET Framework 4）' }
  $ico = Join-Path $here 'assets\icon.ico'
  if (-not (Test-Path $ico)) { throw "缺少图标 $ico" }
  # 版本号跟 package.json 走，避免 exe 属性里的版本跟包版本对不上
  $ver = (Select-String -Path (Join-Path $here 'package.json') -Pattern '"version"\s*:\s*"([^"]+)"').Matches[0].Groups[1].Value
  $asminfo = Join-Path $here 'tools\_stub_version.cs'
  $asm = @"
using System.Reflection;
[assembly: AssemblyVersion("$ver.0")]
[assembly: AssemblyFileVersion("$ver.0")]
"@
  Set-Content -Path $asminfo -Value $asm -Encoding UTF8
  & $csc /nologo /target:winexe /optimize+ "/win32icon:$ico" "/out:tools\OpenSpaceLauncher.exe" 'tools\launcher_stub.cs' $asminfo | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "编译失败 exit=$LASTEXITCODE" }
  Get-Item 'tools\OpenSpaceLauncher.exe' | ForEach-Object { Write-Host ("[OK] {0}  {1:N0} 字节  v{2}" -f $_.Name, $_.Length, $ver) }
}
finally { Pop-Location }
