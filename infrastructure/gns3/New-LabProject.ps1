[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Destination,
    [Parameter(Mandatory)] [string] $UbuntuVmx,
    [string] $QemuPath = '/bin/qemu-system-x86_64',
    [string] $PfSenseDiskImage,
    [ValidatePattern('^[0-9a-fA-F]{32}$')] [string] $PfSenseDiskMd5
)

$ErrorActionPreference = 'Stop'
$destinationPath = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $destinationPath) {
    throw 'Choose a new destination directory.'
}
$vmx = Get-Item -LiteralPath $UbuntuVmx
if ($vmx.PSIsContainer -or $vmx.Extension -ne '.vmx') {
    throw 'UbuntuVmx must point to an existing VMware VMX file.'
}
if ([bool]$PfSenseDiskImage -ne [bool]$PfSenseDiskMd5 -or $PfSenseDiskImage -match '[/\\:]') {
    throw 'Provide a GNS3 image basename and MD5 together when replacing the pfSense disk.'
}

$source = Join-Path $PSScriptRoot 'NetworkSec-N4.2.gns3'
$project = Get-Content -LiteralPath $source -Encoding UTF8 -Raw | ConvertFrom-Json
$project.project_id = [guid]::NewGuid().ToString()
$project.name = Split-Path -Leaf $destinationPath
$project.auto_start = $false

foreach ($node in $project.topology.nodes) {
    if ($node.node_type -eq 'vmware') {
        $node.properties.vmx_path = $vmx.FullName
    }
    if ($node.node_type -eq 'qemu') {
        $node.properties.qemu_path = $QemuPath
    }
    if ($node.name -eq 'pfSense-Firewall-1' -and $PfSenseDiskImage) {
        $node.properties.hda_disk_image = $PfSenseDiskImage
        $node.properties.hda_disk_image_md5sum = $PfSenseDiskMd5.ToLowerInvariant()
        $node.properties.cdrom_image = ''
        $node.properties.cdrom_image_md5sum = ''
    }
}

New-Item -ItemType Directory -Path $destinationPath | Out-Null
foreach ($node in $project.topology.nodes | Where-Object node_type -eq 'vpcs') {
    $nodeDirectory = Join-Path $destinationPath "project-files/vpcs/$($node.node_id)"
    New-Item -ItemType Directory -Path $nodeDirectory -Force | Out-Null
    $startup = Join-Path $PSScriptRoot "../vpcs/$($node.name).startup.vpc"
    Copy-Item -LiteralPath $startup -Destination (Join-Path $nodeDirectory 'startup.vpc')
}

$projectPath = Join-Path $destinationPath "$($project.name).gns3"
$json = $project | ConvertTo-Json -Depth 100
[IO.File]::WriteAllText($projectPath, $json + [Environment]::NewLine, [Text.UTF8Encoding]::new($false))
$projectPath
