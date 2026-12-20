"""Собирает CA-бандл: certifi + корни Минцифры -> max_ca.pem"""
import certifi
from pathlib import Path

BASE = Path(__file__).parent
certs = []

# Сначала стандартный бандл certifi — доверие ко всему остальному миру
certs.append(Path(certifi.where()).read_text(encoding="utf-8"))

# Затем российские корни
for name in ("ru_root.crt", "ru_sub.crt"):
    p = BASE / name
    if not p.exists():
        raise FileNotFoundError(f"Не найден {p} — скачайте его с gu-st.ru")
    text = p.read_text(encoding="utf-8")
    if "-----BEGIN CERTIFICATE-----" not in text:
        raise ValueError(f"{name} не похож на PEM-файл (нет BEGIN CERTIFICATE)")
    certs.append(text)

bundle = "\n".join(certs) + "\n"
out = BASE / "max_ca.pem"
out.write_text(bundle, encoding="utf-8")

n = bundle.count("BEGIN CERTIFICATE")
print(f"Готово: {out.resolve()} ({n} сертификатов)")
