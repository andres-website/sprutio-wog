"""Проверка «двоичный ли файл» (форк): обёртка над binaryornot.

binaryornot смотрит первые 1024 байта. Если 1024-й байт попадает в середину многобайтного символа UTF-8
(русский текст), обрезанный символ сбивает его эвристику, и обычный текстовый файл считается двоичным
(редактор: «Файл имеет бинарный формат»). Здесь: кусок без нулевых байтов, который читается как UTF-8
с допуском неполного последнего символа, — текст; всё остальное решает binaryornot, как раньше.
"""
import codecs

from binaryornot.helpers import is_binary_string

CHUNK = 1024


def chunk_is_binary(chunk):
    if not chunk:
        return False
    if b'\0' not in chunk:
        try:
            codecs.getincrementaldecoder('utf-8')().decode(chunk, final=False)
            return False
        except UnicodeDecodeError:
            pass
    return is_binary_string(chunk)


def is_binary(path):
    """Замена binaryornot.check.is_binary для локальных файлов."""
    with open(path, 'rb') as f:
        return chunk_is_binary(f.read(CHUNK))
