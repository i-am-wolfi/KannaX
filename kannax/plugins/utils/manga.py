"""Busca de mangá na AniList (baseado no .anime, mas para MANGA)."""

from html import escape

from aiohttp import ClientSession

from kannax import Message, kannax
from kannax.utils import post_to_telegraph as post_to_tp

_QUERY = """
query ($id: Int, $idMal: Int, $search: String, $type: MediaType, $asHtml: Boolean) {
  Media (id: $id, idMal: $idMal, search: $search, type: $type) {
    id
    idMal
    title { romaji english native }
    format
    status
    description (asHtml: $asHtml)
    startDate { year month day }
    chapters
    volumes
    countryOfOrigin
    source (version: 2)
    coverImage { extraLarge }
    bannerImage
    genres
    averageScore
    isAdult
    siteUrl
  }
}
"""


def _flag(country: str) -> str:
    code = (country or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        return "🏳️"
    return "".join(chr(0x1F1E6 + ord(char) - 65) for char in code)


async def _search(vars_: dict) -> dict:
    async with ClientSession() as session:
        async with session.post(
            "https://graphql.anilist.co",
            json={"query": _QUERY, "variables": vars_},
            timeout=30,
        ) as resp:
            return await resp.json()


@kannax.on_cmd(
    "manga",
    about={
        "header": "Manga Search",
        "description": "Busca mangá na AniList (sem API key).",
        "flags": {
            "-mid": "Buscar por MAL ID",
            "-wp": "Mostrar como preview de link",
        },
        "usage": "{tr}manga [flag] [nome | ID]",
        "examples": ["{tr}manga One Piece", "{tr}manga -mid 21"],
    },
)
async def manga_search(message: Message):
    query = (message.filtered_input_str or "").strip()
    if not query:
        await message.err("Informe o nome ou ID do mangá.", del_in=5)
        return
    vars_ = {"search": query, "type": "MANGA", "asHtml": True}
    if query.isdigit():
        vars_ = {"id": int(query), "type": "MANGA", "asHtml": True}
        if "-mid" in message.flags:
            vars_ = {"idMal": int(query), "type": "MANGA", "asHtml": True}

    await message.edit("`Buscando mangá...`")
    try:
        result = await _search(vars_)
    except Exception as err:
        await message.err(f"`Falha na AniList: {err}`", del_in=8)
        return
    if result.get("errors"):
        await message.err(f"`{result['errors'][0].get('message')}`", del_in=8)
        return
    data = result.get("data", {}).get("Media")
    if not data:
        await message.err("`Mangá não encontrado.`", del_in=5)
        return

    title = data["title"]
    romaji = title.get("romaji") or ""
    english = title.get("english") or romaji
    native = title.get("native") or romaji
    c_flag = _flag(data.get("countryOfOrigin"))
    genres = data.get("genres") or []
    cover = (data.get("coverImage") or {}).get("extraLarge") or data.get("bannerImage")
    start = data.get("startDate") or {}
    synopsis = data.get("description") or "Sem sinopse."
    url = data.get("siteUrl") or "https://anilist.co"

    html = (
        f"<img src='{cover}'/>"
        f"<h1>[{c_flag}] {escape(native)}</h1>"
        f"<h3>Sinopse:</h3>{synopsis}<br>"
        f"<b>Início:</b> {start.get('day') or '-'}/{start.get('month') or '-'}/{start.get('year') or '-'}<br>"
        f"<b>Capítulos:</b> {data.get('chapters') or '?'} | "
        f"<b>Volumes:</b> {data.get('volumes') or '?'}<br>"
        f"<a href='{url}'>Ver na AniList</a>"
    )
    try:
        synopsis_link = post_to_tp(english or romaji, html)
    except Exception:
        synopsis_link = url

    caption = (
        f"[{c_flag}]**{romaji or english}**\n\n"
        f"**ID | MAL ID:** `{data.get('id')}` | `{data.get('idMal')}`\n"
        f"➤ **FORMATO:** `{data.get('format')}`\n"
        f"➤ **GÊNEROS:** `{', '.join(genres) or '?'}`\n"
        f"➤ **CAPÍTULOS:** `{data.get('chapters') or '?'}` "
        f"➤ **VOLUMES:** `{data.get('volumes') or '?'}`\n"
        f"➤ **STATUS:** `{data.get('status')}`\n"
        f"➤ **SCORE:** `{data.get('averageScore') or '?'}%` 🌟\n"
        f"📖 [Sinopse & mais]({synopsis_link})"
    )
    if "-wp" in message.flags:
        await message.edit(f"[\u200b]({cover}) {caption}")
        return
    if cover:
        await message.reply_photo(cover, caption=caption)
        await message.delete()
    else:
        await message.edit(caption)
