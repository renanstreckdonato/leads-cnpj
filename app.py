"""Tela do Leads CNPJ. Abrir com iniciar.bat."""
import datetime
import html
import json
import shutil
import threading
import time
from pathlib import Path

import altair as alt
import streamlit as st

import leads

AQUI = Path(__file__).parent
st.set_page_config(page_title="Leads CNPJ", page_icon=str(AQUI / "docs" / "icone.png"), layout="wide",
                   initial_sidebar_state="collapsed")
AZUL, LARANJA = "#0B6E99", "#D35400"  # series dos graficos (validadas para daltonismo e contraste)
LOGO = """<svg class="logo" viewBox="0 0 64 64" aria-hidden="true">
<rect x="2" y="2" width="60" height="60" rx="13" fill="#16465C"/>
<g fill="#ffffff" opacity=".55"><rect x="14" y="14" width="16" height="4" rx="2"/><rect x="33" y="14" width="8" height="4" rx="2"/>
<rect x="44" y="14" width="7" height="4" rx="2"/><rect x="14" y="46" width="10" height="4" rx="2"/>
<rect x="27" y="46" width="13" height="4" rx="2"/><rect x="43" y="46" width="8" height="4" rx="2"/></g>
<rect x="10" y="26" width="44" height="12" rx="3" fill="#F6D44C"/>
<g fill="#16465C"><rect x="14" y="30" width="16" height="4" rx="2"/><rect x="33" y="30" width="8" height="4" rx="2"/>
<rect x="44" y="30" width="7" height="4" rx="2"/></g></svg>"""
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;600;800&display=swap');
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
.block-container { max-width: none; padding: 1.4rem 2.5rem 5rem; }
h1, h2, h3 { letter-spacing: -0.01em; }
.marca { display: flex; align-items: center; gap: .8rem; }
.marca .logo { width: 46px; height: 46px; flex: none; }
.marca b { display: block; font-size: 1.6rem; line-height: 1.1; color: #16465C; }
.marca span { color: #4A5A62; font-size: .92rem; }
div.busca { font-size: clamp(1.6rem, 2.4vw, 2.4rem) !important; font-weight: 800; line-height: 1.25;
            margin: 0 0 .6rem; max-width: 34ch; }
.busca mark { background: linear-gradient(transparent 55%, #F6D44C 55%, #F6D44C 92%, transparent 92%);
              color: inherit; padding: 0 .1em; }
.busca .vazio { color: #6B7A82; font-weight: 600; }
.rodape { position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000001; padding: .55rem 2.5rem;
          background: #F2F4F5; border-top: 1px solid #DCE2E5; font-size: .82rem; color: #4A5A62; }
.rodape a { color: #16465C; }
/* barra de carregamento no topo enquanto a tela trabalha. Comeca fora da tela e so entra apos .3s:
   as atualizacoes rapidas (a cada 2s durante o download) nao piscam */
.stApp[data-test-script-state="running"]::before {
  content: ""; position: fixed; top: 0; left: -35%; height: 4px; width: 35%; z-index: 1000002;
  background: #F6D44C; box-shadow: 0 0 0 1px #16465C33; animation: carregando 1.1s .3s ease-in-out infinite; }
@keyframes carregando { from { left: -35%; } to { left: 100%; } }
@media (prefers-reduced-motion: reduce) {
  .stApp[data-test-script-state="running"]::before { animation: none; left: 0; width: 100%; opacity: .7; } }
</style>""", unsafe_allow_html=True)


def rodape():
    st.markdown(
        f'<div class="rodape">Leads CNPJ {leads.VERSAO} · Desenvolvido por <b>Renan Streck Donato</b> · '
        f'<a href="{leads.REPO}" target="_blank">GitHub</a> · '
        '<a href="https://instagram.com/renanstreckdonato" target="_blank">Instagram</a> · '
        '<a href="https://site.renandonato.online" target="_blank">site.renandonato.online</a> · '
        f'<a href="{leads.REPO}/blob/main/TERMOS.md" target="_blank">Termos de uso</a></div>',
        unsafe_allow_html=True)


# ---------- Configuração deste computador ----------
@st.cache_resource
def registro():
    return leads.iniciar_log()


LOG = registro()


def falha(msg):
    """Mostra o erro na tela e grava no registro, com o detalhe tecnico (chamar dentro do except)."""
    leads.log.exception(msg)
    st.error(msg)


CFG = Path.home() / ".leads-cnpj.json"
cfg = json.loads(CFG.read_text("utf-8-sig")) if CFG.exists() else {}  # o instalador grava com BOM


def salvar_cfg(**mudancas):
    cfg.update(mudancas)
    CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf-8")


st.markdown(f'<div class="marca">{LOGO}<div><b>Leads CNPJ</b><span>Empresas ativas com celular, '
            'direto dos dados abertos da Receita Federal</span></div></div>', unsafe_allow_html=True)

# ---------- Termos de uso: aceite antes do primeiro uso ----------
if cfg.get("termos") != leads.TERMOS_VERSAO:
    st.header("Antes de começar")
    with st.container(height=420, border=True):
        st.markdown((AQUI / "TERMOS.md").read_text("utf-8"))
    li = st.checkbox("Li e aceito os termos de uso")
    if st.button("Aceitar e continuar", type="primary", disabled=not li):
        salvar_cfg(termos=leads.TERMOS_VERSAO, termos_aceite=datetime.datetime.now().isoformat(timespec="seconds"))
        st.rerun()
    rodape()
    st.stop()

# ---------- Pasta de dados ----------
st.session_state.setdefault("pasta", cfg.get("dados", str(Path.home() / "leads-cnpj-dados")))


def escolher():
    escolhida = leads.escolher_pasta(st.session_state.pasta)
    if escolhida:
        st.session_state.pasta = str(Path(escolhida))


pasta = Path(st.session_state.pasta)
if str(pasta) != cfg.get("dados"):
    salvar_cfg(dados=str(pasta))
(pasta / "zips").mkdir(parents=True, exist_ok=True)


# ---------- Trabalho em segundo plano (download e preparo) ----------
# No Streamlit, qualquer clique recarrega a pagina e interromperia um trabalho de horas feito dentro dela.
@st.cache_resource
def tarefa():
    return {"rodando": False, "fim": False, "texto": "", "fracao": None, "erro": None, "log": [], "inicio": 0,
            "parar": False, "parado": False}


class Parado(Exception):
    pass


def avanca(t, **mudancas):
    """Atualiza o andamento e e o ponto onde o botao Parar interrompe o trabalho."""
    if t["parar"]:
        raise Parado
    t.update(mudancas)


def em_segundo_plano(trabalho):
    t = tarefa()
    if t["rodando"]:
        return
    t.update(rodando=True, fim=False, texto="Começando...", fracao=None, erro=None, log=[], inicio=time.time(),
             parar=False, parado=False)

    def alvo():
        try:
            trabalho(t)
        except Parado:  # downloads e preparo guardam o que ja fizeram: da para continuar depois
            t["parado"] = True
            leads.log.info("Parado pelo usuário")
        except Exception as e:  # mostra o motivo na tela em vez de sumir com a thread
            leads.log.exception("Erro no trabalho em segundo plano")
            t["erro"] = str(e)
        finally:
            t.update(rodando=False, fim=True)

    threading.Thread(target=alvo, daemon=True).start()


def duracao(seg):
    seg = int(seg)
    if seg < 60:
        return f"{seg} s"
    if seg < 3600:
        return f"{seg // 60} min"
    return f"{seg // 3600} h {seg % 3600 // 60:02d} min"


@st.fragment(run_every="2s")
def andamento():
    t = tarefa()
    if t["rodando"]:
        passou = time.time() - t["inicio"]
        tempo = f"Rodando há {duracao(passou)}"
        f = t["fracao"]
        if f is not None and f >= 0.02 and passou > 20:  # antes disso a estimativa pula demais
            tempo += f" · falta cerca de {duracao(passou * (1 - f) / f)}"
        if f is not None:
            st.progress(min(f, 1.0), text=f"**{f:.0%}** · {t['texto']}")
        else:
            st.info(t["texto"])
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        if t["parar"]:
            c1.caption(f"{tempo} · Parando: termina o passo atual, o que pode levar até alguns minutos.")
        else:
            c1.caption(tempo)
            if c2.button("Parar", width="stretch", help="Interrompe. O que já foi feito fica guardado."):
                t["parar"] = True
                st.rerun(scope="fragment")
        st.caption("Pode continuar usando a tela. Não feche a janela preta do programa.")
    elif t["fim"]:
        t["fim"] = False
        st.rerun()  # atualiza a tela inteira com a base nova


@st.cache_data(ttl=3600, show_spinner="Consultando a Receita...")
def remoto(caminho):
    return leads.meses() if caminho is None else leads.listar(caminho)


def gb(b):
    return f"{b / 1e9:.2f} GB" if b >= 1e8 else f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} KB"


def baixado(n, tam):
    return (pasta / "zips" / n).exists() and (pasta / "zips" / n).stat().st_size == tam


def baixar_todos(t, pasta, mes, escolha, arqs):
    # os pequenos primeiro: nomes de cidades e atividades chegam em segundos, nao depois de horas
    escolha = sorted(escolha, key=arqs.get)
    total, antes = sum(arqs[n] for n in escolha) or 1, 0
    for k, n in enumerate(escolha, 1):
        leads.baixar(pasta, mes, n, arqs[n], lambda f, n=n, k=k, antes=antes: avanca(t,
            fracao=(antes + f) / total,
            texto=f"Baixando {n} ({k} de {len(escolha)}) · {gb(antes + f)} de {gb(total)}"))
        antes += arqs[n]


t = tarefa()

O_QUE_FAZ = (
    "**O que o programa faz:** monta listas de empresas para prospecção a partir do cadastro público de CNPJ. "
    "Você filtra por estado, cidade, atividade, porte, MEI e data de abertura, e baixa um arquivo com nome, "
    "celular e e-mail, pronto para o Excel ou para o seu CRM.\n\n"
    "Só entram empresas com situação **Ativa** na Receita. CNPJs inativos (baixados, inaptos, suspensos ou nulos) não aparecem na busca nem nas listas; eles só são contados na aba Estatísticas.")

# ---------- Guia inicial: o que baixar, so na primeira vez ----------
if not cfg.get("guia"):
    st.header("Primeiros passos")
    st.markdown(O_QUE_FAZ)
    st.write("Para isso, o programa usa os dados abertos de CNPJ que a Receita Federal publica todo mês. "
             "Marque abaixo o que quer baixar; os que o programa usa já vêm marcados.")
    try:
        mes = remoto(None)[0]
        arqs = {n: tam for n, tam in remoto(mes) if tam}
    except Exception as e:
        falha(f"Não consegui falar com o site da Receita agora. Pule este passo e baixe depois na aba "
                 f"Base da Receita. ({e})")
        mes, arqs = None, {}
    marcados = []
    for nome, texto, usa in leads.CONJUNTOS:
        if not usa:
            continue
        arquivos = [n for n in arqs if leads.conjunto(n) == nome]
        tam = sum(arqs[n] for n in arquivos)
        rotulo = f"**{nome}** · {gb(tam)}" + (f" em {len(arquivos)} arquivos" if len(arquivos) > 1 else "")
        obrigatorio = nome == "Estabelecimentos"
        if st.checkbox(rotulo, value=bool(arquivos), disabled=obrigatorio or not arquivos, key=f"guia_{nome}"):
            marcados += [n for n in arquivos if not baixado(n, arqs[n])]
        st.caption(texto)
    with st.expander("Outros arquivos da Receita, que o programa não usa"):
        for nome, texto, usa in leads.CONJUNTOS:
            if not usa:
                st.markdown(f"**{nome}**: {texto}")
    st.info("O site da Receita é lento: a base completa ocupa alguns GB e pode levar horas. Você pode usar o "
            "programa enquanto baixa. Se a internet cair, clique em Baixar de novo na aba Base da Receita, "
            "que continua de onde parou.")
    total = sum(arqs[n] for n in marcados)
    st.subheader("Onde guardar os dados")
    st.write("Escolha uma pasta num disco com espaço. Ali ficam os arquivos da Receita, a base preparada, o "
             "histórico e os segmentos. Dá para trocar depois em Configurações.")
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    c1.text_input("Pasta de dados", key="pasta")
    c2.button("Escolher pasta…", on_click=escolher, width="stretch")
    livre = shutil.disk_usage(pasta).free
    # shortcut: o dobro do download cobre zip + parquet pelo que se viu nos testes; nao medido com a base completa
    (st.warning if livre < 2 * total else st.caption)(
        f"Espaço livre nesse disco: {gb(livre)}. Recomendado para o que está marcado: {gb(2 * total)}.")
    c1, c2 = st.columns([1, 3])
    if c1.button(f"Baixar {gb(total)} e começar" if marcados else "Começar", type="primary", width="stretch"):
        salvar_cfg(guia=True)
        if marcados:
            em_segundo_plano(lambda t: baixar_todos(t, pasta, mes, marcados, arqs))
        st.rerun()
    if marcados and c2.button("Pular, escolho depois"):
        salvar_cfg(guia=True)
        st.rerun()
    rodape()
    st.stop()

prontos = list((pasta / "base").glob("estabele_*.parquet"))
falta = leads.pendentes(pasta)

# ---------- Aviso de versão nova ----------
@st.cache_data(ttl=3600, show_spinner=False)
def versao_remota():
    return leads.versao_remota()


def atualizar_agora(chave):
    if st.button(f"Atualizar para {nova} e reiniciar", type="primary", disabled=t["rodando"], key=chave):
        try:
            with st.spinner("Baixando e instalando a versão nova...", show_time=True):
                leads.atualizar(AQUI)
            leads.reiniciar(AQUI / "app.py", st.get_option("server.port"))
            st.success("Atualizado. O programa vai reiniciar e esta página volta sozinha em alguns segundos.")
        except Exception as e:
            falha(f"Não consegui atualizar: {e}")
    if t["rodando"]:
        st.caption("Para atualizar agora, clique em **Parar** no andamento abaixo. O que já foi baixado ou "
                   "preparado fica guardado e continua depois.")


git = (AQUI / ".git").exists()  # instalado com git: atualiza com git pull
nova = None if git else versao_remota()
if nova:
    with st.container(border=True):
        st.markdown(f"**Versão {nova} disponível.** Você está na {leads.VERSAO}. "
                    f"[Veja o que mudou]({leads.REPO}/commits/main). Seus dados e configurações são mantidos.")
        atualizar_agora("atualizar_topo")

# ---------- Faixa de situação: base, pasta e andamento ----------
if prontos:
    data = datetime.date.fromtimestamp(max(f.stat().st_mtime for f in prontos))
    msg = f"Base pronta, preparada em {data:%d/%m/%Y}."
    if falta and not t["rodando"]:
        msg += f" {len(falta)} arquivo(s) esperando preparo na aba Base da Receita."
    st.success(msg)
else:
    st.warning("Ainda sem base. Comece pela aba **Base da Receita**.")
andamento()
if t["erro"]:
    st.error(t["erro"])
if t["parado"] and not t["rodando"]:
    st.info("Parado. O que já foi baixado ou preparado ficou guardado: na aba **Base da Receita**, clique em "
            "**Baixar** ou **Preparar** para continuar de onde parou.")
avisos = [m for m in t["log"] if "ignorad" in m]
if avisos and not t["rodando"]:
    st.warning("\n\n".join(avisos))

abas = ["Buscar empresas", "Estatísticas", "Base da Receita", "Histórico", "Configurações", "Ajuda"]
if not prontos:
    abas.insert(0, abas.pop(2))  # sem base, a primeira coisa a fazer é baixar
tab = dict(zip(abas, st.tabs(abas)))


# ---------- Aba: Base da Receita ----------
with tab["Base da Receita"]:
    sem_nome = [n for t_, n in (("municipio", "Municipios"), ("cnae", "Cnaes"))
                if not any((pasta / "base").glob(f"{t_}_*.parquet"))]
    if prontos and sem_nome:
        st.warning(f"Falta {' e '.join(sem_nome)}: sem esse arquivo, os filtros mostram códigos em vez de nomes. "
                   "Baixe e prepare abaixo.")
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.subheader("Baixar arquivos da Receita")

        try:
            mes = st.selectbox("Mês", remoto(None), help="O mês mais recente já traz todas as empresas ativas.")
            arqs = {n: tam for n, tam in remoto(mes) if tam}
        except Exception as e:
            falha(f"Não consegui falar com o site da Receita agora. Tente de novo mais tarde. ({e})")
            mes, arqs = None, {}
        tem = lambda n: baixado(n, arqs[n])
        escolha = st.multiselect("Arquivos", list(arqs), [n for n in arqs if leads._tipo(n) and not tem(n)],
                                 format_func=lambda n: f"{n} · {gb(arqs[n])}" + (" · já baixado" if tem(n) else ""),
                                 placeholder="Escolha os arquivos", help="Os arquivos necessários já vêm marcados.")

        if st.button(f"Baixar {gb(sum(arqs[n] for n in escolha))}" if escolha else "Baixar",
                     disabled=not escolha or t["rodando"], type="primary"):
            em_segundo_plano(lambda t, escolha=escolha, mes=mes, arqs=arqs: baixar_todos(t, pasta, mes, escolha, arqs))
            st.rerun()
    with c2:
        st.subheader("Preparar a base")
        st.write("Depois do download, a base precisa ser preparada. Leva alguns minutos por arquivo.")

        def preparar(t, pasta=pasta):
            def aviso(m):
                t["log"].append(m)
                t["texto"] = m
            leads.preparar(pasta, aviso=aviso, progresso=lambda f: avanca(t, fracao=f))

        if st.button(f"Preparar {len(falta)} arquivo(s)" if falta else "Preparar base", type="primary",
                     disabled=not falta or t["rodando"]):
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


# ---------- Aba: Configurações ----------
with tab["Configurações"]:
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("Pasta de dados")
        st.text_input("Pasta de dados", key="pasta", label_visibility="collapsed",
                      help="Onde ficam a base da Receita, o histórico e os segmentos.")
        st.button("Escolher pasta…", on_click=escolher)
    with c2:
        st.subheader("Atualizar o programa")
        if git:
            st.caption(f"Versão {leads.VERSAO}. Instalado com git: atualize com git pull.")
        elif nova:
            st.write(f"Você tem a versão {leads.VERSAO}. A versão {nova} já está disponível.")
            atualizar_agora("atualizar_config")
        else:
            st.success(f"Você está na versão mais recente ({leads.VERSAO}).")
            if st.button("Procurar de novo"):
                versao_remota.clear()
                st.rerun()

    st.subheader("Limpar")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("**Apagar a base e baixar de novo**")
        st.write("Apaga os arquivos baixados e a base preparada. Útil se algo deu errado ou para liberar espaço. "
                 "O histórico de exportações e os segmentos salvos continuam.")
        certeza = st.checkbox("Entendo que vou precisar baixar e preparar tudo de novo", key="certeza_base")
        if st.button("Apagar a base", disabled=not certeza or t["rodando"]):
            try:
                with st.spinner("Apagando os arquivos...", show_time=True):
                    leads.apagar_base(pasta)
                st.cache_data.clear()
                st.session_state.pop("df", None)
                st.rerun()
            except OSError as e:
                falha(f"Não consegui apagar: {e}. Feche outros programas que estejam usando a pasta e tente de novo.")
    with c2:
        st.markdown("**Zerar o programa**")
        st.write("Deixa o programa como recém-instalado: apaga a base, os downloads, o histórico, os segmentos "
                 "e as configurações. Na próxima tela, você aceita os termos e vê o guia inicial de novo.")
        certeza = st.checkbox("Entendo que vou perder o histórico e os segmentos salvos", key="certeza_zerar")
        if st.button("Zerar o programa", disabled=not certeza or t["rodando"]):
            try:
                with st.spinner("Apagando os arquivos...", show_time=True):
                    leads.zerar(pasta)
                CFG.unlink(missing_ok=True)
                st.cache_data.clear()
                st.session_state.clear()
                st.rerun()
            except OSError as e:
                falha(f"Não consegui apagar: {e}. Feche outros programas que estejam usando a pasta e tente de novo.")
    st.subheader("Registro de atividades")
    st.write("O que o programa fez e os erros que encontrou, com o detalhe técnico. Se algo der errado, baixe "
             f"o registro e mande junto ao [pedir ajuda]({leads.REPO}/issues). Ele não guarda dados das empresas.")
    texto = LOG.read_text("utf-8", errors="replace") if LOG.exists() else ""
    st.code("\n".join(texto.splitlines()[-300:]) or "Nada registrado ainda.", language=None, height=320,
            wrap_lines=True)
    c1, c2, c3 = st.columns([2, 2, 3])
    c1.download_button("Baixar o registro", texto, file_name="leads-cnpj-registro.txt", width="stretch")
    if c2.button("Limpar o registro", width="stretch"):
        LOG.write_text("", "utf-8")
        st.rerun()
    c3.caption(f"Arquivo: {LOG}")

    if st.button("Ver o guia inicial de novo"):
        salvar_cfg(guia=False)
        st.rerun()


# ---------- Aba: Ajuda ----------
with tab["Ajuda"]:
    st.markdown(O_QUE_FAZ)
    st.markdown(f"""
**Primeira vez**

1. Na aba **Base da Receita**, clique em **Baixar** e depois em **Preparar**. Só precisa fazer uma vez por mês.
2. Na aba **Buscar empresas**, escolha o estado, a cidade e a atividade, e clique em **Buscar**.
3. Confira a lista e clique em **Baixar lista de contatos**. O arquivo abre no Excel e entra em qualquer CRM.

Cada lead baixado vai para o **Histórico** e não aparece de novo nas próximas buscas.

Em **Configurações** você troca a pasta de dados, atualiza o programa, apaga a base para baixar de novo, zera tudo ou revê o guia inicial.
A aba **Estatísticas** mostra um retrato das empresas da base: abertas, baixadas, porte e MEI.

**Importar na [Prosa](https://prosa.cloud)**

1. Abra **Atendimento › Contatos › Importação Inteligente** e envie o arquivo `leads_cnpj_contatos.csv`.
2. Clique em **Próximo** duas vezes. Em cada coluna, menos *numero*, troque **Sempre atualizar** por
   **Apenas se vazio no sistema**, para não apagar dados de contatos que já existem.
3. Em **Etiquetas**, escolha a etiqueta da campanha, marque **Adicionar as etiquetas às existentes** e clique em
   **Importar**.

**Uso responsável**

Use a lista só para contato profissional, identifique-se e pare quando pedirem. MEI é pessoa física: ali a LGPD
vale por inteiro. Não faça disparo em massa no WhatsApp para quem nunca falou com você.
Leia os [termos de uso]({leads.REPO}/blob/main/TERMOS.md).
""")

if prontos:
    @st.cache_data(show_spinner=False)
    def opcoes(p, _versao):
        return leads.opcoes(p)

    versao_base = max(f.stat().st_mtime for f in (pasta / "base").glob("*.parquet"))
    with st.spinner("Carregando estados, cidades e atividades...", show_time=True):
        locais, cnaes = opcoes(str(pasta), versao_base)
    mun_todos = {f"{n} ({uf})": cod for uf, cod, n in locais}
    rot_cnae = {f"{d} ({c})": c for c, d in cnaes}


# ---------- Aba: Estatísticas ----------
@st.cache_data(show_spinner=False)
def estatisticas(p, ufs, municipios, _versao):
    return leads.estatisticas(p, ufs, municipios)


def barras(df, campo, titulo):
    """Barras horizontais de uma serie so, da maior para a menor, com o numero no fim."""
    base = alt.Chart(df).encode(y=alt.Y(f"{campo}:N", sort="-x", title=None),
                                x=alt.X("n:Q", title=titulo, axis=alt.Axis(format=",d", grid=False)),
                                tooltip=[alt.Tooltip(f"{campo}:N", title=" "), alt.Tooltip("n:Q", format=",d", title="Total")])
    grafico = (base.mark_bar(color=AZUL, cornerRadiusEnd=4, height={"band": 0.7})
               + base.mark_text(align="left", dx=4, color="#1E2A30").encode(text=alt.Text("n:Q", format=",d")))
    st.altair_chart(grafico.properties(height=max(120, 34 * len(df))).configure_view(stroke=None), width="stretch")


with tab["Estatísticas"]:
    if not prontos:
        st.info("Primeiro baixe e prepare a base na aba **Base da Receita**.")
    else:
        f1, f2 = st.columns(2)
        e_ufs = f1.multiselect("Estado (UF)", sorted({l[0] for l in locais}), key="e_ufs",
                               placeholder="Brasil inteiro")
        e_mun = f2.multiselect("Cidade", [m for m in sorted(mun_todos) if m[-3:-1] in e_ufs], key="e_mun",
                               disabled=not e_ufs, placeholder="Todas as cidades do estado")
        try:
            with st.spinner("Calculando as estatísticas... na base completa pode levar alguns segundos.", show_time=True):
                est = estatisticas(str(pasta), tuple(e_ufs), tuple(mun_todos[m] for m in e_mun), versao_base)
        except Exception as e:
            falha(f"Não consegui calcular: {e}")
            est = None
        if est:
            num = lambda v: f"{int(v):,}".replace(",", ".")
            j = est["janelas"].iloc[0]
            sit = dict(zip(est["situacao"].situacao, est["situacao"].n)) if "situacao" in est else {}
            k = st.columns(5)
            k[0].metric("Empresas ativas", num(j.ativas))
            k[1].metric("Abertas nos últimos 30 dias", num(j.d30))
            k[2].metric("Abertas em 12 meses", num(j.d365))
            if sit:
                k[3].metric("Baixadas (extintas)", num(sit.get("08", 0)), help="Total na base, de todos os anos.")
                k[4].metric("Inativas", num(sum(sit.get(c, 0) for c in ("03", "04", "01"))),
                            help="Suspensas, inaptas e nulas: existem no cadastro, mas não estão ativas.")
            else:
                st.info("Para ver baixadas e inativas, prepare a base de novo na aba **Base da Receita**.")

            g1, g2 = st.columns(2, gap="large")
            with g1:
                if "mensal" in est and not est["mensal"].empty:
                    st.subheader("Abertas e baixadas por mês")
                    m = est["mensal"].rename(columns={"abertas": "Abertas", "baixadas": "Baixadas"}) \
                        .melt("mes", var_name="Movimento", value_name="n")
                    linha = alt.Chart(m).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=40)).encode(
                        x=alt.X("yearmonth(mes):T", title=None, axis=alt.Axis(format="%m/%Y", grid=False)),
                        y=alt.Y("n:Q", title=None, axis=alt.Axis(format=",d", tickMinStep=1)),
                        color=alt.Color("Movimento:N", scale=alt.Scale(domain=["Abertas", "Baixadas"],
                                                                         range=[AZUL, LARANJA]),
                                        legend=alt.Legend(orient="top", title=None)),
                        tooltip=[alt.Tooltip("yearmonth(mes):T", title="Mês", format="%m/%Y"), "Movimento:N",
                                 alt.Tooltip("n:Q", format=",d", title="Empresas")])
                    st.altair_chart(linha.properties(height=300).configure_view(stroke=None), width="stretch")
                if sit:
                    st.subheader("Situação no cadastro")
                    barras(est["situacao"].assign(situacao=est["situacao"].situacao.map(leads.SITUACOES)
                                                  .fillna("Outra")), "situacao", "Estabelecimentos")
            with g2:
                if "mei" in est:
                    st.subheader("MEI")
                    mei = dict(zip(est["mei"].mei, est["mei"].n))
                    tot = max(1, sum(mei.values()))
                    c = st.columns(2)
                    c[0].metric("MEI", num(mei.get(True, 0)), f"{100 * mei.get(True, 0) / tot:.0f}% das ativas",
                                delta_color="off", delta_arrow="off")
                    c[1].metric("Não MEI", num(mei.get(False, 0)), f"{100 * mei.get(False, 0) / tot:.0f}% das ativas",
                                delta_color="off", delta_arrow="off")
                if "porte" in est:
                    st.subheader("Porte das empresas ativas")
                    barras(est["porte"].assign(porte=est["porte"].porte.map(leads.PORTES).fillna("Não informado"))
                           .groupby("porte", as_index=False).n.sum(), "porte", "Empresas")
                st.subheader("Atividades mais comuns")
                barras(est["cnae"], "atividade", "Empresas ativas")
            with st.expander("Ver os números em tabela"):
                for nome, df in est.items():
                    st.caption(nome)
                    st.dataframe(df, hide_index=True)


# ---------- Aba: Buscar empresas ----------
with tab["Buscar empresas"]:
    if not prontos:
        st.info("Primeiro baixe e prepare a base na aba **Base da Receita**.")
    else:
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

        def adicionar_atividades():
            achadas = [r for r in rot_cnae if rot_cnae[r] in leads.achar_atividades(cnaes, st.session_state.cnae_txt)]
            st.session_state.f_cnae = list(dict.fromkeys(st.session_state.f_cnae + achadas))
            st.session_state.cnae_txt = ""

        # filtros em cima, resultado embaixo na largura toda; no celular as colunas empilham sozinhas
        c1, c2, c3 = st.columns([1, 1, 2])
        c1.selectbox("Segmento salvo", [PERSONALIZADO, *segs], key="seg", on_change=carregar,
                     help="Segmentos salvos preenchem os filtros sozinhos.")
        ufs = c2.multiselect("Estado (UF)", sorted(OPCOES["f_ufs"]), key="f_ufs", placeholder="Escolha o estado")
        municipios = c3.multiselect("Cidade", [m for m in sorted(mun_todos) if m[-3:-1] in ufs], key="f_mun",
                                    disabled=not ufs, placeholder="Todas as cidades do estado",
                                    help="Escolha o estado primeiro. Vazio = o estado inteiro.")

        c1, cb, c2 = st.columns([2, 1, 5], vertical_alignment="bottom")
        with c1:
            txt = st.text_input("Procurar atividade por palavra", key="cnae_txt", placeholder="odonto, dentist",
                                help="Acha todas as atividades com essa palavra, com ou sem acento. Separe por "
                                     "vírgula para juntar várias (ex.: restaurante, lanchonete, bar). "
                                     "Também aceita o código CNAE.")
        achadas = leads.achar_atividades(cnaes, txt) if txt.strip() else []
        cb.button(f"Adicionar {len(achadas)}" if txt.strip() else "Adicionar", width="stretch",
                  on_click=adicionar_atividades, disabled=not achadas)
        cnae_sel = c2.multiselect(f"Atividades da empresa ({len(st.session_state.f_cnae)} escolhida(s))",
                                  list(rot_cnae), key="f_cnae",
                                  placeholder="Escolha uma ou várias, ou procure por palavra ao lado")
        if txt.strip():
            nomes = [d for c, d in cnaes if c in achadas]
            st.caption(f"{len(achadas)} atividade(s) com “{txt.strip()}”: " + ("; ".join(nomes[:12]) +
                       (f" e mais {len(nomes) - 12}" if len(nomes) > 12 else "") if nomes else "nenhuma. Tente outra palavra."))

        with st.expander("Mais filtros"):
            m1, m2, m3 = st.columns(3, gap="large")
            with m1:
                portes = st.multiselect("Porte", list(leads.PORTES), format_func=leads.PORTES.get, key="f_portes",
                                        placeholder="Todos os portes")
                mei = st.radio("MEI", ["Todos", "Só MEI", "Sem MEI"], horizontal=True, key="f_mei")
                cnae_sec = st.checkbox("Incluir quem tem a atividade como secundária", key="f_cnae_sec")
            with m2:
                novas = st.checkbox("Só empresas abertas recentemente", key="f_novas")
                dias = st.number_input("Abertas nos últimos (dias)", 1, 3650, key="f_dias", disabled=not novas)
                so_matriz = st.checkbox("Só matriz", key="f_matriz")
                so_email = st.checkbox("Só com e-mail", key="f_email")
            with m3:
                max_rep = st.number_input("Descartar celular usado por mais de N empresas", 1, 50, key="f_rep",
                                          help="Corta telefone de contador, que aparece em muitas empresas.")
                nome_seg = st.text_input("Salvar estes filtros como segmento", placeholder="Ex.: Clínicas em São Borja")
                if st.button("Salvar segmento", disabled=not nome_seg.strip()):
                    leads.salvar_segmento(pasta, nome_seg, {k: st.session_state[k] for k in PADRAO})
                    st.toast(f"Segmento “{nome_seg.strip()}” salvo.")

        c1, c2, c3 = st.columns([1, 1, 1], vertical_alignment="bottom")
        ocultar = c1.checkbox("Ocultar leads que já baixei", True)
        lote = c2.number_input("Quantos leads por vez (0 = todos)", 0, 1_000_000, 0, step=100,
                               help="Traz no máximo essa quantidade. Depois de baixar, busque de novo para "
                                    "receber os próximos.")
        filtros_atuais = {k: st.session_state[k] for k in PADRAO}
        buscar = c3.button("Buscar", type="primary", width="stretch", disabled=t["rodando"],
                           help="Espere o download ou o preparo terminar." if t["rodando"] else None)
        st.divider()

        # a frase resume a busca: o que foi escolhido aparece grifado
        grifo = lambda itens: " e ".join(f"<mark>{html.escape(i)}</mark>" for i in itens)
        ativ = [c.rsplit(" (", 1)[0] for c in cnae_sel]
        if len(ativ) > 3:  # com muitas atividades a frase viraria um paragrafo
            ativ = ativ[:2] + [f"mais {len(ativ) - 2} atividades"]
        onde = list(municipios) or ufs
        if ativ or onde:
            frase = (f"Empresas de {grifo(ativ)}" if ativ else "Empresas") + (f" em {grifo(onde)}" if onde else "")
        else:
            frase = '<span class="vazio">Escolha o estado e as atividades acima.</span>'
        st.markdown(f'<div class="busca">{frase}</div>', unsafe_allow_html=True)
        st.caption("Só empresas ativas. CNPJs baixados, inaptos, suspensos ou nulos ficam de fora.")

        if buscar:
            if not (ufs or cnae_sel):
                st.warning("Escolha ao menos um estado ou uma atividade; sem filtro a lista teria milhões de linhas.")
            else:
                try:
                    with st.spinner("Buscando empresas... na base completa pode levar alguns segundos.", show_time=True):
                        inicio = time.time()
                        st.session_state.df = leads.consultar(
                            pasta, ufs, [mun_todos[m] for m in municipios], [rot_cnae[c] for c in cnae_sel],
                            cnae_sec, portes, {"Todos": None, "Só MEI": True, "Sem MEI": False}[mei],
                            datetime.date.today() - datetime.timedelta(days=int(dias)) if novas else None,
                            so_matriz, so_email, max_rep, limite=lote or None, ocultar_exportados=ocultar)
                    leads.log.info("Busca (estados %s, %d cidade(s), %d atividade(s)): %d leads em %.1f s", ufs,
                                   len(municipios), len(cnae_sel), len(st.session_state.df), time.time() - inicio)
                    st.session_state.busca = {
                        "segmento": st.session_state.seg if st.session_state.seg in segs else "",
                        "filtros": filtros_atuais}
                    # gerados uma vez aqui: os botoes de download recebem o arquivo pronto a cada clique
                    df = st.session_state.df
                    st.session_state.csv = (leads.csv_prosa(df), leads.csv_conferencia(df))
                    st.session_state.pop("baixou", None)
                except Exception as e:
                    falha(f"Não consegui buscar: {e}")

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
                               "text/csv", type="primary", disabled=df.empty, on_click=registrar, width="stretch",
                               help="Guarda estes leads no histórico; eles não aparecem de novo nas próximas buscas.")
            d2.download_button("Baixar planilha de conferência", st.session_state.csv[1],
                               "leads_cnpj_conferencia.csv", "text/csv", disabled=df.empty, width="stretch",
                               help="Com CNPJ, cidade e CNAE. Não entra no histórico.")
            if st.session_state.get("baixou"):
                st.success(f"{len(df)} leads guardados no histórico. O arquivo está na sua pasta Downloads. "
                           "Para importar na Prosa, veja a aba **Ajuda**.")

rodape()
