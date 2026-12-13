"""Reordena o teste: recusa de admissão antes de publicar; sem-túnel depois."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "tests" / "test_api.py"
t = P.read_text(encoding="utf-8")

inicio_sem_tunel = t.find("        # 2. sem t")
fim_sem_tunel = t.find("        # 3. manifesto sem hash")
assert inicio_sem_tunel != -1 and fim_sem_tunel != -1, "bloco sem-tunel não encontrado"
bloco_sem_tunel = t[inicio_sem_tunel:fim_sem_tunel]
t = t[:inicio_sem_tunel] + t[fim_sem_tunel:]

marcador_publica = '        assert cliente.get("/api/saude").json()["manifesto_completo"] is True'
assert marcador_publica in t, "publicação não encontrada"
t = t.replace(marcador_publica, marcador_publica + "\n\n" + bloco_sem_tunel, 1)

# número dos comentários seguintes não importa; renumerar os que sobraram
t = t.replace("# 2. sem t", "# 4. sem t")
P.write_text(t, encoding="utf-8")
print("ok: sem-túnel movido para depois da publicação")
