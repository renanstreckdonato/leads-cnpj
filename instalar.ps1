# Instalador do Leads CNPJ (janela com as etapas). Rodar de novo atualiza.
#   irm https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/instalar.ps1 | iex
# Somente ASCII neste arquivo: o Windows PowerShell 5.1 le UTF-8 sem BOM como ANSI.
# Os acentos da janela vem de escapes \uXXXX, convertidos pela funcao U.
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
function U($s) { [regex]::Unescape($s) }

$repo    = 'https://github.com/renanstreckdonato/leads-cnpj'
$destino = Join-Path $env:LOCALAPPDATA 'LeadsCNPJ'
$venv    = Join-Path $env:LOCALAPPDATA 'leads-cnpj-venv'
$azul    = [System.Drawing.Color]::FromArgb(22, 70, 92)
$cinza   = [System.Drawing.Color]::FromArgb(107, 122, 130)

# ---------- Janela ----------
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Instalar Leads CNPJ'
$form.ClientSize = New-Object System.Drawing.Size(520, 630)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.BackColor = [System.Drawing.Color]::White
$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)

$titulo = New-Object System.Windows.Forms.Label
$titulo.Text = 'Leads CNPJ'
$titulo.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 20)
$titulo.ForeColor = $azul
$titulo.AutoSize = $true
$titulo.Location = New-Object System.Drawing.Point(28, 22)
$form.Controls.Add($titulo)

$sub = New-Object System.Windows.Forms.Label
$sub.Text = U 'Listas de empresas a partir dos dados abertos da Receita Federal.'
$sub.ForeColor = $cinza
$sub.AutoSize = $true
$sub.Location = New-Object System.Drawing.Point(31, 66)
$form.Controls.Add($sub)

# ---------- Termos de uso: precisam ser aceitos antes de instalar ----------
$termosVersao = $null
try {
    $r = Invoke-WebRequest 'https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/TERMOS.md' -UseBasicParsing
    $texto = if ($r.Content -is [byte[]]) { [Text.Encoding]::UTF8.GetString($r.Content) } else { $r.Content }
    if ($texto -match 'Vers.o: (\S+)') { $termosVersao = $Matches[1] }
    $texto = ($texto -replace '(?m)^#+ ', '' -replace '\*\*', '') -replace "`r?`n", "`r`n"
} catch {
    $texto = U 'N\u00e3o consegui baixar os termos de uso. Verifique a internet e abra o instalador de novo.'
}
$termos = New-Object System.Windows.Forms.TextBox
$termos.Multiline = $true
$termos.ReadOnly = $true
$termos.ScrollBars = 'Vertical'
$termos.BackColor = [System.Drawing.Color]::FromArgb(242, 244, 245)
$termos.Font = New-Object System.Drawing.Font('Segoe UI', [single]9)
$termos.Text = $texto
$termos.Location = New-Object System.Drawing.Point(31, 100)
$termos.Size = New-Object System.Drawing.Size(458, 170)
$form.Controls.Add($termos)

$aceite = New-Object System.Windows.Forms.CheckBox
$aceite.Text = U 'Li e aceito os termos de uso'
$aceite.AutoSize = $true
$aceite.Location = New-Object System.Drawing.Point(31, 282)
$aceite.Enabled = [bool]$termosVersao
$form.Controls.Add($aceite)

$nomes = @(
    (U 'Baixar o programa'),
    (U 'Verificar o Python'),
    (U 'Instalar os componentes (pode levar alguns minutos)'),
    (U 'Criar o atalho na \u00c1rea de Trabalho')
)
$etapas = @()
for ($i = 0; $i -lt $nomes.Count; $i++) {
    $l = New-Object System.Windows.Forms.Label
    $l.Text = "$([char]0x25CB)  $($nomes[$i])"
    $l.ForeColor = $cinza
    $l.AutoSize = $true
    $l.Location = New-Object System.Drawing.Point(31, (342 + 34 * $i))
    $form.Controls.Add($l)
    $etapas += $l
}

$barra = New-Object System.Windows.Forms.ProgressBar
$barra.Location = New-Object System.Drawing.Point(31, 490)
$barra.Size = New-Object System.Drawing.Size(458, 10)
$barra.Style = 'Marquee'
$barra.Visible = $false
$form.Controls.Add($barra)

$status = New-Object System.Windows.Forms.Label
$status.Location = New-Object System.Drawing.Point(31, 510)
$status.Size = New-Object System.Drawing.Size(458, 44)
$status.ForeColor = $cinza
$status.Text = U 'O programa fica s\u00f3 no seu computador. Seus dados n\u00e3o saem dele.'
$form.Controls.Add($status)

$botao = New-Object System.Windows.Forms.Button
$botao.Text = 'Instalar'
$botao.Size = New-Object System.Drawing.Size(150, 38)
$botao.Location = New-Object System.Drawing.Point(339, 570)
$botao.BackColor = $azul
$botao.ForeColor = [System.Drawing.Color]::White
$botao.FlatStyle = 'Flat'
$botao.FlatAppearance.BorderSize = 0
$botao.Enabled = $false
$form.Controls.Add($botao)
$form.AcceptButton = $botao
$aceite.Add_CheckedChanged({ if (-not $script:pronto) { $botao.Enabled = $aceite.Checked } })

function Passo($i, $estado) {
    # estado: 'agora', 'ok' ou 'erro'
    $marca = @{ agora = [char]0x25CF; ok = [char]0x2714; erro = [char]0x2716 }[$estado]
    $etapas[$i].Text = "$marca  $($nomes[$i])"
    $etapas[$i].ForeColor = @{ agora = $azul; ok = [System.Drawing.Color]::FromArgb(30, 120, 70); erro = [System.Drawing.Color]::FromArgb(180, 40, 40) }[$estado]
    # estilo com tipo explicito: com texto, o PowerShell nao sabe qual construtor de Font usar
    $estilo = [System.Drawing.FontStyle]$(if ($estado -eq 'agora') { 'Bold' } else { 'Regular' })
    $etapas[$i].Font = New-Object System.Drawing.Font('Segoe UI', [single]10, $estilo)
    [System.Windows.Forms.Application]::DoEvents()
}

function Esperar($proc) {
    # mantem a janela respondendo enquanto o comando roda
    while (-not $proc.HasExited) { [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }
    if ($proc.ExitCode -ne 0) { throw (U "o comando terminou com erro (c\u00f3digo $($proc.ExitCode)).") }
}

function AcharPy {
    $cmd = Get-Command py -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($p in @((Join-Path $env:LOCALAPPDATA 'Programs\Python\Launcher\py.exe'), "$env:WINDIR\py.exe")) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

function Instalar {
    $botao.Enabled = $false
    $aceite.Enabled = $false
    $barra.Visible = $true
    $atual = 0
    try {
        Passo 0 'agora'
        $status.Text = U 'Baixando do GitHub...'
        $zip = Join-Path $env:TEMP 'leads-cnpj.zip'
        $tmp = Join-Path $env:TEMP 'leads-cnpj-extraido'
        Invoke-WebRequest "$repo/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive $zip $tmp
        # copia por cima em vez de apagar: com o programa aberto, apagar a pasta falharia no meio
        New-Item -ItemType Directory -Force $destino | Out-Null
        Copy-Item (Join-Path $tmp 'leads-cnpj-main\*') $destino -Recurse -Force
        Remove-Item $zip, $tmp -Recurse -Force
        Passo 0 'ok'

        $atual = 1; Passo 1 'agora'
        $py = AcharPy
        if (-not $py) {
            $status.Text = U 'Instalando o Python. Se o Windows pedir permiss\u00e3o, clique em Sim.'
            $w = Start-Process winget -ArgumentList 'install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements' -PassThru -WindowStyle Hidden
            Esperar $w
            $py = AcharPy
            if (-not $py) { throw 'PYTHON' }
        }
        Passo 1 'ok'

        $atual = 2; Passo 2 'agora'
        $status.Text = U 'Instalando os componentes. Na primeira vez leva alguns minutos.'
        if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
            Esperar (Start-Process $py -ArgumentList "-3 -m venv `"$venv`"" -PassThru -WindowStyle Hidden)
        }
        $pip = Start-Process (Join-Path $venv 'Scripts\python.exe') -PassThru -WindowStyle Hidden `
            -ArgumentList "-m pip install --quiet --disable-pip-version-check -r `"$(Join-Path $destino 'requirements.txt')`""
        Esperar $pip
        Passo 2 'ok'

        $atual = 3; Passo 3 'agora'
        $shell = New-Object -ComObject WScript.Shell
        $icone = Join-Path $destino 'docs\icone.ico'
        foreach ($pasta in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
            $a = $shell.CreateShortcut((Join-Path $pasta 'Leads CNPJ.lnk'))
            $a.TargetPath = Join-Path $destino 'iniciar.bat'
            $a.WorkingDirectory = $destino
            if (Test-Path $icone) { $a.IconLocation = $icone }
            $a.Save()
        }
        # registra o aceite: o programa nao pede de novo na primeira vez que abrir
        $cfgArq = Join-Path $env:USERPROFILE '.leads-cnpj.json'
        $cfg = @{}
        if (Test-Path $cfgArq) {
            (Get-Content $cfgArq -Raw -Encoding UTF8 | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $cfg[$_.Name] = $_.Value }
        }
        $cfg['termos'] = $termosVersao
        $cfg['termos_aceite'] = Get-Date -Format s
        [IO.File]::WriteAllText($cfgArq, ($cfg | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
        Passo 3 'ok'

        $barra.Visible = $false
        $status.ForeColor = $azul
        $status.Text = U 'Pronto! O atalho Leads CNPJ est\u00e1 na \u00c1rea de Trabalho e no menu Iniciar.'
        $botao.Text = 'Abrir agora'
        $botao.Enabled = $true
        $script:pronto = $true
    } catch {
        Passo $atual 'erro'
        $barra.Visible = $false
        $status.ForeColor = [System.Drawing.Color]::FromArgb(180, 40, 40)
        if ("$_" -eq 'PYTHON') {
            $status.Text = U 'N\u00e3o consegui instalar o Python sozinho. Vou abrir o site: instale com as op\u00e7\u00f5es padr\u00e3o e depois clique em Tentar de novo.'
            Start-Process 'https://www.python.org/downloads/'
        } else {
            $status.Text = (U 'Algo deu errado: ') + "$_" + (U ' Verifique a internet e clique em Tentar de novo.')
        }
        $botao.Text = 'Tentar de novo'
        $botao.Enabled = $true
    }
}

$script:pronto = $false
$botao.Add_Click({
    if ($script:pronto) {
        Start-Process (Join-Path $destino 'iniciar.bat') -WorkingDirectory $destino
        $form.Close()
    } else {
        Instalar
    }
})
[void]$form.ShowDialog()
