# Leads CNPJ — manual de uso

O Leads CNPJ monta listas de empresas ativas, com celular, a partir dos dados abertos da Receita Federal, e entrega um CSV pronto para abrir no Excel ou importar no seu CRM.

## Instalar (uma vez só)

1. Baixe o projeto em **Code › Download ZIP** na página do GitHub e descompacte em um lugar fácil de achar, como Documentos.
2. Dê dois cliques em `iniciar.bat`.
3. Se aparecer o aviso de que o Python não está instalado, aperte uma tecla para instalar, feche a janela e abra o `iniciar.bat` de novo.
4. Na primeira vez o programa leva alguns minutos para se preparar. Depois ele abre sozinho no navegador.

Sempre que quiser usar, abra o `iniciar.bat`. A janela preta precisa ficar aberta enquanto você usa; para encerrar, feche essa janela.

## Configurar (lado esquerdo da tela)

- **Pasta de dados**: onde ficam a base da Receita, o histórico e os segmentos salvos. Não precisa mudar.

## Passo 1 — Base da Receita

A base é a lista de empresas. Ela muda uma vez por mês.

Abra "Baixar arquivos da Receita", clique em "Baixar selecionados" e depois em "Preparar base". O site da Receita é lento e isso pode levar horas. Se cair, clique de novo que ele continua.

Quando aparecer "Base pronta" em verde, pode seguir.

## Passo 2 — Quem você quer encontrar

- Escolha um **segmento salvo** e os filtros se preenchem sozinhos, ou
- monte os filtros: estado, cidade e atividade da empresa. Em atividade, digite parte do nome (por exemplo `odontol`, `imobili`, `restaurante`).

Em "Mais filtros" dá para pedir só empresas abertas recentemente, só MEI, só com e-mail, e salvar os filtros atuais como um novo segmento.

## Passo 3 — Buscar e baixar

1. Clique em **Buscar** e confira a quantidade. A tabela mostra 50 por página; use o campo **Página** para ver as demais.
2. Clique em **Baixar lista de contatos (CSV)**. O arquivo vai para a pasta Downloads.

Ao baixar, esses leads vão para o histórico e não aparecem mais nas próximas buscas. Por isso, só baixe o que você realmente vai usar.

Para trabalhar aos poucos, preencha **Tamanho do lote** (por exemplo 200): cada busca traz no máximo essa quantidade, e depois de baixar é só buscar de novo para receber o próximo lote.

A "planilha de conferência" serve só para olhar os dados (CNPJ, cidade, atividade) e não entra no histórico.

## Passo 4 — Importar

O arquivo `leads_cnpj_contatos.csv` abre no Excel e pode ser importado em qualquer CRM ou ferramenta de atendimento. As colunas são `nome;numero;email;cpf;dataNascimento;primeiroNome;ultimoNome;Empresa`; CPF e data de nascimento saem sempre vazios.

Na [Prosa](https://prosa.cloud), o layout já é o da Importação Inteligente:

1. Na Prosa, abra **Atendimento › Contatos** e clique em **Importação Inteligente**.
2. Envie o arquivo `leads_cnpj_contatos.csv` e clique em **Próximo** duas vezes.
3. Em cada coluna, menos *numero*, troque **Sempre atualizar** por **Apenas se vazio no sistema**. Assim a importação não apaga dados de contatos que já existem.
4. Em **Etiquetas**, escolha a etiqueta da campanha e marque **Adicionar as etiquetas às existentes**.
5. Clique em **Importar**. Em listas grandes a tela pode voltar sem aviso; aguarde alguns minutos e confira a contagem em Contatos.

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
| A janela preta fechou sozinha | Abra o `iniciar.bat` de novo. Se repetir, tire uma foto e abra um chamado no GitHub do projeto. |
