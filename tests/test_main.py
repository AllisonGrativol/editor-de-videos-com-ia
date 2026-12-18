"""Testes do editor-de-videos-com-ia (unittest, sem rede, sem exigir ffmpeg)."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("main", RAIZ / "src" / "main.py")
main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main)


class TestMetadados(unittest.TestCase):
    def test_analisar_ffprobe(self):
        dados = {
            "format": {"duration": "12.5"},
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080,
                 "codec_name": "h264"},
                {"codec_type": "audio", "codec_name": "aac"},
            ],
        }
        meta = main.analisar_ffprobe(dados)
        self.assertEqual(meta["duracao_segundos"], 12.5)
        self.assertEqual((meta["largura"], meta["altura"]), (1920, 1080))
        self.assertTrue(meta["tem_audio"])

    def test_dimensoes_alvo(self):
        self.assertEqual(main.dimensoes_alvo("vertical", 1920, 1080), (1080, 1920))
        self.assertEqual(main.dimensoes_alvo("horizontal", None, None), (1920, 1080))
        # "original" só arredonda para lados pares (exigência do H.264).
        self.assertEqual(main.dimensoes_alvo("original", 1279, 719), (1278, 718))


class TestSilencioECortes(unittest.TestCase):
    def test_interpretar_silencedetect(self):
        saida = (
            "[silencedetect @ 0x1] silence_start: 2.0\n"
            "[silencedetect @ 0x1] silence_end: 4.5 | silence_duration: 2.5\n"
            "[silencedetect @ 0x1] silence_start: 9.0\n"
        )
        silencios = main.interpretar_silencedetect(saida, duracao=12.0)
        self.assertEqual(silencios, [{"inicio": 2.0, "fim": 4.5},
                                     {"inicio": 9.0, "fim": 12.0}])

    def test_segmentos_sem_silencio(self):
        segmentos = main.segmentos_sem_silencio(
            12.0, [{"inicio": 2.0, "fim": 4.5}, {"inicio": 9.0, "fim": 12.0}],
            margem=0.0,
        )
        self.assertEqual([(s["inicio"], s["fim"]) for s in segmentos],
                         [(0.0, 2.0), (4.5, 9.0)])

    def test_video_todo_silencioso_mantem_tudo(self):
        segmentos = main.segmentos_sem_silencio(
            5.0, [{"inicio": 0.0, "fim": 5.0}], margem=0.0)
        self.assertEqual(segmentos[0]["fim"], 5.0)

    def test_sem_silencio_um_segmento_so(self):
        segmentos = main.segmentos_sem_silencio(30.0, [])
        self.assertEqual(len(segmentos), 1)
        self.assertEqual(segmentos[0]["duracao"], 30.0)


class TestLegendas(unittest.TestCase):
    def test_formatar_tempo_srt(self):
        self.assertEqual(main.formatar_tempo_srt(0), "00:00:00,000")
        self.assertEqual(main.formatar_tempo_srt(3661.5), "01:01:01,500")

    def test_analisar_srt(self):
        texto = ("1\n00:00:00,000 --> 00:00:02,000\nOlá, mundo!\n\n"
                 "2\n00:00:02,500 --> 00:00:04,000\nSegunda fala.\n")
        falas = main.analisar_srt(texto)
        self.assertEqual(len(falas), 2)
        self.assertEqual(falas[1]["inicio"], 2.5)
        self.assertEqual(falas[0]["texto"], "Olá, mundo!")

    def test_texto_para_srt_distribui_tempo(self):
        srt = main.texto_para_srt("um dois três quatro cinco seis sete oito nove",
                                  duracao=9.0, palavras_por_fala=3)
        falas = main.analisar_srt(srt)
        self.assertEqual(len(falas), 3)
        self.assertAlmostEqual(falas[-1]["fim"], 9.0, places=2)


class TestPlanoEComando(unittest.TestCase):
    def _plano(self, tem_audio=True):
        meta = {"duracao_segundos": 12.0, "largura": 1920, "altura": 1080,
                "tem_audio": tem_audio, "codec_video": "h264",
                "codec_audio": "aac" if tem_audio else None}
        segmentos = main.segmentos_sem_silencio(
            12.0, [{"inicio": 2.0, "fim": 4.5}], margem=0.0)
        return main.gerar_plano(meta, "vertical", segmentos,
                                [{"inicio": 2.0, "fim": 4.5}], None, None,
                                "video.mp4")

    def test_plano_estruturado_e_markdown(self):
        plano = self._plano()
        self.assertEqual(plano["dimensoes_saida"], [1080, 1920])
        self.assertAlmostEqual(plano["duracao_estimada_final_segundos"], 9.5)
        self.assertTrue(plano["sugestoes"])
        md = main.plano_para_markdown(plano)
        self.assertIn("Plano de edição", md)
        json.dumps(plano)  # precisa ser serializável

    def test_comando_ffmpeg_com_audio_e_cortes(self):
        comando = main.construir_comando_ffmpeg("video.mp4", "saida.mp4",
                                                self._plano())
        texto = " ".join(comando)
        self.assertIn("concat=n=2:v=1:a=1", texto)
        self.assertIn("crop=1080:1920", texto)
        self.assertEqual(comando[-1], "saida.mp4")

    def test_comando_sem_audio_usa_an(self):
        comando = main.construir_comando_ffmpeg(
            "video.mp4", "saida.mp4", self._plano(tem_audio=False))
        self.assertIn("-an", comando)


class TestCLI(unittest.TestCase):
    def test_plano_com_metadados_informados(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo = main.main(["--duracao", "30", "--largura", "1920",
                                "--altura", "1080", "--formato", "vertical",
                                "--saida-dir", tmp])
            self.assertEqual(codigo, 0)
            plano = json.loads((Path(tmp) / "plano-de-edicao.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(plano["formato"], "vertical")
            self.assertTrue((Path(tmp) / "plano-de-edicao.md").is_file())

    def test_erro_sem_entrada_nem_duracao(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main.main(["--saida-dir", tmp]), 2)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "ffmpeg/ffprobe não instalados")
    def test_executar_gera_video_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem = Path(tmp) / "origem.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi",
                 "-i", "color=c=blue:s=320x240:r=10:d=3",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                 "-shortest", "-c:v", "libx264", "-c:a", "aac", str(origem)],
                check=True, capture_output=True)
            codigo = main.main([str(origem), "--formato", "vertical",
                                "--saida-dir", tmp, "--executar"])
            self.assertEqual(codigo, 0)
            self.assertGreater((Path(tmp) / "video-editado.mp4").stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
