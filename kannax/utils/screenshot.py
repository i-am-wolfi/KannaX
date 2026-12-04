"""Screenshot local via Selenium — lógica compartilhada por .print e .webss."""

import asyncio

from selenium import webdriver

_JS_SIZE = (
    "return Math.max(document.body.scroll{0}, document.body.offset{0}, "
    "document.documentElement.client{0}, document.documentElement.scroll{0}, "
    "document.documentElement.offset{0});"
)


async def screenshot(link: str, chrome_bin: str, report=None):
    """Devolve (png_bytes, altura, largura) da página.

    ``report`` é um opcional ``async def (texto)`` para mensagens de progresso.
    O Chrome só é iniciado se ``chrome_bin`` for fornecido.
    """
    if not chrome_bin:
        raise RuntimeError("GOOGLE_CHROME_BIN não configurado")

    options = webdriver.ChromeOptions()
    options.binary_location = chrome_bin
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--test-type")
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")

    async def _say(text):
        if report is not None:
            await report(text)

    await _say("`Processando ...`")
    driver = await asyncio.to_thread(webdriver.Chrome, options=options)
    try:
        await asyncio.to_thread(driver.get, link)
        height = await asyncio.to_thread(
            driver.execute_script, _JS_SIZE.format("Height")
        )
        width = await asyncio.to_thread(
            driver.execute_script, _JS_SIZE.format("Width")
        )
        await asyncio.to_thread(driver.set_window_size, width + 125, height + 70)
        wait_for = int(height / 1000)
        await asyncio.sleep(5)
        await _say(
            "`Gerando screenshot da página ...`\n"
            f"`Altura = {height}px`\n`Largura = {width}px`\n"
            f"`Aguardando ({wait_for}s) pelo carregamento.`"
        )
        await asyncio.sleep(5 + wait_for)
        png = await asyncio.to_thread(driver.get_screenshot_as_png)
    finally:
        await asyncio.to_thread(driver.quit)
    return png, height, width
