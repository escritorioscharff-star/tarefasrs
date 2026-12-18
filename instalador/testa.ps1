# Instala em um Windows limpo, abre o programa e confere tela, tarefas, PDF e reinstalação.
param([string]$Instalador)
$ErrorActionPreference = "Stop"
$pasta = "$env:LOCALAPPDATA\Programs\TarefasRS"
function Instala($opcoes) {
  $p = Start-Process $Instalador -ArgumentList $opcoes -PassThru
  if (-not $p.WaitForExit(180000)) { throw "o instalador travou" }
  if ($p.ExitCode -ne 0) { throw "o instalador saiu com o código $($p.ExitCode)" }
}
Instala "/S"
foreach ($f in "tarefas_rs.py", "web\index.html", "python\pythonw.exe", "Desinstalar.exe") {
  if (-not (Test-Path "$pasta\$f")) { throw "faltou $f" }
}
& "$pasta\python\python.exe" -c "import webview, clr, ssl, sqlite3; print('janela e banco ok')"
if ($LASTEXITCODE) { throw "o Python embutido falhou" }

$saida = "$env:RUNNER_TEMP\endereco.txt"
$env:TAREFAS_RS_DADOS = "$env:RUNNER_TEMP\dados"
$s = Start-Process "$pasta\python\python.exe" -ArgumentList "`"$pasta\tarefas_rs.py`"", "--so-servidor" -RedirectStandardOutput $saida -PassThru
Start-Sleep 8
$url = (Get-Content $saida | Select-Object -First 1).Trim()
$chave = [regex]::Match((Invoke-WebRequest $url -UseBasicParsing).Content, 'CHAVE="([^"]+)"').Groups[1].Value
$cab = @{ "X-Chave" = $chave }
Invoke-RestMethod "${url}api/grava" -Method Post -Headers $cab -Body '{"caminho":"tarefas/teste","dados":{"t":"teste","q":1}}' | Out-Null
$d = Invoke-RestMethod "${url}api/dados" -Headers $cab
if ($d.'tarefas/teste'.t -ne "teste") { throw "a tarefa não foi gravada" }
$pdf = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("%PDF-1.3 teste"))
Invoke-RestMethod "${url}api/pdf" -Method Post -Headers $cab -Body (@{ nome = "t.pdf"; conteudo = $pdf } | ConvertTo-Json) | Out-Null
Write-Host "versao:" ((Invoke-RestMethod "${url}api/versao" -Headers $cab) | ConvertTo-Json -Compress)

# atualização com o programa aberto: o instalador espera fechar e reabre
$i = Start-Process $Instalador -ArgumentList "/S", "/ATUALIZA" -PassThru
Start-Sleep 4
Stop-Process -Id $s.Id -Force
if (-not $i.WaitForExit(120000)) { throw "a atualização travou" }
Start-Sleep 10
$aberto = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object CommandLine -like "*tarefas_rs.py*"
if (-not $aberto) { throw "o programa não reabriu depois de atualizar" }
$aberto | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host "tudo certo"
