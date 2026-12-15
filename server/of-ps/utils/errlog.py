# -*- coding: utf-8 -*-
"""被吞掉的异常也要留痕。

背景：服务端里有不少 `except Exception: pass`（容错用，不能改控制流）。
问题是出故障时日志里什么都看不到，只能靠猜。

用法：`except Exception:` 里调 `errlog.note("模块.场景")`。
- 计数，第一次与每 50 次打一条 warning（带 traceback）；
- 进程退出时打一份汇总，谁被吞得最多一眼能看到。
"""
import collections
import logging
import sys

_counts = collections.Counter()
LAST = None

def note(key, exc=None):
    """记一次被吞的异常。返回累计次数。"""
    global LAST
    _counts[key] += 1
    n = _counts[key]
    LAST = key
    if exc is None:
        exc = sys.exc_info()[1]
    if n == 1 or n % 50 == 0:
        try:
            logging.getLogger("errors").warning(
                "[吞异常] %s 第 %d 次: %r%s",
                key, n, exc, "" if sys.exc_info()[0] else "（无 traceback）",
                exc_info=bool(sys.exc_info()[0]),
            )
        except Exception:
            pass
    return n

def summary():
    if not _counts:
        return "无"
    return ", ".join("%s=%d" % (k, v) for k, v in _counts.most_common())

def dump_summary():
    try:
        if _counts:
            logging.getLogger("errors").warning("[吞异常] 本次运行统计：%s", summary())
    except Exception:
        pass
