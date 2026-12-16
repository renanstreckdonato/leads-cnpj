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

# Copia por cima em vez de apagar e mover: com o programa aberto, apagar a pasta falha no meio
# e deixaria o atalho sem programa. Os dados (base, historico) ficam em outra pasta.
New-Item -ItemType Directory -Force $destino | Out-Null
Copy-Item (Join-Path $tmp 'leads-cnpj-main\*') $destino -Recurse -Force
Remove-Item $zip, $tmp -Recurse -Force

$atalho = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Leads CNPJ.lnk'))
$atalho.TargetPath = Join-Path $destino 'iniciar.bat'
$atalho.WorkingDirectory = $destino
$atalho.Save()

Write-Host 'Instalado. Um atalho "Leads CNPJ" foi criado na Area de Trabalho. Abrindo...'
Start-Process (Join-Path $destino 'iniciar.bat') -WorkingDirectory $destino
