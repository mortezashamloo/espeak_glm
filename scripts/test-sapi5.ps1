# espeak_glm: end-to-end SAPI5 test on a GitHub Actions windows runner.
# Rich diagnostics: registry dump, direct CoCreate, control voice, stepwise speak.
param(
    [string]$VoiceName = "eSpeak NG Persian",
    [string]$OutWav = "sapi5-test.wav"
)
$ErrorActionPreference = 'Continue'
function Hr($code) { return ("0x{0:X8}" -f $code) }

Write-Host "=== SAPI5 tokens in registry (64-bit view) ==="
foreach ($t in Get-ChildItem "HKLM:\SOFTWARE\Microsoft\Speech\Voices\Tokens") {
    Write-Host ("TOKEN " + $t.PSChildName)
    $tk = Get-Item $t.PSPath
    foreach ($p in $tk.Property) { Write-Host ("   root: $p = " + (Get-ItemPropertyValue $t.PSPath $p)) }
    foreach ($sub in @("Attributes", "Defaults")) {
        $sp2 = Join-Path $t.PSPath $sub
        if (Test-Path $sp2) {
            $ik = Get-Item $sp2
            foreach ($p in $ik.Property) { Write-Host ("   $sub : $p = " + (Get-ItemPropertyValue $sp2 $p)) }
        }
    }
    $engk = Join-Path $t.PSPath "Engines"
    if (Test-Path $engk) {
        foreach ($e in Get-ChildItem $engk) {
            $ek = Get-Item $e.PSPath
            foreach ($p in $ek.Property) { Write-Host ("   Engines\" + $e.PSChildName + " : $p = " + (Get-ItemPropertyValue $e.PSPath $p)) }
            $ea = Join-Path $e.PSPath "Attributes"
            if (Test-Path $ea) {
                $ik2 = Get-Item $ea
                foreach ($p in $ik2.Property) { Write-Host ("   Engines\" + $e.PSChildName + "\Attributes : $p = " + (Get-ItemPropertyValue $ea $p)) }
            }
        }
    }
}

Write-Host "=== installed files ==="
$inst = "C:\Program Files\eSpeak NG"
foreach ($f in @("libespeak-ng.dll", "espeak-ng-data", "espeak-ng-data\lang\ira\fa",
                 "espeak-ng-data\fa_dict", "espeak-ng-data\lang\gmw\en-US")) {
    Write-Host ("   $f : " + (Test-Path (Join-Path $inst $f)))
}

Write-Host "=== direct CoCreate of engine CLSID (bypasses token) ==="
try {
    $t2 = [Type]::GetTypeFromCLSID([Guid]"61D23633-CE59-4101-8158-569FC6B51B49")
    $eng = [Activator]::CreateInstance($t2)
    Write-Host "   engine CoCreate OK"
} catch {
    Write-Host ("   engine CoCreate FAILED: " + (Hr $_.Exception.HResult) + " " + $_.Exception.Message)
}

Write-Host "=== COM SAPI.SpVoice voices ==="
$v = New-Object -ComObject SAPI.SpVoice
$found = $null
foreach ($tok in $v.GetVoices()) {
    $n = $tok.GetAttribute("Name")
    $lang = ""
    try { $lang = $tok.GetAttribute("LangID") } catch { }
    Write-Host ("   token='" + $n + "' langid=" + $lang)
    if ($n -ieq $VoiceName) { $found = $tok }
}
if ($null -eq $found) {
    Write-Host ("FAILED: SAPI5 voice token not found: " + $VoiceName)
    exit 1
}

# control 1: default Microsoft voice through SpFileStream (validates the
# whole file-render pipeline independent of our engine)
$fs = New-Object -ComObject SAPI.SpFileStream
$fmt = New-Object -ComObject SAPI.SpAudioFormat
$fmt.Type = 18
$fs.Format = $fmt
$outPath = Join-Path (Get-Location) $OutWav
$fs.Open($outPath, 3, $false)
$v.AudioOutputStream = $fs
try {
    $v.Speak("control words")
    Write-Host "   default-voice control speak OK"
} catch {
    Write-Host ("   default-voice control speak FAILED: " + (Hr $_.Exception.HResult) + " " + $_.Exception.Message)
}

Write-Host "=== selecting eSpeak NG token and speaking stepwise ==="
$v.Voice = $found
Write-Host ("   voice now: " + $v.Voice.GetAttribute("Name"))
$failed = $false
foreach ($txt in @("hello world", "telegram github butter", "سلام دنیا", "سلام! این صدای eSpeak NG است. کلمه‌های انگلیسی مثل Telegram و Windows باید با لهجه آمریکایی خوانده شوند.")) {
    try {
        $v.Speak($txt)
        Write-Host ("   speak OK: " + $txt.Substring(0, [Math]::Min(30, $txt.Length)))
    } catch {
        $failed = $true
        Write-Host ("   speak FAILED: " + (Hr $_.Exception.HResult) + " " + $_.Exception.Message)
    }
}
$fs.Close()
# resetting AudioOutputStream to $null makes SAPI revert to the default audio
# device; headless CI runners have none, so swallow the harmless SPERR error here
try { $v.AudioOutputStream = $null } catch { }

if ($failed) { Write-Host "SAPI5 TEST FAILED"; exit 1 }

$f = Get-Item $outPath
Write-Host ("WAV written: " + $f.FullName + " (" + $f.Length + " bytes)")
if ($f.Length -lt 10000) {
    Write-Host "SAPI5 TEST FAILED (WAV too small)"
    exit 1
}
Write-Host "SAPI5 TEST PASSED"
exit 0
