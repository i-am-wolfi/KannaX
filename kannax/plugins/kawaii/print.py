# Modulo print by @Hitalo portado para KannaX
# Agora usa o mesmo screenshot local do .webss (sem API de terceiros).

from io import BytesIO
from re import match

from kannax import Config, Message, kannax
from kannax.utils.screenshot import screenshot


@kannax.on_cmd(
    "print",
    about={
        "header": "Site Screenshot",
        "description": "Obtenha screenshot de algum site",
        "usage": "{tr}print [link]",
    },
)
async def printer(message: Message):
    if not Config.GOOGLE_CHROME_BIN:
        await message.edit(
            "`GOOGLE_CHROME_BIN não configurado. Instale o Chrome/Chromium e defina a variável.`",
            del_in=8,
        )
        return
    link_match = match(r"\bhttps?://.*\.\S+", message.input_str)
    if not link_match:
        await message.err("Preciso de um link válido para tirar o print.")
        return
    png, _, _ = await screenshot(
        link_match.group(), Config.GOOGLE_CHROME_BIN, report=message.edit
    )
    photo = BytesIO(png)
    photo.name = "screenshot.png"
    await message.delete()
    await message.client.send_photo(chat_id=message.chat.id, photo=photo)
