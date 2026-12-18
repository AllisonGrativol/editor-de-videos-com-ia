# Arquitetura — Editor de Vídeos com IA

## Visão geral

CLI em Python (só biblioteca padrão, `src/main.py`) que analisa um vídeo,
propõe cortes removendo silêncios e gera um plano de edição estruturado
(JSON/Markdown) mais o comando ffmpeg que executa esse plano.

```text
vídeo ──ffprobe──► metadados ─┐
      └─ffmpeg silencedetect─► silêncios ─► heurística de cortes ─┐
legendas (.srt/.txt) ─────────────────────────────────────────────┤
trilha (áudio) ───────────────────────────────────────────────────┤
                                                                  ▼
                              plano-de-edicao.json/.md + comando-ffmpeg.txt
                                                                  │ --executar
                                                                  ▼
                                                        video-editado.mp4
```

## Componentes

- **Sondagem** (`sondar_video` / `analisar_ffprobe`): usa o `ffprobe` se
  existir; senão, metadados informados por `--duracao/--largura/--altura`.
- **Detecção de silêncio** (`detectar_silencios` /
  `interpretar_silencedetect`): filtro `silencedetect` do ffmpeg
  (limiar `--silencio-db`, duração mínima `--silencio-minimo`).
- **Heurística de cortes** (`segmentos_sem_silencio`): mantém o que não é
  silêncio, com respiro `--margem` em volta da fala; descarta trechos
  mantidos menores que 0,4s; se tudo for silêncio, mantém o vídeo inteiro.
- **Legendas** (`analisar_srt` / `texto_para_srt`): `.srt` pronto é
  analisado/copiado; `.txt` vira `.srt` rascunho com tempos proporcionais
  à quantidade de palavras por fala.
- **Plano** (`gerar_plano` / `plano_para_markdown`): formato alvo
  (vertical/horizontal/quadrado/original), cortes, duração estimada,
  legendas, trilha e sugestões por regras (`gerar_sugestoes`).
- **Execução** (`construir_comando_ffmpeg`): `trim/atrim` + `concat` dos
  trechos, `scale/crop` central para o formato alvo, `subtitles` opcional
  (`--queimar-legendas`) e trilha misturada com `amix` em volume 0,15.
  Sem `--executar`, nada é renderizado: só o plano e o comando são gerados.

## Onde entra a "IA" (e onde ela ainda não está)

Hoje **não há modelo de IA**: as decisões são regras e heurísticas
documentadas acima. O ponto de extensão é o plano em JSON — um modelo
futuro (por exemplo, sugerindo cortes a partir da transcrição da fala)
pode gerar ou ajustar `cortes_mantidos` e `sugestoes` no mesmo formato, e
o restante do pipeline (comando ffmpeg, execução) continua igual.

## Limites conhecidos

- Tempos de legenda não são reajustados após os cortes.
- Enquadramento é corte central, sem detecção de rosto/assunto.
- Sem transcrição de fala nem análise de conteúdo.

## Princípios

- Menor fluxo completo primeiro; tudo local, sem rede e sem enviar dados.
- Falhar com mensagem clara (arquivo ausente, ffmpeg ausente, etc.).
- Testes em `tests/` sem rede; testes que exigem ffmpeg são pulados
  quando ele não está instalado.
