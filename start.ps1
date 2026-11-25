$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$env:PHOTO_ALBUM_FOLDER = "G:\Meu Drive\ALBUM_DA_FAMILIA\FOTOS"

if (-not (Test-Path -LiteralPath $env:PHOTO_ALBUM_FOLDER -PathType Container)) {
    throw "A pasta do álbum não está disponível: $env:PHOTO_ALBUM_FOLDER"
}

Push-Location $RepoRoot
try {
    if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
        py -m venv .venv
        & $VenvPython -m pip install -e ".[ui]"
    }

    $PreviousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $VenvPython -c "import importlib.util, sys; sys.exit(0 if all(importlib.util.find_spec(name) for name in ('kivy', 'photo_album_organizer')) else 1)" 2>$null
    $DependencyExitCode = $LASTEXITCODE
    $ErrorActionPreference = $PreviousErrorActionPreference
    if ($DependencyExitCode -ne 0) {
        & $VenvPython -m pip install -e ".[ui]"
    }

    $ErrorActionPreference = "Continue"
    & $VenvPython -m photo_album_organizer.ui.app
    $AppExitCode = $LASTEXITCODE
    $ErrorActionPreference = $PreviousErrorActionPreference
    if ($AppExitCode -ne 0) {
        throw "Photo Album Organizer terminou com código $AppExitCode."
    }
}
finally {
    Pop-Location
}

