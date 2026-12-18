# Editor de Vídeos com IA

![Editor de Vídeos com IA](assets/banner.svg)

<p align="center"><img src="assets/logo.svg" alt="Logotipo Editor de Vídeos com IA" width="120"></p>

Editor de vídeo programático: analisa um vídeo, detecta os silêncios, propõe os cortes e gera o plano de edição + o comando ffmpeg pronto para executar.

> **Status:** MVP funcional testado em 2026-12-17. Funciona de verdade com Python + ffmpeg, mas ainda é um MVP — leia os limites honestos abaixo antes de usar para publicar.

## O que ele faz de verdade hoje

- Analisa o vídeo com `ffprobe` (duração, resolução, codecs, se tem áudio). Sem ffprobe/arquivo, aceita metadados informados (`--duracao`, `--largura`, `--altura`).
- Detecta silêncios com o filtro `silencedetect` do ffmpeg e propõe cortes mantendo só os trechos falados, com um respiro configurável (`--margem`).
- Gera um **plano de edição estruturado** em `plano-de-edicao.json` e `plano-de-edicao.md`: cortes, formato, legendas, trilha e sugestões.
- Formatos de saída: `vertical` (1080×1920), `horizontal` (1920×1080), `quadrado` (1080×1080) e `original`, com corte central sem deformar a imagem.
- Legendas a partir de um `.srt` pronto ou de um `.txt` com as falas (vira um `.srt` rascunho com tempos proporcionais às palavras). Com `--queimar-legendas`, desenha a legenda no vídeo.
- Trilha de fundo opcional (`--trilha`), misturada em volume baixo (0.15) quando o vídeo já tem áudio.
- Gera o comando ffmpeg completo em `comando-ffmpeg.txt` e, com `--executar`, roda ele de verdade e entrega o MP4 editado.

## E o "com IA"? (honestidade)

**Não existe modelo de IA dentro deste projeto ainda.** Hoje o "com IA" é automação por **regras e heurísticas documentadas** (detecção de silêncio, respiro nos cortes, sugestões por duração/formato) somada ao ffmpeg. O plano em JSON foi desenhado como ponto de extensão: amanhã um modelo de verdade pode sugerir cortes pelo conteúdo da fala gerando o mesmo formato de plano, sem mudar o restante. Detalhes em [`docs/architecture.md`](docs/architecture.md).

## Instalação

Pré-requisitos: Python 3.11+ (só biblioteca padrão, nada para instalar via pip) e [ffmpeg](https://ffmpeg.org/) no PATH para sondar, detectar silêncio e executar. Sem ffmpeg, ele ainda gera o plano a partir de metadados informados.

```bash
git clone https://github.com/AllisonGrativol/editor-de-videos-com-ia.git
cd editor-de-videos-com-ia
python3 src/main.py --help
```

## Uso

Gerar só o plano (sem mexer no vídeo):

```bash
python3 src/main.py meu-video.mp4 --formato vertical
# gera output/plano-de-edicao.json, output/plano-de-edicao.md
# e output/comando-ffmpeg.txt
```

Editar de verdade, com legendas queimadas e trilha de fundo:

```bash
python3 src/main.py meu-video.mp4 --formato vertical \
  --legendas examples/legendas-exemplo.srt --queimar-legendas \
  --trilha trilha.mp3 --executar
# gera output/video-editado.mp4
```

Sem arquivo/ffprobe, só com metadados informados:

```bash
python3 src/main.py --duracao 45 --largura 1920 --altura 1080 --formato vertical
```

### Exemplo real executado (2026-12-17)

Vídeo de teste de 8s (640×360, som–silêncio–som–silêncio), formato vertical, legendas e trilha:

```text
$ python3 src/main.py bruto.mp4 --formato vertical --legendas examples/legendas-exemplo.srt --queimar-legendas --trilha trilha.mp3 --executar
Vídeo: bruto.mp4 — 8.0s, 640x360, áudio: sim
Silêncios detectados: 2 | trechos mantidos: 2 | duração estimada final: 4.45s
Plano salvo em: output/plano-de-edicao.json e output/plano-de-edicao.md
Comando ffmpeg salvo em: output/comando-ffmpeg.txt
Executando ffmpeg...
Vídeo editado gerado: output/video-editado.mp4
```

Resultado conferido com `ffprobe`: MP4 1080×1920, 4,53s, com áudio. Os arquivos de exemplo ficam em `examples/` (`legendas-exemplo.srt` e `falas-exemplo.txt`).

## Testes

```bash
python3 -m unittest discover -s tests -v
```

15 testes (unittest, sem rede). Os que precisam de ffmpeg são pulados automaticamente se ele não estiver instalado. Em 2026-12-17: **15 passaram**.

## Limites honestos

- Sem IA de verdade: nada de entender o conteúdo, escolher "melhores momentos" ou transcrever fala. Os cortes são só por silêncio.
- Os tempos das legendas **não** são reajustados depois dos cortes — legenda queimada pode dessincronizar se muito silêncio for removido antes dela.
- Legenda gerada de `.txt` é rascunho com tempo proporcional às palavras, não sincronização real.
- O enquadramento vertical é corte central: assunto nas bordas pode sair do quadro.
- Sem prévia visual/timeline gráfica: a revisão é pelo plano em Markdown/JSON.

## Estrutura

```text
.
├── assets/banner.svg
├── docs/architecture.md
├── examples/            # legendas e falas de exemplo
├── src/main.py          # CLI + heurísticas + geração do comando ffmpeg
├── tests/test_main.py
├── .gitignore
├── LICENSE
├── PROMPT-MUSE.md
└── README.md
```

## Roadmap

- [x] Menor caso de uso funcional (plano + cortes por silêncio + ffmpeg)
- [x] Testes automatizados e exemplo reproduzível
- [ ] Reajustar os tempos das legendas após os cortes
- [ ] Transcrição de fala para gerar legendas sincronizadas
- [ ] Sugestões de corte por conteúdo (aí sim, com um modelo de IA)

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
