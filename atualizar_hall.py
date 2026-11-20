import json
import shutil
import sqlite3
from pathlib import Path

ARQUIVOS = {
    "17": "hall_of_fame.json",
    "18": "hall_of_fame_18.json",
    "19": "hall_of_fame_19.json",
    "20": "hall_of_fame_20.json",
}
FAIXAS = (15, 14, 13, 12, 11)
COLS = "concurso,n01,n02,n03,n04,n05,n06,n07,n08,n09,n10,n11,n12,n13,n14,n15"


def _carregar_sorteios(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(f"select {COLS} from sorteios order by concurso").fetchall()
    finally:
        conn.close()
    return [(r[0], frozenset(r[1:])) for r in rows]


def _formatar(contagem):
    return " | ".join(f"{p}pt: {contagem.get(p, 0)}x" for p in FAIXAS)


def atualizar_hall_stats(base_dir=None, force=False, verbose=True):
    base = Path(base_dir) if base_dir else Path(__file__).parent
    data_dir = base / "data"
    db_path = data_dir / "lotofacil.db"
    meta_path = data_dir / "hall_stats_meta.json"

    if not db_path.exists():
        return False
    sorteios = _carregar_sorteios(db_path)
    if not sorteios:
        return False
    ultimo = sorteios[-1][0]

    meta = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    if not force and meta.get("ultimo_concurso") == ultimo:
        return False

    backup_dir = data_dir / "backup_hall"
    atualizou = False
    for elite, nome in ARQUIVOS.items():
        path = data_dir / nome
        if not path.exists():
            continue
        try:
            dados = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"  [hall] erro lendo {nome}: {e}")
            continue
        for k in ("15", "14", "13", "12", "11"):
            rei = dados.get(k)
            if not isinstance(rei, dict) or "dezenas" not in rei:
                continue
            jogo = frozenset(int(x) for x in rei["dezenas"])
            contagem = {}
            for _, s in sorteios:
                a = len(jogo & s)
                contagem[a] = contagem.get(a, 0) + 1
            rei["stats"] = _formatar(contagem)
        backup_dir.mkdir(exist_ok=True)
        shutil.copy2(path, backup_dir / f"{path.stem}_ate_{meta.get('ultimo_concurso', 'antigo')}.json")
        path.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        atualizou = True
        if verbose:
            print(f"  [hall] {nome} recalculado ({len(sorteios)} concursos, ultimo {ultimo}).")

    meta["ultimo_concurso"] = ultimo
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return atualizou


if __name__ == "__main__":
    atualizar_hall_stats(force=True)
