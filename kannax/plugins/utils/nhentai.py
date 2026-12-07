"""Busca no nhentai via API v2 (sem scraping, sem chave).

Conteúdo adulto: o comando devolve apenas texto e links, nunca envia
imagens automaticamente.
"""

from aiohttp import ClientResponseError, ClientSession

from kannax import Message, kannax

_BASE = "https://nhentai.net"
_API = f"{_BASE}/api/v2"
_UA = {"User-Agent": "Mozilla/5.0 (compatible; KannaX nhentai)"}


async def _get(path: str, params: dict | None = None) -> dict:
    async with ClientSession(headers=_UA) as session:
        async with session.get(
            f"{_API}{path}", params=params, timeout=30
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


def _title(text: str, limit: int = 90) -> str:
    text = text or "Sem título"
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _detail(gallery: dict) -> str:
    title = (
        (gallery.get("title") or {}).get("pretty")
        or (gallery.get("title") or {}).get("english")
        or "Sem título"
    )
    tags = [
        tag.get("name")
        for tag in (gallery.get("tags") or [])
        if tag.get("name")
    ]
    lines = [
        f"🔞 **{_title(title)}**",
        f"🆔 `{gallery.get('id')}` · 📄 `{gallery.get('num_pages') or '?'}` páginas · "
        f"❤️ `{gallery.get('num_favorites') or 0}`",
    ]
    if tags:
        lines.append("🏷️ " + ", ".join(f"`{t}`" for t in tags[:12]))
    lines.append(f"🔗 [Abrir no nhentai]({_BASE}/g/{gallery.get('id')}/)")
    return "\n".join(lines)


@kannax.on_cmd(
    "nhentai",
    about={
        "header": "Busca nhentai (conteúdo adulto)",
        "description": "Busca por nome ou ID. Mostra apenas texto e links.",
        "flags": {"-full": "Detalhes/tags da primeira galeria encontrada"},
        "usage": "{tr}nhentai [flag] [termo | ID]",
        "examples": ["{tr}nhentai one piece", "{tr}nhentai 1", "{tr}nhentai -full one piece"],
    },
)
async def nhentai_(message: Message):
    query = (message.filtered_input_str or "").strip()
    if not query:
        await message.err("Informe um termo ou ID.", del_in=5)
        return
    await message.edit("`Buscando no nhentai...`")
    try:
        if query.isdigit():
            gallery = await _get(f"/galleries/{int(query)}")
            out = _detail(gallery)
        else:
            data = await _get("/search", {"query": query, "page": 1})
            results = data.get("result") or []
            if not results:
                await message.edit("`Nada encontrado.`", del_in=5)
                return
            if "-full" in message.flags:
                gallery = await _get(f"/galleries/{results[0]['id']}")
                out = _detail(gallery)
            else:
                lines = [
                    f"🔞 **nhentai:** `{query}` ({data.get('total', len(results))} resultados)",
                    "",
                ]
                for item in results[:8]:
                    title = _title(item.get("english_title") or item.get("japanese_title"))
                    lines.append(
                        f"• [{_title(title)}]({_BASE}/g/{item['id']}/) "
                        f"· `{item.get('num_pages') or '?'}p` "
                        f"· ❤️{item.get('num_favorites') or 0}"
                    )
                out = "\n".join(lines)
    except ClientResponseError as err:
        if err.status == 404:
            await message.edit(
                "`Galeria não encontrada (removida do nhentai ou ID inválido).`",
                del_in=8,
            )
        else:
            await message.err(f"`Falha no nhentai: {err}`", del_in=10)
        return
    except Exception as err:
        await message.err(f"`Falha no nhentai: {err}`", del_in=10)
        return
    await message.edit(out, disable_web_page_preview=True)
