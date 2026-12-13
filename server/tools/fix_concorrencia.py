"""Conserta indentação do bloco de concorrência."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "app.py"
linhas = p.read_text(encoding="utf-8").split("\n")

saida: list[str] = []
i = 0
while i < len(linhas):
    if 'FFGUARD_CONCORRENCIA' in linhas[i]:
        saida.append('    if os.environ.get("FFGUARD_CONCORRENCIA", "1") != "0":')
        saida.append('        aberta = db.um(')
        saida.append('            "SELECT id FROM matches WHERE player_id = ? AND estado IN '
                     '(\'em_checagem\',\'ativa\')"')
        saida.append('            " ORDER BY criado_em DESC LIMIT 1",')
        saida.append('            (corpo.player_id,),')
        saida.append('        )')
        saida.append('        if aberta:')
        saida.append('            raise HTTPException(409, f"concorrente: jogador já está '
                     'na partida {aberta[\'id\']}")')
        # pula o bloco antigo até a linha em branco após o raise
        i += 1
        while i < len(linhas) and 'concorrente' not in linhas[i]:
            i += 1
        i += 1
        continue
    saida.append(linhas[i])
    i += 1

p.write_text("\n".join(saida), encoding="utf-8")
print("ok")
