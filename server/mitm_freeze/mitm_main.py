# -*- coding: utf-8 -*-
"""把 mitmdump 冻成单文件（给便携包用）。"""
import sys

if __name__ == "__main__":
    from mitmproxy.tools.main import mitmdump
    sys.argv[0] = "mitmdump"
    mitmdump()
