#!/usr/bin/env python3
"""Editor de Vídeos com IA — MVP honesto em Python (só biblioteca padrão).

O que este programa faz de verdade hoje:
  1. Analisa um vídeo com o ``ffprobe`` (se ele existir na máquina) ou usa
     metadados informados manualmente (``--duracao``, ``--largura``...).
  2. Detecta silêncios com o filtro ``silencedetect`` do ffmpeg (quando há
     arquivo de vídeo e ffmpeg) e propõe cortes removendo esses trechos.
  3. Gera um plano de edição estruturado em JSON e Markdown: cortes,
     formato (vertical/horizontal/original), legendas e trilha.
  4. Gera o comando ffmpeg pronto para executar o plano e, com
     ``--executar``, roda esse comando de verdade.

O que ele NÃO faz (limite honesto): não existe modelo de IA aqui dentro.
O "com IA" do nome é, por enquanto, automação por regras e heurísticas
documentadas (ver ``docs/architecture.md``) somada ao ffmpeg. O código foi
organizado para que um modelo de verdade possa entrar depois no lugar das
heurísticas — por exemplo, sugerindo cortes pelo conteúdo da fala — sem
mudar o formato do plano gerado.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

FORMATOS = {
    # nome -> (largura, altura) alvo; "original" mantém o tamanho da fonte.
    "vertical": (1080, 1920),
    "horizontal": (1920, 1080),
    "quadrado": (1080, 1080),
    "original": None,
}


# --------------------------------------------------------------------------
# Metadados do vídeo
# --------------------------------------------------------------------------

def analisar_ffprobe(dados: dict) -> dict:
    """Extrai duração, dimensões e presença de áudio do JSON do ffprobe."""
    formato = dados.get("format", {}) or {}
    duracao = float(formato.get("duration") or 0.0)
    largura = altura = None
    tem_audio = False
    codec_video = codec_audio = None
    for stream in dados.get("streams", []) or []:
        if stream.get("codec_type") == "video" and largura is None:
            largura = stream.get("width")
            altura = stream.get("height")
            codec_video = stream.get("codec_name")
            if not duracao and stream.get("duration"):
                duracao = float(stream["duration"])
        elif stream.get("codec_type") == "audio":
            tem_audio = True
            codec_audio = stream.get("codec_name")
    return {
        "duracao_segundos": round(duracao, 3),
        "largura": largura,
        "altura": altura,
        "tem_audio": tem_audio,
        "codec_video": codec_video,
        "codec_audio": codec_audio,
    }


def sondar_video(caminho: Path) -> dict | None:
    """Roda o ffprobe no arquivo; devolve None se ele não estiver disponível."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    resultado = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json",
         "-show_format", "-show_streams", str(caminho)],
        capture_output=True, text=True, timeout=120,
    )
    if resultado.returncode != 0:
        raise RuntimeError(
            f"ffprobe não conseguiu ler '{caminho}': {resultado.stderr.strip()[:300]}"
        )
    return analisar_ffprobe(json.loads(resultado.stdout or "{}"))


# --------------------------------------------------------------------------
# Detecção de silêncio e heurística de cortes
# --------------------------------------------------------------------------

_RE_INICIO_SILENCIO = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
_RE_FIM_SILENCIO = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")


def interpretar_silencedetect(texto: str, duracao: float | None = None) -> list[dict]:
    """Lê a saída (stderr) do filtro silencedetect e lista os silêncios.

    Cada silêncio vira ``{"inicio": float, "fim": float}`` em segundos.
    Se o último silêncio não tiver fim registrado (vai até o fim do
    vídeo), usa ``duracao`` como fim quando ela é conhecida.
    """
    eventos: list[tuple[str, float]] = []
    for linha in texto.splitlines():
        m = _RE_INICIO_SILENCIO.search(linha)
        if m:
            eventos.append(("inicio", float(m.group(1))))
            continue
        m = _RE_FIM_SILENCIO.search(linha)
        if m:
            eventos.append(("fim", float(m.group(1))))

    silencios: list[dict] = []
    inicio_atual: float | None = None
    for tipo, tempo in eventos:
        if tipo == "inicio":
            inicio_atual = tempo
        elif tipo == "fim" and inicio_atual is not None:
            silencios.append({"inicio": inicio_atual, "fim": tempo})
            inicio_atual = None
    if inicio_atual is not None and duracao is not None and duracao > inicio_atual:
        silencios.append({"inicio": inicio_atual, "fim": float(duracao)})
    return silencios


def detectar_silencios(caminho: Path, limiar_db: float, minimo: float,
                       duracao: float | None = None) -> list[dict] | None:
    """Roda ffmpeg + silencedetect; None se o ffmpeg não existir."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    filtro = f"silencedetect=noise={limiar_db}dB:d={minimo}"
    resultado = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(caminho),
         "-af", filtro, "-f", "null", "-"],
        capture_output=True, text=True, timeout=1800,
    )
    return interpretar_silencedetect(resultado.stderr, duracao=duracao)


def segmentos_sem_silencio(duracao: float, silencios: list[dict],
                           margem: float = 0.15,
                           minimo_segmento: float = 0.4) -> list[dict]:
    """Heurística de corte: mantém tudo que NÃO é silêncio.

    - ``margem``: respiro mantido em volta de cada trecho falado, para o
      corte não "comer" o começo/fim das palavras.
    - Trechos mantidos menores que ``minimo_segmento`` são descartados
      (costumam ser ruído entre silêncios).
    - Se nada sobrar (vídeo todo silencioso), mantém o vídeo inteiro —
      melhor entregar o original do que um vídeo vazio.
    """
    if duracao <= 0:
        return []
    ordenados = sorted(silencios, key=lambda s: s["inicio"])
    mantidos: list[tuple[float, float]] = []
    cursor = 0.0
    for silencio in ordenados:
        inicio = max(0.0, silencio["inicio"] - 0.0)
        fim = min(duracao, silencio["fim"])
        if inicio > cursor:
            mantidos.append((cursor, inicio))
        cursor = max(cursor, fim)
    if cursor < duracao:
        mantidos.append((cursor, duracao))

    segmentos: list[dict] = []
    for inicio, fim in mantidos:
        # Aplica a margem sem invadir o silêncio além do respiro desejado:
        # na prática, encolhemos o corte para dentro do trecho falado só
        # quando o trecho é longo o bastante para isso não apagar fala.
        ini = inicio if inicio == 0 else max(0.0, inicio - margem)
        f = fim if fim >= duracao else min(duracao, fim + margem)
        if f - ini >= minimo_segmento:
            segmentos.append({"inicio": round(ini, 3), "fim": round(f, 3),
                              "duracao": round(f - ini, 3)})
    if not segmentos:
        segmentos = [{"inicio": 0.0, "fim": round(duracao, 3),
                      "duracao": round(duracao, 3)}]
    return segmentos


# --------------------------------------------------------------------------
# Legendas (.srt existente ou texto puro)
# --------------------------------------------------------------------------

def formatar_tempo_srt(segundos: float) -> str:
    """Segundos -> 'HH:MM:SS,mmm' (formato do arquivo .srt)."""
    segundos = max(0.0, segundos)
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int(round((segundos - int(segundos)) * 1000))
    if milis == 1000:  # arredondamento estourou para o próximo segundo
        return formatar_tempo_srt(int(segundos) + 1)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"


def analisar_srt(texto: str) -> list[dict]:
    """Lê um .srt e devolve as falas: [{inicio, fim, texto}, ...]."""
    falas = []
    blocos = re.split(r"\n\s*\n", texto.strip())
    padrao = re.compile(
        r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)"
    )
    for bloco in blocos:
        linhas = [l for l in bloco.strip().splitlines() if l.strip()]
        for i, linha in enumerate(linhas):
            m = padrao.search(linha)
            if m:
                g = [int(x) for x in m.groups()]
                inicio = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                fim = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                falas.append({
                    "inicio": round(inicio, 3), "fim": round(fim, 3),
                    "texto": " ".join(linhas[i + 1:]).strip(),
                })
                break
    return falas


def texto_para_srt(texto: str, duracao: float, palavras_por_fala: int = 8) -> str:
    """Transforma texto puro em .srt distribuindo as falas pela duração.

    Heurística simples e assumida: sem transcrição de verdade, cada fala
    recebe um tempo proporcional à quantidade de palavras. Serve como
    rascunho para ajustar depois — não é legenda sincronizada por IA.
    """
    palavras = texto.split()
    if not palavras or duracao <= 0:
        return ""
    falas = [" ".join(palavras[i:i + palavras_por_fala])
             for i in range(0, len(palavras), palavras_por_fala)]
    total_palavras = len(palavras)
    linhas: list[str] = []
    cursor = 0.0
    for numero, fala in enumerate(falas, start=1):
        fatia = duracao * (len(fala.split()) / total_palavras)
        fim = duracao if numero == len(falas) else cursor + fatia
        linhas += [str(numero),
                   f"{formatar_tempo_srt(cursor)} --> {formatar_tempo_srt(fim)}",
                   fala, ""]
        cursor = fim
    return "\n".join(linhas)


# --------------------------------------------------------------------------
# Plano de edição (heurísticas documentadas)
# --------------------------------------------------------------------------

def dimensoes_alvo(formato: str, largura: int | None,
                   altura: int | None) -> tuple[int, int] | None:
    """Dimensões de saída; 'original' só garante lados pares (exigência do H.264)."""
    if formato != "original":
        return FORMATOS[formato]
    if largura and altura:
        return (largura - largura % 2, altura - altura % 2)
    return None


def gerar_sugestoes(meta: dict, formato: str, segmentos: list[dict],
                    silencios: list[dict]) -> list[str]:
    """Sugestões por regras simples — é isto que hoje faz o papel da 'IA'."""
    sugestoes: list[str] = []
    duracao = meta.get("duracao_segundos") or 0
    largura, altura = meta.get("largura"), meta.get("altura")
    if silencios:
        removido = sum(s["fim"] - s["inicio"] for s in silencios)
        sugestoes.append(
            f"Remover {len(silencios)} silêncio(s) detectado(s) "
            f"(~{removido:.1f}s) deixa o vídeo mais dinâmico."
        )
    else:
        sugestoes.append(
            "Nenhum silêncio acima do limiar foi detectado (ou a detecção "
            "não rodou): o plano mantém o vídeo inteiro."
        )
    if formato == "vertical" and largura and altura and largura > altura:
        sugestoes.append(
            "A fonte é horizontal e o alvo é vertical: o plano usa corte "
            "central (crop). Se o assunto estiver nas bordas, ajuste o "
            "enquadramento antes de publicar."
        )
    if duracao > 60 and formato == "vertical":
        sugestoes.append(
            "Vídeo vertical com mais de 60s: considere uma versão curta "
            "com o trecho mais forte nos primeiros 3 segundos (gancho)."
        )
    if not meta.get("tem_audio"):
        sugestoes.append(
            "Nenhuma faixa de áudio detectada: considere adicionar uma "
            "trilha com --trilha ou narrar por cima."
        )
    if len(segmentos) > 1:
        sugestoes.append(
            f"O plano junta {len(segmentos)} trechos; confira as emendas "
            "antes de publicar (cortes secos podem soar abruptos)."
        )
    return sugestoes


def gerar_plano(meta: dict, formato: str, segmentos: list[dict],
                silencios: list[dict], legendas: dict | None,
                trilha: str | None, entrada: str | None) -> dict:
    """Monta o plano de edição estruturado (o coração do MVP)."""
    alvo = dimensoes_alvo(formato, meta.get("largura"), meta.get("altura"))
    duracao_final = round(sum(s["duracao"] for s in segmentos), 3)
    return {
        "ferramenta": "editor-de-videos-com-ia",
        "versao_plano": 1,
        "entrada": entrada,
        "metadados": meta,
        "formato": formato,
        "dimensoes_saida": list(alvo) if alvo else None,
        "silencios_detectados": silencios,
        "cortes_mantidos": segmentos,
        "duracao_original_segundos": meta.get("duracao_segundos"),
        "duracao_estimada_final_segundos": duracao_final,
        "legendas": legendas,
        "trilha": trilha,
        "sugestoes": gerar_sugestoes(meta, formato, segmentos, silencios),
        "observacao": (
            "Plano gerado por regras/heurísticas + ffmpeg, sem modelo de "
            "IA. Tempos de legenda NÃO são reajustados após os cortes."
        ),
    }


def plano_para_markdown(plano: dict) -> str:
    """Versão legível do plano, para revisar antes de executar."""
    meta = plano["metadados"]
    linhas = [
        "# Plano de edição",
        "",
        f"- Entrada: `{plano['entrada'] or '(metadados informados)'}`",
        f"- Duração original: {meta.get('duracao_segundos')}s "
        f"({meta.get('largura')}x{meta.get('altura')}, "
        f"áudio: {'sim' if meta.get('tem_audio') else 'não'})",
        f"- Formato de saída: {plano['formato']} "
        f"{plano['dimensoes_saida'] or ''}",
        f"- Duração estimada final: {plano['duracao_estimada_final_segundos']}s",
        f"- Trilha: {plano['trilha'] or 'nenhuma'}",
        "",
        "## Cortes mantidos",
        "",
        "| # | Início (s) | Fim (s) | Duração (s) |",
        "|---|-----------|---------|-------------|",
    ]
    for i, seg in enumerate(plano["cortes_mantidos"], start=1):
        linhas.append(f"| {i} | {seg['inicio']} | {seg['fim']} | {seg['duracao']} |")
    linhas += ["", "## Sugestões (heurísticas)", ""]
    linhas += [f"- {s}" for s in plano["sugestoes"]]
    if plano["legendas"]:
        leg = plano["legendas"]
        linhas += ["", "## Legendas", "",
                   f"- Fonte: `{leg['fonte']}` ({leg['quantidade_falas']} fala(s))",
                   f"- Arquivo gerado/copiado: `{leg['arquivo_srt']}`"]
    linhas += ["", f"> {plano['observacao']}", ""]
    return "\n".join(linhas)


# --------------------------------------------------------------------------
# Comando ffmpeg
# --------------------------------------------------------------------------

def _escapar_filtro(caminho: str) -> str:
    """Escapa um caminho para uso dentro de um filtro do ffmpeg."""
    return caminho.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def construir_comando_ffmpeg(entrada: str, saida: str, plano: dict,
                             trilha: str | None = None,
                             legendas_srt: str | None = None,
                             queimar_legendas: bool = False) -> list[str]:
    """Monta o comando ffmpeg que executa o plano (lista de argumentos)."""
    segmentos = plano["cortes_mantidos"]
    tem_audio = bool(plano["metadados"].get("tem_audio"))
    alvo = plano["dimensoes_saida"]

    filtros: list[str] = []
    rotulos_v, rotulos_a = [], []
    for i, seg in enumerate(segmentos):
        filtros.append(
            f"[0:v]trim=start={seg['inicio']}:end={seg['fim']},"
            f"setpts=PTS-STARTPTS[v{i}]"
        )
        rotulos_v.append(f"[v{i}]")
        if tem_audio:
            filtros.append(
                f"[0:a]atrim=start={seg['inicio']}:end={seg['fim']},"
                f"asetpts=PTS-STARTPTS[a{i}]"
            )
            rotulos_a.append(f"[a{i}]")

    n = len(segmentos)
    if tem_audio:
        pares = "".join(f"{v}{a}" for v, a in zip(rotulos_v, rotulos_a))
        filtros.append(f"{pares}concat=n={n}:v=1:a=1[vcat][acat]")
    else:
        filtros.append(f"{''.join(rotulos_v)}concat=n={n}:v=1:a=0[vcat]")

    cadeia_video = "[vcat]"
    if alvo:
        largura, altura = alvo
        # Preenche o quadro alvo cortando o excesso no centro (crop),
        # sem deformar a imagem.
        cadeia_video += (
            f"scale={largura}:{altura}:force_original_aspect_ratio=increase,"
            f"crop={largura}:{altura},setsar=1"
        )
    else:
        cadeia_video += "setsar=1"
    if queimar_legendas and legendas_srt:
        cadeia_video += f",subtitles='{_escapar_filtro(legendas_srt)}'"
    cadeia_video += "[vout]"
    filtros.append(cadeia_video)

    comando = ["ffmpeg", "-y", "-i", entrada]
    if trilha:
        comando += ["-stream_loop", "-1", "-i", trilha]
    duracao_final = plano["duracao_estimada_final_segundos"]

    if tem_audio and trilha:
        filtros.append(
            f"[1:a]atrim=0:{duracao_final},asetpts=PTS-STARTPTS,"
            f"volume=0.15[trilha];[acat][trilha]amix=inputs=2:"
            f"duration=first:dropout_transition=0[aout]"
        )
        mapa_audio = "[aout]"
    elif tem_audio:
        mapa_audio = "[acat]"
    elif trilha:
        filtros.append(
            f"[1:a]atrim=0:{duracao_final},asetpts=PTS-STARTPTS[aout]"
        )
        mapa_audio = "[aout]"
    else:
        mapa_audio = None

    comando += ["-filter_complex", ";".join(filtros), "-map", "[vout]"]
    if mapa_audio:
        comando += ["-map", mapa_audio, "-c:a", "aac", "-b:a", "160k"]
    else:
        comando += ["-an"]
    comando += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-movflags", "+faststart", saida]
    return comando


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="editor-de-videos-com-ia",
        description=(
            "Analisa um vídeo, propõe cortes removendo silêncios e gera o "
            "plano de edição (JSON/Markdown) + comando ffmpeg pronto. "
            "Hoje é automação por regras/heurísticas + ffmpeg, sem modelo "
            "de IA embutido."
        ),
    )
    parser.add_argument("entrada", nargs="?",
                        help="arquivo de vídeo de entrada (ex.: video.mp4). "
                             "Opcional se você informar --duracao.")
    parser.add_argument("--duracao", type=float,
                        help="duração em segundos (quando não há arquivo "
                             "ou ffprobe); substitui a sondagem")
    parser.add_argument("--largura", type=int, help="largura da fonte em pixels")
    parser.add_argument("--altura", type=int, help="altura da fonte em pixels")
    parser.add_argument("--sem-audio", action="store_true",
                        help="informa que a fonte não tem áudio")
    parser.add_argument("--formato", choices=sorted(FORMATOS),
                        default="vertical",
                        help="formato de saída (padrão: vertical 1080x1920)")
    parser.add_argument("--legendas",
                        help="arquivo .srt pronto ou .txt com o texto das falas")
    parser.add_argument("--queimar-legendas", action="store_true",
                        help="desenha as legendas no vídeo ao executar "
                             "(exige ffmpeg com suporte a subtitles)")
    parser.add_argument("--trilha", help="arquivo de áudio de fundo (mp3/wav...)")
    parser.add_argument("--silencio-db", type=float, default=-35.0,
                        help="limiar de silêncio em dB (padrão: -35)")
    parser.add_argument("--silencio-minimo", type=float, default=0.7,
                        help="duração mínima do silêncio em segundos (padrão: 0.7)")
    parser.add_argument("--margem", type=float, default=0.15,
                        help="respiro mantido em volta da fala, em segundos (padrão: 0.15)")
    parser.add_argument("--saida-dir", default="output",
                        help="pasta dos arquivos gerados (padrão: output)")
    parser.add_argument("--video-saida",
                        help="nome/caminho do vídeo editado "
                             "(padrão: <saida-dir>/video-editado.mp4)")
    parser.add_argument("--executar", action="store_true",
                        help="roda o ffmpeg de verdade e gera o vídeo editado")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    saida_dir = Path(args.saida_dir)
    saida_dir.mkdir(parents=True, exist_ok=True)

    entrada = Path(args.entrada) if args.entrada else None
    if entrada and not entrada.is_file():
        print(f"Erro: arquivo de entrada não encontrado: {entrada}", file=sys.stderr)
        return 2
    if not entrada and not args.duracao:
        print("Erro: informe um arquivo de vídeo ou --duracao SEGUNDOS.",
              file=sys.stderr)
        return 2
    if args.trilha and not Path(args.trilha).is_file():
        print(f"Erro: trilha não encontrada: {args.trilha}", file=sys.stderr)
        return 2
    if args.legendas and not Path(args.legendas).is_file():
        print(f"Erro: arquivo de legendas não encontrado: {args.legendas}",
              file=sys.stderr)
        return 2

    # 1) Metadados: ffprobe quando possível, senão o que foi informado.
    meta = None
    if entrada and not args.duracao:
        try:
            meta = sondar_video(entrada)
        except RuntimeError as erro:
            print(f"Erro: {erro}", file=sys.stderr)
            return 1
    if meta is None:
        if not args.duracao:
            print("Erro: ffprobe não encontrado e --duracao não informado. "
                  "Instale o ffmpeg ou informe --duracao/--largura/--altura.",
                  file=sys.stderr)
            return 2
        meta = {
            "duracao_segundos": args.duracao,
            "largura": args.largura, "altura": args.altura,
            "tem_audio": not args.sem_audio,
            "codec_video": None, "codec_audio": None,
        }
    if args.sem_audio:
        meta["tem_audio"] = False
    if not meta.get("duracao_segundos"):
        print("Erro: não foi possível descobrir a duração do vídeo.",
              file=sys.stderr)
        return 1

    # 2) Silêncios (só com arquivo + ffmpeg + áudio).
    silencios: list[dict] = []
    if entrada and meta.get("tem_audio"):
        detectados = detectar_silencios(
            entrada, args.silencio_db, args.silencio_minimo,
            duracao=meta["duracao_segundos"],
        )
        if detectados is None:
            print("Aviso: ffmpeg não encontrado; pulando a detecção de silêncio.")
        else:
            silencios = detectados

    segmentos = segmentos_sem_silencio(
        meta["duracao_segundos"], silencios, margem=args.margem
    )

    # 3) Legendas: .srt pronto é copiado/analisado; .txt vira .srt rascunho.
    legendas_info = None
    arquivo_srt: Path | None = None
    if args.legendas:
        origem = Path(args.legendas)
        texto = origem.read_text(encoding="utf-8", errors="replace")
        arquivo_srt = saida_dir / "legendas.srt"
        if origem.suffix.lower() == ".srt":
            falas = analisar_srt(texto)
            arquivo_srt.write_text(texto, encoding="utf-8")
        else:
            conteudo = texto_para_srt(texto, meta["duracao_segundos"])
            falas = analisar_srt(conteudo)
            arquivo_srt.write_text(conteudo, encoding="utf-8")
        legendas_info = {
            "fonte": str(origem),
            "arquivo_srt": str(arquivo_srt),
            "quantidade_falas": len(falas),
        }

    # 4) Plano + comando.
    plano = gerar_plano(meta, args.formato, segmentos, silencios,
                        legendas_info, args.trilha,
                        str(entrada) if entrada else None)
    caminho_json = saida_dir / "plano-de-edicao.json"
    caminho_md = saida_dir / "plano-de-edicao.md"
    caminho_json.write_text(json.dumps(plano, ensure_ascii=False, indent=2),
                            encoding="utf-8")
    caminho_md.write_text(plano_para_markdown(plano), encoding="utf-8")

    video_saida = args.video_saida or str(saida_dir / "video-editado.mp4")
    comando = None
    if entrada:
        comando = construir_comando_ffmpeg(
            str(entrada), video_saida, plano, trilha=args.trilha,
            legendas_srt=str(arquivo_srt) if arquivo_srt else None,
            queimar_legendas=args.queimar_legendas,
        )
        (saida_dir / "comando-ffmpeg.txt").write_text(
            shlex.join(comando) + "\n", encoding="utf-8"
        )

    print(f"Vídeo: {entrada or '(metadados informados)'} — "
          f"{meta['duracao_segundos']}s, {meta.get('largura')}x{meta.get('altura')}, "
          f"áudio: {'sim' if meta.get('tem_audio') else 'não'}")
    print(f"Silêncios detectados: {len(silencios)} | "
          f"trechos mantidos: {len(segmentos)} | "
          f"duração estimada final: {plano['duracao_estimada_final_segundos']}s")
    print(f"Plano salvo em: {caminho_json} e {caminho_md}")
    if comando:
        print(f"Comando ffmpeg salvo em: {saida_dir / 'comando-ffmpeg.txt'}")
        print(shlex.join(comando))

    # 5) Execução de verdade, só se pedida.
    if args.executar:
        if not entrada:
            print("Erro: --executar precisa de um arquivo de vídeo de entrada.",
                  file=sys.stderr)
            return 2
        if not shutil.which("ffmpeg"):
            print("Erro: ffmpeg não encontrado no PATH; não dá para executar.",
                  file=sys.stderr)
            return 1
        print("Executando ffmpeg...")
        resultado = subprocess.run(comando, capture_output=True, text=True)
        if resultado.returncode != 0:
            print("Erro: o ffmpeg falhou. Últimas linhas da saída:",
                  file=sys.stderr)
            print("\n".join(resultado.stderr.splitlines()[-15:]), file=sys.stderr)
            return 1
        print(f"Vídeo editado gerado: {video_saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
