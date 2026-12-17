$ErrorActionPreference = 'Stop'
# Шаг 1 из 2: сырая речь. Дальше python tools/voices_fx.py превращает её в радио/телефон/«голос из стены».
# Реплики идут через SSML: свой темп и высота у каждого говорящего, паузы между фразами, короткие после запятых.
Add-Type -AssemblyName System.Speech
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice = $speech.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq 'ru-RU' } | Select-Object -First 1
if (-not $voice) { throw 'Нужен русский голос SAPI (Microsoft Irina), чтобы заново записать реплики.' }
$speech.SelectVoice($voice.VoiceInfo.Name)
$root = Split-Path -Parent $PSScriptRoot
$raw = Join-Path $PSScriptRoot 'voice_raw'
New-Item -ItemType Directory -Force -Path $raw | Out-Null
$story = Get-Content -LiteralPath (Join-Path $root 'data/night.json') -Raw -Encoding UTF8 | ConvertFrom-Json

# говорящий -> темп, высота (процентов), пауза между фразами в мс
$style = @{
    dispatcher = @{ rate = '-12%'; pitch = '-4%'; gap = 520 }
    phone      = @{ rate = '-6%';  pitch = '+3%'; gap = 380 }
    aliya      = @{ rate = '-22%'; pitch = '-10%'; gap = 900 }
    echo       = @{ rate = '-30%'; pitch = '-16%'; gap = 700 }
}

function Speak-Line($name, $text, $kind) {
    $st = $style[$kind]
    $safe = [System.Security.SecurityElement]::Escape($text)
    $safe = $safe -replace '([\.\!\?…])\s+', ('$1<break time="' + $st.gap + 'ms"/> ')
    $safe = $safe -replace ',\s+', ', <break time="170ms"/> '
    $ssml = '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ru-RU">' +
            '<prosody rate="' + $st.rate + '" pitch="' + $st.pitch + '">' + $safe + '</prosody></speak>'
    $speech.SetOutputToWaveFile((Join-Path $raw ($name + '.wav')))
    $speech.SpeakSsml($ssml)
    $speech.SetOutputToNull()
}

foreach ($step in $story.steps) {
    if ($step.voice) {
        $kind = if ($step.speaker) { $step.speaker } else { 'dispatcher' }
        Speak-Line $step.voice $step.body $kind
    }
}
Speak-Line 'voice-echo' $story.reelPhrase 'echo'
$speech.Dispose()
Write-Host 'raw voices ->' $raw
