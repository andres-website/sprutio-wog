"""Текстовый файл с русским текстом, где 1024-й байт — середина символа UTF-8, открывается в редакторе.

binaryornot (оригинал) по первым 1024 байтам считал такой файл двоичным («File has binary content»).
Двоичный файл (с нулевыми байтами) по-прежнему не открывается.
"""
import os

import pytest

from fmclient import FMError
from test_remote import remote, rwork  # noqa: F401  (фикстуры удалённых серверов)

# 7 ASCII-байт + 508 двухбайтных «я» = 1023 байта: следующая «я» разрезана границей 1024
SPLIT = "<?php\n " + "я" * 600 + "\n"


@pytest.mark.orig_differs(strict=True)
def test_home_split_utf8_is_text(fm, work):
    assert len(SPLIT.encode()[:1024].decode("utf-8", "ignore").encode()) == 1023
    fm.write(work + "/split.php", SPLIT)
    assert fm.read(work + "/split.php")["content"] == SPLIT


def test_home_binary_still_refused(fm, work):
    png = os.path.join(os.path.dirname(__file__), "..", "..", "sprutio", "app", "public", "logo.png")
    with open(png, "rb") as f:
        fm.upload(work, "logo.png", f.read())
    with pytest.raises(FMError) as e:
        fm.read(work + "/logo.png")
    assert "binary" in str(e.value).lower()


@pytest.mark.orig_differs(strict=False)
def test_remote_split_utf8_is_text(remote, rwork):  # noqa: F811
    remote.touch(rwork + "/split.php", SPLIT)
    assert remote.read(rwork + "/split.php")["content"] == SPLIT
