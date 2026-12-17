"""Auto-teste com arquivos sinteticos no layout da Receita:  python teste.py"""
import datetime
import json
import time
import tempfile
import zipfile
from pathlib import Path

import leads


def est(basico, ordem, fantasia, sit, inicio, cnae, uf, mun, ddd1, tel1, email, sec="", ddd2="", tel2=""):
    c = [basico, ordem, "00", "1" if ordem == "0001" else "2", fantasia, sit, "20200101", "00", "", "", inicio, cnae,
         sec, "RUA", "X", "1", "", "CENTRO", "97670000", uf, mun, ddd1, tel1, ddd2, tel2, "", "", email, "", ""]
    return ";".join(f'"{x}"' for x in c)


ESTAB = [
    est("11111111", "0001", "CLÍNICA SÃO JOÃO", "02", (datetime.date.today() - datetime.timedelta(10)).strftime("%Y%m%d"), "8630503", "RS", "8869", "55", "99991111", "A@X.COM"),
    est("22222222", "0001", "", "02", "20150101", "6821801", "RS", "8869", "55", "34301111", "b@x.com", ddd2="0055", tel2="988882222"),
    est("33333333", "0001", "BAIXADA", "08", "20100101", "8630503", "RS", "8869", "55", "999993333", ""),   # baixada: fora
    est("44444444", "0001", "SO FIXO", "02", "20200101", "8630503", "RS", "8869", "55", "34304444", ""),    # sem celular: fora
    est("55555555", "0001", "LOJA SC", "02", "20200101", "4751201", "SC", "8105", "48", "999995555", "", sec="8630503,6201501"),
] + [est(f"6000000{i}", "0001", f"CLIENTE CONTADOR {i}", "02", "20200101", "8630503", "RS", "8869", "55", "999990000", "")
     for i in range(5)] + ['"99999999";"0001";"LINHA QUEBRADA']  # mesmo celular em 5 CNPJs: contador; linha com defeito
EMP = ['"11111111";"CLINICA SAO JOAO LTDA";"2062";"49";"1000,00";"01";""',
       '"22222222";"FULANO DE TAL 12345678901";"2135";"50";"0,00";"01";""',
       '"33333333";"BAR \u201cDO ZE\u201d \u2013 ME";"2135";"50";"0,00";"01";""']  # bytes 0x93/0x94/0x96: Windows-1252
SIMPLES = ['"22222222";"S";"20150101";"00000000";"S";"20150101";"00000000"',
           '"11111111";"S";"20200101";"00000000";"N";"00000000";"00000000"']

with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    (p / "zips").mkdir()
    for nome, linhas in [("Estabelecimentos0", ESTAB), ("Empresas0", EMP), ("Simples", SIMPLES),
                         ("Cnaes", ['"8630503";"Atividade médica ambulatorial"', '"6821801";"Corretagem de imóveis"']),
                         ("Municipios", ['"08869";"SAO BORJA"', '"8105";"FLORIANOPOLIS"']), ("Socios0", ["x"])]:
        with zipfile.ZipFile(p / "zips" / f"{nome}.zip", "w") as z:
            z.writestr(f"K3241.{nome.upper()}", "\n".join(linhas).encode("cp1252"))

    assert len(leads.pendentes(p)) == 5          # Socios e ignorado
    avisos, fracoes = [], []
    leads.preparar(p, aviso=avisos.append, progresso=fracoes.append)
    assert fracoes == sorted(fracoes) and fracoes[-1] == 1 and 0 <= fracoes[0], fracoes   # so avanca, termina em 100%
    assert leads.pendentes(p) == []
    import duckdb                                                  # arquivo da Receita em Windows-1252
    with duckdb.connect() as c:
        razoes = [r[0] for r in c.execute(f"SELECT razao_social FROM read_parquet('{p}/base/empresa_*.parquet')").fetchall()]
    assert "BAR \u201cDO ZE\u201d \u2013 ME" in razoes, razoes
    assert any("1 linha(s) com defeito" in m for m in avisos), avisos             # linha quebrada e contada
    locais, cnaes = leads.opcoes(p)
    lista = [("8630504", "Atividade odontológica"), ("3250706", "Serviços de prótese dentária"),
             ("5611201", "Restaurantes e similares"), ("4771701", "Comércio varejista de produtos farmacêuticos")]
    assert leads.achar_atividades(lista, "ODONTOLOGICA") == ["8630504"]                 # sem acento e maiusculas
    assert leads.achar_atividades(lista, "odonto, protese") == ["8630504", "3250706"]   # virgula = um ou outro
    assert leads.achar_atividades(lista, "comercio farmac") == ["4771701"]              # palavras = todas
    assert leads.achar_atividades(lista, "5611") == ["5611201"] and leads.achar_atividades(lista, " , ") == []
    assert ("RS", "8869", "Sao Borja") in locais and ("8630503", "Atividade médica ambulatorial") in cnaes

    st = leads.estatisticas(p, ufs=["RS"])
    sit = dict(zip(st["situacao"].situacao, st["situacao"].n))
    assert sit["08"] == 1 and sit["02"] == 8, sit                                       # baixada so aparece no resumo
    j = st["janelas"].iloc[0]
    assert j.ativas == 8 and j.d30 == 1 and j.d365 == 1, j                              # clinica aberta ha 10 dias
    assert dict(zip(st["mei"].mei, st["mei"].n)) == {True: 1, False: 7}
    assert st["porte"].n.sum() == 8 and st["cnae"].iloc[0].atividade == "Atividade médica ambulatorial"
    assert set(st["mensal"].columns) == {"mes", "abertas", "baixadas"}
    assert leads.estatisticas(p, municipios=["8105"])["janelas"].iloc[0].ativas == 1     # filtro por cidade

    rs = leads.consultar(p, ufs=["RS"])
    assert sorted(rs.numero) == ["5555988882222", "5555999991111"], rs.numero.tolist()   # 9 inserido; 2o telefone usado
    cli = rs[rs.numero == "5555999991111"].iloc[0]
    assert cli.nome == "CLÍNICA SÃO JOÃO" and cli.email == "a@x.com" and cli.municipio == "Sao Borja"
    mei = rs[rs.numero == "5555988882222"].iloc[0]
    assert mei.nome == "FULANO DE TAL" and "123" not in mei.empresa                      # CPF removido da razao social

    assert len(leads.consultar(p, ufs=["RS"], limite=1)) == 1                              # lote
    assert len(leads.consultar(p, ufs=["RS"], max_repeticoes=10)) == 3                   # contador entra, 1 linha por celular
    assert leads.consultar(p, ufs=["RS"], mei=True).numero.tolist() == ["5555988882222"]
    assert leads.consultar(p, ufs=["RS"], mei=False).numero.tolist() == ["5555999991111"]
    assert leads.consultar(p, cnaes=["8630503"]).numero.tolist() == ["5555999991111"]
    assert len(leads.consultar(p, cnaes=["8630503"], cnae_secundario=True)) == 2
    assert leads.consultar(p, ufs=["RS"], abertura_desde=datetime.date(2026, 1, 1)).numero.tolist() == ["5555999991111"]
    assert leads.consultar(p, municipios=["8105"]).nome.tolist() == ["LOJA SC"]
    (p / "base" / "_repetidos.parquet").unlink()                                         # preparo interrompido
    assert len(leads.consultar(p, ufs=["RS"])) == 2 and (p / "base" / "_repetidos.parquet").exists()

    # historico: o que foi exportado nao volta nas proximas buscas; segmentos salvos
    assert leads.historico(p) == [] and leads.segmentos(p) == {}
    assert len(leads.consultar(p, ufs=["RS"], ocultar_exportados=True)) == 2             # sem historico: nada some
    leads.registrar(p, "Clínicas SB", {"f_ufs": ["RS"]}, rs[rs.numero == "5555999991111"])
    assert leads.consultar(p, ufs=["RS"], ocultar_exportados=True).numero.tolist() == ["5555988882222"]
    assert len(leads.consultar(p, ufs=["RS"])) == 2                                      # sem ocultar: mostra tudo
    reg = leads.historico(p)
    assert reg[0]["quantidade"] == 1 and reg[0]["segmento"] == "Clínicas SB"
    leads.salvar_segmento(p, "Clínicas / São Borja", {"f_ufs": ["RS"], "f_rep": 3})
    assert leads.segmentos(p) == {"Clínicas / São Borja": {"f_ufs": ["RS"], "f_rep": 3}}

    import pandas as pd
    perigo = pd.DataFrame({"nome": ["=HYPERLINK(1)", "+SAUDE", "Normal"], "numero": ["5555", "5556", "5557"],
                           "email": ["", "", ""], "empresa": ["@CASA", "", "-X"]})
    assert leads.csv_prosa(perigo).decode("utf-8-sig").splitlines()[1:] == [
        "'=HYPERLINK(1);5555;;;;;;'@CASA", "'+SAUDE;5556;;;;;;", "Normal;5557;;;;;;'-X"]       # nada vira formula

    txt = leads.csv_prosa(rs).decode("utf-8-sig").splitlines()
    assert txt[0] == "nome;numero;email;cpf;dataNascimento;primeiroNome;ultimoNome;Empresa"
    assert "CLÍNICA SÃO JOÃO;5555999991111;a@x.com;;;;;CLINICA SAO JOAO LTDA" in txt

    # layout errado tem que parar, nao gerar base vazia
    with zipfile.ZipFile(p / "zips" / "Estabelecimentos9.zip", "w") as z:
        z.writestr("x", '"a";"b";"c"\n"d";"e";"f"')
    try:
        leads.preparar(p, aviso=lambda m: None)
        raise SystemExit("deveria ter falhado com layout errado")
    except ValueError as e:
        assert "layout" in str(e)
    assert not list((p / "base").glob("estabele_Estabelecimentos9*"))
    (p / "zips" / "Estabelecimentos9.zip").unlink()

    # zip corrompido: apaga para poder baixar de novo
    (p / "zips" / "Estabelecimentos8.zip").write_bytes(b"PK\x03\x04 isso nao e um zip")
    try:
        leads.preparar(p, aviso=lambda m: None); raise SystemExit("deveria ter falhado com zip corrompido")
    except ValueError as e:
        assert "corrompido" in str(e)
    assert not (p / "zips" / "Estabelecimentos8.zip").exists()

    # apagar a base: some o que veio da Receita, fica o historico e os segmentos
    leads.apagar_base(p)
    assert leads.pendentes(p) == [] and not (p / "base").exists() and (p / "zips").is_dir()
    assert leads.historico(p) and leads.segmentos(p)
    (p / "outra coisa.txt").write_text("do usuario")
    leads.zerar(p)                            # zerar: so as pastas do programa, o resto da pasta fica
    assert not leads.historico(p) and not leads.segmentos(p) and (p / "outra coisa.txt").exists()

# ---- parar no meio do preparo: nada pela metade, arquivo continua pendente ----
with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    (p / "zips").mkdir()
    with zipfile.ZipFile(p / "zips" / "Cnaes.zip", "w") as z:
        z.writestr("CNAE", '"8630503";"Atividade médica"')

    def para(fracao):
        if fracao > 0:
            raise InterruptedError
    try:
        leads.preparar(p, progresso=para)
        assert False, "deveria ter parado"
    except InterruptedError:
        pass
    assert [z.name for z in leads.pendentes(p)] == ["Cnaes.zip"] and not list((p / "base" / "tmp").iterdir())
    leads.preparar(p)                                              # e continua depois
    assert leads.pendentes(p) == []

# ---- guia e atualizacao ----
assert leads.conjunto("Estabelecimentos7.zip") == "Estabelecimentos" and leads.conjunto("Socios0.zip") == "Socios"
assert leads.conjunto("cnpj.tar.gz") is None
assert all(leads.conjunto(f"{c}.zip") for c, _, usa in leads.CONJUNTOS if usa)
with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    (p / "novo.py").write_text('VERSAO = "99.0.0"\n'); (p / "velho.py").write_text(f'VERSAO = "{leads.VERSAO}"\n')
    assert leads.versao_remota((p / "novo.py").as_uri()) == "99.0.0"
    assert leads.versao_remota((p / "velho.py").as_uri()) is None
    assert leads.versao_remota((p / "nao-existe.py").as_uri()) is None             # sem internet: segue a vida
    with zipfile.ZipFile(p / "main.zip", "w") as z:
        z.writestr("leads-cnpj-main/app.py", "nova")
        z.writestr("leads-cnpj-main/requirements.txt", "")
    (p / "programa").mkdir(); (p / "programa" / "app.py").write_text("velha"); (p / "programa" / "meu.txt").write_text("x")
    leads.atualizar(p / "programa", (p / "main.zip").as_uri())
    assert (p / "programa" / "app.py").read_text() == "nova" and (p / "programa" / "meu.txt").exists()

# ---- download: servidor WebDAV falso com Range, e retomada apos queda ----
import http.server, io, os, threading

CONTEUDO = io.BytesIO()
with zipfile.ZipFile(CONTEUDO, "w") as z:
    z.writestr("dados", os.urandom(300_000))
CONTEUDO = CONTEUDO.getvalue()
falhar = {"n": 0}


class Falso(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_PROPFIND(self):
        assert self.headers["Authorization"].startswith("Basic ")
        raiz = self.path.rstrip("/").endswith("webdav")
        filhos = '<d:response><d:href>/webdav/2026-12/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>' if raiz else \
            f'<d:response><d:href>/webdav/2026-12/Cnaes.zip</d:href><d:propstat><d:prop><d:getcontentlength>{len(CONTEUDO)}</d:getcontentlength></d:prop></d:propstat></d:response>'
        corpo = f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:"><d:response><d:href>{self.path}</d:href></d:response>{filhos}</d:multistatus>'.encode()
        self.send_response(207); self.send_header("Content-Length", len(corpo)); self.end_headers(); self.wfile.write(corpo)

    def do_GET(self):
        if falhar["n"] > 0:
            falhar["n"] -= 1
            self.send_error(503); return
        ini, fim = map(int, self.headers["Range"].split("=")[1].split("-"))
        self.send_response(206); self.send_header("Content-Length", fim - ini + 1); self.end_headers()
        self.wfile.write(CONTEUDO[ini:fim + 1])


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falso)
threading.Thread(target=srv.serve_forever, daemon=True).start()
leads.WEBDAV, leads.PEDACO = f"http://127.0.0.1:{srv.server_port}/webdav/", 50_000
leads.time.sleep = lambda s: None
with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    assert leads.meses() == ["2026-12"] and leads.listar("2026-12") == [("Cnaes.zip", len(CONTEUDO))]
    (p / "base").mkdir(); (p / "base" / "cnae_Cnaes.parquet").write_text("velho")
    falhar["n"] = 10_000                      # servidor fora do ar: falha, mas guarda o parcial
    try:
        leads.baixar(p, "2026-12", "Cnaes.zip", len(CONTEUDO)); raise SystemExit("deveria falhar")
    except OSError:
        pass
    assert (p / "zips" / "Cnaes.zip.parcial").exists() and not (p / "zips" / "Cnaes.zip").exists()
    (p / "zips" / "Cnaes.zip.feitos").write_text("0\n")   # simula 1 pedaco ja baixado...
    with open(p / "zips" / "Cnaes.zip.parcial", "r+b") as f: f.write(CONTEUDO[:50_000])
    falhar["n"] = 3                           # ...e algumas falhas passageiras na retomada
    vistos = []
    leads.baixar(p, "2026-12", "Cnaes.zip", len(CONTEUDO), vistos.append)
    assert (p / "zips" / "Cnaes.zip").read_bytes() == CONTEUDO
    assert vistos[0] == 50_000 and vistos[-1] == len(CONTEUDO)       # retomou, nao recomecou
    assert not list((p / "zips").glob("*.parcial")) + list((p / "zips").glob("*.feitos"))
    assert not (p / "base" / "cnae_Cnaes.parquet").exists()          # conversao antiga invalidada
srv.shutdown()
srv.server_close()

# ---- tela: abre, prepara em segundo plano, busca, pagina e baixa ----
import os
from streamlit.testing.v1 import AppTest

leads.meses, leads.listar = (lambda: ["2026-12"]), (lambda caminho="": [])  # sem rede no teste de tela
with tempfile.TemporaryDirectory() as d:
    os.environ["HOME"] = os.environ["USERPROFILE"] = d                    # Path.home() no Linux e no Windows
    p = Path(d) / "leads-cnpj-dados"
    (p / "zips").mkdir(parents=True)
    with zipfile.ZipFile(p / "zips" / "Cnaes.zip", "w") as z:
        z.writestr("x", '"8630503";"Atividade médica ambulatorial"'.encode("cp1252"))
    with zipfile.ZipFile(p / "zips" / "Estabelecimentos0.zip", "w") as z:
        z.writestr("x", "\n".join(est(f"7{i:07d}", "0001", f"EMPRESA {i:03d}", "02", "20200101", "8630503", "RS", "8869",
                                     "55", f"9900{i:05d}", "") for i in range(120)).encode("latin-1"))
    tela = str(Path(__file__).with_name("app.py"))
    import streamlit.delta_generator
    # aviso "rode com streamlit run": no Windows ele inspeciona a pilha inteira e leva mais de um minuto
    streamlit.delta_generator._use_warning_has_been_displayed = True
    at = AppTest.from_file(tela, default_timeout=60).run()
    assert not at.exception, at.exception
    assert [b for b in at.button if b.label == "Aceitar e continuar"][0].disabled             # termos antes de tudo
    at.checkbox[0].check().run()
    [b for b in at.button if b.label == "Aceitar e continuar"][0].click().run()
    assert json.loads((Path(d) / ".leads-cnpj.json").read_text("utf-8"))["termos"] == leads.TERMOS_VERSAO
    assert at.header[0].value == "Primeiros passos" and at.checkbox(key="guia_Estabelecimentos").disabled
    assert at.text_input(key="pasta").value == str(p)                      # pasta perguntada no guia
    [b for b in at.button if b.label == "Começar"][0].click().run()                   # guia so na primeira vez
    assert json.loads((Path(d) / ".leads-cnpj.json").read_text("utf-8"))["guia"] is True
    at.run()
    assert not any(h.value == "Primeiros passos" for h in at.header)
    [b for b in at.button if b.label.startswith("Preparar")][0].click().run()
    for _ in range(120):                                                    # preparo roda em segundo plano
        if any("Base pronta" in s.value for s in at.success):
            break
        time.sleep(0.5)
        at.run()
    assert not at.exception, at.exception
    assert any("Base pronta" in s.value for s in at.success), [e.value for e in at.error]
    at.text_input(key="cnae_txt").input("MEDICA").run()                    # procurar atividade por palavra
    [b for b in at.button if b.label == "Adicionar 1"][0].click().run()
    assert at.multiselect(key="f_cnae").value == ["Atividade médica ambulatorial (8630503)"], at.multiselect(key="f_cnae").value
    assert at.text_input(key="cnae_txt").value == ""
    at.multiselect(key="f_cnae").set_value([]).run()
    [m for m in at.multiselect if m.label == "Estado (UF)"][0].select("RS").run()
    [b for b in at.button if b.label == "Buscar"][0].click().run()
    assert not at.exception, at.exception
    assert at.subheader[0].value.startswith("120 leads") and len(at.dataframe[0].value) == 50
    [n for n in at.number_input if n.label.startswith("Página")][0].set_value(3).run()
    assert len(at.dataframe[0].value) == 20
    [m for m in at.multiselect if m.label == "Estado (UF)"][0].unselect("RS").run()
    assert any("mudou os filtros" in i.value for i in at.info)
    assert any(m.label == "Empresas ativas" and m.value == "120" for m in at.metric)    # aba Estatisticas
    zerar = lambda: [b for b in at.button if b.label == "Zerar o programa"][0]
    assert zerar().disabled
    at.checkbox(key="certeza_zerar").check().run()
    zerar().click().run()                                                   # volta aos termos, sem base
    assert not at.exception, at.exception
    assert any(b.label == "Aceitar e continuar" for b in at.button) and not (Path(d) / ".leads-cnpj.json").exists()
    assert not (p / "base").exists()
    reg = (Path(d) / ".leads-cnpj.log").read_text("utf-8")                       # registro de atividades
    assert "Programa aberto" in reg and "Preparando" in reg and "Zerando o programa" in reg, reg
    for h in list(leads.log.handlers):                       # solta o arquivo: o Windows nao apaga arquivo aberto
        h.close()
        leads.log.removeHandler(h)
# o aceite gravado pelo programa e pelo instalador usa a versao escrita no TERMOS.md
import re
assert re.search(r"Versão: (\S+)", Path(__file__).with_name("TERMOS.md").read_text("utf-8"))[1] == leads.TERMOS_VERSAO
print("ok")
