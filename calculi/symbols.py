import unicodedata

# latin/greek letters + math-ish symbols below U+3000, names from unicodedata
_CATS = ("Sm", "So", "Ll", "Lu", "Sc", "Sk")


def all_symbols():
    rows = []
    for cp in range(0x21, 0x3000):
        ch = chr(cp)
        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue
        if unicodedata.category(ch) in _CATS:
            rows.append((ch, name))
    return rows
