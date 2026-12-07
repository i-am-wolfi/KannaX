# bootleggers rom builds by device codename (SourceForge RSS: official + backup)

"""builds do Bootleggers ROM por codinome. Ex: ,btlg mojito [,btlg mido all]"""

import asyncio
import difflib
import re
import time
from xml.etree import ElementTree as ET

import requests

from kannax import Message, kannax

_UA = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "Chrome/120 Safari/537.36"
}
_REPOS = {
    "official": {
        "label": "Oficial",
        "slug": "bootleggersrom",
        "paths": ["/builds"],
        "files": "https://sourceforge.net/projects/bootleggersrom/files/builds/",
    },
    "backup": {
        "label": "Backup",
        "slug": "bootleggers-bkp",
        "paths": ["/Shishufied", "/Unshishufied"],
        "files": "https://sourceforge.net/projects/bootleggers-bkp/files/",
    },
}
_RSS = "https://sourceforge.net/projects/{slug}/rss"
_MEDIA = "{http://video.search.yahoo.com/mrss/}"
_CACHE_TTL = 6 * 3600
_cache = {}


def _human(num: int) -> str:
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} GB"


def _parse(xml: str, repo_key: str) -> list:
    """extrai os zips de um feed RSS do SourceForge"""
    out = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return out
    for item in root.findall("./channel/item"):
        link = (item.findtext("link") or "").strip()
        if "/files/" not in link or not link.endswith("/download"):
            continue
        rel = link.split("/files/", 1)[1][: -len("/download")]
        name = rel.rsplit("/", 1)[-1]
        if not name.lower().endswith(".zip"):
            continue
        parts = rel.split("/")
        if repo_key == "official":
            if parts[0] != "builds" or len(parts) < 3:
                continue
            code = parts[1]
            variant = "Shishufied" if "shishufied" in name.lower() else ""
        else:
            if parts[0] not in ("Shishufied", "Unshishufied") or len(parts) < 3:
                continue
            variant = parts[0]
            code = parts[1]
        content = item.find(_MEDIA + "content")
        size = int(content.get("filesize") or 0) if content is not None else 0
        md5 = (content.findtext(_MEDIA + "hash") or "") if content is not None else ""
        dm = re.search(r"(\d{8})(?:-(\d{6}))?", name)
        date = (dm.group(1) + "-" + (dm.group(2) or "000000")) if dm else ""
        versions = re.findall(r"(?<!\d)(\d{1,2}[._]\d{1,2})(?!\d)", name)
        flavor = (
            "GApps"
            if "gapps" in name.lower()
            else ("Vanilla" if "vanilla" in name.lower() else "")
        )
        out.append(
            {
                "repo": repo_key,
                "codename": code,
                "variant": variant,
                "flavor": flavor,
                "version": versions[-1].replace("_", ".") if versions else "?",
                "date": date,
                "name": name,
                "url": link,
                "folder": link.rsplit("/", 2)[0] + "/",
                "size": size,
                "md5": md5,
            }
        )
    return out


def _fetch(repo_key: str, path: str) -> list:
    key = (repo_key, path)
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return cached[1]
    resp = requests.get(
        _RSS.format(slug=_REPOS[repo_key]["slug"]),
        params={"path": path},
        headers=_UA,
        timeout=45,
    )
    if resp.status_code == 404:
        builds = []
    else:
        resp.raise_for_status()
        builds = _parse(resp.text, repo_key)
    _cache[key] = (time.time(), builds)
    return builds


def _all() -> list:
    """todos os builds visíveis nos feeds (cache de 6h)"""
    builds = []
    for repo_key, repo in _REPOS.items():
        for path in repo["paths"]:
            try:
                builds += _fetch(repo_key, path)
            except Exception:
                pass
    seen = set()
    unique = []
    for build in builds:
        if build["url"] not in seen:
            seen.add(build["url"])
            unique.append(build)
    return unique


def _match(builds: list, want: str):
    codes = {b["codename"] for b in builds}
    low = {c.lower(): c for c in codes}
    w = want.strip().lower()
    if w in low:
        return [low[w]]
    return difflib.get_close_matches(w, low.keys(), n=5, cutoff=0.55)


def _latest_per_group(builds: list) -> list:
    groups = {}
    for b in builds:
        key = (b["repo"], b["variant"], b["flavor"])
        if key not in groups or b["date"] > groups[key]["date"]:
            groups[key] = b
    return sorted(groups.values(), key=lambda b: b["date"], reverse=True)


def _pretty_date(value: str) -> str:
    return f"{value[6:8]}/{value[4:6]}/{value[:4]}" if len(value) >= 8 else value or "?"


def _msg_devices(builds: list) -> str:
    by_repo = {}
    for b in builds:
        entry = by_repo.setdefault(b["repo"], {})
        old = entry.get(b["codename"])
        if not old or b["date"] > old:
            entry[b["codename"]] = b["date"]
    lines = ["📱 **Bootleggers ROM** — aparelhos nos feeds do SourceForge\n"]
    for key, repo in _REPOS.items():
        devices = by_repo.get(key, {})
        lines.append(f"**{repo['label']}** ({len(devices)} aparelhos):")
        lines.append(
            " ".join(f"`{c}`" for c in sorted(devices, key=str.lower))
            or "`nenhum`"
        )
        lines.append("")
    lines += [
        "Ex: `,btlg mido` | `,btlg mido all` | `,btlg mido bkp`",
        "⚠️ O feed do SourceForge mostra apenas os arquivos mais recentes;",
        "   a lista pode não cobrir todos os aparelhos já publicados.",
        f"📂 [Arquivos oficiais]({_REPOS['official']['files']}) | "
        f"[Backup]({_REPOS['backup']['files']})",
    ]
    return "\n".join(lines)


def _msg_build(b: dict) -> str:
    repo = _REPOS[b["repo"]]["label"]
    variant = " ".join(x for x in (b["variant"], b["flavor"]) if x)
    msg = (
        f"📱 **Bootleggers — {b['codename']}**\n"
        f"🏷️ {repo}" + (f" · {variant}" if variant else "") + "\n"
        f"🤖 v{b['version']} · 📅 {_pretty_date(b['date'])}\n"
        f"📦 {_human(b['size'])}\n"
    )
    if b["md5"]:
        msg += f"🔑 `MD5 {b['md5']}`\n"
    msg += (
        f"\n⬇️ [DOWNLOAD]({b['url']})\n"
        f"📂 [Pasta da build]({b['folder']})\n"
        f"📝 <code>{b['name']}</code>"
    )
    return msg


def _msg_code(builds: list, code: str, show_all: bool) -> str:
    latest = _latest_per_group(builds)
    if not latest:
        return f"`Sem builds para {code}.`"
    if show_all:
        lines = [f"📱 **Bootleggers — {code}** ({len(builds)} builds)\n"]
        for b in sorted(builds, key=lambda x: x["date"], reverse=True)[:18]:
            label = " ".join(
                x for x in (_REPOS[b["repo"]]["label"], b["variant"], b["flavor"])
                if x
            )
            lines.append(
                f"• [{label} v{b['version']} · {_pretty_date(b['date'])} · "
                f"{_human(b['size'])}]({b['url']})"
            )
        if len(builds) > 18:
            lines.append(f"`… e mais {len(builds) - 18} builds.`")
        lines.append(f"\n📂 [Oficial]({_REPOS['official']['files']}) | [Backup]({_REPOS['backup']['files']})")
        return "\n".join(lines)
    msg = _msg_build(latest[0])
    if len(latest) > 1:
        msg += "\n\n**Outras variantes:**"
        for b in latest[1:7]:
            label = " ".join(
                x for x in (_REPOS[b["repo"]]["label"], b["variant"], b["flavor"])
                if x
            )
            msg += f"\n• [{label} · {_pretty_date(b['date'])}]({b['url']})"
        if len(latest) > 7:
            msg += f"\n`… use ,btlg {code} all para ver todas.`"
    return msg


@kannax.on_cmd(
    "btlg",
    about={
        "header": "Bootleggers ROM por codinome",
        "description": "Busca builds nos repos oficial e backup do Bootleggers no SourceForge e devolve o link de download.",
        "usage": "{tr}btlg [codinome] [all|ofc|bkp]  (ex: {tr}btlg mojito)",
        "flags": {},
        "examples": [
            "{tr}btlg           # lista aparelhos disponíveis",
            "{tr}btlg mojito    # última build do aparelho",
            "{tr}btlg mido all  # todas as builds de mido",
            "{tr}btlg mido bkp  # só do repo de backup",
        ],
    },
)
async def btlg_(message: Message):
    """bootleggers rom latest build by codename"""
    args = (message.input_str or "").strip().split()
    skip = {"all", "todas", "tudo", "ofc", "oficial", "official", "bkp", "backup"}
    show_all = any(a.lower() in ("all", "todas", "tudo") for a in args)
    repo_filter = None
    for arg in args:
        word = arg.lower()
        if word in ("ofc", "oficial", "official"):
            repo_filter = "official"
        elif word in ("bkp", "backup"):
            repo_filter = "backup"
    code = next((a for a in args if a.lower() not in skip), None)
    await message.edit("`Buscando builds do Bootleggers...`")
    try:
        builds = await asyncio.to_thread(_all)
    except Exception as e:
        await message.edit(f"`Falha ao ler o SourceForge: {e}`", del_in=10)
        return
    if not builds:
        await message.edit("`Não consegui ler os feeds do SourceForge agora.`", del_in=10)
        return
    if not code:
        await message.edit(_msg_devices(builds), disable_web_page_preview=True)
        return
    codes = _match(builds, code)
    if not codes:
        sample = ", ".join(
            f"`{c}`" for c in sorted({b["codename"] for b in builds}, key=str.lower)[:25]
        )
        await message.edit(
            f"`{code} não encontrado no Bootleggers.`\n"
            f"Alguns aparelhos: {sample}\n"
            "`Use ,btlg sem argumentos para ver a lista completa.`",
            del_in=15,
        )
        return
    exact = next((c for c in codes if c.lower() == code.lower()), None)
    target = exact or codes[0]
    found = [b for b in builds if b["codename"] == target]
    if repo_filter:
        found = [b for b in found if b["repo"] == repo_filter]
    if not found:
        await message.edit(
            f"`Sem builds de {target} no repo {repo_filter}.`", del_in=10
        )
        return
    if len(codes) > 1 and not exact:
        hint = "\n\nOutros parecidos: " + ", ".join(
            f"`{c}`" for c in codes if c != target
        )
    else:
        hint = ""
    await message.edit(
        _msg_code(found, target, show_all) + hint, disable_web_page_preview=True
    )
