# Como contribuir

Contribuições são bem-vindas: correção de erro, melhoria de texto, filtro novo, suporte a outro CRM.

## Relatar um problema

Abra uma [issue](https://github.com/renanstreckdonato/leads-cnpj/issues) contando o que você fez, o que esperava e o que apareceu. Se for erro, cole a mensagem ou uma foto da tela. Não inclua dados de empresas ou pessoas reais.

## Enviar uma mudança

1. Faça um fork e crie um branch a partir do `main`.
2. Instale e rode os testes:
   ```
   pip install -r requirements.txt
   python teste.py
   ```
3. Faça a mudança. Se mexer na lógica (`leads.py`), acrescente uma verificação no `teste.py`.
4. Abra um pull request explicando o que mudou e por quê.

## Combinados do projeto

- **Simples primeiro.** A lógica fica em `leads.py`, a tela em `app.py`. Evite dependências novas.
- **Windows é o alvo.** O programa é usado por quem não é técnico, com dois cliques no `iniciar.bat`.
- **Privacidade.** O projeto não exporta CPF nem dados de sócios, e isso não muda. Dados de teste são sempre fictícios.
- **Textos em português**, sem jargão na tela.
