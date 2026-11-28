# Shared by the Alpaca scripts (Phase A, CLAUDE.md section 10, ADR 0040): reads the keys from .env
# and calls data.alpaca.markets only (no trading host, no account call). Never prints a key.
# Dot-source after _common.ps1:  . "$PSScriptRoot\_alpaca.ps1"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$script:AlpacaKeys = @{}
foreach ($line in (Get-Content (Join-Path $RepoRoot '.env') -ErrorAction SilentlyContinue)) {
    if ($line -match '^\s*(ALPACA_API_\w+)\s*=\s*(.*?)\s*$') { $AlpacaKeys[$Matches[1]] = $Matches[2] -replace '^[''"]|[''"]$' }
}
if (-not $AlpacaKeys['ALPACA_API_KEY_ID'] -or -not $AlpacaKeys['ALPACA_API_SECRET_KEY']) {
    throw 'ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY are empty in .env: run .\scripts\alpaca-keys.ps1 first.'
}
$script:AlpacaHeaders = @{
    'APCA-API-KEY-ID' = $AlpacaKeys['ALPACA_API_KEY_ID']
    'APCA-API-SECRET-KEY' = $AlpacaKeys['ALPACA_API_SECRET_KEY']
}
$script:Inv = [Globalization.CultureInfo]::InvariantCulture

# GET a market-data path; never throws. Code is 200, the HTTP status, or 'no-response'.
function Invoke-AlpacaData([string]$PathAndQuery) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Headers $AlpacaHeaders -Uri ('https://data.alpaca.markets' + $PathAndQuery)
        $rl = ($r.Headers.GetEnumerator() | Where-Object { $_.Key -like '*ratelimit-limit' } |
            ForEach-Object { $_.Value }) -join ''
    } catch {
        $code = if ($_.Exception.Response) { [int]($_.Exception.Response.StatusCode) } else { 'no-response' }
        $msg = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
        return [pscustomobject]@{ Code = $code; Content = $msg; Json = $null; Error = $msg; RateLimit = '' }
    }
    try { $json = $r.Content | ConvertFrom-Json } catch {
        return [pscustomobject]@{ Code = 200; Content = $r.Content; Json = $null; Error = 'the body is not JSON'; RateLimit = $rl }
    }
    [pscustomobject]@{ Code = 200; Content = $r.Content; Json = $json; Error = ''; RateLimit = $rl }
}

# Throw (so nothing is printed or saved) if either key appears in Text.
function Assert-NoAlpacaKeys([string]$Text) {
    foreach ($key in $AlpacaKeys.Values) {
        if ($key -and $Text.Contains($key)) { throw 'An Alpaca key appeared in the output: nothing was printed or saved.' }
    }
}
