# Instalador do Leads CNPJ: baixa o projeto, instala em %LOCALAPPDATA%\LeadsCNPJ,
# cria um atalho na Area de Trabalho e abre o programa. Rodar de novo atualiza.
# (Somente ASCII neste arquivo: o Windows PowerShell 5.1 le UTF-8 sem BOM como ANSI.)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$destino = Join-Path $env:LOCALAPPDATA 'LeadsCNPJ'
$zip = Join-Path $env:TEMP 'leads-cnpj.zip'
$tmp = Join-Path $env:TEMP 'leads-cnpj-extraido'

Write-Host 'Baixando o Leads CNPJ...'
Invoke-WebRequest 'https://github.com/renanstreckdonato/leads-cnpj/archive/refs/heads/main.zip' -OutFile $zip -UseBasicParsing
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive $zip $tmp

# Os dados (base da Receita, historico) ficam em outra pasta, entao trocar a pasta do programa e seguro.
if (Test-Path $destino) { Remove-Item $destino -Recurse -Force }
Move-Item (Join-Path $tmp 'leads-cnpj-main') $destino
Remove-Item $zip, $tmp -Recurse -Force

$atalho = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Leads CNPJ.lnk'))
$atalho.TargetPath = Join-Path $destino 'iniciar.bat'
$atalho.WorkingDirectory = $destino
$atalho.Save()

Write-Host 'Instalado. Um atalho "Leads CNPJ" foi criado na Area de Trabalho. Abrindo...'
Start-Process (Join-Path $destino 'iniciar.bat') -WorkingDirectory $destino
