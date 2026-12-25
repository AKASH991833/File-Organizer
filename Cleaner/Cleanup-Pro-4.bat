@echo off
setlocal DisableDelayedExpansion
title Cleanup Pro - temporary files
set "CP_SOURCE=%~f0"
set "CP_MODE=clean"
if not "%~1"=="" set "CP_MODE=preview"
for %%M in (preview scan deep restore purge history schedule unschedule exclude menu weeklyrun selftest) do if /i "%~1"=="%%M" set "CP_MODE=%%M"
if "%~1"=="" if /i "%~n0"=="Cleanup-Tools" set "CP_MODE=menu"
if /i "%~n0"=="Cleanup-Preview" set "CP_MODE=preview"
pushd "%SystemRoot%\System32" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$s=[IO.File]::ReadAllText($env:CP_SOURCE); & ([scriptblock]::Create(($s -split '(?m)^:CLEANER_START\r?$',2)[1]))"
set "rc=%errorlevel%"
popd
if "%~1"=="" timeout /t 15 /nobreak >nul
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
    if((Excluded $entry) -or ($entry.Attributes -band $blocked) -or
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
function Excluded($item){
 foreach($pattern in $ignoreList){if($item.Name -like $pattern -or $item.FullName -like $pattern){return $true}}
 return $false
}
function Sources($localRoot){
 $list=[Collections.ArrayList]::new()
 foreach($item in @('Temp|Temp|14','CrashDumps|Dumps|30','Microsoft\Windows\WER\ReportArchive|Reports|30')){
  $s=$item.Split('|')
  [void]$list.Add(@{path=(Join-Path $localRoot $s[0]);kind=$s[1];days=[int]$s[2];app=''})
 }
 foreach($item in @('Google\Chrome\User Data|chrome','Microsoft\Edge\User Data|msedge','BraveSoftware\Brave-Browser\User Data|brave','Mozilla\Firefox\Profiles|firefox')){
  $s=$item.Split('|');$parent=Join-Path $localRoot $s[0]
  if(!(Check-Local $parent)){continue}
  foreach($profile in Get-ChildItem -LiteralPath $parent -Directory -ErrorAction SilentlyContinue){
   if(!(Check-Local $profile.FullName)){continue}
   if($s[1] -eq 'firefox'){$sub='cache2\entries'}
   elseif($profile.Name -match '^(Default|Profile [0-9]+)$'){$sub='Cache\Cache_Data'}
   else{continue}
   [void]$list.Add(@{path=(Join-Path $profile.FullName $sub);kind='Cache';days=7;app=$s[1]})
  }
 }
 return $list
}
function Allowed-Deep($s,$f){
 if($f.Name -match '^~|\.(partial|part|crdownload|download)\.' -or (Excluded $f)){return $false}
 switch($s.kind){
  'Temp'{return $f.Extension -in @('.tmp','.temp','.log')}
  'Dumps'{return $f.Extension -eq '.dmp'}
  'Reports'{return $f.Extension -in @('.wer','.dmp','.hdmp','.mdmp')}
  'Cache'{
   if($s.app -eq 'firefox'){return $f.Name -match '^[a-f0-9]{40}$'}
   return $f.Name -match '^[a-f0-9]{16}_[0-9]+$'
  }
 }
 return $false
}
function App-Busy($s){
 return ($s.app -and [bool](Get-Process -Name $s.app -ErrorAction SilentlyContinue))
}
function Collect-Deep($s,$dir,$depth,$bag){
 if(!(Check-Local $dir)){return}
 $date=[datetime]::UtcNow.AddDays(-$s.days)
 try{
  foreach($f in ([IO.DirectoryInfo]$dir).EnumerateFileSystemInfos()){
   try{
    if(($f.Attributes -band $blocked) -or (Excluded $f)){continue}
    if($f -is [IO.DirectoryInfo]){
     if($depth -lt 3 -and $s.kind -in @('Temp','Reports')){Collect-Deep $s $f.FullName ($depth+1) $bag}
     continue
    }
    if(!(Allowed-Deep $s $f) -or !(Is-Old $f $date)){continue}
    [void]$bag.Add([pscustomobject]@{Source=$s;Path=$f.FullName;Bytes=$f.Length;Ticks=$f.LastWriteTimeUtc.Ticks})
   }catch{$script:errorsSeen++}
  }
 }catch{$script:errorsSeen++}
}
function Deep-Plan($sources){
 $bag=[Collections.ArrayList]::new()
 foreach($s in $sources){
  if(App-Busy $s){Write-Report "Skipped open browser: $($s.app)";continue}
  Collect-Deep $s $s.path 0 $bag
 }
 return $bag
}
function File-SHA($file){
 $stream=[IO.File]::Open($file,'Open','Read','None')
 $sha=[Security.Cryptography.SHA256]::Create()
 try{return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')}
 finally{$stream.Dispose();$sha.Dispose()}
}
function Find-Extras($items){
 $total=0
 foreach($group in @($items | Where-Object {$_.Source.kind -eq 'Temp' -and $_.Bytes -gt 0} | Group-Object Bytes)){
  if($group.Count -lt 2){continue}
  $seen=@{}
  foreach($row in $group.Group){
   try{
    $file=[IO.FileInfo]$row.Path
    if(!(Check-Local $file.DirectoryName) -or !(Is-Old $file ([datetime]::UtcNow.AddDays(-14)))){continue}
    $hash=File-SHA $row.Path
    if($seen.ContainsKey($hash)){
     Write-Report ("Matching temp content: {0} and {1}" -f $seen[$hash],$row.Path)
     $total++
    }else{$seen[$hash]=$row.Path}
   }catch{$script:errorsSeen++}
  }
 }
 return $total
}
function Vault-Files($items,$vault){
 if(!(Check-Local $vault)){throw 'Unsafe quarantine location'}
 $n=0
 foreach($row in $items){
  try{
   $f=[IO.FileInfo]$row.Path;$s=$row.Source
   if(!(Check-Local $f.DirectoryName) -or !(Allowed-Deep $s $f) -or (App-Busy $s)){continue}
   if(!(Is-Old $f ([datetime]::UtcNow.AddDays(-$s.days))) -or $f.Length -ne $row.Bytes -or $f.LastWriteTimeUtc.Ticks -ne $row.Ticks){continue}
   $sha=File-SHA $f.FullName
   $id=[guid]::NewGuid().ToString('N')
   $target=Join-Path $vault "$id.hold"
   $meta=Join-Path $vault "$id.json"
   $record=ConvertTo-Json -Compress -InputObject @{path=$f.FullName;sha=$sha}
   if(!(Check-Local $f.DirectoryName) -or !(Check-Local $vault) -or (App-Busy $s)){continue}
   $f.Refresh()
   if($f.LastWriteTimeUtc.Ticks -ne $row.Ticks -or $f.Length -ne $row.Bytes -or ($f.Attributes -band $blocked)){continue}
   [IO.File]::WriteAllText($meta,$record)
   [IO.File]::Move($f.FullName,$target);$n++
  }catch{$script:errorsSeen++}
 }
 return $n
}
function Process-Vault($vault,$sources,$purge){
 if(!(Check-Local $vault)){throw 'Invalid quarantine path'}
 $n=0
 foreach($entry in ([IO.DirectoryInfo]$vault).GetFiles('*.json')){
  try{
   if($entry.Name -notmatch '^[a-f0-9]{32}\.json$' -or $entry.Attributes -band $blocked){continue}
   $hold=[IO.Path]::ChangeExtension($entry.FullName,'.hold')
   if(![IO.File]::Exists($hold) -or ([IO.File]::GetAttributes($hold) -band $blocked)){continue}
   $record=ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($entry.FullName))
   if((File-SHA $hold) -ne $record.sha){continue}
   if($purge){[IO.File]::Delete($hold)}
   else{
    if($record.path -notmatch '^[A-Za-z]:\\[^:]+$'){continue}
    $dest=[IO.FileInfo]$record.path
    $found=$false
    foreach($s in $sources){
     if($dest.FullName.StartsWith(($s.path+'\'),[StringComparison]::OrdinalIgnoreCase) -and (Allowed-Deep $s $dest) -and !(App-Busy $s)){$found=$true;break}
    }
    if(!$found -or !(Check-Local $dest.DirectoryName) -or (Test-Path -LiteralPath $dest.FullName)){continue}
    [IO.File]::Move($hold,$dest.FullName)
   }
   $n++;[IO.File]::Delete($entry.FullName)
  }catch{$script:errorsSeen++}
 }
 return $n
}
function Export-Summary($obj){
 $csv=[IO.Path]::ChangeExtension($report,'.csv')
 $html=[IO.Path]::ChangeExtension($report,'.html')
 $obj | Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath $csv
 $obj | ConvertTo-Html -As List -Title 'Cleanup Pro 4.0' -Head '<style>body{font:16px Segoe UI;background:#102335;color:#ddf6ff;padding:36px}td{padding:9px 20px;border-bottom:1px solid #335065}td:first-child{color:#72e3cf}</style>' -PreContent '<h1>Cleanup Pro 4.0</h1>' | Set-Content -LiteralPath $html -Encoding UTF8
}
function Machine-Report {
 try{
  $os=Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
  $cpu=(Get-CimInstance Win32_Processor -ErrorAction Stop | Measure-Object LoadPercentage -Average).Average
  Write-Report ("RAM used {0:N1} of {1:N1} GB | CPU snapshot {2}%" -f (($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)/1MB),($os.TotalVisibleMemorySize/1MB),$cpu)
  foreach($disk in Get-PhysicalDisk -ErrorAction Stop){
   Write-Report ("Disk {0} | {1} | {2:N1} GB | {3}" -f $disk.DeviceId,$disk.MediaType,($disk.Size/1GB),$disk.HealthStatus)
  }
 }catch{Write-Report 'Some hardware information is unavailable.'}
}
function Set-Weekly($remove){
 $id=[Security.Principal.WindowsIdentity]::GetCurrent()
 $name='CleanupPro4-Weekly-'+$id.User.Value
 $old=Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
 if($old -and $old.Description -ne 'Cleanup Pro 4.0 weekly quick clean'){throw 'Name already used'}
 if($remove){
  if($old){Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false}
  Write-Host 'Weekly cleanup is off.';return
 }
 if($old){Write-Host 'Already enabled.';return}
 if($env:CP_SOURCE -match '[%!"&^|<>]' -or $env:CP_SOURCE -notmatch '^[a-z]:\\'){throw 'Keep the BAT in a simple permanent local path.'}
 Write-Host 'Weekly Quick Clean permanently removes eligible temp files every Sunday at 10 AM while signed in on AC power.'
 Write-Host "Keep this file in place: $env:CP_SOURCE"
 if((Read-Host 'Type WEEKLY to register the current-user task') -ne 'WEEKLY'){return}
 $cmd=Join-Path ([Environment]::GetFolderPath('System')) 'cmd.exe'
 $action=New-ScheduledTaskAction -Execute $cmd -Argument ('/d /s /c ""'+$env:CP_SOURCE+'" weeklyrun"')
 $trigger=New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At '10:00AM'
 $principal=New-ScheduledTaskPrincipal -UserId $id.Name -LogonType Interactive -RunLevel Limited
 $settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
 [void](Register-ScheduledTask -TaskName $name -TaskPath '\' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Cleanup Pro 4.0 weekly quick clean')
 Write-Host 'Weekly Quick Clean enabled. Use unschedule to remove it.'
}
function Test-Deep {
 $base=Join-Path ([IO.Path]::GetTempPath()) ('CP4-'+[guid]::NewGuid())
 $vault=Join-Path $base 'Vault'
 [void][IO.Directory]::CreateDirectory($vault)
 try{
  $old=[datetime]::UtcNow.AddDays(-45)
  foreach($name in @('Temp\work\log.tmp','Temp\work\keep.tmp','Temp\work\a.docx','CrashDumps\app.dmp','Mozilla\Firefox\Profiles\sample\cache2\entries\aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa','Mozilla\Firefox\Profiles\sample\cookies.sqlite')){
   $p=Join-Path $base $name
   [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($p))
   [IO.File]::WriteAllText($p,'sample')
   [IO.File]::SetCreationTimeUtc($p,$old);[IO.File]::SetLastWriteTimeUtc($p,$old)
  }
  $copy=Join-Path $base 'Temp\work\other.tmp'
  [IO.File]::WriteAllText($copy,'sample')
  [IO.File]::SetCreationTimeUtc($copy,$old);[IO.File]::SetLastWriteTimeUtc($copy,$old)
  $ignoreList=@('keep*')
  $sources=@(Sources $base)
  $items=@(Deep-Plan $sources)
  if($items.Count -ne 4 -or (Find-Extras $items) -ne 1){throw 'Temp duplicate test failed'}
  Write-Host 'PASS: SHA-256 duplicate detection'
  if((Vault-Files $items $vault) -ne 4){throw 'Quarantine failed'}
  $p=Join-Path $base 'CrashDumps\app.dmp'
  [IO.File]::WriteAllText($p,'replacement')
  if((Process-Vault $vault $sources $false) -ne 3 -or [IO.File]::ReadAllText($p) -ne 'replacement'){throw 'Restore conflict failed'}
  if((Process-Vault $vault $sources $true) -ne 1){throw 'Purge failed'}
  if(!(Test-Path -LiteralPath (Join-Path $base 'Temp\work\keep.tmp'))){throw 'Exclusion failed'}
  $report=Join-Path $vault 'test.txt'
  Export-Summary ([pscustomobject]@{Mode='Test';Count=3})
  if(!(Test-Path (Join-Path $vault 'test.html')) -or !(Test-Path (Join-Path $vault 'test.csv'))){throw 'Reports missing'}
  Write-Host 'PASS: deep scan, cache boundaries, exclusion, quarantine, restore, conflict, purge, HTML and CSV'
 }finally{[IO.Directory]::Delete($base,$true)}
}
try{
 $report=$null;$ignoreList=@();$script:errorsSeen=0;$guard=$null
 $mode=$env:CP_MODE
 if($mode -eq 'selftest'){Test-Cleaner;Test-Deep;exit 0}
 $local=[Environment]::GetFolderPath('LocalApplicationData')
 $win=[Environment]::GetFolderPath('Windows')
 if(!(Check-Local $local) -or !(Check-Local $win)){throw 'Local folders unavailable'}
 $history=Join-Path $local 'CleanupPro'
 [void][IO.Directory]::CreateDirectory($history)
 if(!(Check-Local $history)){throw 'Invalid report location'}
 $guard=[IO.File]::Open((Join-Path $history 'running.lock'),'OpenOrCreate','ReadWrite','None')
 $vault=Join-Path $history 'Quarantine'
 $ignore=Join-Path $history 'exclude.txt'
 if(![IO.File]::Exists($ignore)){[IO.File]::WriteAllText($ignore,"# One wildcard per line, for example myproject*")}
 $ignoreList=@([IO.File]::ReadAllLines($ignore) | Where-Object {$_ -and !$_.StartsWith('#')})
 if($mode -eq 'menu'){
  Write-Host 'CLEANUP PRO 4.0  |  Tools' -ForegroundColor Cyan
  Write-Host '1  Quick preview       2  Deep scan only     3  Deep quarantine'
  Write-Host '4  Restore held files  5  Purge quarantine   6  Open history'
  Write-Host '7  Weekly quick clean  8  Disable weekly     9  Edit exclusions'
  Write-Host '10 Windows Storage settings (manual cleanup)   0  Exit'
  $choice=Read-Host 'Choose an option'
  if($choice -eq '10'){Start-Process 'ms-settings:storagesense';exit 0}
  if($choice -notmatch '^[1-9]$'){exit 0}
  $mode=@('','preview','scan','deep','restore','purge','history','schedule','unschedule','exclude')[[int]$choice]
 }
 if($mode -eq 'schedule' -and [IO.Path]::GetFileNameWithoutExtension($env:CP_SOURCE) -eq 'Cleanup-Preview'){throw 'Cannot schedule a preview-only copy.'}
 if($mode -eq 'schedule'){Set-Weekly $false;exit 0}
 if($mode -eq 'unschedule'){Set-Weekly $true;exit 0}
 if($mode -eq 'history'){Start-Process -FilePath $history;exit 0}
 if($mode -eq 'exclude'){Start-Process notepad.exe -ArgumentList ('"'+$ignore+'"');exit 0}
 $duplicates=0;$quarantined=0
 $report=Join-Path $history ("{0:yyyy-MM-dd_HH-mm-ss}-{1}.txt" -f (Get-Date),[guid]::NewGuid().ToString('N').Substring(0,6))
 [IO.File]::Open($report,'CreateNew','Write','None').Dispose()
 Write-Host "Reports: $history" -ForegroundColor Cyan
 Write-Report "CLEANUP PRO 4.0 | $mode | $(Get-Date -Format s)"
 $drives=@{}
 foreach($path in @($local,$win)){
  $letter=[IO.Path]::GetPathRoot($path)
  $drives[$letter]=[IO.DriveInfo]::new($letter).AvailableFreeSpace
 }
 $count=0;$bytes=0;$skips=0;$locations=0;$folders=0
 if($mode -in @('clean','weeklyrun','preview')){
  $preview=$mode -eq 'preview'
  if($preview){Write-Report 'PREVIEW ONLY'}else{Write-Report 'Quick Clean - permanent removal of old temporary files'}
  $user=Inspect-Temp (Join-Path $local 'Temp') 7 $preview
  $system=Inspect-Temp (Join-Path $win 'Temp') 14 $preview
  $count=$user.files+$system.files;$folders=$user.folders+$system.folders;$bytes=$user.bytes+$system.bytes
  $locations=$user.unavailable+$system.unavailable
  $skips=$user.protected+$system.protected+$user.recent+$system.recent+$user.busy+$system.busy
  Write-Report "Files: $count | Empty folders: $folders | Skipped: $skips | Incomplete locations: $locations"
 }elseif($mode -in @('scan','deep','restore','purge')){
  [void][IO.Directory]::CreateDirectory($vault)
  if(!(Check-Local $vault)){throw 'Invalid quarantine path'}
  $sources=@(Sources $local)
  if($mode -in @('scan','deep')){
   Write-Report 'User Temp (.tmp .temp .log) 14d | local crash dumps and WER 30d | closed browser cache 7d'
   $items=@(Deep-Plan $sources | Sort-Object Bytes -Descending)
   $total=[long]($items | Measure-Object Bytes -Sum).Sum
   Write-Report ("Candidates: {0} | {1:N2} MB | largest first" -f $items.Count,($total/1MB))
   foreach($row in $items){Write-Report ("{0:N2} MB  {1}" -f ($row.Bytes/1MB),$row.Path)}
   $duplicates=Find-Extras $items
   Write-Report "Extra matching temp copies: $duplicates (informational only)"
   $count=$items.Count;$bytes=$total
   if($mode -eq 'deep'){
    Write-Host 'Moving to quarantine does not free space. Close browsers and other apps first.'
    if($count -and (Read-Host 'Type HOLD to quarantine listed files') -eq 'HOLD'){
     $n=Vault-Files $items $vault;$quarantined=$n
     Write-Report "Quarantined $n of $count files. Restore before purging if needed."
    }else{Write-Report 'Scan only. Nothing quarantined.'}
   }
  }else{
   $purge=$mode -eq 'purge'
   $held=@(([IO.DirectoryInfo]$vault).GetFiles('*.hold'))
   Write-Report "Held files: $($held.Count). Restore skips conflicts. PURGE permanently deletes all verified held files."
   if($held.Count -and (Read-Host "Type $($mode.ToUpper()) to proceed") -ceq $mode.ToUpper()){
    $count=Process-Vault $vault $sources $purge
    Write-Report "Processed $count of $($held.Count) held files."
   }
  }
  Write-Report "Access or processing errors: $script:errorsSeen"
 }else{throw 'Unsupported mode'}
 $space=@()
 foreach($letter in $drives.Keys){
  $drive=[IO.DriveInfo]::new($letter);$after=$drive.AvailableFreeSpace
  $line=("{0} free before {1:N2} GB / after {2:N2} GB (includes other activity)" -f $letter,($drives[$letter]/1GB),($after/1GB))
  Write-Report $line;$space+=$line
  if($after -lt $drive.TotalSize*0.1){Write-Report "LOW SPACE: $letter has less than 10 percent free"}
 }
 if($mode -in @('scan','deep')){Machine-Report}
 $seconds=[Math]::Round($clock.Elapsed.TotalSeconds,1)
 Export-Summary ([pscustomobject]@{Time=(Get-Date -Format s);Mode=$mode;FilesOrScanCandidates=$count;LogicalBytesOrScanBytes=$bytes;EmptyFolders=$folders;QuickSkipped=$skips;IncompleteLocations=$locations;DeepErrors=$script:errorsSeen;DuplicateCopies=$duplicates;Quarantined=$quarantined;Storage=($space -join ' / ');Seconds=$seconds})
 Write-Report "Elapsed: $seconds seconds. See TXT for details, CSV and HTML for summary."
 if($locations){exit 2}
 exit 0
}catch{Write-Host "Stopped: $_" -ForegroundColor Red;Write-Host $_.ScriptStackTrace;exit 1}
finally{if($guard){$guard.Dispose()}}
