$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice = $speech.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq 'ru-RU' } | Select-Object -First 1
if (-not $voice) { throw 'A Russian SAPI voice is required to regenerate the bundled radio recordings.' }
$speech.SelectVoice($voice.VoiceInfo.Name)
$speech.Rate = -1
$root = Split-Path -Parent $PSScriptRoot
$story = Get-Content -LiteralPath (Join-Path $root 'data/night.json') -Raw -Encoding UTF8 | ConvertFrom-Json
for ($i=0; $i -lt $story.steps.Count; $i++) {
    $step = $story.steps[$i]
    if ($step.voice) {
        $speech.SetOutputToWaveFile((Join-Path $root ("assets/voice-{0}.wav" -f $i)))
        $speech.Speak($step.body)
        $speech.SetOutputToNull()
    }
}
$speech.SetOutputToWaveFile((Join-Path $root "assets/voice-echo.wav"))
$speech.Speak($story.reelPhrase)
$speech.SetOutputToNull()
$speech.Dispose()

