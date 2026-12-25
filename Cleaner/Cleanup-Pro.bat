@echo off
setlocal DisableDelayedExpansion
title Cleanup Pro - temporary files
set "CP_SOURCE=%~f0"
set "CP_MODE=clean"
if not "%~1"=="" set "CP_MODE=preview"
if /i "%~1"=="selftest" set "CP_MODE=selftest"
if /i "%~n0"=="Cleanup-Preview" set "CP_MODE=preview"
pushd "%SystemRoot%\System32" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$s=[IO.File]::ReadAllText($env:CP_SOURCE); & ([scriptblock]::Create(($s -split '(?m)^:CLEANER_START\r?$',2)[1]))"
set "rc=%errorlevel%"
popd
if not "%CP_MODE%"=="selftest" timeout /t 15 /nobreak >nul
exit /b %rc%
:CLEANER_START
$ErrorActionPreference='Stop'
$clock=[Diagnostics.Stopwatch]::StartNew()
$blocked=[IO.FileAttributes]'Hidden,System,ReadOnly,ReparsePoint,Offline,Encrypted'
function Check-Local([string]$path){
 if($path -notmatch '^[A-Za-z]:\\' -or $path.Length -lt 5){return $false}
 $dir=[IO.DirectoryInfo]$path
 while($null -ne $dir){
  if(!$dir.Exists -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)){return $false}
  $dir=$dir.Parent
 }
 return $true
}
function Write-Report([string]$message){
 Write-Host $message
 if($report){[IO.File]::AppendAllText($report,$message+[Environment]::NewLine)}
}
function Is-Old($item,$cutoff){
 $item.Refresh()
 return ($item.Exists -and !($item.Attributes -band $blocked) -and $item.LastWriteTimeUtc -lt $cutoff -and $item.CreationTimeUtc -lt $cutoff)
}
function Inspect-Temp([string]$path,[int]$days,[bool]$preview){
 $stats=@{files=0;folders=0;bytes=[long]0;protected=0;recent=0;busy=0;unavailable=0}
 $cutoff=[DateTime]::UtcNow.AddDays(-$days)
 Write-Report ("{0}   |   older than {1} days" -f $path,$days)
 try{
  if(!(Check-Local $path)){throw 'Missing, remote or linked location'}
  $dir=[IO.DirectoryInfo]$path
  if($dir.Name -ne 'Temp'){throw 'Only Temp roots allowed'}
  foreach($entry in $dir.EnumerateFileSystemInfos()){
   try{
    $folder=$entry -is [IO.DirectoryInfo]
    if(($entry.Attributes -band $blocked) -or
       ($folder -and $entry.Name -notmatch '^(tmp[-_a-z0-9]{4,}|[a-z0-9_-]+\.tmp)$') -or
       (!$folder -and ($entry.Extension -notin @('.tmp','.temp') -or $entry.Name -match '^~|\.(part|crdownload|partial|download)\.'))){
       $stats.protected++;continue
    }
    if(!(Is-Old $entry $cutoff)){$stats.recent++;continue}
    $full=$entry.FullName
    if(!$folder -and $entry.DirectoryName -ne $dir.FullName){throw 'Unexpected parent'}
    if($folder){
     if([IO.Directory]::GetFileSystemEntries($full).Length -gt 0){$stats.protected++;continue}
     if(!(Check-Local $path) -or !(Is-Old $entry $cutoff)){throw 'Changed'}
     if(!$preview){[IO.Directory]::Delete($full,$false)}
     $stats.folders++
    }else{
     $length=$entry.Length;$stamp=$entry.LastWriteTimeUtc
     $stream=[IO.File]::Open($full,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::None)
     try{
      if(!(Check-Local $path) -or !(Is-Old $entry $cutoff) -or $entry.Length -ne $length -or $entry.LastWriteTimeUtc -ne $stamp){throw 'Changed'}
     }finally{$stream.Dispose()}
     if(!$preview){[IO.File]::Delete($full)}
     $stats.files++;$stats.bytes+=$length
    }
    if($preview){Write-Report "  Would remove: $full"}
   }catch{$stats.busy++}
  }
 }catch{$stats.unavailable++;Write-Report "  Location skipped or incomplete: $($_.Exception.Message)"}
 Write-Report ("  Files {0} | empty folders {1} | logical size {2:N2} MB ({3} bytes)" -f $stats.files,$stats.folders,($stats.bytes/1MB),$stats.bytes)
 Write-Report ("  Skipped: recent {0}, protected/other {1}, locked or error {2}" -f $stats.recent,$stats.protected,$stats.busy)
 return $stats
}
function Test-Cleaner {
 $base=Join-Path ([IO.Path]::GetTempPath()) ('CleanupTest-'+[guid]::NewGuid())
 $temp=Join-Path $base 'Temp'
 [void][IO.Directory]::CreateDirectory($temp)
 $old=[DateTime]::UtcNow.AddDays(-25)
 $lock=$null
 try{
  foreach($n in @('a [1] & B.tmp','test.temp','my.pdf','notes.txt','active.tmp','fresh.tmp','held.tmp','record.part.tmp','readonly.tmp','ten.tmp','newcopy.tmp')){
   $p=Join-Path $temp $n
   [IO.File]::WriteAllText($p,'sample')
   if($n -ne 'fresh.tmp'){
    $date=if($n -eq 'ten.tmp'){[DateTime]::UtcNow.AddDays(-10)}else{$old}
    if($n -ne 'newcopy.tmp'){[IO.File]::SetCreationTimeUtc($p,$date)}
    if($n -ne 'active.tmp'){[IO.File]::SetLastWriteTimeUtc($p,$date)}
   }
  }
  $ro=Join-Path $temp 'readonly.tmp'
  [IO.File]::SetAttributes($ro,[IO.FileAttributes]::ReadOnly)
  $lock=[IO.File]::Open((Join-Path $temp 'held.tmp'),'Open','ReadWrite','None')
  foreach($n in @('tmpempty','tmpkeep','Photos')){
   $p=Join-Path $temp $n
   [void][IO.Directory]::CreateDirectory($p)
   if($n -eq 'tmpkeep'){[IO.File]::WriteAllText((Join-Path $p 'inside.tmp'),'keep')}
   [IO.Directory]::SetCreationTimeUtc($p,$old);[IO.Directory]::SetLastWriteTimeUtc($p,$old)
  }
  $r=Inspect-Temp $temp 7 $true
  if($r.files -ne 3 -or $r.folders -ne 1 -or [IO.Directory]::GetFiles($temp).Length -ne 11){throw 'Preview test failed'}
  $r=Inspect-Temp $temp 14 $false
  if($r.files -ne 2 -or $r.bytes -ne 12 -or $r.folders -ne 1 -or !(Test-Path -LiteralPath (Join-Path $temp 'ten.tmp'))){throw '14 day test failed'}
  $r=Inspect-Temp $temp 7 $false
  if($r.files -ne 1 -or $r.bytes -ne 6){throw '7 day test failed'}
  foreach($n in @('my.pdf','notes.txt','active.tmp','fresh.tmp','held.tmp','record.part.tmp','readonly.tmp','newcopy.tmp','tmpkeep\\inside.tmp','Photos')){
   if(!(Test-Path -LiteralPath (Join-Path $temp $n))){throw "Protected item missing: $n"}
  }
  $r=Inspect-Temp $temp 7 $false
  if($r.files -or $r.folders -or !$r.busy){throw 'Repeat test failed'}
  $r=Inspect-Temp $base 7 $false
  if(!$r.unavailable){throw 'Wrong root accepted'}
  Write-Host 'PASS: preview, 7/14 day rules, locked, recent, read-only, incomplete, documents, folders, byte counts, repeat, root guard'
 }finally{
  if($lock){$lock.Dispose()}
  if($ro -and [IO.File]::Exists($ro)){[IO.File]::SetAttributes($ro,[IO.FileAttributes]::Normal)}
  [IO.Directory]::Delete($base,$true)
 }
}
try{
 $report=$null
 if($env:CP_MODE -eq 'selftest'){Test-Cleaner;exit 0}
 $preview=$env:CP_MODE -ne 'clean'
 $local=[Environment]::GetFolderPath('LocalApplicationData')
 $win=[Environment]::GetFolderPath('Windows')
 if(!(Check-Local $local) -or !(Check-Local $win)){throw 'Local Windows folders unavailable; stopped.'}
 $history=Join-Path $local 'CleanupPro'
 [void][IO.Directory]::CreateDirectory($history)
 if(!(Check-Local $history)){throw 'Invalid report location.'}
 $report=Join-Path $history ("{0:yyyy-MM-dd_HH-mm-ss}-{1}.txt" -f (Get-Date),[guid]::NewGuid().ToString('N').Substring(0,6))
 [IO.File]::Open($report,'CreateNew','Write','None').Dispose()
 $tag=if($preview){'PREVIEW - no cleanup'}else{'CLEAN - permanent removal'}
 Write-Report "CLEANUP PRO   |   $tag   |   $(Get-Date -Format s)"
 Write-Report 'Top-level .tmp / .temp only, plus old empty temp-named folders.'
 $drives=@{}
 foreach($p in @($local,$win)){
  $letter=[IO.Path]::GetPathRoot($p)
  $drives[$letter]=[IO.DriveInfo]::new($letter).AvailableFreeSpace
 }
 $user=Inspect-Temp (Join-Path $local 'Temp') 7 $preview
 $system=Inspect-Temp (Join-Path $win 'Temp') 14 $preview
 Write-Report ("TOTAL: {0} files | {1} folders | {2:N2} MB logical size | {3} incomplete locations" -f ($user.files+$system.files),($user.folders+$system.folders),(($user.bytes+$system.bytes)/1MB),($user.unavailable+$system.unavailable))
 foreach($letter in $drives.Keys){
  $after=[IO.DriveInfo]::new($letter).AvailableFreeSpace
  Write-Report ("{0} free before {1:N2} GB / after {2:N2} GB (includes other activity)" -f $letter,($drives[$letter]/1GB),($after/1GB))
 }
 Write-Report ("Elapsed: {0:N1} seconds" -f $clock.Elapsed.TotalSeconds)
 Write-Host "Report: $report" -ForegroundColor Cyan
 if($user.unavailable -or $system.unavailable){exit 2}
 exit 0
}catch{Write-Host "Stopped: $_" -ForegroundColor Red;Write-Host $_.ScriptStackTrace;exit 1}
