
# Scryfall Dinosaur Search Exporter
# Compatible with Windows PowerShell 5.1 and PowerShell 7+

#$Query = "(art:dinosaur or type:dinosaur or o:dinosaur) and id<=rgu and f:commander"
$Query = "set:rex and id<=rgu and f:commander"
#$Query = "(art:dinosaur or o:dinosaur or (art:reptile or art:snake or art:lizard or art:bird or type:dinosaur) and -type:creature) and id<=rgu and f:commander"

$OutputDirectory = (Get-Location).Path
$CsvFile  = Join-Path $OutputDirectory "Scryfall_REX.csv"
$JsonFile = Join-Path $OutputDirectory "Scryfall_REX.json"
#$CsvFile  = Join-Path $OutputDirectory "Scryfall_Dinosaur.csv"
#$JsonFile = Join-Path $OutputDirectory "Scryfall_Dinosaur.json"
#$CsvFile  = Join-Path $OutputDirectory "Scryfall_Reptiles+Birds.csv"
#$JsonFile = Join-Path $OutputDirectory "Scryfall_Reptiles+Birds.json"

$EncodedQuery = [uri]::EscapeDataString($Query)

$Url = "https://api.scryfall.com/cards/search?q=$EncodedQuery&unique=art&order=edhrec"

$Headers = @{
    "User-Agent" = "PersonalMTGDeckBuilder/1.0"
    "Accept"     = "application/json"
}

$Cards = [System.Collections.Generic.List[object]]::new()
$Page = 0

# Download all pages
while ($Url) {
    $Page++
    Write-Host "Fetching page $Page..." -ForegroundColor Cyan

    $Response = $null

    for ($Attempt = 1; $Attempt -le 4; $Attempt++) {
        try {
            $Response = Invoke-RestMethod `
                -Uri $Url `
                -Headers $Headers `
                -Method Get `
                -TimeoutSec 30 `
                -ErrorAction Stop

            break
        }
        catch {
            if ($Attempt -eq 4) {
                throw "Failed on page $Page`: $_"
            }

            $Delay = [math]::Pow(2, $Attempt)
            Write-Warning "Request failed. Retrying in $Delay seconds."
            Start-Sleep -Seconds $Delay
        }
    }

    foreach ($Card in $Response.data) {
        [void]$Cards.Add($Card)
    }

    Write-Host "Collected $($Cards.Count) / $($Response.total_cards)"

    if ($Response.has_more) {
        $Url = $Response.next_page
        Start-Sleep -Milliseconds 200
    }
    else {
        $Url = $null
    }
}

# Export full Scryfall card data to JSON
ConvertTo-Json -InputObject $Cards.ToArray() -Depth 100 |
    Set-Content -Path $JsonFile -Encoding UTF8

# Export useful card fields to CSV
$Cards | ForEach-Object {
    $Card = $_

    $OracleText = $Card.oracle_text
    if (-not $OracleText -and $Card.card_faces) {
        $OracleText = ($Card.card_faces |
            ForEach-Object { $_.oracle_text }) -join "`n"
    }

    $ImageUrl = $Card.image_uris.normal
    if (-not $ImageUrl -and $Card.card_faces) {
        $ImageUrl = $Card.card_faces[0].image_uris.normal
    }

    [PSCustomObject]@{
        Name           = $Card.name
        Set            = $Card.set
        CollectorNumber = $Card.collector_number
        Type           = $Card.type_line
        ManaCost       = $Card.mana_cost
        ManaValue      = $Card.cmc
        ColorIdentity  = ($Card.color_identity -join "")
        OracleText     = $OracleText
        EDHRECRank     = $Card.edhrec_rank
        Artist         = $Card.artist
        ImageURL       = $ImageUrl
        ScryfallURL    = $Card.scryfall_uri
        ScryfallID     = $Card.id
    }
} | Export-Csv -Path $CsvFile -NoTypeInformation -Encoding UTF8

Write-Host ""
Write-Host "Export complete!" -ForegroundColor Green
Write-Host "Cards collected: $($Cards.Count)"
Write-Host "CSV:  $CsvFile"
Write-Host "JSON: $JsonFile"