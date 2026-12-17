# Leads CNPJ — manual de uso

O Leads CNPJ monta listas de empresas ativas, com celular, a partir dos dados abertos da Receita Federal, e entrega um CSV pronto para abrir no Excel ou importar no seu CRM.

Só entram empresas com situação **Ativa** na Receita. CNPJs inativos (baixados, inaptos, suspensos ou nulos) não aparecem na busca nem nas listas; eles só são contados na aba Estatísticas.

## Instalar (uma vez só)

1. Baixe o projeto em **Code › Download ZIP** na página do GitHub e descompacte em um lugar fácil de achar, como Documentos.
2. Dê dois cliques em `iniciar.bat`.
3. Se aparecer o aviso de que o Python não está instalado, aperte uma tecla para instalar, feche a janela e abra o `iniciar.bat` de novo. Se não der certo, ele abre o site do Python: instale com as opções padrão.

Ou use o instalador de uma linha descrito no README, que faz tudo isso numa janela com as etapas.
4. Na primeira vez o programa leva alguns minutos para se preparar. Depois ele abre sozinho no navegador.

Sempre que quiser usar, abra o `iniciar.bat`. A janela preta precisa ficar aberta enquanto você usa; para encerrar, feche essa janela.

**No Linux:** rode no terminal `curl -fsSL https://raw.githubusercontent.com/renanstreckdonato/leads-cnpj/main/instalar.sh | bash` e abra **Leads CNPJ** pelo menu de aplicativos. O terminal que abre junto faz o papel da janela preta. Detalhes no README.

## Configurar

Na primeira vez, o programa mostra os [termos de uso](TERMOS.md). Leia e aceite para continuar.

Em seguida vem o **guia inicial**, só na primeira vez. Ele explica o que tem em cada conjunto de dados da Receita e deixa marcar o que baixar:

| Conjunto | O que tem | Precisa? |
|---|---|---|
| Estabelecimentos | CNPJ, nome fantasia, situação, data de abertura, atividade, endereço, telefones e e-mail | Sim, é de onde saem os leads |
| Empresas | Razão social, porte, natureza jurídica, capital social | Para filtrar por porte |
| Simples | Optantes do Simples Nacional e MEI | Para filtrar MEI |
| Municipios | Nomes das cidades | Para ver cidades pelo nome |
| Cnaes | Nomes das atividades | Para ver atividades pelo nome |
| Socios, Naturezas, Qualificacoes, Motivos, Paises | Sócios e tabelas de códigos | Não: o programa não usa |

No fim do guia, escolha a **pasta de dados**, de preferência num disco com espaço. O guia mostra o espaço livre e quanto é recomendado para o que você marcou.

A tela tem seis abas: **Buscar empresas**, **Estatísticas**, **Base da Receita**, **Histórico**, **Configurações** e **Ajuda**.

## Configurações

- **Pasta de dados**: onde ficam a base da Receita, o histórico e os segmentos salvos. Use **Escolher pasta…** para trocar, por exemplo, para um disco com mais espaço.
- **Atualizar o programa**: quando sai uma versão nova, um aviso aparece no alto da tela ao abrir o programa, com o botão **Atualizar e reiniciar** (o mesmo botão fica aqui). O programa baixa a versão nova, reinicia e a página volta sozinha. Seus dados não são tocados.
- **Apagar a base e baixar de novo**: apaga os downloads e a base preparada. O histórico e os segmentos continuam.
- **Zerar o programa**: deixa como recém-instalado, sem base, histórico, segmentos nem configurações.
- **Registro de atividades**: o que o programa fez e os erros, com o detalhe técnico. Se algo der errado, use **Baixar o registro** e mande o arquivo junto ao pedir ajuda. Ele não guarda dados das empresas.
- **Ver o guia inicial de novo**.

## Passo 1: Base da Receita

A base é a lista de empresas. Baixe sempre o mês mais recente: ele já traz todas as empresas ativas, não só as novas.

Na aba **Base da Receita**, clique em **Baixar** e depois em **Preparar**. Os arquivos pequenos (nomes de cidades e atividades) vêm primeiro. O site da Receita é lento e o download completo pode levar horas. Você pode continuar usando a tela enquanto isso; o andamento aparece no alto da tela. Se a internet cair, clique em **Baixar** de novo que ele continua de onde parou.

Quando aparecer "Base pronta" em verde, pode seguir.

## Passo 2: Escolher quem você quer encontrar

Na aba **Buscar empresas**, à esquerda:

- escolha um **segmento salvo** e os filtros se preenchem sozinhos, ou
- escolha estado, cidade e atividades. Dá para escolher várias atividades. O jeito mais rápido é **Procurar atividade por palavra**: digite `odonto` (com ou sem acento) e clique em **Adicionar** para incluir todas as atividades com essa palavra. Separe por vírgula para juntar várias de uma vez, como `restaurante, lanchonete, bar`. Também aceita o código CNAE.

Em **Mais filtros** dá para pedir só empresas abertas recentemente, só MEI, só com e-mail, e salvar os filtros atuais como um segmento.

A frase grande à direita resume o que você está buscando.

## Passo 3: Buscar e baixar

1. Clique em **Buscar** e confira a quantidade. A tabela mostra 50 por página; use o campo **Página** para ver as demais.
2. Clique em **Baixar lista de contatos**. O arquivo vai para a pasta Downloads.

Ao baixar, esses leads vão para o **Histórico** e não aparecem mais nas próximas buscas. Por isso, só baixe o que você realmente vai usar.

Para trabalhar aos poucos, preencha **Quantos leads por vez** (por exemplo 200): cada busca traz no máximo essa quantidade, e depois de baixar é só buscar de novo para receber os próximos.

A **planilha de conferência** serve só para olhar os dados (CNPJ, cidade, atividade) e não entra no histórico.

## Estatísticas

A aba **Estatísticas** mostra um retrato das empresas da base, do Brasil inteiro ou de um estado ou cidade: empresas ativas, abertas nos últimos 30 dias e em 12 meses, baixadas (extintas), inativas, abertas e baixadas por mês, porte, MEI e as atividades mais comuns.

Se a base foi preparada numa versão antiga do programa, ele pede para preparar de novo para mostrar baixadas e inativas.

## Passo 4: Importar

O arquivo `leads_cnpj_contatos.csv` abre no Excel e pode ser importado em qualquer CRM ou ferramenta de atendimento. As colunas são `nome;numero;email;cpf;dataNascimento;primeiroNome;ultimoNome;Empresa`; CPF e data de nascimento saem sempre vazios.

Na [Prosa](https://prosa.cloud), o layout já é o da Importação Inteligente. O passo a passo está na aba **Ajuda** do programa.

## Cuidados

- Os dados são de empresas, mas MEI é pessoa física: use só para contato profissional e respeite quem pedir para não receber mais mensagens.
- Muitos cadastros têm o telefone do contador. O programa já descarta celulares que aparecem em várias empresas, mas alguns ainda passam.
- Não envie mensagem em massa pelo WhatsApp para quem nunca falou com a empresa: isso pode bloquear o número.

## Problemas comuns

| O que aparece | O que fazer |
|---|---|
| "Não consegui falar com o site da Receita" | O site está fora do ar ou a internet caiu. Tente mais tarde. |
| "O layout não bate com o esperado" | A Receita mudou o arquivo. Abra um chamado no GitHub do projeto. |
| A busca não traz ninguém | Tire filtros, ou desmarque "Ocultar leads que já exportei" para conferir. |
| Quer interromper um download ou preparo | Clique em **Parar** embaixo da barra de andamento. O que já foi feito fica guardado; clique em **Baixar** ou **Preparar** para continuar. |
| Quer recomeçar do zero | Em **Configurações**, use **Apagar a base** (mantém histórico e segmentos) ou **Zerar o programa** (apaga tudo). |
| Cidades aparecem como número | Falta o arquivo **Municipios**. Baixe e prepare na aba **Base da Receita**. |
| A janela preta fechou sozinha | Abra o `iniciar.bat` de novo. Se repetir, tire uma foto e abra um chamado no GitHub do projeto. |
