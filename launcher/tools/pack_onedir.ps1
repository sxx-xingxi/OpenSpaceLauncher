$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $PSScriptRoot
$proj = Split-Path -Parent $here
Push-Location $here
try {
  $env:ELECTRON_MIRROR = 'https://npmmirror.com/mirrors/electron/'
  $env:ELECTRON_BUILDER_BINARIES_MIRROR = 'https://npmmirror.com/mirrors/electron-builder-binaries/'

  Write-Host '[1/5] 构建 onedir ...'
  & .\node_modules\.bin\electron-builder --win dir --config.directories.output=build\out 2>&1 | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "electron-builder 失败 exit=$LASTEXITCODE" }

  $src = Join-Path $here 'build\out\win-unpacked'
  if (-not (Test-Path (Join-Path $src 'OSL.exe'))) { throw "找不到 $src\OSL.exe" }

  $ver = (Select-String -Path package.json -Pattern '"releaseVersion"\s*:\s*"([^"]+)"').Matches[0].Groups[1].Value
  $pkgName = "OSL-$ver"
  $pkg = Join-Path $here "build\pkg\$pkgName"
  Write-Host "[2/5] 组装 $pkg ..."
  if (Test-Path (Join-Path $here 'build\pkg')) { Remove-Item (Join-Path $here 'build\pkg') -Recurse -Force }
  New-Item -ItemType Directory -Path (Join-Path $pkg 'OSL') -Force | Out-Null
  Copy-Item "$src\*" (Join-Path $pkg 'OSL') -Recurse -Force

  Write-Host '[3/5] 放入服务端 / 默认模板 / mitm / 登录桩 ...'
  $res = Join-Path $pkg 'OSL\resources'
  New-Item -ItemType Directory -Path (Join-Path $res 'server') -Force | Out-Null
  New-Item -ItemType Directory -Path (Join-Path $res 'defaults\templates') -Force | Out-Null
  $srvExe = Join-Path $proj 'server\ofps_headless\dist\ofps-server.exe'
  if (-not (Test-Path $srvExe)) { throw "缺少服务端 $srvExe（先按 server/ofps_headless/README 构建）" }
  Copy-Item $srvExe (Join-Path $res 'server\ofps-server.exe') -Force
  $resSrc = Join-Path $proj 'server\of-ps\resources'
  foreach ($need in @('data', 'swirlnoisetexture')) {
    if (-not (Test-Path (Join-Path $resSrc $need))) { throw "缺少游戏资源 server/of-ps/resources/$need，见 README 的数据来源说明" }
  }
  Copy-Item $resSrc (Join-Path $res 'server\resources') -Recurse -Force
  $srvDb = Join-Path $res 'server\resources\player.db'
  if (Test-Path $srvDb) { Remove-Item $srvDb -Force }
  $tplSrc = Join-Path $proj 'server\of-ps\templates'
  if (Test-Path $tplSrc) {
    $tpls = @(Get-ChildItem $tplSrc -Filter '*.json.gz' -File -ErrorAction SilentlyContinue)
    if ($tpls.Count -gt 0) { Copy-Item (Join-Path $tplSrc '*.json.gz') (Join-Path $res 'defaults\templates') -Force }
    else { Write-Host '  [提示] server/of-ps/templates 里没有默认模板，本次不打进包' }
  }
  $mitmSrc = Join-Path $proj 'server\mitm'
  foreach ($n in @('mitmdump.exe', 'Redirect.py', 'mitmproxy-ca-cert.cer', 'conf')) {
    if (-not (Test-Path (Join-Path $mitmSrc $n))) { throw "缺少 server/mitm/$n，先按 server/mitm/README 构建 mitmdump 并生成证书" }
  }
  Copy-Item $mitmSrc (Join-Path $res 'mitm') -Recurse -Force
  $stubSrc = Join-Path $proj 'server\sdk_stub\dist\PCSDKUI'
  if (Test-Path $stubSrc) { New-Item -ItemType Directory -Path (Join-Path $res 'sdk_stub') -Force | Out-Null; Copy-Item $stubSrc (Join-Path $res 'sdk_stub\PCSDKUI') -Recurse -Force }
  else { Write-Host '  [提示] 没有 server/sdk_stub/dist/PCSDKUI，跳过登录桩（需要时先按 server/sdk_stub/README 构建）' }
  & (Join-Path $here 'tools\build_updater.ps1') 2>&1 | Out-Host
  $updaterExe = Join-Path $here 'tools\OSLUpdater.exe'
  if (-not (Test-Path $updaterExe)) { throw "缺少 $updaterExe，tools\build_updater.ps1 没跑成功" }
  New-Item -ItemType Directory -Path (Join-Path $res 'updater') -Force | Out-Null
  Copy-Item $updaterExe (Join-Path $res 'updater\OSLUpdater.exe') -Force

  Write-Host '[4/5] 建存档/日志目录，放外层启动器和更新日志 ...'
  $dataDir = Join-Path $pkg '存档'
  foreach ($d in @('templates', '头像', '备份', '账号导出')) { New-Item -ItemType Directory -Path (Join-Path $dataDir $d) -Force | Out-Null }
  $logDir = Join-Path $pkg '日志'
  foreach ($d in @('诊断包', '旧更新日志')) { New-Item -ItemType Directory -Path (Join-Path $logDir $d) -Force | Out-Null }
  $change = Join-Path $here "更新日志-$ver.txt"
  if (-not (Test-Path $change)) { throw "缺少 $change" }
  Copy-Item $change (Join-Path $pkg "更新日志-$ver.txt") -Force
  & (Join-Path $here 'tools\build_stub.ps1') 2>&1 | Out-Host
  $stub = Join-Path $here 'tools\OpenSpaceLauncher.exe'
  if (-not (Test-Path $stub)) { throw "缺少 $stub，tools\build_stub.ps1 没跑成功" }
  $outerName = 'OpenSpace Launcher 开放空间.exe'
  Copy-Item $stub (Join-Path $pkg $outerName) -Force
  $outer = Get-Item (Join-Path $pkg $outerName)
  Write-Host ("  外层 exe {0}  {1:N0} 字节" -f $outer.Name, $outer.Length)

  Write-Host '[5/5] 打包 zip ...'
  $py = $env:OSL_PY
  if (-not $py) {
    $v = Join-Path $proj 'server\of-ps\.venv\Scripts\python.exe'
    if (Test-Path $v) { $py = $v } else { $py = 'python' }
  }
  & $py (Join-Path $here 'tools\mkzip.py') 2>&1 | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "mkzip 失败 exit=$LASTEXITCODE" }
  & $py (Join-Path $here 'tools\mkupdate.py') 2>&1 | Out-Host
  if ($LASTEXITCODE -ne 0) { throw "mkupdate 失败 exit=$LASTEXITCODE" }
}
finally { Pop-Location }
