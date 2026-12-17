"""Leads a partir dos dados abertos de CNPJ da Receita Federal.

preparar(pasta): converte os .zip de pasta/zips em parquet (pasta/base).
consultar(pasta, ...): aplica os filtros e devolve um DataFrame.
"""
import base64
import datetime
import http.client
import io
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import duckdb

VERSAO = "1.10.0"
TERMOS_VERSAO = "2026-12-16"  # igual a linha "Versão:" do TERMOS.md; mudar pede novo aceite
REPO = "https://github.com/renanstreckdonato/leads-cnpj"
log = logging.getLogger("leads_cnpj")


def iniciar_log(arquivo=None):
    """Grava o registro de atividades em arquivo (no maximo ~2 MB, em duas partes). Devolve o caminho."""
    from logging.handlers import RotatingFileHandler
    import platform
    arquivo = Path(arquivo or Path.home() / ".leads-cnpj.log")
    if not log.handlers:
        h = RotatingFileHandler(arquivo, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%d/%m/%Y %H:%M:%S"))
        log.addHandler(h)
        log.setLevel(logging.INFO)
        log.info("Programa aberto: versão %s, Python %s, %s, DuckDB %s", VERSAO, platform.python_version(),
                 platform.platform(), duckdb.__version__)
    return arquivo

# Layout dos arquivos da Receita (sem cabecalho, separador ';', Windows-1252).
LAYOUT = {
    "estabele": ["cnpj_basico", "cnpj_ordem", "cnpj_dv", "matriz_filial", "nome_fantasia", "situacao",
                 "data_situacao", "motivo_situacao", "cidade_exterior", "pais", "data_inicio", "cnae",
                 "cnae_sec", "tipo_logradouro", "logradouro", "numero", "complemento", "bairro", "cep",
                 "uf", "municipio", "ddd1", "tel1", "ddd2", "tel2", "ddd_fax", "fax", "email",
                 "situacao_especial", "data_situacao_especial"],
    "empresa": ["cnpj_basico", "razao_social", "natureza", "qualificacao", "capital", "porte", "ente"],
    "simples": ["cnpj_basico", "simples", "dt_simples", "dt_exc_simples", "mei", "dt_mei", "dt_exc_mei"],
    "cnae": ["codigo", "descricao"],
    "municipio": ["codigo", "descricao"],
}

# Conjuntos de dados da Receita, na ordem do guia. (nome no inicio do arquivo, o que traz, se o programa usa)
CONJUNTOS = [
    ("Estabelecimentos", "Obrigatório. Um registro por endereço de empresa (matriz e filiais): CNPJ completo, "
     "nome fantasia, situação (ativa, baixada, inapta...), data de abertura, atividade principal e secundárias, "
     "endereço, telefones e e-mail. É daqui que saem os leads.", True),
    ("Empresas", "Razão social, porte (micro, pequena ou demais), natureza jurídica e capital social. "
     "Sem ele não dá para filtrar por porte nem mostrar a razão social.", True),
    ("Simples", "Quem é optante do Simples Nacional e quem é MEI, com as datas de entrada e saída. "
     "Sem ele não dá para filtrar MEI.", True),
    ("Municipios", "Nomes das cidades. Sem ele as cidades aparecem como código.", True),
    ("Cnaes", "Nomes das atividades econômicas (CNAE). Sem ele as atividades aparecem como código.", True),
    ("Socios", "Sócios e administradores, com nome e parte do CPF. O programa não usa: por privacidade, "
     "nunca mostra nem exporta sócios.", False),
    ("Naturezas", "Nomes das naturezas jurídicas (LTDA, empresário individual...).", False),
    ("Qualificacoes", "Nomes das qualificações de sócios e responsáveis.", False),
    ("Motivos", "Motivos da situação cadastral (por que foi baixada, por exemplo).", False),
    ("Paises", "Nomes dos países, para empresas com endereço no exterior.", False),
]


def conjunto(nome):
    """Nome do conjunto de um arquivo da Receita (Empresas3.zip -> Empresas), ou None."""
    return next((c for c, _, _ in CONJUNTOS if nome.lower().startswith(c.lower())), None)


# Celular no padrao da Prosa (55 + DDD + 9 digitos); fixo e numero invalido viram NULL.
CEL = """CASE
  WHEN regexp_full_match(ltrim({d}, '0'), '[1-9][0-9]') AND regexp_full_match({t}, '9[0-9]{{8}}')
    THEN '55' || ltrim({d}, '0') || {t}
  WHEN regexp_full_match(ltrim({d}, '0'), '[1-9][0-9]') AND regexp_full_match({t}, '[6-9][0-9]{{7}}')
    THEN '55' || ltrim({d}, '0') || '9' || {t}
END"""

SELECT = {
    # so estabelecimentos ativos (situacao 02) entram na base
    "estabele": f"""SELECT cnpj_basico || cnpj_ordem || cnpj_dv AS cnpj, cnpj_basico,
        matriz_filial = '1' AS matriz, trim(nome_fantasia) AS nome_fantasia,
        CAST(try_strptime(data_inicio, '%Y%m%d') AS DATE) AS abertura, cnae, cnae_sec, uf, municipio,
        coalesce({CEL.format(d="trim(ddd1)", t="trim(tel1)")}, {CEL.format(d="trim(ddd2)", t="trim(tel2)")}) AS celular,
        lower(trim(email)) AS email
        FROM src WHERE situacao = '02'""",
    # razao social de MEI antigo termina com o CPF do titular: removido aqui
    "empresa": r"""SELECT cnpj_basico, trim(regexp_replace(razao_social, '\s*\d{11}\s*$', '')) AS razao_social, porte
        FROM src""",
    "simples": "SELECT cnpj_basico FROM src WHERE mei = 'S'",
    "cnae": "SELECT codigo, descricao FROM src",
    "municipio": "SELECT codigo, descricao FROM src",
}

PORTES = {"01": "Microempresa", "03": "Pequeno porte", "05": "Demais", "00": "Não informado"}
SITUACOES = {"02": "Ativa", "03": "Suspensa", "04": "Inapta", "08": "Baixada", "01": "Nula"}

# Contagem de todos os estabelecimentos (nao so os ativos), para as estatisticas.
# Meses so dos ultimos 2 anos: mantem o resumo pequeno.
RESUMO = """SELECT situacao, uf, municipio,
    CASE WHEN ini >= date_trunc('month', current_date) - INTERVAL 24 MONTH THEN date_trunc('month', ini) END AS mes_abertura,
    CASE WHEN sit >= date_trunc('month', current_date) - INTERVAL 24 MONTH THEN date_trunc('month', sit) END AS mes_situacao,
    count(*) AS n
    FROM (SELECT situacao, uf, municipio, try_strptime(data_inicio, '%Y%m%d') AS ini,
                 try_strptime(data_situacao, '%Y%m%d') AS sit FROM src)
    GROUP BY ALL"""


def _q(p):
    return str(p).replace("'", "''")


def _tipo(nome):
    n = nome.lower()
    return next((k for k in LAYOUT if n.startswith(k)), None)


def pendentes(pasta):
    """Zips reconhecidos em pasta/zips que ainda nao foram convertidos."""
    pasta = Path(pasta)
    out = []
    for z in sorted((pasta / "zips").glob("*.zip")):
        t = _tipo(z.name)
        base = pasta / "base"
        # estabelecimentos tambem precisam do resumo (bases de versoes antigas nao tem)
        if t and not ((base / f"{t}_{z.stem}.parquet").exists() and
                      (t != "estabele" or (base / f"resumo_{z.stem}.parquet").exists())):
            out.append(z)
    return out


def preparar(pasta, aviso=print, progresso=lambda fracao: None):
    aviso_tela = aviso

    def aviso(m):
        log.info(m)
        aviso_tela(m)

    pasta = Path(pasta)
    base = pasta / "base"
    tmp = base / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    (pasta / "zips").mkdir(exist_ok=True)
    con = duckdb.connect()
    lista = pendentes(pasta)
    for k, z in enumerate(lista):
        t = _tipo(z.name)
        passo = f"Preparando {z.name} ({k + 1} de {len(lista)})"
        aviso(f"{passo}: convertendo o texto...")
        progresso(k / len(lista))
        csv = tmp / f"{z.stem}.csv"
        # A Receita grava em Windows-1252 (aspas curvas, travessao...). O latin-1 do DuckDB recusa esses
        # bytes, entao o arquivo e convertido para UTF-8 aqui, contando as linhas no caminho.
        linhas, ultimo = 0, "\n"
        try:
            with zipfile.ZipFile(z) as zf, \
                    io.TextIOWrapper(zf.open(zf.namelist()[0]), "cp1252", errors="replace", newline="") as f, \
                    open(csv, "w", encoding="utf-8", newline="") as saida:
                tamanho, feito = zf.infolist()[0].file_size or 1, 0
                for bloco in iter(lambda: f.read(1 << 24), ""):
                    saida.write(bloco)
                    linhas, ultimo = linhas + bloco.count("\n"), bloco[-1:]
                    feito += len(bloco)  # cp1252: um caractere por byte
                    progresso((k + 0.4 * min(feito / tamanho, 1)) / len(lista))
        except BaseException as e:
            csv.unlink(missing_ok=True)
            if not isinstance(e, (zipfile.BadZipFile, EOFError)):
                raise  # disco cheio, sem permissao: o zip esta bom, nao apaga
            z.unlink(missing_ok=True)  # sai da pasta para aparecer de novo na lista de download
            log.warning("%s corrompido (%s): apagado", z.name, e)
            raise ValueError(f"{z.name} veio corrompido e foi apagado. Baixe esse arquivo de novo.")
        linhas += ultimo not in ("\n", "")  # ultima linha sem quebra no fim
        cols = ", ".join(f"'{c}': 'VARCHAR'" for c in LAYOUT[t])
        destino = base / f"{t}_{z.stem}.parquet"
        parcial = destino.with_suffix(".parcial")
        resumo = base / f"resumo_{z.stem}.parquet"
        resumo_parcial = resumo.with_suffix(".parcial")
        try:
            con.execute(f"""CREATE OR REPLACE TEMP VIEW src AS SELECT * FROM read_csv('{_q(csv)}',
                sep=';', quote='"', escape='"', header=false, encoding='utf-8', auto_detect=false,
                ignore_errors=true, strict_mode=false, columns={{{cols}}})""")
            lidas = con.execute("SELECT count(*) FROM src").fetchone()[0]
            if t == "estabele":
                ok = con.execute("SELECT count(*) FROM src WHERE regexp_full_match(uf, '[A-Z]{2}')").fetchone()[0]
            else:
                ok = lidas
            # layout diferente do esperado derruba todas as linhas: melhor parar do que gerar base errada
            if lidas == 0 or ok < 0.9 * lidas:
                raise ValueError(f"{z.name}: o layout não bate com o esperado ({len(LAYOUT[t])} colunas). "
                                 "A Receita pode ter mudado o arquivo.")
            aviso(f"{passo}: gravando a base. Este passo não mostra avanço e pode levar alguns minutos.")
            progresso((k + 0.5) / len(lista))
            if linhas > lidas:
                aviso(f"{z.name}: {linhas - lidas:,} linha(s) com defeito foram ignoradas.".replace(",", "."))
            con.execute(f"COPY ({SELECT[t]}) TO '{_q(parcial)}' (FORMAT parquet)")
            if t == "estabele":
                con.execute(f"COPY ({RESUMO}) TO '{_q(resumo_parcial)}' (FORMAT parquet)")
                resumo_parcial.replace(resumo)
            parcial.replace(destino)
            progresso((k + 1) / len(lista))
        finally:
            csv.unlink(missing_ok=True)
            parcial.unlink(missing_ok=True)
            resumo_parcial.unlink(missing_ok=True)
    con.close()
    _repetidos(pasta, aviso)
    return len(list(base.glob("estabele_*.parquet")))


def _repetidos(pasta, aviso=lambda m: None):
    """(Re)gera a contagem de celulares repetidos quando falta ou esta mais velha que a base."""
    base = Path(pasta) / "base"
    est = list(base.glob("estabele_*.parquet"))
    rep = base / "_repetidos.parquet"
    if est and (not rep.exists() or rep.stat().st_mtime < max(f.stat().st_mtime for f in est)):
        aviso("Contando telefones repetidos...")
        parcial = rep.with_suffix(".parcial")
        with duckdb.connect() as con:
            con.execute(f"""COPY (SELECT celular, count(*) AS n FROM read_parquet('{_q(base)}/estabele_*.parquet')
                WHERE celular IS NOT NULL GROUP BY 1 HAVING count(*) > 1) TO '{_q(parcial)}' (FORMAT parquet)""")
        parcial.replace(rep)


# codigo do municipio com ou sem zeros a esquerda ("0001" e "1") e o mesmo municipio
_MUN = "ltrim(m.codigo, '0') = ltrim(e.municipio, '0')"


def _tem(pasta, t):
    return any((Path(pasta) / "base").glob(f"{t}_*.parquet"))


def achar_atividades(cnaes, texto):
    """Codigos das atividades cuja descricao tem todas as palavras do texto, sem ligar para acento e maiuscula.
    Aceita varios termos separados por virgula (um OU outro) e tambem o codigo CNAE."""
    import unicodedata
    limpa = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    termos = [t.split() for t in limpa(texto).split(",") if t.strip()]
    return [c for c, d in cnaes
            if any(all(p in limpa(d) or c.startswith(p.replace("-", "").replace("/", "")) for p in t) for t in termos)]


def opcoes(pasta):
    """Listas para os filtros: UFs, municipios (uf, codigo, nome) e CNAEs (codigo, descricao)."""
    b = _q(Path(pasta) / "base")
    con = duckdb.connect()
    nome = "coalesce(m.descricao, e.municipio)" if _tem(pasta, "municipio") else "e.municipio"
    join = f"LEFT JOIN read_parquet('{b}/municipio_*.parquet') m ON {_MUN}" if _tem(pasta, "municipio") else ""
    locais = con.execute(f"""SELECT DISTINCT e.uf, e.municipio, {nome} FROM read_parquet('{b}/estabele_*.parquet') e
        {join} ORDER BY 1, 3""").fetchall()
    cnaes = con.execute(f"SELECT codigo, descricao FROM read_parquet('{b}/cnae_*.parquet') ORDER BY 2").fetchall() \
        if _tem(pasta, "cnae") else []
    con.close()  # no Windows, arquivo aberto nao pode ser apagado nem substituido
    return [(uf, cod, nome.title()) for uf, cod, nome in locais], cnaes


def consultar(pasta, ufs=(), municipios=(), cnaes=(), cnae_secundario=False, portes=(), mei=None,
              abertura_desde=None, so_matriz=False, so_email=False, max_repeticoes=3, limite=None, ocultar_exportados=False):
    """Uma linha por celular. mei: None (todos), True (so MEI) ou False (sem MEI).
    ocultar_exportados: deixa de fora os celulares que ja estao no historico de exportacoes."""
    b = _q(Path(pasta) / "base")
    tem_emp, tem_mei = _tem(pasta, "empresa"), _tem(pasta, "simples")
    if (portes and not tem_emp) or (mei is not None and not tem_mei):
        raise ValueError("Filtro de porte precisa dos arquivos Empresas; filtro de MEI precisa do Simples.")
    _repetidos(pasta)
    onde, p = ["e.celular IS NOT NULL", "coalesce(r.n, 1) <= ?"], [max_repeticoes]
    if ufs:
        onde.append("e.uf IN (SELECT unnest(?))"); p.append(list(ufs))
    if municipios:
        onde.append("e.municipio IN (SELECT unnest(?))"); p.append(list(municipios))
    if cnaes:
        sec = " OR list_has_any(string_split(e.cnae_sec, ','), ?)" if cnae_secundario else ""
        onde.append(f"(e.cnae IN (SELECT unnest(?)){sec})"); p += [list(cnaes)] * (2 if cnae_secundario else 1)
    if portes:
        onde.append("emp.porte IN (SELECT unnest(?))"); p.append(list(portes))
    if mei is not None:
        onde.append(f"{'' if mei else 'NOT '}EXISTS (SELECT 1 FROM read_parquet('{b}/simples_*.parquet') s "
                    "WHERE s.cnpj_basico = e.cnpj_basico)")
    if abertura_desde:
        onde.append("e.abertura >= ?"); p.append(abertura_desde)
    if so_matriz:
        onde.append("e.matriz")
    if so_email:
        onde.append("e.email LIKE '%@%'")
    if ocultar_exportados and any((Path(pasta) / "historico").glob("*.csv")):
        onde.append(f"""NOT EXISTS (SELECT 1 FROM read_csv('{_q(Path(pasta) / "historico")}/*.csv', delim=';',
            header=true, columns={{'cnpj': 'VARCHAR', 'numero': 'VARCHAR'}}) h WHERE h.numero = e.celular)""")
    razao = "emp.razao_social" if tem_emp else "NULL"
    sql = f"""SELECT coalesce(nullif(e.nome_fantasia, ''), {razao}, e.cnpj) AS nome, e.celular AS numero,
            CASE WHEN e.email LIKE '%@%' THEN e.email ELSE '' END AS email, coalesce({razao}, '') AS empresa,
            e.cnpj, e.uf, {'coalesce(m.descricao, e.municipio)' if _tem(pasta, 'municipio') else 'e.municipio'} AS municipio,
            e.cnae, e.abertura
        FROM read_parquet('{b}/estabele_*.parquet') e
        LEFT JOIN read_parquet('{b}/_repetidos.parquet') r ON r.celular = e.celular
        {f"LEFT JOIN read_parquet('{b}/empresa_*.parquet') emp ON emp.cnpj_basico = e.cnpj_basico" if tem_emp else ""}
        {f"LEFT JOIN read_parquet('{b}/municipio_*.parquet') m ON {_MUN}" if _tem(pasta, "municipio") else ""}
        WHERE {' AND '.join(onde)}
        QUALIFY row_number() OVER (PARTITION BY e.celular ORDER BY e.matriz DESC, e.abertura DESC) = 1
        ORDER BY municipio, nome {f'LIMIT {int(limite)}' if limite else ''}"""
    with duckdb.connect() as con:
        df = con.execute(sql, p).df()
    df["municipio"] = df["municipio"].str.title()
    return df


def _csv(df):
    # nome vem do cadastro publico: texto que comeca com = + - @ viraria formula no Excel
    df = df.apply(lambda col: col.map(lambda v: "'" + v if isinstance(v, str) and v[:1] in tuple("=+-@\t\r") else v))
    return df.to_csv(sep=";", index=False).encode("utf-8-sig")


def csv_prosa(df):
    """CSV de contatos (nome;numero;email;...;Empresa), o mesmo layout da Importação Inteligente da Prosa."""
    out = df[["nome", "numero", "email"]].copy()
    for c in ("cpf", "dataNascimento", "primeiroNome", "ultimoNome"):
        out[c] = ""
    out["Empresa"] = df["empresa"]
    return _csv(out)


def csv_conferencia(df):
    """CSV com todas as colunas da busca (CNPJ, cidade, CNAE), so para conferir."""
    return _csv(df)



def estatisticas(pasta, ufs=(), municipios=()):
    """Numeros da base para o painel. Cada item e um DataFrame; item ausente quando falta o arquivo."""
    b = _q(Path(pasta) / "base")
    onde, p = ["true"], []
    if ufs:
        onde.append("e.uf IN (SELECT unnest(?))"); p.append(list(ufs))
    if municipios:
        onde.append("ltrim(e.municipio, '0') IN (SELECT ltrim(unnest(?), '0'))"); p.append(list(municipios))
    w = " AND ".join(onde)
    hoje = datetime.date.today()
    out = {}
    with duckdb.connect() as con:
        q = lambda sql, vezes=1: con.execute(sql, p * vezes).df()  # filtro repetido = parametros repetidos
        out["janelas"] = q(f"""SELECT count(*) AS ativas,
            count(*) FILTER (WHERE abertura > DATE '{hoje}' - 30) AS d30,
            count(*) FILTER (WHERE abertura > DATE '{hoje}' - 90) AS d90,
            count(*) FILTER (WHERE abertura > DATE '{hoje}' - 365) AS d365
            FROM read_parquet('{b}/estabele_*.parquet') e WHERE {w}""")
        if _tem(pasta, "resumo"):
            out["situacao"] = q(f"""SELECT situacao, sum(n)::BIGINT AS n FROM read_parquet('{b}/resumo_*.parquet') e
                WHERE {w} GROUP BY 1 ORDER BY 2 DESC""")
            out["mensal"] = q(f"""SELECT mes, sum(abertas)::BIGINT AS abertas, sum(baixadas)::BIGINT AS baixadas FROM (
                  SELECT mes_abertura AS mes, n AS abertas, 0 AS baixadas FROM read_parquet('{b}/resumo_*.parquet') e
                    WHERE {w} AND mes_abertura IS NOT NULL
                  UNION ALL
                  SELECT mes_situacao, 0, n FROM read_parquet('{b}/resumo_*.parquet') e
                    WHERE {w} AND situacao = '08' AND mes_situacao IS NOT NULL)
                WHERE mes < date_trunc('month', current_date) GROUP BY 1 ORDER BY 1""", 2)
        if _tem(pasta, "empresa"):
            out["porte"] = q(f"""SELECT coalesce(emp.porte, '00') AS porte, count(*) AS n
                FROM read_parquet('{b}/estabele_*.parquet') e
                LEFT JOIN read_parquet('{b}/empresa_*.parquet') emp USING (cnpj_basico) WHERE {w} GROUP BY 1""")
        if _tem(pasta, "simples"):
            out["mei"] = q(f"""SELECT EXISTS (SELECT 1 FROM read_parquet('{b}/simples_*.parquet') s
                WHERE s.cnpj_basico = e.cnpj_basico) AS mei, count(*) AS n
                FROM read_parquet('{b}/estabele_*.parquet') e WHERE {w} GROUP BY 1""")
        cnae = (f"LEFT JOIN read_parquet('{b}/cnae_*.parquet') c ON c.codigo = e.cnae" if _tem(pasta, "cnae") else "")
        out["cnae"] = q(f"""SELECT {'coalesce(c.descricao, e.cnae)' if cnae else 'e.cnae'} AS atividade, count(*) AS n
            FROM read_parquet('{b}/estabele_*.parquet') e {cnae} WHERE {w} GROUP BY 1 ORDER BY 2 DESC LIMIT 10""")
    return out


def apagar_base(pasta):
    """Apaga os arquivos baixados e a base preparada, para baixar tudo de novo.
    Historico e segmentos ficam: eles nao vem da Receita."""
    log.info("Apagando a base em %s", pasta)
    import shutil
    for sub in ("zips", "base"):
        shutil.rmtree(Path(pasta) / sub, ignore_errors=False) if (Path(pasta) / sub).exists() else None
    (Path(pasta) / "zips").mkdir(parents=True)

def zerar(pasta):
    """Deixa o programa como novo: apaga base, downloads, historico e segmentos.
    So as subpastas do programa: a pasta de dados pode ter sido escolhida pelo usuario e ter outras coisas."""
    log.info("Zerando o programa em %s", pasta)
    import shutil
    for sub in ("zips", "base", "historico", "segmentos"):
        if (Path(pasta) / sub).exists():
            shutil.rmtree(Path(pasta) / sub)


# ---- Atualizacao do programa a partir do GitHub ----
RAW = "https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/leads.py"
ZIP = REPO + "/archive/refs/heads/main.zip"


def _ver(v):
    return tuple(int(x) for x in v.split("."))


def versao_remota(url=RAW):
    """Versao publicada no GitHub se for mais nova que esta; None se igual, mais velha ou sem internet."""
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            v = re.search(r'^VERSAO = "([\d.]+)"', r.read().decode("utf-8"), re.M).group(1)
        return v if _ver(v) > _ver(VERSAO) else None
    except Exception as e:
        log.info("Não consegui procurar versão nova: %s", e)
        return None


def atualizar(destino, url=ZIP):
    """Baixa o programa do GitHub, copia por cima de destino e instala as dependencias.
    Dados e configuracao ficam fora da pasta do programa, entao nao sao tocados."""
    import io
    import shutil
    import subprocess
    import sys
    import tempfile
    log.info("Atualizando: baixando %s", url)
    with urllib.request.urlopen(url, timeout=60) as r:
        dados = r.read()
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(dados)).extractall(tmp)
        raiz = next(Path(tmp).iterdir())  # o GitHub poe tudo dentro de leads-cnpj-main/
        shutil.copytree(raiz, destino, dirs_exist_ok=True)
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-r", str(Path(destino) / "requirements.txt")],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Não consegui instalar as dependências: " + (r.stderr or r.stdout)[-500:])
    log.info("Atualização instalada em %s", destino)


def reiniciar(app, porta):
    """Sobe o servidor de novo com o codigo atualizado (no Windows, em outra janela).
    O navegador reconecta sozinho quando o novo sobe."""
    import os
    import subprocess
    import sys
    # espera este processo sair e liberar a porta antes de subir o novo
    log.info("Reiniciando o programa na porta %s", porta)
    servidor = [sys.executable, "-m", "streamlit", "run", str(Path(app).resolve()),
                "--server.port", str(porta), "--server.headless", "true"]
    if os.name == "nt":
        # no Windows nao existe exec: abre outra janela que espera esta sair e liberar a porta
        espera = "import sys, time, subprocess; time.sleep(3); sys.exit(subprocess.call(sys.argv[1:]))"
        subprocess.Popen([sys.executable, "-c", espera, *servidor], cwd=Path(app).parent,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        threading.Timer(1.5, os._exit, [0]).start()  # da tempo da tela mostrar o aviso
    else:
        # Linux e Mac: troca o processo no lugar, no mesmo terminal; a porta fecha no exec e reabre em seguida
        def trocar():
            os.chdir(Path(app).resolve().parent)
            os.closerange(3, 65536)  # o servidor marca a porta como herdavel; sem fechar, o novo acha a porta ocupada
            os.execv(sys.executable, servidor)
        threading.Timer(1.5, trocar).start()


# ---- Historico de exportacoes e segmentos salvos (uso individual, dentro da pasta de dados) ----
def _slug(texto):
    return re.sub(r"[^\w-]+", "_", texto.strip()) or "sem_nome"


def registrar(pasta, segmento, filtros, df):
    """Guarda o que foi exportado: CNPJ/celular (para nao repetir) e um resumo (para o historico)."""
    h = Path(pasta) / "historico"
    h.mkdir(parents=True, exist_ok=True)
    agora = datetime.datetime.now()
    nome = f"{agora:%Y%m%d-%H%M%S}"
    df[["cnpj", "numero"]].to_csv(h / f"{nome}.csv", sep=";", index=False)
    (h / f"{nome}.json").write_text(json.dumps(
        {"quando": agora.isoformat(timespec="seconds"), "segmento": segmento, "quantidade": len(df),
         "filtros": filtros}, ensure_ascii=False, indent=1), "utf-8")


def historico(pasta):
    """Resumos das exportacoes, da mais recente para a mais antiga."""
    arqs = sorted((Path(pasta) / "historico").glob("*.json"), reverse=True)
    return [json.loads(a.read_text("utf-8")) for a in arqs]


def salvar_segmento(pasta, nome, filtros):
    s = Path(pasta) / "segmentos"
    s.mkdir(parents=True, exist_ok=True)
    (s / f"{_slug(nome)}.json").write_text(json.dumps({"nome": nome.strip(), "filtros": filtros},
                                                      ensure_ascii=False, indent=1), "utf-8")


def segmentos(pasta):
    """{nome: filtros} dos segmentos salvos."""
    itens = [json.loads(a.read_text("utf-8")) for a in sorted((Path(pasta) / "segmentos").glob("*.json"))]
    return {i["nome"]: i["filtros"] for i in itens}


# ---- Download direto do repositorio da Receita (WebDAV publico) ----
WEBDAV = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
TOKEN = "YggdBLfdninEJX9"  # identificador publico do compartilhamento (usuario; senha vazia)
CONEXOES = 16              # o servidor e lento por conexao e bloqueia o IP se abrir conexoes demais
PEDACO = 1 << 20


def _req(caminho, metodo="GET", espera=120, **cabecalhos):
    auth = base64.b64encode(f"{TOKEN}:".encode()).decode()
    r = urllib.request.Request(WEBDAV + urllib.parse.quote(caminho), method=metodo,
                               headers={"Authorization": f"Basic {auth}", **cabecalhos})
    return urllib.request.urlopen(r, timeout=espera)


def listar(caminho=""):
    """[(nome, tamanho)] de uma pasta do repositorio; tamanho None quando e pasta."""
    with _req(caminho, "PROPFIND", espera=20, Depth="1") as r:  # listagem nao pode travar a tela
        raiz = ET.fromstring(r.read())
    itens = []
    for resp in list(raiz)[1:]:  # a primeira resposta e a propria pasta
        tam = resp.findtext(".//{DAV:}getcontentlength")
        nome = urllib.parse.unquote(resp.findtext("{DAV:}href").rstrip("/").rsplit("/", 1)[-1])
        itens.append((nome, int(tam) if tam else None))
    return itens


def meses():
    return sorted((n for n, t in listar() if t is None), reverse=True)


def baixar(pasta, mes, nome, tamanho, progresso=lambda feito: None):
    """Baixa mes/nome para pasta/zips em pedacos paralelos; se cair, continua de onde parou."""
    zips = Path(pasta) / "zips"
    zips.mkdir(parents=True, exist_ok=True)
    parcial, marcas = zips / f"{nome}.parcial", zips / f"{nome}.feitos"
    if parcial.exists() and marcas.exists() and parcial.stat().st_size == tamanho:
        feitos = {int(x) for x in marcas.read_text().split()}
    else:
        feitos = set()
        with open(parcial, "wb") as f:
            f.truncate(tamanho)
        marcas.write_text("")
    log.info("Baixando %s/%s (%s bytes, %d pedaço(s) já baixados)", mes, nome, tamanho, len(feitos))
    limites = lambda i: (i * PEDACO, min(tamanho, (i + 1) * PEDACO) - 1)
    trava = threading.Lock()

    def pedaco(i):
        ini, fim = limites(i)
        for tentativa in range(5):
            try:
                with _req(f"{mes}/{nome}", Range=f"bytes={ini}-{fim}") as r:
                    dados = r.read()
                    if r.status != 206 or len(dados) != fim - ini + 1:
                        raise OSError(f"resposta inesperada do servidor (HTTP {r.status})")
                break
            except (OSError, http.client.HTTPException) as e:
                log.warning("%s: pedaço %d falhou na tentativa %d: %s", nome, i, tentativa + 1, e)
                if tentativa == 4:
                    raise
                time.sleep(2 ** tentativa)
        with trava:
            with open(parcial, "r+b") as f:
                f.seek(ini)
                f.write(dados)
            with open(marcas, "a") as f:
                f.write(f"{i}\n")
        return len(dados)

    feito = sum(fim - ini + 1 for ini, fim in map(limites, feitos))
    progresso(feito)
    ex = ThreadPoolExecutor(CONEXOES)
    try:
        for fut in as_completed([ex.submit(pedaco, i) for i in range(-(-tamanho // PEDACO)) if i not in feitos]):
            feito += fut.result()
            progresso(feito)
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
    if not zipfile.is_zipfile(parcial):
        raise OSError(f"{nome}: o arquivo baixado não é um zip válido.")
    parcial.replace(zips / nome)
    marcas.unlink()
    log.info("%s baixado", nome)
    # zip novo invalida a conversao antiga do mesmo arquivo
    t = _tipo(nome)
    if t:
        (Path(pasta) / "base" / f"{t}_{Path(nome).stem}.parquet").unlink(missing_ok=True)
        (Path(pasta) / "base" / f"resumo_{Path(nome).stem}.parquet").unlink(missing_ok=True)


def escolher_pasta(inicial):
    """Abre a janela do Windows para escolher uma pasta; devolve o caminho ou None se cancelar."""
    import subprocess
    import sys
    # em processo separado: o tkinter precisa da thread principal, e o Streamlit roda a tela em outra
    codigo = ("import sys, tkinter as tk; from tkinter import filedialog; r = tk.Tk(); r.withdraw(); "
              "r.attributes('-topmost', True); "
              "print(filedialog.askdirectory(initialdir=sys.argv[1], title='Escolha a pasta de dados') or '')")
    r = subprocess.run([sys.executable, "-c", codigo, str(inicial)], capture_output=True, text=True, timeout=600)
    return r.stdout.strip() or None
