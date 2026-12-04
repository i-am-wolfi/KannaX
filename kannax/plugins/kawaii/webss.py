import asyncio
import os
from re import match

import aiofiles

from kannax import Config, Message, kannax
from kannax.utils.screenshot import screenshot


@kannax.on_cmd("webss", about={"header": "Get snapshot of a website"})
async def webss(message: Message):
    if not Config.GOOGLE_CHROME_BIN:
        await message.edit(
            "`GOOGLE_CHROME_BIN não configurado. Instale o Chrome/Chromium e defina a variável.`",
            del_in=8,
        )
        return
    link_match = match(r"\bhttps?://.*\.\S+", message.input_str)
    if not link_match:
        await message.err("I need a valid link to take screenshots from.")
        return
    link = link_match.group()
    png, _, _ = await screenshot(
        link, Config.GOOGLE_CHROME_BIN, report=message.edit
    )
    message_id = message.message_id
    if message.reply_to_message:
        message_id = message.reply_to_message.message_id
    file_path = os.path.join(Config.DOWN_PATH, "screenshot.png")
    async with aiofiles.open(file_path, "wb") as out_file:
        await out_file.write(png)
    await asyncio.gather(
        message.delete(),
        message.client.send_document(
            chat_id=message.chat.id,
            document=file_path,
            caption=link,
            reply_to_message_id=message_id,
        ),
    )
    os.remove(file_path)
