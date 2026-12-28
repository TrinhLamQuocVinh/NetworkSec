[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $ProjectFile,
    [Parameter(Mandatory)] [string] $Gns3Vmx,
    [Parameter(Mandatory)] [string] $VmrunPath,
    [string] $Gns3ServerPath,
    [uri] $Controller = 'http://localhost:3080',
    [ValidateRange(15, 600)] [int] $TimeoutSeconds = 180,
    [string] $LogPath = (Join-Path $env:LOCALAPPDATA 'NetworkSec/gns3-startup.log')
)

$ErrorActionPreference = 'Stop'

function Write-StartupLog([string] $Message) {
    $line = '{0:yyyy-MM-ddTHH:mm:ssK} {1}' -f (Get-Date), $Message
    Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
    Write-Host $line
}

function Invoke-Controller([string] $Route, [string] $Method = 'Get', [string] $Body, [int] $Limit = 5) {
    $request = @{
        Uri = "$api/$Route"
        Method = $Method
        TimeoutSec = $Limit
        ErrorAction = 'Stop'
    }
    if ($Method -ne 'Get') {
        $request.Body = $Body
        $request.ContentType = 'application/json'
    }
    Invoke-RestMethod @request
}

function Invoke-Vmrun([string] $Arguments) {
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $vmrunExe
    $info.Arguments = "-T ws $Arguments"
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $process = [Diagnostics.Process]::Start($info)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit(8000)) {
            $process.Kill()
            throw 'VMware vmrun timed out after 8 seconds.'
        }
        $outputText = $stdout.GetAwaiter().GetResult().Trim()
        if ($process.ExitCode -ne 0) {
            $errorText = $stderr.GetAwaiter().GetResult().Trim()
            throw "VMware vmrun failed ($($process.ExitCode)). $outputText $errorText"
        }
        $outputText
    } finally {
        $process.Dispose()
    }
}

$logFile = [IO.Path]::GetFullPath($LogPath)
New-Item -ItemType Directory -Force -Path ([IO.Path]::GetDirectoryName($logFile)) | Out-Null
$mutex = New-Object System.Threading.Mutex($false, 'Local\NetworkSec-GNS3-Startup')
$acquired = $false
try {
    try {
        $acquired = $mutex.WaitOne(0)
    } catch [System.Threading.AbandonedMutexException] {
        $acquired = $true
    }
    if (-not $acquired) { throw 'A NetworkSec startup is already in progress.' }

    if (-not $Controller.IsLoopback -or $Controller.Scheme -notin @('http', 'https') -or $Controller.UserInfo) {
        throw 'Supply the local GNS3 controller HTTP or HTTPS address without credentials.'
    }
    $api = "$($Controller.GetLeftPart([UriPartial]::Authority))/v2"
    $projectPath = (Get-Item -LiteralPath $ProjectFile).FullName
    $vmxPath = (Get-Item -LiteralPath $Gns3Vmx).FullName
    $vmrunExe = (Get-Item -LiteralPath $VmrunPath).FullName
    $project = Get-Content -LiteralPath $projectPath -Raw | ConvertFrom-Json
    $projectId = [guid] $project.project_id
    if ($projectId -eq [guid]::Empty) { throw 'The existing project file has no valid project ID.' }
    $vmNameLine = Select-String -LiteralPath $vmxPath -Pattern '^displayname\s*=\s*"([^"]+)"\s*$' | Select-Object -First 1
    if (-not $vmNameLine) { throw 'The VMware configuration has no display name.' }
    $vmName = $vmNameLine.Matches[0].Groups[1].Value

    $clock = [Diagnostics.Stopwatch]::StartNew()
    $running = ((Invoke-Vmrun 'list') -split '\r?\n') -contains $vmxPath
    Write-StartupLog "VMware reports '$vmName' running=$running. Waiting for the local GNS3 controller."

    $controllerVersion = $null
    $startRequested = $false
    try { $controllerVersion = Invoke-Controller 'version' -Limit 3 } catch [System.Net.WebException] { }
    if (-not $controllerVersion -and -not (Get-Process -Name 'gns3server' -ErrorAction SilentlyContinue)) {
        if (-not $Gns3ServerPath) { throw 'The controller is down. Supply -Gns3ServerPath to start it.' }
        $serverExe = (Get-Item -LiteralPath $Gns3ServerPath).FullName
        $serverLog = Join-Path ([IO.Path]::GetDirectoryName($logFile)) 'gns3-controller.log'
        Start-Process -FilePath $serverExe -ArgumentList '--local', "--log=`"$serverLog`"" -WindowStyle Hidden
        $startRequested = $true
        Write-StartupLog "Started the local controller with its configured native VM startup. Controller log: $serverLog"
    }

    $verified = $false
    $lastStatus = 'The controller has not answered yet.'
    while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
        try {
            $controllerVersion = Invoke-Controller 'version' -Limit 3
            $vmSettings = Invoke-Controller 'gns3vm' -Limit 3
            if (-not $vmSettings.enable -or $vmSettings.engine -ne 'vmware' -or $vmSettings.vmname -ne $vmName) {
                throw "The controller must have VMware startup enabled for '$vmName'."
            }
            $computes = Invoke-Controller 'computes' -Limit 3
            $compute = $computes | Where-Object compute_id -eq 'vm'
            if (-not $startRequested -and -not $running -and -not $compute.connected) {
                # GNS3 2.2 retries an inactive VM when its unchanged settings are submitted.
                $startRequested = $true
                $remaining = [Math]::Max(1, [Math]::Ceiling($TimeoutSeconds - $clock.Elapsed.TotalSeconds))
                Write-StartupLog 'Requested native startup using the existing GNS3 VM settings.'
                $null = Invoke-Controller 'gns3vm' -Method Put -Body ($vmSettings | ConvertTo-Json -Compress) -Limit $remaining
            }
            $lastStatus = 'The controller has yet to connect to the VMware compute.'
            if ($compute.connected) {
                $running = ((Invoke-Vmrun 'list') -split '\r?\n') -contains $vmxPath
                if (-not $running) { throw 'The connected compute does not correspond to the requested running VMware VM.' }
                $guestAddress = Invoke-Vmrun "readVariable `"$vmxPath`" guestVar gns3.eth0"
                if (-not $guestAddress) { $guestAddress = Invoke-Vmrun "getGuestIPAddress `"$vmxPath`"" }
                $observedIp = [ipaddress]::None
                $reportedIp = [ipaddress]::None
                if (-not [ipaddress]::TryParse($guestAddress, [ref] $observedIp) -or
                    -not [ipaddress]::TryParse($compute.host, [ref] $reportedIp) -or
                    -not $observedIp.Equals($reportedIp) -or $compute.port -ne $vmSettings.port) {
                    throw 'The registered compute address does not match the running VMware guest.'
                }
                $versionUri = [UriBuilder]::new($compute.protocol, $reportedIp.ToString(), $compute.port, '/v2/version').Uri
                $guestVersion = Invoke-RestMethod -Uri $versionUri -TimeoutSec 5
                if ($guestVersion.version -ne $controllerVersion.version) { throw 'Guest and controller API versions differ.' }
                Write-StartupLog "Compute connected and HTTP API ready at $versionUri, version $($guestVersion.version)."
                $verified = $true
                break
            }
        } catch [System.Net.WebException] {
            $lastStatus = $_.Exception.Message
            if ($_.Exception.Response -and [int] $_.Exception.Response.StatusCode -in 401, 403, 404) { throw }
        }
        Start-Sleep -Seconds 2
    }
    if (-not $verified) { throw "Compute readiness timed out after $TimeoutSeconds seconds. $lastStatus" }

    $registered = Invoke-Controller "projects/$projectId"
    $registeredPath = Join-Path $registered.path $registered.filename
    if ([IO.Path]::GetFullPath($registeredPath) -ne $projectPath) {
        throw 'The controller project ID maps to a different file.'
    }
    if ($registered.status -ne 'opened') {
        $registered = Invoke-Controller "projects/$projectId/open" -Method Post -Body '{}' -Limit 30
        if ($registered.status -ne 'opened') { throw 'The controller did not confirm that the project opened.' }
        Write-StartupLog "Opened existing project '$($registered.name)'."
    } else {
        Write-StartupLog "Project '$($registered.name)' is already open."
    }
} catch {
    Write-StartupLog "Startup failed. $($_.Exception.Message)"
    throw
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
