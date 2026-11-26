param(
    [string]$InputJsonl = (Join-Path $PSScriptRoot 'annotation_tasks.jsonl'),
    [string]$OutputJsonl = (Join-Path $PSScriptRoot 'weak_annotated_candidates.jsonl'),
    [string]$AliasJson = (Join-Path $PSScriptRoot 'symptom_aliases.json')
)

$aliasDoc = Get-Content -Raw -LiteralPath $AliasJson | ConvertFrom-Json
$terms = foreach ($property in $aliasDoc.aliases.PSObject.Properties) {
    foreach ($term in $property.Value) {
        [PSCustomObject]@{ Canonical = $property.Name; Term = $term }
    }
}
$terms = @($terms | Sort-Object { $_.Term.Length } -Descending)

$bodyRules = @(
    @{ Region = 'LEFT_ARM'; Pattern = '\bleft arm\b' },
    @{ Region = 'RIGHT_ARM'; Pattern = '\bright arm\b' },
    @{ Region = 'LEFT_LEG'; Pattern = '\bleft leg\b' },
    @{ Region = 'RIGHT_LEG'; Pattern = '\bright leg\b' },
    @{ Region = 'LOWER_BACK'; Pattern = '\b(lower back|lumbar)\b' },
    @{ Region = 'UPPER_BACK'; Pattern = '\b(upper back|thoracic back)\b' },
    @{ Region = 'ABDOMEN'; Pattern = '\b(abdomen|stomach|tummy|belly)\b' },
    @{ Region = 'CHEST'; Pattern = '\bchest\b' },
    @{ Region = 'NECK'; Pattern = '\bneck\b' },
    @{ Region = 'HEAD'; Pattern = '\b(head|forehead|temple|face|eye|ear|nose)\b' },
    @{ Region = 'PELVIS'; Pattern = '\b(pelvis|pelvic)\b' },
    @{ Region = 'GENERALIZED'; Pattern = '\b(throughout the body|all over|whole body|body-wide)\b' }
)

$personPattern = '(?i)\b(my (mother|mom|father|dad|child|son|daughter|friend|wife|husband|sister|brother)|my parent|my sibling)\b'
$durationPattern = '(?i)\b(for\s+)?(?<value>\d+)\s*(?<unit>minutes?|mins?|hours?|hrs?|days?|weeks?|months?)\b'
$approxDurationPattern = '(?i)\b(for\s+)?(a few|few|several|couple of)\s+(?<unit>minutes?|hours?|days?|weeks?|months?|years?)\b'
$severityRules = @(
    @{ Severity = 'SEVERE'; Pattern = '(?i)\b(severe|terrible|unbearable|excruciating|extreme|debilitating)\b' },
    @{ Severity = 'MILD'; Pattern = '(?i)\b(mild|slight|little|nagging)\b' },
    @{ Severity = 'MODERATE'; Pattern = '(?i)\b(moderate|manageable|tolerable)\b' }
)

$inputRecords = @(Get-Content -LiteralPath $InputJsonl | ForEach-Object { ConvertFrom-Json -InputObject $_ })
$outputRecords = foreach ($record in $inputRecords) {
    if ($record.review_status -eq 'DRAFT_REVIEW') {
        $record | Add-Member -NotePropertyName annotation_method -NotePropertyValue 'human_draft' -Force
        $record | Add-Member -NotePropertyName human_review_required -NotePropertyValue $true -Force
        $record
        continue
    }

    $text = [string]$record.description
    $mentions = [System.Collections.Generic.List[object]]::new()
    $seen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($entry in $terms) {
        $pattern = '(?i)(?<![\p{L}\p{N}])' + [regex]::Escape($entry.Term) + '(?![\p{L}\p{N}])'
        foreach ($match in [regex]::Matches($text, $pattern)) {
            $key = "$($entry.Canonical)|$($match.Index)|$($match.Length)"
            if ($seen.Add($key)) {
                $mentions.Add([PSCustomObject]@{ text_span = $match.Value; canonical = $entry.Canonical; start_char = $match.Index; end_char = $match.Index + $match.Length })
            }
        }
    }

    $isOtherPerson = [regex]::IsMatch($text, $personPattern)
    $symptoms = [System.Collections.Generic.List[object]]::new()
    $otherSymptoms = [System.Collections.Generic.List[object]]::new()
    $approxMatches = @([regex]::Matches($text, $approxDurationPattern))
    $numericMatches = @([regex]::Matches($text, $durationPattern))
    foreach ($mention in $mentions) {
        $left = [Math]::Max(0, $mention.start_char - 45)
        $right = [Math]::Min($text.Length, $mention.end_char + 45)
        $window = $text.Substring($left, $right - $left)
        $severity = 'MODERATE'
        $severitySpan = $null
        foreach ($rule in $severityRules) {
            $cue = [regex]::Match($window, $rule.Pattern)
            if ($cue.Success) { $severity = $rule.Severity; $severitySpan = $cue.Value; break }
        }
        $duration = $null
        $candidateDuration = @($numericMatches | Sort-Object { [Math]::Abs($_.Index - $mention.start_char) } | Select-Object -First 1)
        if ($candidateDuration.Count -gt 0) {
            $m = $candidateDuration[0]
            $unitText = $m.Groups['unit'].Value.ToLowerInvariant()
            $unit = if ($unitText.StartsWith('min')) { 'MINUTES' } elseif ($unitText.StartsWith('hour') -or $unitText.StartsWith('hr')) { 'HOURS' } elseif ($unitText.StartsWith('day')) { 'DAYS' } elseif ($unitText.StartsWith('week')) { 'WEEKS' } else { 'MONTHS' }
            $duration = @{ value = [int]$m.Groups['value'].Value; unit = $unit; text_span = $m.Value.Trim() }
        } elseif ($approxMatches.Count -gt 0) {
            $m = @($approxMatches | Sort-Object { [Math]::Abs($_.Index - $mention.start_char) } | Select-Object -First 1)[0]
            $duration = @{ value = $null; unit = $null; text_span = $m.Value.Trim(); resolution_status = 'UNRESOLVED' }
        }
        $item = @{ text_span = $mention.text_span; canonical = $mention.canonical; status = $(if ($isOtherPerson) { 'OTHER_PERSON' } else { 'AFFIRMED' }); severity = $severity; severity_span = $severitySpan; duration = $duration; _start_char = $mention.start_char; _end_char = $mention.end_char }
        if ($isOtherPerson) { $otherSymptoms.Add($item) } else { $symptoms.Add($item) }
    }

    $bodyParts = [System.Collections.Generic.List[object]]::new()
    foreach ($rule in $bodyRules) {
        foreach ($match in [regex]::Matches($text, '(?i)' + $rule.Pattern)) {
            $laterality = if ($rule.Region -in @('LEFT_ARM','LEFT_LEG')) { 'LEFT' } elseif ($rule.Region -in @('RIGHT_ARM','RIGHT_LEG')) { 'RIGHT' } else { 'UNSPECIFIED' }
            $bodyParts.Add(@{ text_span = $match.Value; region = $rule.Region; laterality = $laterality })
        }
    }

    $negated = [System.Collections.Generic.List[object]]::new()
    foreach ($mention in $mentions) {
        $prefix = $text.Substring(0, $mention.start_char)
        if ($prefix -match '(?i)\bno\s+relief\b') { continue }
        $tail = if ($prefix.Length -gt 40) { $prefix.Substring($prefix.Length - 40) } else { $prefix }
        if ([regex]::IsMatch($tail, '(?i)\b(no|denies|without|do not have|does not have|not experiencing)\s+(?:\w+\s+){0,2}$')) {
            $negated.Add(@{ text_span = $mention.text_span; canonical = $mention.canonical })
            if (-not $isOtherPerson) {
                $activeItem = $symptoms | Where-Object text_span -eq $mention.text_span | Select-Object -First 1
                if ($null -ne $activeItem) { [void]$symptoms.Remove($activeItem) }
            }
        }
    }

    $hasApprox = $approxMatches.Count -gt 0
    $hasUnmatchedHint = $true
    $record | Add-Member -NotePropertyName annotations -NotePropertyValue ([PSCustomObject]@{ symptoms = @($symptoms); body_parts = @($bodyParts); negated_symptoms = @($negated); historical_symptoms = @(); other_person_symptoms = @($otherSymptoms) }) -Force
    $record | Add-Member -NotePropertyName annotation_method -NotePropertyValue 'weak_lexicon_rules' -Force
    $record | Add-Member -NotePropertyName human_review_required -NotePropertyValue $true -Force
    $record | Add-Member -NotePropertyName weak_label_notes -NotePropertyValue 'Source label is only a hint. Lexicon coverage is partial; verify symptom spans, attribute links, negation, and history before training.' -Force
    $record | Add-Member -NotePropertyName review_status -NotePropertyValue 'WEAK_AUTO_DRAFT' -Force
    $record
}

$writer = [System.IO.StreamWriter]::new($OutputJsonl, $false, [System.Text.UTF8Encoding]::new($false))
try { foreach ($record in $outputRecords) { $writer.WriteLine(($record | ConvertTo-Json -Depth 20 -Compress)) } }
finally { $writer.Dispose() }
Write-Output "Wrote $($outputRecords.Count) weakly annotated draft records to $OutputJsonl"
