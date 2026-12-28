# -*- coding: utf-8 -*-
"""Build the three requirement-analysis diagrams as HTML+inline SVG and export PNG with headless Chrome."""
from pathlib import Path
import html
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_build" / "figures_src"
OUT = ROOT / "figures"
SRC.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

FONT = "'Microsoft YaHei', 'Noto Sans SC', 'PingFang SC', sans-serif"
INK = "#263142"
MUTED = "#667085"
SOFT = "#98A2B3"
RULE = "#D4D9E0"
PAPER = "#F7F4EE"
ACCENT = "#B5472A"
ACCENT_TINT = "#FBE9E2"
WHITE = "#FFFFFF"


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def text(x, y, value, size=22, fill=INK, weight=400, anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(value)}</text>'
    )


def svg_document(viewbox_w, viewbox_h, title, desc, body, extra_defs=""):
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
  html, body {{ margin: 0; padding: 0; background: {WHITE}; overflow: hidden; }}
  svg {{ display: block; width: {viewbox_w}px; height: {viewbox_h}px; }}
  text {{ font-kerning: normal; }}
</style>
</head>
<body>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {viewbox_w} {viewbox_h}" width="{viewbox_w}" height="{viewbox_h}" role="img" aria-labelledby="diagram-title diagram-desc">
<title id="diagram-title">{esc(title)}</title>
<desc id="diagram-desc">{esc(desc)}</desc>
<defs>
  <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M 0 0 L 10 5 L 0 10 z" fill="{MUTED}"/>
  </marker>
  {extra_defs}
</defs>
{body}
</svg>
</body>
</html>
'''


def rounded_rect(x, y, w, h, r, fill=WHITE, stroke=RULE, sw=1.5, extra=""):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'
    )


def flow_svg():
    W, H = 1400, 486
    body = []
    boxes = [
        (32, "选 / 拍食材", ["常见或自定义", "相册或相机选图"]),
        (304, "识别与确认", ["模型返回食材清单", "删减后加入或直达"]),
        (576, "生成菜谱", ["异步任务，轮询状态", "失败重试 / 超时提示"]),
        (848, "查看并入采购", ["分量换算、步骤计时", "按菜谱分组写入"]),
        (1120, "勾选与复制", ["已购划线、删除清空", "复制 ☑/☐ 文本清单"]),
    ]
    # phase backgrounds
    for x1, x2 in [(20, 564), (564, 1108), (1108, 1380)]:
        body.append(f'<rect x="{x1}" y="18" width="{x2-x1}" height="274" rx="18" fill="{PAPER}"/>')
    # central phase (AI) is focal; soft accent ring behind
    body.append(f'<rect x="568" y="22" width="536" height="266" rx="16" fill="none" stroke="#E8C9B9" stroke-width="1.5"/>')
    phases = [
        (292, "01　食材识别"),
        (836, "02　菜谱生成"),
        (1244, "03　采购执行"),
    ]
    for cx, label in phases:
        body.append(text(cx, 51, label, size=20, fill=INK, weight=700, anchor="middle"))
    # arrows behind boxes
    guide_y = 166
    for i in range(len(boxes) - 1):
        x = boxes[i][0]
        start = x + 248 + 1
        end = boxes[i + 1][0] - 3
        body.append(f'<line x1="{start}" y1="{guide_y}" x2="{end}" y2="{guide_y}" stroke="{MUTED}" stroke-width="2" marker-end="url(#arrow)"/>')
    # boxes and labels
    for idx, (x, title, subs) in enumerate(boxes, 1):
        y, w, h = 82, 248, 168
        focal = idx == 3
        body.append(rounded_rect(x, y, w, h, 12, fill=WHITE, stroke=ACCENT if focal else RULE, sw=1.8 if focal else 1.5))
        body.append(f'<circle cx="{x+31}" cy="{y+31}" r="16" fill="{ACCENT_TINT if focal else "#EEF1F5"}"/>')
        body.append(text(x + 31, y + 37, f"{idx:02d}", size=16, fill=ACCENT if focal else MUTED, weight=700, anchor="middle"))
        body.append(text(x + 58, y + 54, title, size=28, fill=INK, weight=700))
        body.append(text(x + 22, y + 103, subs[0], size=22, fill=MUTED))
        body.append(text(x + 22, y + 136, subs[1], size=22, fill=MUTED))
    # exception band
    body.append(rounded_rect(32, 314, 1336, 146, 14, fill="#FCF6F2", stroke="#E8D4C8", sw=1.4))
    body.append(f'<rect x="32" y="314" width="7" height="146" rx="3.5" fill="{ACCENT}"/>')
    body.append(text(54, 349, "异常与降级", size=22, fill=ACCENT, weight=700))
    body.append(text(190, 349, "识别失败或无结果 → 重试，手动选择始终可用；任务失败 → 自动重试或重新生成；", size=22, fill=INK))
    body.append(text(54, 389, "等待超过 5 分钟 → 提示稍后重试，已选食材不丢失；用户取消选图 → 静默返回，不视为失败。", size=22, fill=INK))
    body.append(text(54, 429, "采购：同次加入的同名食材按数量合并；再次加入同来源项时更新原项并恢复为未购。", size=22, fill=MUTED))
    desc = "从选拍食材、视觉识别与确认、异步生成菜谱、查看并加入采购，到勾选复制采购清单的五步闭环，以及识别和生成异常时的降级路径。"
    return svg_document(W, H, "404菜谱核心业务闭环", desc, "\n".join(body))


def tree_svg():
    W, H = 1240, 492
    body = []
    col_w, gap, x0 = 226, 14, 27
    centers = [x0 + col_w / 2 + i * (col_w + gap) for i in range(5)]
    root_x, root_y, root_w, root_h = 370, 22, 500, 78
    body.append(rounded_rect(root_x, root_y, root_w, root_h, 14, fill=INK, stroke=INK))
    body.append(text(620, 57, "404菜谱", size=30, fill=WHITE, weight=700, anchor="middle"))
    body.append(text(620, 83, "AI 智能菜谱助手 · 微信小程序", size=18, fill="#D9E0EA", anchor="middle"))
    # connectors
    body.append(f'<line x1="620" y1="100" x2="620" y2="122" stroke="{MUTED}" stroke-width="1.8"/>')
    body.append(f'<line x1="{centers[0]}" y1="122" x2="{centers[-1]}" y2="122" stroke="{MUTED}" stroke-width="1.8"/>')
    for cx in centers:
        body.append(f'<line x1="{cx}" y1="122" x2="{cx}" y2="146" stroke="{MUTED}" stroke-width="1.8"/>')
    columns = [
        ("菜谱发现", ["首页精选与入口", "关键词搜索与分页", "分类浏览与快捷筛选", "菜谱详情（三来源）", "份量换算与步骤计时"]),
        ("食材决策", ["常见食材快捷勾选", "自定义食材输入", "拍照识别与结果确认", "AI 生成与任务跟踪"]),
        ("场景配餐", ["配餐条件表单", "套餐方案生成与查看", "套餐食材转采购单"]),
        ("后厨问答", ["多轮烹饪问答", "快捷提问入口", "等待态与失败兜底"]),
        ("个人中心", ["登录与资料维护", "收藏与浏览历史", "采购单管理", "自创菜谱创作", "发布 / 下架 / 删除"]),
    ]
    for cx, (head, children) in zip(centers, columns):
        left = cx - col_w / 2
        body.append(rounded_rect(left, 146, col_w, 50, 9, fill=INK, stroke=INK))
        body.append(text(cx, 179, head, size=23, fill=WHITE, weight=700, anchor="middle"))
        for j, child in enumerate(children):
            top = 210 + j * 52
            body.append(rounded_rect(left, top, col_w, 44, 8, fill=WHITE, stroke=RULE, sw=1.3))
            body.append(text(left + 14, top + 29, child, size=21, fill=INK))
    desc = "404菜谱功能分为菜谱发现、食材决策、场景配餐、后厨问答和个人中心五个功能域，各自包含的子功能逐项列于对应列中。"
    return svg_document(W, H, "404菜谱功能结构图", desc, "\n".join(body))


def actor(cx, top, label, scale=1.0):
    # stick figure, origin top of head centre
    s = scale
    parts = [
        f'<circle cx="{cx}" cy="{top + 22*s}" r="{20*s}" fill="{WHITE}" stroke="{INK}" stroke-width="{2.2*s}"/>',
        f'<line x1="{cx}" y1="{top + 42*s}" x2="{cx}" y2="{top + 102*s}" stroke="{INK}" stroke-width="{2.2*s}"/>',
        f'<line x1="{cx - 38*s}" y1="{top + 63*s}" x2="{cx + 38*s}" y2="{top + 63*s}" stroke="{INK}" stroke-width="{2.2*s}"/>',
        f'<line x1="{cx}" y1="{top + 102*s}" x2="{cx - 29*s}" y2="{top + 142*s}" stroke="{INK}" stroke-width="{2.2*s}"/>',
        f'<line x1="{cx}" y1="{top + 102*s}" x2="{cx + 29*s}" y2="{top + 142*s}" stroke="{INK}" stroke-width="{2.2*s}"/>',
        text(cx, top + 174 * s, label, size=22, fill=INK, weight=700, anchor="middle"),
    ]
    return "\n".join(parts)


def usecase_svg():
    W, H = 1240, 1028
    body = []
    # main system boundary
    body.append(rounded_rect(250, 38, 740, 760, 20, fill="#FCFBF8", stroke="#CBD2DB", sw=1.5))
    body.append(text(620, 79, "404菜谱微信小程序", size=23, fill=INK, weight=700, anchor="middle"))
    cases = [
        "浏览、搜索与分类筛选",
        "拍照识别食材",
        "按食材生成菜谱",
        "智能配餐与采购联动",
        "后厨烹饪问答",
        "管理个人数据（收藏 / 历史 / 采购单）",
        "创作与发布自创菜谱",
    ]
    ys = []
    for i, label in enumerate(cases):
        top = 112 + i * 94
        cy = top + 38
        ys.append(cy)
        body.append(f'<ellipse cx="620" cy="{cy}" rx="292" ry="38" fill="{WHITE}" stroke="{ACCENT if i == 2 else "#7C8796"}" stroke-width="{1.9 if i == 2 else 1.4}"/>')
        body.append(text(620, cy + 8, label, size=22, fill=INK, weight=700 if i == 2 else 400, anchor="middle"))
    # primary actor
    body.append(actor(108, 330, "普通用户"))
    # associations from actor to all use cases
    fan_x, fan_y = 165, 390
    for cy in ys:
        body.append(f'<line x1="{fan_x}" y1="{fan_y}" x2="328" y2="{cy}" stroke="{MUTED}" stroke-width="1.5" stroke-linecap="round"/>')
    # maintenance boundary
    body.append(rounded_rect(250, 820, 740, 144, 18, fill=PAPER, stroke="#DDD3C4", sw=1.4))
    body.append(text(620, 855, "后台运维（非小程序界面）", size=19, fill=MUTED, weight=700, anchor="middle"))
    body.append(f'<ellipse cx="620" cy="915" rx="238" ry="37" fill="{WHITE}" stroke="#7C8796" stroke-width="1.4"/>')
    body.append(text(620, 923, "配置与运维 AI 服务", size=22, fill=INK, anchor="middle"))
    body.append(actor(1090, 846, "系统维护者", scale=0.92))
    body.append(f'<line x1="1005" y1="915" x2="862" y2="915" stroke="{MUTED}" stroke-width="1.5" stroke-linecap="round"/>')
    body.append(text(620, 1006, "注：本图仅画直接参与者与目标；包含、扩展关系见正文 3.2。", size=18, fill=SOFT, anchor="middle"))
    desc = "普通用户使用浏览搜索、拍照识别、按食材生成菜谱、智能配餐、后厨问答、管理个人数据与创作发布七类用例；系统维护者另行配置与运维 AI 服务。"
    return svg_document(W, H, "404菜谱用例图", desc, "\n".join(body))


def export_png(html_path: Path, png_path: Path, w: int, h: int):
    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    browser = next((p for p in chrome_candidates if Path(p).exists()), None)
    if not browser:
        raise RuntimeError("No Chrome/Edge found for PNG export")
    with tempfile.TemporaryDirectory(prefix="req-fig-profile-") as profile:
        args = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            "--disable-extensions",
            f"--user-data-dir={profile}",
            "--force-device-scale-factor=2",
            f"--window-size={w},{h}",
            f"--screenshot={png_path}",
            html_path.resolve().as_uri(),
        ]
        cp = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        if cp.returncode != 0 or not png_path.exists():
            raise RuntimeError(f"Browser export failed ({cp.returncode}): {cp.stderr[-1200:]}")


def main():
    diagrams = [
        ("fig1-core-flow", flow_svg(), 1400, 486),
        ("fig2-function-tree", tree_svg(), 1240, 492),
        ("fig3-use-cases", usecase_svg(), 1240, 1028),
    ]
    for slug, markup, w, h in diagrams:
        html_path = SRC / f"{slug}.html"
        html_path.write_text(markup, encoding="utf-8")
        png_path = OUT / f"{slug}.png"
        export_png(html_path, png_path, w, h)
        print(f"{slug}: {png_path} ({png_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
