# 抓取开放空间客户端与官服之间的流量（需要管理员权限运行）
# 用法：右键「以管理员身份运行 PowerShell」，然后执行本脚本
$ErrorActionPreference = "Stop"
if ($env:OSL_CAPTURE_DIR) {
    $out = $env:OSL_CAPTURE_DIR
} else {
    $out = Join-Path $PSScriptRoot "抓包"
}
New-Item -ItemType Directory -Force -Path $out | Out-Null

$etl = Join-Path $out "capture.etl"
$pcap = Join-Path $out "capture.pcapng"

Write-Host "=== 1/4 清理旧过滤器与旧文件" -ForegroundColor Cyan
PktMon filter remove 2>$null | Out-Null
Remove-Item $etl, $pcap -Force -ErrorAction SilentlyContinue

Write-Host "=== 2/4 添加过滤器（网关端口 11001-11004 / 21001 / 21002 与 11033）" -ForegroundColor Cyan
foreach ($p in 11001,11002,11003,11004,11033,21001,21002) {
    PktMon filter add -p $p -t TCP 2>$null | Out-Null
}
PktMon filter list

Write-Host ""
Write-Host "=== 3/4 开始抓包" -ForegroundColor Cyan
PktMon start --capture --pkt-size 0 -f $etl --comp 0

Write-Host ""
Write-Host "现在请：启动游戏 -> 正常登录你的原号 -> 进游戏后把下面这些东西逐个打开一遍" -ForegroundColor Yellow
Write-Host "  角色 / 背包 / 装备 / 宠物 / 邮件 / 商店 / 家园(进一次房子) / 图鉴 / 任务" -ForegroundColor Yellow
Write-Host "开得越全，抓到的越全。开完回到游戏主界面，再回来按回车停止抓包。" -ForegroundColor Yellow
Read-Host "全部开完后，按回车停止抓包"

Write-Host "=== 4/4 停止并转换格式" -ForegroundColor Cyan
PktMon stop
Start-Sleep -Seconds 2
PktMon etl2pcap $etl -o $pcap
PktMon filter remove 2>$null | Out-Null

Write-Host ""
Write-Host "完成：" -ForegroundColor Green
Get-ChildItem $etl, $pcap -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
