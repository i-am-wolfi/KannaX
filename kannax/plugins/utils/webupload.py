import asyncio
from os import path as ospath
from os import remove

from kannax import Config, Message, kannax
from kannax.utils import progress
from kannax.utils.webupload_hosts import HOSTS, upload_file


@kannax.on_cmd(
    "web",
    about={
        "header": "Envia arquivos para hosts de upload sem API key",
        "description": "Use um caminho local ou responda a uma mídia.",
        "usage": "{tr}web [pomf2|tmpfiles|filebin|gofile] [caminho do arquivo]",
        "types": list(HOSTS),
        "examples": [
            "{tr}web pomf2 downloads/teste.zip",
            "{tr}web gofile  (respondendo a um arquivo)",
        ],
    },
)
async def web(message: Message):
    args = (message.input_str or "").strip().split()
    host = args[0].lower() if args else ""
    if host not in HOSTS:
        await message.err(
            f"Host inválido. Use um de: {', '.join(HOSTS)}", del_in=8
        )
        return

    file_path = " ".join(args[1:])
    downloaded = False
    if not file_path:
        reply = message.reply_to_message
        if not reply or not reply.media:
            await message.err("Responda a uma mídia ou informe o caminho.", del_in=8)
            return
        await message.edit("`Baixando mídia...`")
        file_path = await message.client.download_media(
            message=reply,
            file_name=Config.DOWN_PATH,
            progress=progress,
            progress_args=(message, "baixando"),
        )
        if message.process_is_canceled:
            await message.err("Processo cancelado!")
            return
        if not file_path:
            await message.err("Falha ao baixar a mídia.", del_in=8)
            return
        downloaded = True
    elif not ospath.isfile(file_path):
        await message.err(f"Arquivo não encontrado: {file_path}", del_in=8)
        return

    try:
        await message.edit(f"`Enviando arquivo para {host}...`")
        url = await asyncio.to_thread(upload_file, host, file_path)
    except Exception as err:
        await message.err(f"`Falha no upload: {err}`", del_in=10)
        return
    finally:
        if downloaded:
            try:
                remove(file_path)
            except OSError:
                pass
    await message.edit(f"**Upload ({host}):**\n{url}", disable_web_page_preview=True)
