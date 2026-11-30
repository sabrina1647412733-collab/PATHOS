# PATHOS Windows Server deployment (PowerShell 7, native, no Docker)
# Run as Administrator in an elevated PowerShell 7 window.
param(
    [string]$InstallRoot = 'C:\PATHOS',
    [string]$PackageZip = '',
    [string]$PgHost = '127.0.0.1',
    [int]$PgPort = 5432,
    [string]$PgSuperUser = 'postgres',
    [string]$PgSuperPassword = '',
    [string]$DbName = 'pathos',
    [string]$DbUser = 'pathos',
    [string]$ApiToken = '',
    [switch]$SkipSeed,
    [switch]$SkipTasks
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function New-RandomHex([int]$Bytes = 24) {
    $buffer = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    return (($buffer | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Find-Executable([string[]]$Candidates, [string]$Name) {
    foreach ($candidate in $Candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    throw "未找到 $Name，请先安装并加入 PATH。"
}

function Invoke-Psql([string]$Database, [string]$Sql, [string]$User = $PgSuperUser) {
    $oldPassword = $env:PGPASSWORD
    $env:PGPASSWORD = $script:superPassword
    try {
        & $script:psql -h $PgHost -p $PgPort -U $User -d $Database -v ON_ERROR_STOP=1 -c $Sql | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "psql 执行失败，退出码 $LASTEXITCODE" }
    }
    finally {
        $env:PGPASSWORD = $oldPassword
    }
}

function Get-PsqlScalar([string]$Database, [string]$Sql) {
    $oldPassword = $env:PGPASSWORD
    $env:PGPASSWORD = $script:superPassword
    try {
        $result = & $script:psql -h $PgHost -p $PgPort -U $PgSuperUser -d $Database -tAc $Sql
        if ($LASTEXITCODE -ne 0) { throw "psql 查询失败，退出码 $LASTEXITCODE" }
        return (($result | Out-String).Trim())
    }
    finally {
        $env:PGPASSWORD = $oldPassword
    }
}

$isWindows = if ($PSVersionTable.PSVersion.Major -lt 6) { $true } else { $IsWindows }
if (-not $isWindows) { throw '此脚本仅支持 Windows Server。' }
$currentIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $currentIdentity
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw '请用管理员权限运行 PowerShell 5.1+（推荐 PowerShell 7）。'
}

$script:psql = Find-Executable @(
    'C:\Program Files\PostgreSQL\17\bin\psql.exe',
    'C:\Program Files\PostgreSQL\16\bin\psql.exe'
) 'psql.exe'
$pyLauncher = Find-Executable @('C:\Windows\py.exe') 'py.exe'

if ($PackageZip) {
    if (-not (Test-Path $PackageZip)) { throw "发布包不存在：$PackageZip" }
    New-Item -ItemType Directory -Force $InstallRoot | Out-Null
    Expand-Archive -Path $PackageZip -DestinationPath $InstallRoot -Force
    Write-Host "已解压发布包到 $InstallRoot" -ForegroundColor Green
}
if (-not (Test-Path (Join-Path $InstallRoot 'backend\requirements.txt'))) {
    throw "安装目录不完整：$InstallRoot\backend\requirements.txt 不存在。请用 -PackageZip 或先解压完整发布包。"
}

if (-not $PgSuperPassword) {
    $secure = Read-Host "请输入 PostgreSQL 超级用户 $PgSuperUser 的密码" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $PgSuperPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
$script:superPassword = $PgSuperPassword
$dbPassword = New-RandomHex 24
$apiToken = if ($ApiToken) { $ApiToken } else { New-RandomHex 32 }
$escapedPassword = $dbPassword.Replace("'", "''")

$roleExists = Get-PsqlScalar 'postgres' "SELECT 1 FROM pg_roles WHERE rolname = '$DbUser'"
if ($roleExists -ne '1') {
    Invoke-Psql 'postgres' "CREATE ROLE $DbUser LOGIN PASSWORD '$escapedPassword'"
    Write-Host "已创建数据库角色 $DbUser" -ForegroundColor Green
} else {
    Invoke-Psql 'postgres' "ALTER ROLE $DbUser WITH PASSWORD '$escapedPassword'"
    Write-Host "数据库角色已存在，已更新密码" -ForegroundColor Yellow
}

$databaseExists = Get-PsqlScalar 'postgres' "SELECT 1 FROM pg_database WHERE datname = '$DbName'"
if ($databaseExists -ne '1') {
    Invoke-Psql 'postgres' "CREATE DATABASE $DbName OWNER $DbUser"
    Write-Host "已创建数据库 $DbName" -ForegroundColor Green
} else {
    Write-Host "数据库 $DbName 已存在，保留现有数据" -ForegroundColor Yellow
}
Invoke-Psql $DbName 'CREATE EXTENSION IF NOT EXISTS postgis'

$envPath = Join-Path $InstallRoot '.env'
if (Test-Path $envPath) {
    $backup = "$envPath.$(Get-Date -Format 'yyyyMMddHHmmss').bak"
    Copy-Item $envPath $backup
    Write-Host "已备份现有 .env 到 $backup" -ForegroundColor Yellow
}
$envText = @"
DATABASE_URL=postgresql+psycopg://${DbUser}:${dbPassword}@${PgHost}:${PgPort}/${DbName}
STORAGE_ROOT=$($InstallRoot.Replace('\','/'))/storage
PATHOS_API_TOKEN=$apiToken
"@
[IO.File]::WriteAllText($envPath, $envText, (New-Object System.Text.UTF8Encoding($false)))
New-Item -ItemType Directory -Force (Join-Path $InstallRoot 'storage') | Out-Null
Write-Host "已写入 $envPath" -ForegroundColor Green

$backend = Join-Path $InstallRoot 'backend'
$venvPython = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) {
    & $pyLauncher -3.12 -m venv (Join-Path $backend '.venv')
    if ($LASTEXITCODE -ne 0) { throw '创建 Python 虚拟环境失败（需要 Python 3.12）。' }
}
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $backend 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw '安装 Python 依赖失败。' }

Push-Location $backend
try {
    & $venvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Alembic 迁移失败。' }
    if (-not $SkipSeed) {
        & $venvPython -m app.catalog_seed
        if ($LASTEXITCODE -ne 0) { throw 'catalog_seed 失败。' }
        & $venvPython -m app.covid (Join-Path $InstallRoot 'data\WHO-COVID-19-weekly.csv')
        if ($LASTEXITCODE -ne 0) { throw 'WHO 数据导入失败。' }
        & $venvPython -m app.geography
        if ($LASTEXITCODE -ne 0) { throw '地理数据导入失败。' }
        & $venvPython -m app.multi_disease
        if ($LASTEXITCODE -ne 0) { throw '多病种数据导入失败。' }
    }
}
finally { Pop-Location }

if (-not $SkipTasks) {
    $previewAction = New-ScheduledTaskAction -Execute $venvPython -Argument '-m uvicorn app.preview:app --host 127.0.0.1 --port 5180'
    $syncAction = New-ScheduledTaskAction -Execute $venvPython -Argument '-m app.sync_service'
    $trigger = New-ScheduledTaskTrigger -AtStartup
    Register-ScheduledTask -TaskName 'PATHOS-Preview' -Action $previewAction -Trigger $trigger -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
    Register-ScheduledTask -TaskName 'PATHOS-Sync' -Action $syncAction -Trigger $trigger -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
    Start-ScheduledTask -TaskName 'PATHOS-Preview'
    Start-ScheduledTask -TaskName 'PATHOS-Sync'
    Write-Host '已注册并启动计划任务：PATHOS-Preview、PATHOS-Sync' -ForegroundColor Green
} else {
    Start-Process -FilePath $venvPython -ArgumentList '-m','uvicorn','app.preview:app','--host','127.0.0.1','--port','5180' -WorkingDirectory $backend -WindowStyle Hidden
    Start-Process -FilePath $venvPython -ArgumentList '-m','app.sync_service' -WorkingDirectory $backend -WindowStyle Hidden
    Write-Host '已启动 Preview 与 Sync 后台进程' -ForegroundColor Green
}

Start-Sleep -Seconds 5
try {
    $health = Invoke-RestMethod 'http://127.0.0.1:5180/api/health/database' -TimeoutSec 15
    Write-Host ("数据库健康检查：{0}" -f ($health | ConvertTo-Json -Compress)) -ForegroundColor Green
} catch {
    Write-Warning "健康检查失败：$($_.Exception.Message)。请查看 C:\PATHOS\runtime 日志或手动启动 preview。"
}
Write-Host ''
Write-Host '部署完成。' -ForegroundColor Green
Write-Host '首次登录：http://127.0.0.1:5180/login' -ForegroundColor Cyan
Write-Host '首次进入请创建管理员账号；PATHOS_API_TOKEN 仅用于脚本/验收。' -ForegroundColor Yellow
Write-Host "数据库密码已写入 $envPath，请妥善备份该文件和 storage 目录。" -ForegroundColor Yellow
