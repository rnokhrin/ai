"""Проверка локальной копии библиотеки. Python 3, без сети и установки пакетов."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
SECTIONS = ("tools", "systems")
HEADINGS = ("Назначение", "Первоисточники", "Зависимости", "Вход", "Выход",
            "Совместимость", "Установка", "Настройка", "Первый запуск",
            "Использование", "Контрольный пример", "Проверка",
            "Устранение ошибок", "Повторный запуск", "Удаление", "Статус проверки")
INTRO_LINK = "../../../README.md#знакомство"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


def without_examples(markdown):
    """Не учитываем комментарии и образцы разметки в блоках кода."""
    markdown = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    return re.sub(r"^~~~.*?^~~~[ \t]*$|^```.*?^```[ \t]*$", "", markdown,
                  flags=re.M | re.S)


def links(markdown):
    """Относительные Markdown-ссылки вне примеров кода."""
    section = ""
    for line in markdown.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        plain = re.sub(r"`[^`]*`", "", line)
        for raw in re.findall(r"\]\((<[^>]+>|[^\s)]+)", plain):
            url = urlsplit(raw.strip("<>"))
            if not url.scheme and not url.netloc and url.path:
                yield section, unquote(url.path)


def validate():
    errors, names, catalog = [], {}, set()
    graph = {}
    files = {Path(p) for p in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "START.md")}
    for area in SECTIONS:
        files.add(Path(area, "README.md"))
        files.update(p.relative_to(ROOT) for p in (ROOT / area).rglob("*.md"))
    for path in sorted(files):
        if not (ROOT / path).is_file():
            errors.append(f"{path} — нет файла")
            continue
        doc = without_examples(text(path))
        if path == Path("README.md") and not re.search(r"^## Знакомство[ \t]*$", doc, re.M):
            errors.append(f"{path} — нет раздела «Знакомство»")
        if path == Path("START.md"):
            for name in ("Как выбрать режим", "Если нужен переход", "Если человек остаётся в чате",
                         "Если новичок выбрал чат и ему трудно", "Если агент работает на компьютере"):
                part = re.search(r"^## " + re.escape(name) + r"\s*?\n(.*?)(?=^## |\Z)", doc, re.M | re.S)
                if not part or not re.search(r"\w", part[1]):
                    errors.append(f"{path} — нужен заполненный раздел «{name}»")
        skill = path.name == "SKILL.md"
        if skill:
            graph[path] = []
            intro = re.sub(r"`[^`\n]*`", "", doc.split("\n## ", 1)[0])
            if "](../../../START.md)" not in intro:
                errors.append(f"{path} — под заголовком нужна ссылка на выбор режима")
            if f"]({INTRO_LINK})" not in intro:
                errors.append(f"{path} — под заголовком нужна ссылка на знакомство с библиотекой")
            if len(path.parts) != 4 or not all(SLUG.fullmatch(s) for s in path.parts[1:3]):
                errors.append(f"{path} — проверьте область и имя папки")
            header = re.match(r"\A---\n(.*?)\n---\s*(?:\n|$)", doc, re.S)
            meta = header[1] if header else ""
            name = re.search(r"^name:[ \t]*(.+)$", meta, re.M)
            key = name[1].strip().strip("'\"") if name else ""
            if key != path.parent.name or not re.search(r"^description:[ \t]*\S", meta, re.M):
                errors.append(f"{path} — проверьте name и description")
            if key in names:
                errors.append(f"{path} — имя {key} уже есть в {names[key]}")
            names[key] = path
            sections = re.split(r"^##[ \t]+(.+?)[ \t]*$", doc, flags=re.M)
            bodies = dict(zip(sections[1::2], sections[2::2]))
            for heading in HEADINGS:
                if heading not in bodies:
                    errors.append(f"{path} — нет раздела «{heading}»")
                elif not re.search(r"\w", bodies[heading]):
                    errors.append(f"{path} — пустой раздел «{heading}»")
        for section, link in links(doc):
            try:
                target = (ROOT / path.parent / link).resolve().relative_to(ROOT)
            except ValueError:
                errors.append(f"{path} — ссылка за пределы библиотеки {link}")
                continue
            if not (ROOT / target).exists():
                errors.append(f"{path} — не найден {link}")
                continue
            if target.name != "SKILL.md":
                continue
            if target not in files:
                errors.append(f"{path} — инструкция вне разделов библиотеки {target}")
                continue
            if path == Path(target.parts[0], "README.md"):
                catalog.add(target)
            if skill and section == "Зависимости":
                if path.parts[0] == "tools" and target.parts[0] != "tools":
                    errors.append(f"{path} — инструмент зависит от системы {target}")
                graph[path].append(target)
    done, stack = set(), []

    def visit(path):
        if path in stack:
            chain = stack[stack.index(path):] + [path]
            errors.append("Цикл " + " → ".join(p.parent.name for p in chain))
        elif path not in done:
            stack.append(path)
            for other in graph.get(path, []):
                visit(other)
            stack.pop()
            done.add(path)

    for path in graph:
        visit(path)
        if path not in catalog:
            errors.append(f"{path} — нет ссылки из каталога {path.parts[0]}")
        if path.parts[0] == "systems" and not graph[path]:
            errors.append(f"{path} — у системы нет ссылок на компоненты")
    return graph, errors


if __name__ == "__main__":
    graph, errors = validate()
    for message in errors:
        print(message, file=sys.stderr)
    print(f"Инструкций — {len(graph)}, связей — {sum(map(len, graph.values()))}, "
          f"ошибок — {len(errors)}.")
    sys.exit(1 if errors else 0)
