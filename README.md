# Editor de Vídeos com IA

![Editor de Vídeos com IA](assets/banner.svg)

Editor de vídeo programático orientado por agentes para montagem, revisão e automação de cortes.

> **Status:** estrutura inicial e desenho do projeto em desenvolvimento. Este repositório ainda não deve ser tratado como ferramenta pronta para produção.

## Objetivo

Construir uma solução pequena, testável e documentada, evoluindo por entregas verificáveis em vez de promessas genéricas.

## Escopo planejado

- Timeline programável, tarefas de agentes, prévia e exportação.
- Interface simples, mensagens de erro claras e configuração por arquivo de exemplo.
- Testes automatizados para o comportamento principal.
- Documentação de instalação, uso, limites e decisões técnicas.

## Stack planejada

- Python 3.11+
- Git e GitHub para versionamento e revisão

## Estrutura

```text
.
├── docs/
│   └── architecture.md
├── src/
├── tests/
├── .gitignore
├── LICENSE
└── README.md
```

## Instalação e uso

A instalação executável será publicada junto do primeiro MVP. Até lá, use `docs/architecture.md` como referência do desenho e acompanhe o roadmap abaixo.

```bash
git clone https://github.com/AllisonGrativol/editor-de-videos-com-ia.git
cd editor-de-videos-com-ia
```

## Roadmap

- [ ] Definir o menor caso de uso funcional
- [ ] Implementar o núcleo com testes
- [ ] Adicionar exemplo reproduzível de uso
- [ ] Revisar segurança, privacidade e limites
- [ ] Publicar a primeira versão utilizável

## PROMPT PARA COLOCAR NO MUSE

Copie o texto abaixo e cole no Muse para ele instalar, implementar, testar e deixar esta ferramenta funcionando no seu computador:

```text
Muse, instale e deixe funcionando neste computador a ferramenta Editor de Vídeos com IA.

Repositório: https://github.com/AllisonGrativol/editor-de-videos-com-ia
O que ela é: Editor de vídeo programático orientado por agentes para montagem, revisão e automação de cortes.
Topics do projeto: python, video-editing, agents, automation, ai, educacao

Faça tudo, nesta ordem, sem pular etapa:

1. ANALISE O REPOSITÓRIO INTEIRO antes de programar: README.md, docs/architecture.md, descrição, topics e estrutura de pastas. Entenda qual é a ferramenta, para quem ela serve e qual é o menor funcionamento real e útil dela. Se algo estiver ambíguo, escolha a opção mais simples e segura e me diga o que escolheu.

2. IMPLEMENTE O CÓDIGO COMPLETO E FUNCIONAL dentro de src/, certinho e organizado: ponto de entrada claro (ex.: src/main.py ou CLI equivalente), código limpo e comentado em português onde ajudar, mensagens de erro claras, sem senha/token/dado pessoal no código, e requirements.txt ou pyproject.toml quando houver dependências (prefira biblioteca padrão e ferramentas gratuitas). Nada de código de mentira, função vazia ou "TODO" no caminho principal.

3. CRIE TESTES em tests/ cobrindo o caminho principal e os erros mais comuns, e RODE os testes até todos passarem. Se um teste falhar, corrija o código, não o teste só para passar.

4. INSTALE A FERRAMENTA NESTE COMPUTADOR: baixe/clone o repositório, instale as dependências, configure o que for preciso e deixe um comando ou atalho pronto para eu usar. Peça minha confirmação antes de instalar algo fora da pasta do projeto ou que peça permissão de administrador, e não apague meus arquivos.

5. DOCUMENTE INSTALAÇÃO E USO passo a passo no README, em português brasileiro simples, com exemplos reais de comando (entrada e saída esperada), para qualquer pessoa saber utilizar a ferramenta certinho sem precisar adivinhar nada. Atualize o README somente com o que foi realmente implementado e testado — nunca apresente como pronto algo que não funciona.

6. ORGANIZE AS IMAGENS: mantenha o banner em assets/banner.svg referenciado no topo do README e, quando fizer sentido, adicione diagrama ou imagem de exemplo em assets/ explicando o fluxo da ferramenta. Deixe a estrutura profissional: README, PROMPT-MUSE.md, docs/architecture.md, LICENSE, .gitignore, src/, tests/ e assets/.

RESPONSABILIDADE: respeite direitos autorais, privacidade, consentimento das pessoas e os termos de uso dos serviços envolvidos. Não implemente nada para burlar proteções, coletar dados de terceiros sem consentimento ou usar a ferramenta de forma abusiva.

7. VERIFIQUE EXECUTANDO DE VERDADE: rode a ferramenta com um exemplo real, mostre a saída, rode os testes de novo e só considere pronto quando funcionar. No final, me entregue um resumo curto: o que a ferramenta faz, onde ficou instalada, o comando para usar, o que foi testado e passou, e como desinstalar se eu quiser.

Meta: sair de repositório só organizado para ferramenta nota 10 — funcionando, testada, documentada e bonita.

AUTONOMIA TOTAL (prompt único): este é um super prompt de ponta a ponta — eu mando uma vez só e você faz tudo lá dentro, sem eu precisar mandar vários comandos depois. Não pare no meio, não faça perguntas desnecessárias e decida sozinho todos os detalhes razoáveis (estrutura, nomes de arquivos, biblioteca gratuita, formato de saída). Só pare e me pergunte se houver bloqueio real de permissão/segurança ou uma decisão que só eu posso tomar. Se uma etapa falhar, tente outra forma segura antes de desistir, e continue até a ferramenta estar funcionando e testada.
```

## Licença

MIT. Consulte `LICENSE`.
