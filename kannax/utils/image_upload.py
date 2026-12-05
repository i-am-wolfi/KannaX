"""Upload de imagens para um host público, sem depender do telegra.ph.

Os plugins Xtra chamam ``upload_image(path)`` (antes do
html_telegraph_poster, que hoje falha com "Error while uploading the image").
"""

from kannax.utils.webupload_hosts import upload_file


def upload_image(path: str) -> str:
    """Devolve uma URL pública direta para a imagem."""
    return upload_file("pomf2", path)
