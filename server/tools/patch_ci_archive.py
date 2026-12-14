"""CI: preserva log do archive e mostra erros quando falhar."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent.parent / ".github" / "workflows" / "ci.yml"
t = P.read_text(encoding="utf-8")

t = t.replace(
    "CODE_SIGNING_ALLOWED=NO archive 2>&1 | tail -40",
    "CODE_SIGNING_ALLOWED=NO archive 2>&1 | tee archive.log | tail -40",
)

if "3b. Erros do archive" not in t:
    t = t.replace(
        "      - uses: actions/upload-artifact@v4",
        "      - name: 3b. Erros do archive\n"
        "        if: failure()\n"
        "        working-directory: ios\n"
        "        run: grep -nE \"error:|ARCHIVE FAILED|Command .* failed\" archive.log | head -40 || tail -80 archive.log\n\n"
        "      - uses: actions/upload-artifact@v4",
        1,
    )

P.write_text(t, encoding="utf-8")
print("ok: ci archive log")
