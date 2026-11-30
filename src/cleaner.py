"""Очистка текста статей."""
import re
import unicodedata

import mwparserfromhell as mw
from mwparserfromhell import nodes as N

SERVICE = {
    "примечания", "примечание", "сноски", "комментарии", "источники", "источник",
    "литература", "ссылки", "внешние ссылки", "см. также", "смотрите также",
    "примечания и источники", "источники и литература", "литература и ссылки",
}
FACTS = set("""статус|страна|регион|район|область|население|год переписи|площадь|
высота центра нп|прежние имена|оригинальное название|дата основания|первое упоминание|
дата рождения|дата смерти|место рождения|место смерти|гражданство|профессия|
род деятельности|награды и премии|научная сфера|жанр|режиссёр|композитор|
производитель|годы производства|длина|площадь бассейна|исток|устье|год|
основатель|столица|язык|год основания|имя при рождении""".replace("\n", "").split("|"))
MULTI = set("""bt btname bt-ruslat bt-latrus медаль нихонго футбол пляжфут гандболм
ряд ряд-л нп-пн странаои странаои2 хоксб гол""".split())
SPORT_ROWS = ("вфильме", "всериале", "вролях", "фт-команда", "ф1т", "тскнба2-и")
INLINE = {"nts", "num", "nobr", "nowrap", "s", "center", "comment", "abbr", "sub",
          "sup", "small", "число", "date", "в кино", "год в кино", "год в музыке", "год в театре"}
PROFESSIONS = set("""историк филолог эпиграфист египтолог писатель поэт журналист
актёр актриса художник переводчик музыкант певец певица режиссёр драматург археолог
политик юрист лингвист философ физик химик геолог математик прозаик публицист
этнограф этнолог антрополог литературовед педагог сценарист композитор пианист
писательница переводчица журналистка поэтесса спортсмен футболист тренер кинорежиссёр продюсер сатирик юморист эссеист""".split())
MEDIA = {"файл", "file", "изображение", "image", "медиа", "media"}
SKIP_NS = {"категория", "category", "портал", "шаблон", "template", "служебная", "commons", "википедия"}
URL = re.compile(r"(?:https?|ftp)://[^\s<>\[\]]+", re.I)
FILE = re.compile(r"\.(?:svg|png|jpe?g|gif|webp|ogg|tif)\b", re.I)


def render(code):
    return "".join(render_node(n) for n in code.nodes) if code else ""


def template(node):
    name = str(node.name).strip().casefold().replace("_", " ")
    params = {str(p.name).strip().casefold(): p.value for p in node.params}

    def get(key):
        value = params.get(str(key))
        result = render(value).strip()
        if value and "{{!}}" in str(value) and "|" in result:
            return result.rsplit("|", 1)[-1].strip()
        return result

    def values():
        return [get(k) for k in sorted((int(k) for k in params if k.isdecimal()))]

    if name.startswith("formatnum:"):
        return render(mw.parse(str(node.name).split(":", 1)[1])).strip()
    if name in {"nbsp", "nbs"}:
        return " "
    if name == "!":
        return "|"
    if re.fullmatch(r"(?:iw|нп|не переведено)\s*[1-5]?", name) and "1" in params:
        return get(2) or get(1)
    if name.replace(" ", "") in {"мр", "мс", "месторождения", "местосмерти", "местозахоронения"}:
        return get(1)
    if name == "hungarianname":
        return get(1)
    if name == "китайский":
        return " / ".join(filter(None, values()))
    if name == "lang":
        return get(2)
    if name.startswith("lang-"):
        return " / ".join(filter(None, values()[:2]))
    if name in PROFESSIONS and "1" in params and len(params) <= 4:
        return str(node.name).strip()
    if name == "годы автомобиля":
        return "–".join(filter(None, values()))
    if name == "автонумерация" and get("столбцов").isdigit():
        width = int(get("столбцов"))
        cells = values()
        if 0 < width <= 100:
            rows = [" · ".join(v for v in cells[i:i + width] if v and v != "%")
                    for i in range(0, len(cells), width)]
            return "\n".join(rows)
    if name == "y":
        return "да"
    if name in {"coord", "coord-simple"}:
        coords = [v for v in values() if re.fullmatch(r"-?\d+(?:[.,]\d+)?|[NSEW]", v, re.I)]
        return " ".join(coords)
    if name.startswith("турнир") and any(re.fullmatch(r"rd\d+-team\d+", k) for k in params):
        rows = []
        for key in params:
            match = re.fullmatch(r"(rd\d+)-team(\d+)", key)
            if match and get(key):
                round_id, team = match.groups()
                scores = [get(k) for k in params if k.startswith(f"{round_id}-score{team}-")]
                rows.append(" · ".join(filter(None, (get(round_id), get(key), *scores))))
        return "\n" + "\n".join(rows) + "\n"
    if name in {"sub", "sup"}:
        return script_text(name, get(1))
    if name in INLINE:
        return get(1)
    if name.replace(" ", "") in {"датарождения", "датасмерти", "родился", "умер"}:
        return ".".join(filter(None, (get(1), get(2), get(3))))
    if name == "сс3":
        return get(1)
    if name in {"сс", "сс2", "стст"}:
        return " ".join(filter(None, (get(1), get(2), get(3))))
    if name in {"флаг", "flag", "flagcountry", "флагификация", "спортсменои флаг", "спортсменои флаг 2"}:
        return get(1)
    if name in {"цитата", "quote", "цитирование", "цитата дня"}:
        return " — ".join(filter(None, (get("текст") or get("text") or get(1), get("автор") or get("author"))))
    if name in {"публикация", "статья", "книга", "cite book", "cite web", "cite journal"}:
        return ", ".join(filter(None, (get("автор") or get("author"), get("заглавие") or get("title"), get("год") or get("year"))))
    if name.startswith(SPORT_ROWS) or name in MULTI:
        return " · ".join(t for t in values() if t)
    if name.startswith(("орден ", "медаль ", "золотая медаль", "серебряная медаль", "бронзовая медаль")):
        return str(node.name).strip()
    # Берём только известные поля карточки.
    if len(params) >= 3 and any(k in FACTS for k in params):
        lines = []
        for k in params:
            if k in FACTS:
                value = get(k)
                if re.search(r"\w", value) and not FILE.search(value):
                    lines.append(f"{k.capitalize()}: {value}")
        return "\n" + "\n".join(lines) + "\n" if lines else ""
    return ""


def script_text(tag, content):
    normal = "0123456789+-=()"
    raised = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾" if tag == "sup" else "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎"
    return content.translate(str.maketrans(normal, raised)) if all(c in normal for c in content) else content


def render_node(n):
    if isinstance(n, N.Text):
        return str(n)
    if isinstance(n, N.HTMLEntity):
        try:
            return n.normalize()
        except ValueError:
            return ""
    if isinstance(n, N.Template):
        return template(n)
    if isinstance(n, N.Wikilink):
        target = str(n.title).strip()
        ns = target.lstrip(":").partition(":")[0].casefold()
        if ":" in target and ns in MEDIA | SKIP_NS:
            return ""
        if n.text is not None:
            return render(n.text) or re.sub(r"\s*\(.*?\)$", "", target)
        return render(n.title).replace("_", " ").lstrip(":")
    if isinstance(n, N.ExternalLink):
        return render(n.title)
    if isinstance(n, N.Tag):
        tag = str(n.tag).strip().lower()
        if tag in {"ref", "references", "gallery", "timeline", "mapframe", "graph", "imagemap", "templatestyles", "score"}:
            return ""
        if tag in {"br", "hr"}:
            return "\n"
        if tag in {"sub", "sup"}:
            return script_text(tag, render(n.contents))
        if tag == "li":
            return "• " + render(n.contents)
        if tag in {"td", "th"}:
            cell = render(n.contents).strip()
            if cell.startswith("+ "):
                return cell[2:] + "\n"
            return (cell or "—") + " · "
        content = render(n.contents)
        if tag in {"table", "tr", "p", "div", "blockquote"}:
            return "\n" + content + "\n"
        return content
    if isinstance(n, N.Heading):
        return render(n.title)
    return ""


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"</?(?:div|p|span|small|center|font|big|table|tr|td|th|sup|sub|b|i)\b[^<>]*>", " ", text, flags=re.I)
    text = URL.sub("", text)
    text = re.sub(r"[\u00ad\u200b\u200e\u200f\ufeff]", "", text)
    text = re.sub(r"__(?:NOTOC|TOC|FORCETOC|NOINDEX)__", "", text, flags=re.I)
    # Убираем атрибуты ячеек, если парсер прочитал их как обычный текст.
    text = re.sub(r"""(?i)\b(?:style|class|align|valign|rowspan|colspan|width|height|bgcolor|scope)\s*=\s*(?:"[^"\n]*"|'[^'\n]*'|[^\s|·!]+)""", "", text)
    text = re.sub(r"(?im)\bнаселение\s*[—–-]\s*(?:чел\.\.?|человек\.)(?=\s|$)", "", text)
    text = re.sub(r"(?<=\.)\[\d+\](?=\s+[А-ЯЁA-Z])", "", text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[^\S\n]+", " ", line).strip()
        if line.startswith(("|", "!")) and "|" in line and not line.startswith("|\\"):
            line = re.sub(r"^\s*[!|]+|[!|]+\s*$", "", line)
            line = re.sub(r"\s*(?:\|+|!!+)\s*", " · ", line).strip()
        line = re.sub(r"(?:\s*·\s*)+$", "", line)
        line = re.sub(r"^(?:·\s*)+|(?:·\s*){2,}", lambda m: "" if m.start() == 0 else "· ", line)
        line = re.sub(r"\(\s*\)|\(\s*,\s*\)", "", line)
        line = re.sub(r" +([,.;:)])", r"\1", line)
        line = re.sub(r",(?:\s*,)+", ",", line)
        line = re.sub(r"\(\s*,\s*", "(", line)
        line = re.sub(r"^\*+\s*", "• ", line)
        line = re.sub(r"^!+\s+(?=\w)", "", line)
        line = re.sub(r"\(\s*;\s*", "(", line)
        line = re.sub(r",([.)])", r"\1", line)
        line = re.sub(r"^(Население\s*—\s*)человек\.?$", "", line)
        line = re.sub(r" {2,}", " ", line).strip()
        if not line or re.search(r"[\w\d]", line):
            lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def clean(text):
    # Обходим верхний уровень, чтобы заголовок внутри сноски не разрывал статью.
    blocks, pending, body = [], [], []
    skip_level = None

    def flush():
        paragraph = normalize("".join(body))
        if paragraph:
            blocks.extend(h for _, h in pending)
            blocks.append(paragraph)
            pending.clear()
        body.clear()

    for node in mw.parse(text, skip_style_tags=True).nodes:
        if isinstance(node, N.Heading):
            flush()
            if skip_level is not None and node.level > skip_level:
                continue
            heading = normalize(render(node.title))
            skip_level = node.level if heading.casefold().rstrip(":") in SERVICE else None
            pending[:] = [(level, h) for level, h in pending if level < node.level]
            if skip_level is None and heading:
                pending.append((node.level, heading))
        elif skip_level is None:
            body.append(render_node(node))
    flush()
    return "\n\n".join(blocks)
