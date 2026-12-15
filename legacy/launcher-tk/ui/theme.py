"""启动器主题：颜色 / 字体 / 间距的唯一定义处。

只做「把散落各处的字面量收拢到一处」，所有取值与原代码逐字节一致，
所以搬完行为不变（可用 tools/split_check.py 之外的方式人工核对）：
  - 颜色：原来各页直接写 "#c0392b" 之类，现在统一走这里的常量
  - 字体：原来散着 ("Microsoft YaHei UI", 10)，现在走 FONT_BODY 等
  - 间距：这一版只登记常用值，暂不替换（换皮时再统一调）

换皮时只改本文件即可：改 C_ERR 的色值、改 FONT_FAMILY 的字体，全站一起变。
"""

# ---- 颜色 ----
C_ERR        = "#c0392b"   # 失败 / 危险
C_ERR_DARK   = "#c92a2a"   # 失败强调（删除类按钮）
C_OK         = "#2b8a3e"   # 成功
C_OK_DARK    = "#1f6f43"   # 成功（深）
C_OK_MID     = "#2c7a4b"   # 成功（中）
C_OK_STRONG  = "#0a7a2f"   # 成功（重）
C_WARN       = "#8a5a00"   # 提醒
C_WARN_DARK  = "#a15c00"   # 提醒（深）
C_MUTED      = "#6b6b6b"   # 次要文字
C_LINE       = "#c9d1d9"   # 分隔线 / 边框
C_LINK       = "#2f6fd0"   # 链接 / 可点文字
C_CARD       = "#f7f9fc"   # 卡片底色
C_BRAND      = "#3B62C9"   # 品牌蓝
C_BRAND_DARK = "#334c8a"   # 品牌蓝（深）
C_BG_DARK    = "#0f1115"   # 深色日志区底色

# ---- 字体 ----
FONT_FAMILY  = "Microsoft YaHei UI"
FONT_BODY    = (FONT_FAMILY, 10)
FONT_SECTION = (FONT_FAMILY, 13, "bold")
FONT_TITLE   = (FONT_FAMILY, 14, "bold")
FONT_MONO    = ("Consolas", 9)

# ---- 间距（登记用，暂不替换）----
PAD_PAGE = 18
PAD_BOX  = 10
PAD_ROW  = 6

__all__ = [
    "C_ERR", "C_ERR_DARK", "C_OK", "C_OK_DARK", "C_OK_MID", "C_OK_STRONG",
    "C_WARN", "C_WARN_DARK", "C_MUTED", "C_LINE", "C_LINK", "C_CARD",
    "C_BRAND", "C_BRAND_DARK", "C_BG_DARK",
    "FONT_FAMILY", "FONT_BODY", "FONT_SECTION", "FONT_TITLE", "FONT_MONO",
    "PAD_PAGE", "PAD_BOX", "PAD_ROW",
]
