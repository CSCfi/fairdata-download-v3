#Requires -Version 5.1
#----------------------------------------------------------------------------------
# Copyright (C) 2026 CSC - IT Center for Science Ltd.
#
# This program is free software: you can redistribute it and/or modify it under the
# terms of the GNU Affero General Public License as published by the Free Software
# Foundation, either version 3 of the License, or (at your option) any later version.
# See https://www.gnu.org/licenses/agpl-3.0.html
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
# or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public
# License for more details.
#
# @author CSC - IT Center for Science Ltd., Espoo Finland <servicedesk@csc.fi>
# @license GNU Affero General Public License, version 3
# @link https://www.csc.fi/
#----------------------------------------------------------------------------------
#
# Validate the file contents of an RO-Crate using the manifest details contained
# in the ro-crate-metadata.json and ro-crate-metadata.json.sha256 files.
#
# The RO-Crate is expected to be a valid RO-Crate which conforms to the Manifest
# RO-Crate Profile such that every file included in the RO-Crate content is
# specified to be of @type File and to have both a contentSize in bytes and
# sha256 checksum defined. C.f. https://download.fairdata.fi/profiles/Manifest
#
# Reports the following errors if detected:
#
# - MISSING: files listed in the manifest but not found in the RO-Crate content
# - FAIL:    mismatch between manifest details and file on disk
# - EXTRA:   files present in the RO-Crate content but not in the manifest
#
# This script is intended to be highly portable and compatible with Windows
# Powershell version 5.1 or later.
#
# Execute the script within the root directory of the RO-Crate, e.g.:
#
#     cd <RO-Crate root directory>
#     powershell -NoProfile -ExecutionPolicy Bypass -File utilities\validate.ps1
#
#----------------------------------------------------------------------------------

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$QuickCheck = ($env:QUICK_CHECK -eq 'true')
$ForceValidation = ($env:FORCE_VALIDATION -eq 'true')
$TrustManifest = ($env:TRUST_MANIFEST -eq 'true')

if ($QuickCheck) {
    Write-Host ""
    Write-Host "*** Warning: Performing quick check using file sizes in place of checksums"
    Write-Host "*** Full validation is NOT being performed!"
}

if ($TrustManifest) {
    Write-Host ""
    Write-Host "*** Warning: The validity of ro-crate-metadata.json will NOT be verified against a checksum"
}

$ValidationDir = (Get-Location).Path

# Check if RO-Crate is read-only mounted share, and if so, exit with message
$isMounted = $false

$driveRoot = [System.IO.Path]::GetPathRoot($ValidationDir)
if (-not [string]::IsNullOrWhiteSpace($driveRoot)) {
    try {
        $driveInfo = [System.IO.DriveInfo]::new($driveRoot)
        if ($driveInfo.DriveType -eq [System.IO.DriveType]::Network -or
            $driveInfo.DriveType -eq [System.IO.DriveType]::CDRom) {
            $isMounted = $true
        }
    }
    catch {
        # Fallback if DriveInfo is unavailable on non-standard paths
    }
}

if (-not $isMounted) {
    $dirItem = Get-Item -LiteralPath $ValidationDir -Force
    if ($dirItem.Attributes.HasFlag([System.IO.FileAttributes]::ReadOnly)) {
        $isMounted = $true
    }
}

if ($isMounted) {
    if (-not $ForceValidation) {
        Write-Host "Validation does not need to be run on read-only mounted shares"
        exit 1
    }
}

$ManifestFile = Join-Path $ValidationDir 'ro-crate-metadata.json'
$ManifestShaFile = "$ManifestFile.sha256"

if (-not (Test-Path -LiteralPath $ManifestFile -PathType Leaf)) {
    [Console]::Error.WriteLine("Error: The file $ManifestFile does not exist")
    exit 1
}

Set-Location -LiteralPath $ValidationDir

function ConvertFrom-RoCrateFileId {
    param([string]$Id)

    if ([string]::IsNullOrEmpty($Id)) {
        return ""
    }

    # URL escaped character decoding (%25, %20, etc.)
    $urldecoded = [System.Uri]::UnescapeDataString($Id)

    # Clean up remaining JSON/System escapes
    $cleaned = $urldecoded -replace '\\"', '"' `
                           -replace '\\/', '/' `
                           -replace '\\t', "`t" `
                           -replace '\\[nrfb]', '' `
                           -replace '\\\\', '\'

    $cleaned = $cleaned.Trim()

    # Delete control characters (ASCII 0-31 and 127)
    $chars = foreach ($ch in $cleaned.ToCharArray()) {
        $code = [int]$ch
        if ($code -ge 32 -and $code -ne 127) {
            $ch
        }
    }

    $decodedPath = -join $chars
    $isWin = ($PSVersionTable.PSVersion.Major -lt 6) -or ($IsWindows -eq $true)
    if ($isWin) {
        return $decodedPath -replace '/', '\'
    }
    return $decodedPath
}

function Get-ManifestFileEntries {
    param([string]$Path)

    $rawText = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    $crate = $rawText | ConvertFrom-Json
    $entries = [System.Collections.Generic.List[object]]::new()

    if ($null -eq $crate -or ($crate.PSObject.Properties.Match('@graph').Count -eq 0)) {
        return $entries
    }

    foreach ($node in @($crate.'@graph')) {
        if ($null -eq $node) {
            continue
        }

        if ($node.PSObject.Properties.Match('@type').Count -eq 0) {
            continue
        }

        $types = @($node.'@type')
        $isFile = $false
        foreach ($t in $types) {
            if ([string]$t -eq 'File') {
                $isFile = $true
                break
            }
        }

        if (-not $isFile) {
            continue
        }

        $idVal = if ($node.PSObject.Properties.Match('@id').Count -gt 0) { [string]$node.'@id' } else { '' }
        if ([string]::IsNullOrEmpty($idVal)) {
            continue
        }

        $sizeVal = if ($node.PSObject.Properties.Match('contentSize').Count -gt 0 -and $null -ne $node.contentSize) {
            [string]$node.contentSize
        } else {
            ''
        }

        $shaVal = if ($node.PSObject.Properties.Match('sha256').Count -gt 0 -and $null -ne $node.sha256) {
            [string]$node.sha256
        } else {
            ''
        }

        $entries.Add([PSCustomObject]@{
            Id          = $idVal
            ContentSize = $sizeVal
            Sha256      = $shaVal
        })
    }

    return $entries
}

function Get-FileSha256Lower {
    param([string]$FilePath)

    $stream = [System.IO.File]::OpenRead($FilePath)
    try {
        $sha256 = [System.Security.Cryptography.SHA256]::Create()
        try {
            $bytes = $sha256.ComputeHash($stream)
            return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
        }
        finally {
            $sha256.Dispose()
        }
    }
    finally {
        $stream.Dispose()
    }
}

Write-Host ""
Write-Host "Package content:  $ValidationDir"
Write-Host "Package manifest: $ManifestFile"
Write-Host ""
if ($QuickCheck) {
    Write-Host "Using file size check (Quick check mode)"
}
else {
    Write-Host "Using SHA256"
}

if (-not $TrustManifest) {

    Write-Host "Validating the manifest ..."

    if (-not (Test-Path -LiteralPath $ManifestShaFile -PathType Leaf)) {
        [Console]::Error.WriteLine("The package manifest checksum file $ManifestShaFile does not exist! Aborting")
        exit 1
    }

    $calcManifest = Get-FileSha256Lower -FilePath $ManifestFile
    $rawManifestHash = ([System.IO.File]::ReadAllText($ManifestShaFile, [System.Text.Encoding]::UTF8)).Trim()
    $hashParts = $rawManifestHash -split '\s+'
    $expectedManifest = if ($hashParts.Length -gt 0) { $hashParts[0].ToLowerInvariant() } else { '' }

    if ($calcManifest -ne $expectedManifest) {
        [Console]::Error.WriteLine("The package manifest file is corrupted! Aborting")
        exit 1
    }
}

Write-Host "Validating all files listed in the manifest ..."

$FILES = 0
$MISSING = 0
$INVALID = 0
$UNEXPECTED = 0
$ERRORS = 0

$manifestFiles = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$manifestEntries = Get-ManifestFileEntries -Path $ManifestFile

foreach ($entry in $manifestEntries) {

    $file = ConvertFrom-RoCrateFileId -Id $entry.Id
    $fileNormalized = $file -replace '/', '\'

    # Ignore all RO-Crate special files
    if ($fileNormalized -like 'ro-crate-*') {
        continue
    }

    Write-Host '.' -NoNewline
    $FILES++

    if ([string]::IsNullOrEmpty($fileNormalized)) {
        Write-Host ""
        Write-Host "MISSING: @id '$entry.Id' could not be decoded to path"
        $MISSING++
        continue
    }

    [void]$manifestFiles.Add($fileNormalized)

    $targetPath = Join-Path $ValidationDir $fileNormalized
    if (-not (Test-Path -LiteralPath $targetPath -PathType Leaf)) {
        Write-Host "MISSING: $file"
        $MISSING++
        continue
    }

    if ($QuickCheck) {
        $fileInfo = Get-Item -LiteralPath $targetPath -Force
        $resolvedTargetPath = $targetPath
        if ($fileInfo.PSObject.Properties.Match('Target').Count -gt 0 -and $null -ne $fileInfo.Target) {
            $targetList = @($fileInfo.Target)
            if ($targetList.Count -gt 0 -and -not [string]::IsNullOrWhiteSpace([string]$targetList[0])) {
                $rawTarget = [string]$targetList[0]
                if ([System.IO.Path]::IsPathRooted($rawTarget)) {
                    $resolvedTargetPath = $rawTarget
                }
                else {
                    $resolvedTargetPath = Join-Path (Split-Path -Parent $targetPath) $rawTarget
                }
            }
        }
        if (-not (Test-Path -LiteralPath $resolvedTargetPath -PathType Leaf)) {
            Write-Host ""
            Write-Host "MISSING: $file"
            $MISSING++
            continue
        }
        $targetInfo = Get-Item -LiteralPath $resolvedTargetPath -Force
        $calcVal = [string]$targetInfo.Length
        $expectedVal = [string]$entry.ContentSize
    }
    else {
        $calcVal = Get-FileSha256Lower -FilePath $targetPath
        $expectedVal = ([string]$entry.Sha256).Trim().ToLowerInvariant()
    }

    if ($calcVal -ne $expectedVal) {
        Write-Host ""
        Write-Host "INVALID: $file"
        if ($QuickCheck) {
            Write-Host "  Expected size: $expectedVal bytes"
            Write-Host "  Actual size:   $calcVal bytes"
        }
        else {
            Write-Host "  Expected checksum: $expectedVal"
            Write-Host "  Actual checksum:   $calcVal"
        }
        $INVALID++
    }
}

Write-Host ""
Write-Host "Checking for files not listed in manifest ..."

$ignoredFiles = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)

$diskFiles = Get-ChildItem -LiteralPath $ValidationDir -Recurse -File -Force |
    Where-Object {
        # Skip symlinks/reparse points that point to directories
        -not ($_.Attributes.HasFlag([System.IO.FileAttributes]::ReparsePoint) -and $_.PSIsContainer)
    } |
    ForEach-Object {
        $_.FullName.Substring($ValidationDir.Length).TrimStart('\', '/')
    } |
    Sort-Object

foreach ($rel in $diskFiles) {

    $relNormalized = $rel -replace '/', '\'

    # Ignore special RO-Crate files
    if ($relNormalized -like 'ro-crate-*') {
        continue
    }

    Write-Host -NoNewline "."

    if ($ignoredFiles.Contains($relNormalized)) {
        continue
    }

    if (-not $manifestFiles.Contains($relNormalized)) {
        Write-Host ""
        Write-Host "UNEXPECTED: $rel"
        $UNEXPECTED++
    }
}

$ERRORS = $MISSING + $INVALID + $UNEXPECTED

Write-Host ""
Write-Host "Total files validated:  $FILES"
Write-Host "Total invalid files:    $INVALID"
Write-Host "Total missing files:    $MISSING"
Write-Host "Total unexpected files: $UNEXPECTED"
Write-Host ""
if ($ERRORS -gt 0) {
    Write-Host "WARNING: The RO-Crate is INVALID according to the manifest details"
    Write-Host "Errors detected: $ERRORS"
    exit 1
}
else {
    Write-Host "The RO-Crate is VALID according to the manifest details"
    exit 0
}
