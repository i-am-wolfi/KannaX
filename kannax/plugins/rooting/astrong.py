# alwaysstrong zips (latest release via GitLab)

"""manda os links do AlwaysStrong mais recente. Ex: ,astrong"""

import asyncio

import requests

from kannax import Message, kannax

_UA = {"User-Agent": "Mozilla/5.0 (compatible; KannaX)"}
_API = "https://gitlab.com/api/v4/projects/Evokerr%2FAlwaysStrong/releases"
_PAGE = "https://gitlab.com/Evokerr/AlwaysStrong/-/releases"


def _latest():
    resp = requests.get(_API, params={"per_page": 1}, headers=_UA, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    if not data:
        raise RuntimeError("nenhuma release encontrada")
    release = data[0]
    tag = release["tag_name"]
    assets = release.get("assets", {})
    zips = [
        link["url"]
        for link in assets.get("links", [])
        if link.get("url", "").lower().endswith(".zip")
    ]
    if not zips:
        zips = [
            src["url"]
            for src in assets.get("sources", [])
            if src.get("format") == "zip" and src.get("url")
        ]
    if not zips:
        raise RuntimeError(f"sem ZIP na release {tag}")
    return tag, zips


@kannax.on_cmd(
    "astrong",
    about={
        "header": "AlwaysStrong mais recente",
        "description": "Manda os links dos ZIPs do AlwaysStrong oficial (GitLab).",
        "usage": "{tr}astrong",
    },
)
async def astrong_(message: Message):
    """latest alwaysstrong zips"""
    await message.edit("`Buscando AlwaysStrong...`")
    try:
        tag, zips = await asyncio.to_thread(_latest)
    except Exception as e:
        await message.edit(f"`Falha buscando AlwaysStrong: {e}`", del_in=10)
        return
    lines = [f"💪 **AlwaysStrong `{tag}`**", f"📄 [Release]({_PAGE})", ""]
    for z in zips:
        name = z.rsplit("/", 1)[1]
        lines.append(f"⬇️ [{name}]({z})")
    await message.edit("\n".join(lines), disable_web_page_preview=True)
