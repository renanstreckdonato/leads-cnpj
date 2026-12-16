"""Tela do Leads CNPJ. Abrir com iniciar.bat."""
import datetime
import json
import threading
from pathlib import Path

import streamlit as st

import leads

st.set_page_config(page_title="Leads CNPJ", layout="wide")
st.title("Leads CNPJ")
st.caption(f"Empresas ativas com celular, a partir dos dados abertos da Receita Federal · versão {leads.VERSAO}")

# ---------- Configuração deste computador ----------
CFG = Path.home() / ".leads-cnpj.json"
cfg = json.loads(CFG.read_text("utf-8")) if CFG.exists() else {}
pasta = Path(st.sidebar.text_input("Pasta de dados", cfg.get("dados", str(Path.home() / "leads-cnpj-dados")),
                                   help="Onde ficam a base da Receita, o histórico e os segmentos salvos."))
if str(pasta) != cfg.get("dados"):
    CFG.write_text(json.dumps({"dados": str(pasta)}, ensure_ascii=False, indent=1), "utf-8")
(pasta / "zips").mkdir(parents=True, exist_ok=True)

with st.expander("Como usar (leia na primeira vez)"):
    st.markdown("""
1. **Base da Receita** — é a lista de empresas. Só precisa ser preparada uma vez por mês.
2. **Quem você quer encontrar** — escolha um segmento pronto ou monte os filtros.
3. **Buscar e baixar** — confira a quantidade e baixe a lista de contatos em CSV.
4. **Importar** — o CSV abre no Excel e entra em qualquer CRM; para a Prosa, o passo a passo aparece depois do download.

Cada lead baixado fica guardado no histórico e não aparece de novo nas próximas buscas.
""")

# ---------- Passo 1: base ----------
# Download e preparo rodam em segundo plano: no Streamlit, qualquer clique recarrega a pagina e
# interromperia um trabalho de horas feito dentro dela.
@st.cache_resource
def tarefa():
    return {"rodando": False, "fim": False, "texto": "", "fracao": None, "erro": None, "log": []}


def em_segundo_plano(trabalho):
    t = tarefa()
    if t["rodando"]:
        return
    t.update(rodando=True, fim=False, texto="Começando...", fracao=None, erro=None, log=[])

    def alvo():
        try:
            trabalho(t)
        except Exception as e:  # mostra o motivo na tela em vez de sumir com a thread
            t["erro"] = str(e)
        finally:
            t.update(rodando=False, fim=True)

    threading.Thread(target=alvo, daemon=True).start()


@st.fragment(run_every="2s")
def andamento():
    t = tarefa()
    if t["rodando"]:
        st.progress(t["fracao"] or 0.0, text=t["texto"]) if t["fracao"] is not None else st.info(t["texto"])
        st.caption("Pode continuar usando a tela; o trabalho segue em segundo plano. "
                   "Não feche a janela preta do programa.")
    elif t["fim"]:
        t["fim"] = False
        st.rerun()  # atualiza a tela inteira com a base nova


t = tarefa()
st.header("1. Base da Receita")
prontos = list((pasta / "base").glob("estabele_*.parquet"))
falta = leads.pendentes(pasta)
if prontos:
    data = datetime.date.fromtimestamp(max(f.stat().st_mtime for f in prontos))
    st.success(f"Base pronta ({len(prontos)} arquivo(s) de empresas, preparada em {data:%d/%m/%Y}).")
else:
    st.warning("Este computador ainda não tem a base. Baixe os arquivos abaixo e depois clique em Preparar base.")
andamento()
if t["erro"]:
    st.error(t["erro"])
avisos = [m for m in t["log"] if "ignorad" in m]
if avisos and not t["rodando"]:
    st.warning("\n\n".join(avisos))

with st.expander("Baixar arquivos da Receita", expanded=not prontos and not falta):
    @st.cache_data(ttl=3600, show_spinner="Consultando a Receita...")
    def remoto(caminho):
        return leads.meses() if caminho is None else leads.listar(caminho)

    try:
        mes = st.selectbox("Mês", remoto(None))
        arqs = {n: t for n, t in remoto(mes) if t}
    except Exception as e:
        st.error(f"Não consegui falar com o site da Receita agora. Tente de novo mais tarde. ({e})")
        arqs = {}
    tem = lambda n: (pasta / "zips" / n).exists() and (pasta / "zips" / n).stat().st_size == arqs[n]
    gb = lambda b: f"{b / 1e9:.2f} GB" if b >= 1e8 else f"{b / 1e6:.1f} MB"
    escolha = st.multiselect("Arquivos", list(arqs), [n for n in arqs if leads._tipo(n) and not tem(n)],
                             format_func=lambda n: f"{n} · {gb(arqs[n])}" + (" · já baixado" if tem(n) else ""),
                             placeholder="Escolha os arquivos", help="Os arquivos necessários já vêm marcados.")
    st.caption(f"Selecionado: {gb(sum(arqs[n] for n in escolha))}. O site da Receita é lento: a base completa "
               "pode levar horas. Se a internet cair ou você fechar o programa, clique de novo que continua "
               "de onde parou.")

    def baixar_todos(t, pasta=pasta, mes=mes, escolha=list(escolha), arqs=arqs):
        for k, n in enumerate(escolha, 1):
            leads.baixar(pasta, mes, n, arqs[n], lambda f, n=n, k=k: t.update(
                fracao=f / arqs[n], texto=f"Baixando {n} ({k} de {len(escolha)}) · {gb(f)} de {gb(arqs[n])}"))

    if st.button("Baixar selecionados", disabled=not escolha or t["rodando"]):
        em_segundo_plano(baixar_todos)
        st.rerun()

if falta:
    st.info(f"Há {len(falta)} arquivo(s) baixado(s) esperando preparo.")
    if st.button("Preparar base", type="primary", disabled=t["rodando"]):
        def preparar(t, pasta=pasta):
            def aviso(m):
                t["log"].append(m)
                t["texto"] = m
            leads.preparar(pasta, aviso=aviso)
        em_segundo_plano(preparar)
        st.rerun()
if not prontos:
    st.stop()


@st.cache_data(show_spinner="Carregando filtros...")
def opcoes(p, _versao):
    return leads.opcoes(p)


locais, cnaes = opcoes(str(pasta), max(f.stat().st_mtime for f in (pasta / "base").glob("*.parquet")))
mun_todos = {f"{n} ({uf})": cod for uf, cod, n in locais}
rot_cnae = {f"{d} ({c})": c for c, d in cnaes}
OPCOES = {"f_ufs": {l[0] for l in locais}, "f_mun": set(mun_todos), "f_cnae": set(rot_cnae), "f_portes": set(leads.PORTES)}
PADRAO = {"f_ufs": [], "f_mun": [], "f_cnae": [], "f_cnae_sec": False, "f_portes": [], "f_mei": "Todos",
          "f_novas": False, "f_dias": 90, "f_matriz": False, "f_email": False, "f_rep": 3}
for k, v in PADRAO.items():
    st.session_state.setdefault(k, v)

# ---------- Passo 2: filtros ----------
st.header("2. Quem você quer encontrar")
segs = leads.segmentos(pasta)
PERSONALIZADO = "— montar os filtros —"


def carregar():
    salvo = segs.get(st.session_state.seg)
    if salvo:
        for k, v in {**PADRAO, **salvo}.items():
            # opcao que nao existe mais na base (mes novo) e descartada em vez de quebrar a tela
            st.session_state[k] = [x for x in v if x in OPCOES[k]] if k in OPCOES else v


st.selectbox("Segmento salvo", [PERSONALIZADO, *segs], key="seg", on_change=carregar,
             help="Segmentos prontos preenchem os filtros sozinhos.")

c1, c2 = st.columns(2)
ufs = c1.multiselect("Estado (UF)", sorted(OPCOES["f_ufs"]), key="f_ufs", placeholder="Escolha o estado")
municipios = c2.multiselect("Cidade", [m for m, _ in sorted(mun_todos.items()) if m[-3:-1] in ufs], key="f_mun",
                            disabled=not ufs, placeholder="Todas as cidades",
                            help="Escolha o estado primeiro. Vazio = o estado inteiro.")
cnae_sel = st.multiselect("Atividade da empresa (CNAE)", list(rot_cnae), key="f_cnae", placeholder="Todas as atividades",
                          help="Digite parte do nome da atividade, por exemplo: odontol, imobili, restaurante.")
with st.expander("Mais filtros"):
    cnae_sec = st.checkbox("Incluir empresas que têm essa atividade como secundária", key="f_cnae_sec")
    c3, c4 = st.columns(2)
    portes = c3.multiselect("Porte", list(leads.PORTES), format_func=leads.PORTES.get, key="f_portes",
                            placeholder="Todos os portes")
    mei = c4.radio("MEI", ["Todos", "Só MEI", "Sem MEI"], horizontal=True, key="f_mei")
    c5, c6 = st.columns(2)
    novas = c5.checkbox("Só empresas abertas recentemente", key="f_novas")
    dias = c6.number_input("Abertas nos últimos (dias)", 1, 3650, key="f_dias", disabled=not novas)
    c7, c8, c9 = st.columns(3)
    so_matriz = c7.checkbox("Só matriz", key="f_matriz")
    so_email = c8.checkbox("Só com e-mail", key="f_email")
    max_rep = c9.number_input("Descartar celular usado por mais de N empresas", 1, 50, key="f_rep",
                              help="Corta telefone de contador, que aparece em muitas empresas.")
    st.divider()
    s1, s2 = st.columns([3, 1])
    nome_seg = s1.text_input("Salvar estes filtros como segmento", placeholder="Ex.: Clínicas em São Borja")
    if s2.button("Salvar segmento", disabled=not nome_seg.strip()):
        leads.salvar_segmento(pasta, nome_seg, {k: st.session_state[k] for k in PADRAO})
        st.toast(f"Segmento “{nome_seg.strip()}” salvo.")

# ---------- Passo 3: buscar e baixar ----------
st.header("3. Buscar e baixar")
b1, b2 = st.columns([2, 1])
ocultar = b1.checkbox("Ocultar leads que já exportei", True)
lote = b2.number_input("Tamanho do lote (0 = todos)", 0, 1_000_000, 0, step=100,
                       help="Traz no máximo essa quantidade por busca. Depois de baixar um lote, "
                            "clique em Buscar de novo para receber o próximo.")
filtros_atuais = {k: st.session_state[k] for k in PADRAO}
if st.button("Buscar", type="primary", disabled=t["rodando"],
             help="Espere o download ou o preparo terminar." if t["rodando"] else None):
    if not (ufs or cnae_sel):
        st.warning("Escolha ao menos um estado ou uma atividade; sem filtro a lista teria milhões de linhas.")
        st.stop()
    try:
        with st.spinner("Buscando..."):
            st.session_state.df = leads.consultar(
                pasta, ufs, [mun_todos[m] for m in municipios], [rot_cnae[c] for c in cnae_sel], cnae_sec, portes,
                {"Todos": None, "Só MEI": True, "Sem MEI": False}[mei],
                datetime.date.today() - datetime.timedelta(days=int(dias)) if novas else None,
                so_matriz, so_email, max_rep, limite=lote or None, ocultar_exportados=ocultar)
            st.session_state.busca = {"segmento": st.session_state.seg if st.session_state.seg in segs else "",
                                      "filtros": filtros_atuais}
            # gerados uma vez aqui: os botoes de download recebem o arquivo pronto a cada clique na tela
            st.session_state.csv = (leads.csv_prosa(st.session_state.df), leads.csv_conferencia(st.session_state.df))
            st.session_state.pop("baixou", None)
    except Exception as e:
        st.error(f"Não consegui buscar: {e}")
        st.stop()

if "df" in st.session_state:
    df = st.session_state.df
    if st.session_state.busca["filtros"] != filtros_atuais:
        st.info("Você mudou os filtros. Clique em **Buscar** para atualizar a lista.")
    st.subheader(f"{len(df):,} leads com celular".replace(",", "."))
    POR_PAGINA = 50
    paginas = max(1, -(-len(df) // POR_PAGINA))
    pag = st.number_input(f"Página (de {paginas})", 1, paginas, 1) if paginas > 1 else 1
    ini = (pag - 1) * POR_PAGINA
    st.dataframe(df.iloc[ini:ini + POR_PAGINA], hide_index=True)
    if paginas > 1:
        st.caption(f"Mostrando {ini + 1} a {min(ini + POR_PAGINA, len(df))} de {len(df)}. O download leva todos.")


    def registrar():
        if not st.session_state.get("baixou"):  # baixar de novo a mesma lista nao duplica o historico
            leads.registrar(pasta, st.session_state.busca["segmento"], st.session_state.busca["filtros"], df)
            st.session_state.baixou = True


    d1, d2 = st.columns(2)
    d1.download_button("Baixar lista de contatos (CSV)", st.session_state.csv[0], "leads_cnpj_contatos.csv",
                       "text/csv", type="primary", disabled=df.empty, on_click=registrar,
                       help="Guarda estes leads no histórico; eles não aparecem de novo nas próximas buscas.")
    d2.download_button("Baixar planilha de conferência (com CNPJ, cidade e CNAE)",
                       st.session_state.csv[1], "leads_cnpj_conferencia.csv", "text/csv",
                       disabled=df.empty, help="Só para conferir; não registra nada.")
    if st.session_state.get("baixou"):
        st.success(f"Arquivo baixado e {len(df)} leads guardados no histórico.")
        st.header("4. Importar")
        st.markdown("""
O arquivo `leads_cnpj_contatos.csv` abre no Excel e pode ser importado em qualquer CRM ou ferramenta de atendimento.
Na [Prosa](https://prosa.cloud), o layout já é o da Importação Inteligente:

1. Na Prosa, abra **Atendimento › Contatos** e clique em **Importação Inteligente**.
2. Envie o arquivo `leads_cnpj_contatos.csv` (fica na pasta Downloads) e clique em **Próximo** duas vezes.
3. Em cada coluna (menos *numero*), troque **Sempre atualizar** por **Apenas se vazio no sistema**,
   para não apagar dados de contatos que já existem.
4. Em **Etiquetas**, escolha a etiqueta da campanha e marque **Adicionar as etiquetas às existentes**.
5. Clique em **Importar**. Em listas grandes a tela pode voltar sem aviso: aguarde e confira a contagem em Contatos.
""")

# ---------- Registro ----------
with st.expander("Histórico de exportações"):
    reg = leads.historico(pasta)
    if reg:
        st.dataframe([{"Quando": r["quando"].replace("T", " "), "Segmento": r["segmento"],
                       "Leads": r["quantidade"],
                       "Filtros": ", ".join(str(x) for k in ("f_ufs", "f_mun", "f_cnae") for x in r["filtros"].get(k, []))}
                      for r in reg], hide_index=True)
    else:
        st.caption("Nenhuma exportação ainda.")

st.divider()
st.caption(f"Leads CNPJ {leads.VERSAO} · Desenvolvido por **Renan Streck Donato** · "
           f"[GitHub]({leads.REPO}) · [Instagram](https://instagram.com/renanstreckdonato) · "
           "[site.renandonato.online](https://site.renandonato.online) · Software livre (licença MIT). "
           "Use os dados com responsabilidade e respeite a LGPD.")
