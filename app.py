"""Tela do Leads CNPJ. Abrir com iniciar.bat."""
import datetime
import html
import json
import threading
from pathlib import Path

import streamlit as st

import leads

st.set_page_config(page_title="Leads CNPJ", page_icon="🔎", layout="wide")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;600;800&display=swap');
.block-container { max-width: none; padding: 2.2rem 2.5rem 5rem; }
h1, h2, h3 { letter-spacing: -0.01em; }
div.busca { font-size: clamp(1.6rem, 2.4vw, 2.4rem) !important; font-weight: 800; line-height: 1.25;
             margin: 0 0 .6rem; max-width: 34ch; }
.busca mark { background: linear-gradient(transparent 55%, #F6D44C 55%, #F6D44C 92%, transparent 92%);
              color: inherit; padding: 0 .1em; }
.busca .vazio { color: #6B7A82; font-weight: 600; }
.rodape { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000001; padding: .55rem 2.5rem;
          background: #F2F4F5; border-top: 1px solid #DCE2E5; font-size: .82rem; color: #4A5A62; }
.rodape a { color: #16465C; }
</style>""", unsafe_allow_html=True)


# ---------- Pasta de dados ----------
CFG = Path.home() / ".leads-cnpj.json"
cfg = json.loads(CFG.read_text("utf-8")) if CFG.exists() else {}
st.session_state.setdefault("pasta", cfg.get("dados", str(Path.home() / "leads-cnpj-dados")))


def escolher():
    escolhida = leads.escolher_pasta(st.session_state.pasta)
    if escolhida:
        st.session_state.pasta = str(Path(escolhida))


pasta = Path(st.session_state.pasta)
if str(pasta) != cfg.get("dados"):
    CFG.write_text(json.dumps({"dados": str(pasta)}, ensure_ascii=False, indent=1), "utf-8")
(pasta / "zips").mkdir(parents=True, exist_ok=True)


# ---------- Trabalho em segundo plano (download e preparo) ----------
# No Streamlit, qualquer clique recarrega a pagina e interromperia um trabalho de horas feito dentro dela.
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
        if t["fracao"] is not None:
            st.progress(t["fracao"], text=t["texto"])
        else:
            st.info(t["texto"])
        st.caption("Pode continuar usando a tela. Não feche a janela preta do programa.")
    elif t["fim"]:
        t["fim"] = False
        st.rerun()  # atualiza a tela inteira com a base nova


t = tarefa()
prontos = list((pasta / "base").glob("estabele_*.parquet"))
falta = leads.pendentes(pasta)

# ---------- Barra lateral: pasta e situação da base ----------
with st.sidebar:
    st.title("Leads CNPJ")
    st.caption("Empresas ativas com celular, direto dos dados abertos da Receita Federal.")
    st.text_input("Pasta de dados", key="pasta", help="Onde ficam a base da Receita, o histórico e os segmentos.")
    st.button("Escolher pasta…", on_click=escolher, width="stretch")
    st.divider()
    if prontos:
        data = datetime.date.fromtimestamp(max(f.stat().st_mtime for f in prontos))
        st.success(f"Base pronta, preparada em {data:%d/%m/%Y}.")
    else:
        st.warning("Ainda sem base. Abra a aba **Base da Receita**.")
    if falta and not t["rodando"]:
        st.info(f"{len(falta)} arquivo(s) baixado(s) esperando preparo.")
    andamento()
    if t["erro"]:
        st.error(t["erro"])
    avisos = [m for m in t["log"] if "ignorad" in m]
    if avisos and not t["rodando"]:
        st.warning("\n\n".join(avisos))

abas = ["Buscar empresas", "Base da Receita", "Histórico", "Ajuda"]
if not prontos:
    abas.insert(0, abas.pop(1))  # sem base, a primeira coisa a fazer é baixar
tab = dict(zip(abas, st.tabs(abas)))


# ---------- Aba: Base da Receita ----------
with tab["Base da Receita"]:
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.subheader("Baixar arquivos da Receita")

        @st.cache_data(ttl=3600, show_spinner="Consultando a Receita...")
        def remoto(caminho):
            return leads.meses() if caminho is None else leads.listar(caminho)

        try:
            mes = st.selectbox("Mês", remoto(None), help="O mês mais recente já traz todas as empresas ativas.")
            arqs = {n: tam for n, tam in remoto(mes) if tam}
        except Exception as e:
            st.error(f"Não consegui falar com o site da Receita agora. Tente de novo mais tarde. ({e})")
            mes, arqs = None, {}
        tem = lambda n: (pasta / "zips" / n).exists() and (pasta / "zips" / n).stat().st_size == arqs[n]
        gb = lambda b: f"{b / 1e9:.2f} GB" if b >= 1e8 else f"{b / 1e6:.1f} MB"
        escolha = st.multiselect("Arquivos", list(arqs), [n for n in arqs if leads._tipo(n) and not tem(n)],
                                 format_func=lambda n: f"{n} · {gb(arqs[n])}" + (" · já baixado" if tem(n) else ""),
                                 placeholder="Escolha os arquivos", help="Os arquivos necessários já vêm marcados.")

        def baixar_todos(t, pasta=pasta, mes=mes, escolha=list(escolha), arqs=arqs):
            for k, n in enumerate(escolha, 1):
                leads.baixar(pasta, mes, n, arqs[n], lambda f, n=n, k=k: t.update(
                    fracao=f / arqs[n], texto=f"Baixando {n} ({k} de {len(escolha)}): {gb(f)} de {gb(arqs[n])}"))

        if st.button(f"Baixar {gb(sum(arqs[n] for n in escolha))}" if escolha else "Baixar",
                     disabled=not escolha or t["rodando"], type="primary"):
            em_segundo_plano(baixar_todos)
            st.rerun()
    with c2:
        st.subheader("Preparar a base")
        st.write("Depois do download, a base precisa ser preparada uma vez. Leva alguns minutos.")

        def preparar(t, pasta=pasta):
            def aviso(m):
                t["log"].append(m)
                t["texto"] = m
            leads.preparar(pasta, aviso=aviso)

        if st.button("Preparar base", type="primary", disabled=not falta or t["rodando"]):
            em_segundo_plano(preparar)
            st.rerun()
        if not falta:
            st.caption("Nada esperando preparo.")
    st.caption("O site da Receita é lento: a base completa pode levar horas e ocupa alguns GB. "
               "Se a internet cair ou você fechar o programa, clique em Baixar de novo que continua de onde parou.")


# ---------- Aba: Histórico ----------
with tab["Histórico"]:
    reg = leads.historico(pasta)
    if reg:
        st.write("Os leads já baixados ficam guardados aqui e não aparecem de novo nas próximas buscas.")
        st.dataframe([{"Quando": r["quando"].replace("T", " "), "Segmento": r["segmento"], "Leads": r["quantidade"],
                       "Filtros": ", ".join(str(x) for k in ("f_ufs", "f_mun", "f_cnae")
                                            for x in r["filtros"].get(k, []))}
                      for r in reg], hide_index=True, width="stretch")
    else:
        st.info("Nenhuma exportação ainda. Os leads que você baixar aparecem aqui.")


# ---------- Aba: Ajuda ----------
with tab["Ajuda"]:
    st.markdown("""
**Primeira vez**

1. Na aba **Base da Receita**, clique em **Baixar** e depois em **Preparar base**. Só precisa fazer uma vez por mês.
2. Na aba **Buscar empresas**, escolha o estado, a cidade e a atividade, e clique em **Buscar**.
3. Confira a lista e clique em **Baixar lista de contatos**. O arquivo abre no Excel e entra em qualquer CRM.

Cada lead baixado vai para o **Histórico** e não aparece de novo nas próximas buscas.

**Importar na [Prosa](https://prosa.cloud)**

1. Abra **Atendimento › Contatos › Importação Inteligente** e envie o arquivo `leads_cnpj_contatos.csv`.
2. Clique em **Próximo** duas vezes. Em cada coluna, menos *numero*, troque **Sempre atualizar** por
   **Apenas se vazio no sistema**, para não apagar dados de contatos que já existem.
3. Em **Etiquetas**, escolha a etiqueta da campanha, marque **Adicionar as etiquetas às existentes** e clique em
   **Importar**.

**Uso responsável**

Use a lista só para contato profissional, identifique-se e pare quando pedirem. MEI é pessoa física: ali a LGPD
vale por inteiro. Não faça disparo em massa no WhatsApp para quem nunca falou com você.
""")


# ---------- Aba: Buscar empresas ----------
with tab["Buscar empresas"]:
    if not prontos:
        st.info("Primeiro baixe e prepare a base na aba **Base da Receita**.")
    else:
        @st.cache_data(show_spinner="Carregando filtros...")
        def opcoes(p, _versao):
            return leads.opcoes(p)

        locais, cnaes = opcoes(str(pasta), max(f.stat().st_mtime for f in (pasta / "base").glob("*.parquet")))
        mun_todos = {f"{n} ({uf})": cod for uf, cod, n in locais}
        rot_cnae = {f"{d} ({c})": c for c, d in cnaes}
        OPCOES = {"f_ufs": {l[0] for l in locais}, "f_mun": set(mun_todos), "f_cnae": set(rot_cnae),
                  "f_portes": set(leads.PORTES)}
        PADRAO = {"f_ufs": [], "f_mun": [], "f_cnae": [], "f_cnae_sec": False, "f_portes": [], "f_mei": "Todos",
                  "f_novas": False, "f_dias": 90, "f_matriz": False, "f_email": False, "f_rep": 3}
        for k, v in PADRAO.items():
            st.session_state.setdefault(k, v)
        segs = leads.segmentos(pasta)
        PERSONALIZADO = "Nenhum: vou escolher os filtros"

        def carregar():
            salvo = segs.get(st.session_state.seg)
            if salvo:
                for k, v in {**PADRAO, **salvo}.items():
                    # opcao que nao existe mais na base (mes novo) e descartada em vez de quebrar a tela
                    st.session_state[k] = [x for x in v if x in OPCOES[k]] if k in OPCOES else v

        filtros_col, resultado_col = st.columns([1, 2], gap="large")
        with filtros_col:
            st.selectbox("Segmento salvo", [PERSONALIZADO, *segs], key="seg", on_change=carregar,
                         help="Segmentos salvos preenchem os filtros sozinhos.")
            ufs = st.multiselect("Estado (UF)", sorted(OPCOES["f_ufs"]), key="f_ufs", placeholder="Escolha o estado")
            municipios = st.multiselect("Cidade", [m for m in sorted(mun_todos) if m[-3:-1] in ufs], key="f_mun",
                                        disabled=not ufs, placeholder="Todas as cidades do estado",
                                        help="Escolha o estado primeiro. Vazio = o estado inteiro.")
            cnae_sel = st.multiselect("Atividade da empresa", list(rot_cnae), key="f_cnae",
                                      placeholder="Digite: odontol, imobili, restaurante...")
            with st.expander("Mais filtros"):
                cnae_sec = st.checkbox("Incluir quem tem a atividade como secundária", key="f_cnae_sec")
                portes = st.multiselect("Porte", list(leads.PORTES), format_func=leads.PORTES.get, key="f_portes",
                                        placeholder="Todos os portes")
                mei = st.radio("MEI", ["Todos", "Só MEI", "Sem MEI"], horizontal=True, key="f_mei")
                novas = st.checkbox("Só empresas abertas recentemente", key="f_novas")
                dias = st.number_input("Abertas nos últimos (dias)", 1, 3650, key="f_dias", disabled=not novas)
                so_matriz = st.checkbox("Só matriz", key="f_matriz")
                so_email = st.checkbox("Só com e-mail", key="f_email")
                max_rep = st.number_input("Descartar celular usado por mais de N empresas", 1, 50, key="f_rep",
                                          help="Corta telefone de contador, que aparece em muitas empresas.")
                nome_seg = st.text_input("Salvar estes filtros como segmento", placeholder="Ex.: Clínicas em São Borja")
                if st.button("Salvar segmento", disabled=not nome_seg.strip()):
                    leads.salvar_segmento(pasta, nome_seg, {k: st.session_state[k] for k in PADRAO})
                    st.toast(f"Segmento “{nome_seg.strip()}” salvo.")
            ocultar = st.checkbox("Ocultar leads que já baixei", True)
            lote = st.number_input("Quantos leads por vez (0 = todos)", 0, 1_000_000, 0, step=100,
                                   help="Traz no máximo essa quantidade. Depois de baixar, busque de novo para "
                                        "receber os próximos.")
            filtros_atuais = {k: st.session_state[k] for k in PADRAO}
            buscar = st.button("Buscar", type="primary", width="stretch", disabled=t["rodando"],
                               help="Espere o download ou o preparo terminar." if t["rodando"] else None)

        with resultado_col:
            # a frase resume a busca: o que foi escolhido aparece grifado
            grifo = lambda itens: " e ".join(f"<mark>{html.escape(i)}</mark>" for i in itens)
            ativ = [c.rsplit(" (", 1)[0] for c in cnae_sel]
            onde = list(municipios) or ufs
            if ativ or onde:
                frase = (f"Empresas de {grifo(ativ)}" if ativ else "Empresas") + (f" em {grifo(onde)}" if onde else "")
            else:
                frase = '<span class="vazio">Escolha o estado e a atividade ao lado.</span>'
            st.markdown(f'<div class="busca">{frase}</div>', unsafe_allow_html=True)

            if buscar:
                if not (ufs or cnae_sel):
                    st.warning("Escolha ao menos um estado ou uma atividade; sem filtro a lista teria milhões de linhas.")
                else:
                    try:
                        with st.spinner("Buscando..."):
                            st.session_state.df = leads.consultar(
                                pasta, ufs, [mun_todos[m] for m in municipios], [rot_cnae[c] for c in cnae_sel],
                                cnae_sec, portes, {"Todos": None, "Só MEI": True, "Sem MEI": False}[mei],
                                datetime.date.today() - datetime.timedelta(days=int(dias)) if novas else None,
                                so_matriz, so_email, max_rep, limite=lote or None, ocultar_exportados=ocultar)
                        st.session_state.busca = {
                            "segmento": st.session_state.seg if st.session_state.seg in segs else "",
                            "filtros": filtros_atuais}
                        # gerados uma vez aqui: os botoes de download recebem o arquivo pronto a cada clique
                        df = st.session_state.df
                        st.session_state.csv = (leads.csv_prosa(df), leads.csv_conferencia(df))
                        st.session_state.pop("baixou", None)
                    except Exception as e:
                        st.error(f"Não consegui buscar: {e}")

            if "df" in st.session_state:
                df = st.session_state.df
                if st.session_state.busca["filtros"] != filtros_atuais:
                    st.info("Você mudou os filtros. Clique em **Buscar** para atualizar a lista.")
                st.subheader(f"{len(df):,} leads com celular".replace(",", "."))
                POR_PAGINA = 50
                paginas = max(1, -(-len(df) // POR_PAGINA))
                pag = st.number_input(f"Página (de {paginas})", 1, paginas, 1) if paginas > 1 else 1
                ini = (pag - 1) * POR_PAGINA
                st.dataframe(df.iloc[ini:ini + POR_PAGINA], hide_index=True, width="stretch",
                             column_config={"nome": "Nome", "numero": "Celular", "email": "E-mail",
                                            "empresa": "Razão social", "cnpj": "CNPJ", "uf": "UF",
                                            "municipio": "Cidade", "cnae": "CNAE",
                                            "abertura": st.column_config.DateColumn("Abertura", format="DD/MM/YYYY")})
                if paginas > 1:
                    st.caption(f"Mostrando {ini + 1} a {min(ini + POR_PAGINA, len(df))} de {len(df)}. "
                               "O download leva todos.")

                def registrar():
                    if not st.session_state.get("baixou"):  # baixar de novo a mesma lista nao duplica o historico
                        leads.registrar(pasta, st.session_state.busca["segmento"],
                                        st.session_state.busca["filtros"], df)
                        st.session_state.baixou = True

                d1, d2 = st.columns(2)
                d1.download_button("Baixar lista de contatos", st.session_state.csv[0], "leads_cnpj_contatos.csv",
                                   "text/csv", type="primary", disabled=df.empty, on_click=registrar,
                                   width="stretch",
                                   help="Guarda estes leads no histórico; eles não aparecem de novo nas próximas buscas.")
                d2.download_button("Baixar planilha de conferência", st.session_state.csv[1],
                                   "leads_cnpj_conferencia.csv", "text/csv", disabled=df.empty,
                                   width="stretch", help="Com CNPJ, cidade e CNAE. Não entra no histórico.")
                if st.session_state.get("baixou"):
                    st.success(f"{len(df)} leads guardados no histórico. O arquivo está na sua pasta Downloads. "
                               "Para importar na Prosa, veja a aba **Ajuda**.")


st.markdown(
    f'<div class="rodape">Leads CNPJ {leads.VERSAO} · Desenvolvido por <b>Renan Streck Donato</b> · '
    f'<a href="{leads.REPO}" target="_blank">GitHub</a> · '
    '<a href="https://instagram.com/renanstreckdonato" target="_blank">Instagram</a> · '
    '<a href="https://site.renandonato.online" target="_blank">site.renandonato.online</a> · '
    'Software livre (MIT). Use os dados com responsabilidade e respeite a LGPD.</div>',
    unsafe_allow_html=True)
