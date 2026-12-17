![Leads CNPJ: empresas ativas com celular, direto dos dados abertos da Receita Federal](docs/capa.png)

# Leads CNPJ

**Monte listas de empresas para prospecção a partir dos dados abertos da Receita Federal.** Você escolhe o estado, a cidade e a atividade, e o programa entrega um CSV com nome, celular e e-mail das empresas ativas, pronto para abrir no Excel ou importar no seu CRM.

Gratuito, de código aberto e roda no seu próprio computador (Windows). Nenhum dado sai da sua máquina.

[![teste](https://github.com/renanstreckdonato/leads-cnpj/actions/workflows/teste.yml/badge.svg)](https://github.com/renanstreckdonato/leads-cnpj/actions/workflows/teste.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green.svg)](LICENSE)

![Tela do Leads CNPJ com filtros e resultado](docs/tela.png)

*As empresas da imagem são fictícias.*

## O que ele faz

- **Baixa a base oficial** de CNPJ direto do repositório público da Receita, com retomada se a conexão cair.
- **Filtra** por estado, cidade, atividade (CNAE), porte, MEI e data de abertura. Dá para buscar só empresas abertas nos últimos dias.
- **Entrega só o que serve para contato**: empresas ativas, com celular no padrão `55 + DDD + 9 dígitos`, uma linha por número. CNPJs inativos (baixados, inaptos, suspensos ou nulos) não entram nas listas; aparecem só nas estatísticas.
- **Descarta telefone de contador**: celular que aparece em várias empresas fica de fora.
- **Não repete lead**: guarda o que você já exportou e esconde nas próximas buscas.
- **Trabalha em lotes**: peça 200 por vez e busque de novo para receber os próximos.
- **Segmentos salvos**: monte o filtro uma vez e reutilize com um clique.
- **Atualiza sozinho**: em Configurações, um botão baixa a versão nova e reinicia o programa.
- **Mostra o retrato do mercado**: a aba Estatísticas traz empresas ativas, abertas e baixadas por mês, inativas, porte, MEI e as atividades mais comuns, por estado ou cidade.
- **Cuida da privacidade**: o CSV não leva CPF nem dados de sócios.

## Instalar

Funciona no Windows 10 ou 11 e no Linux. Precisa de internet.

### Windows — instalador (recomendado)

O Python é instalado automaticamente se faltar.

Abra o **PowerShell** (menu Iniciar › digite `powershell`), cole a linha abaixo e aperte Enter:

```powershell
irm https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/instalar.ps1 | iex
```

Abre uma janela que baixa o programa, instala o Python e os componentes se faltarem, e cria o atalho **Leads CNPJ** na Área de Trabalho e no menu Iniciar. Rodar de novo atualiza para a versão mais recente.

### Windows — manual

1. Clique em [**Baixar ZIP**](https://github.com/renanstreckdonato/leads-cnpj/archive/refs/heads/main.zip) e descompacte onde quiser.
2. Dê dois cliques em `iniciar.bat`.

Na primeira vez o programa leva alguns minutos para se preparar. Depois abre sozinho no navegador.

### Linux

Precisa do Python 3 com venv. No Ubuntu/Debian: `sudo apt install python3 python3-venv python3-tk`. Depois, no terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/instalar.sh | bash
```

O instalador baixa o programa em `~/.local/share/leads-cnpj`, prepara os componentes e cria o atalho **Leads CNPJ** no menu de aplicativos. Também dá para abrir pelo terminal com `~/.local/share/leads-cnpj/iniciar.sh`. Rodar o instalador de novo atualiza o programa, e o botão **Atualizar e reiniciar** também funciona.

Quem preferir o `git clone` roda `./iniciar.sh` dentro da pasta e atualiza com `git pull`.

## Usar

1. Na primeira vez, o guia inicial explica o que tem em cada arquivo da Receita (Estabelecimentos, Empresas, Simples, Municípios, Cnaes) e já deixa marcados os que o programa usa. Clique em **Baixar e começar**. Depois, na aba **Base da Receita**, clique em **Preparar**. Só precisa fazer uma vez por mês, e você pode continuar usando a tela enquanto baixa.
2. Na aba **Buscar empresas**, escolha estado, cidade e atividade e clique em **Buscar**.
3. Confira a lista e clique em **Baixar lista de contatos**.
4. O arquivo entra em qualquer CRM. Na [Prosa](https://prosa.cloud), o layout já é o da Importação Inteligente; o passo a passo está na aba **Ajuda**.

O passo a passo completo, com solução para os problemas mais comuns, está no [MANUAL.md](MANUAL.md).

## Antes de começar, saiba

- **O download é demorado.** O servidor da Receita é lento e a base completa tem alguns GB; pode levar horas. Deixe rodando: se cair, é só clicar de novo que continua de onde parou.
- **Precisa de espaço em disco.** Reserve em torno de 15 GB livres para os arquivos e a base preparada.
- **Nem todo telefone é do dono.** Muitos cadastros têm o contato do contador. O filtro de repetidos ajuda, mas não resolve tudo.

## Uso responsável e LGPD

Os dados de CNPJ são públicos, mas isso não libera qualquer uso. Quem usa a lista é responsável por ela. Para usar o programa é preciso aceitar os [termos de uso](TERMOS.md).

- Use somente para **contato profissional** com a empresa, identifique-se e pare quando pedirem (opt-out).
- **MEI é pessoa física.** Nesses casos os dados são pessoais e a LGPD se aplica por inteiro.
- **Não faça disparo em massa no WhatsApp** para quem nunca falou com você. Além de incomodar, costuma bloquear o número.
- O programa não exporta CPF nem sócios, e o histórico de exportações ajuda a prestar contas do que foi feito.

Este projeto não é aconselhamento jurídico. Em dúvida, consulte quem cuida de privacidade na sua empresa.

## Como funciona por dentro

| Arquivo | Papel |
|---|---|
| `app.py` | Tela ([Streamlit](https://streamlit.io)) |
| `leads.py` | Lógica: download, preparo, consulta ([DuckDB](https://duckdb.org)) e histórico |
| `teste.py` | Auto-teste com dados fictícios e um servidor falso |
| `iniciar.bat` | Prepara o ambiente e abre o programa |
| `instalar.ps1` | Instalador de uma linha |

Os zips da Receita são convertidos uma vez para Parquet, mantendo só empresas ativas e as colunas usadas. As buscas rodam com DuckDB direto nesses arquivos, sem servidor de banco de dados.

Para desenvolver:

```
pip install -r requirements.txt
python teste.py
streamlit run app.py
```

## Contribuir

Achou um erro ou tem uma ideia? Abra uma [issue](https://github.com/renanstreckdonato/leads-cnpj/issues) ou envie um pull request. As orientações estão em [CONTRIBUTING.md](CONTRIBUTING.md).

Se o projeto foi útil, deixe uma estrela no repositório. Ajuda outras pessoas a encontrá-lo.

## Autor

Desenvolvido por **Renan Streck Donato**.

- Instagram: [@renanstreckdonato](https://instagram.com/renanstreckdonato), com conteúdo sobre tecnologia e IA para pequenos negócios
- Site: [site.renandonato.online](https://site.renandonato.online)
- [Prosa](https://prosa.cloud): atendimento multicanal com inteligência artificial

## Licença

[MIT](LICENSE). Pode usar, modificar e distribuir, inclusive comercialmente, mantendo o aviso de autoria.
