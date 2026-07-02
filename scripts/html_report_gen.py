#!/usr/bin/env python3
"""从入库数据生成可视化匹配分析报告（HTML→PDF）。

报告职责：数据可视化、匹配度分析、评分依据、增强建议。
这是给候选人自己看的决策仪表盘，不是给 HR 看的简历。

用法：
  python html_report_gen.py --name 李明 --data-dir ./data --jd zhilian-aiagent-p6 --out report.html
"""
import argparse
import json
import math
import sys
from pathlib import Path

FONTS = '"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei","WenQuanYi Micro Hei",sans-serif'


def score_color(s):
    if s >= 90: return "#1a1a1a"
    if s >= 75: return "#4a4a4a"
    if s >= 60: return "#8a8a8a"
    return "#b8b8b8"


def score_bg(s):
    if s >= 90: return "#e0e0e0"
    if s >= 75: return "#ececec"
    if s >= 60: return "#f5f5f5"
    return "#fafafa"


def donut_svg(score, size=120):
    r = size * 0.38
    cx = cy = size / 2
    c = 2 * math.pi * r
    fill = c * score / 100
    col = score_color(score)
    sw = size * 0.08
    return f'''<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  <circle cx="{cx}" cy="{cy}" r="{r:.0f}" fill="none" stroke="#e0e0e0" stroke-width="{sw:.0f}"/>
  <circle cx="{cx}" cy="{cy}" r="{r:.0f}" fill="none" stroke="{col}" stroke-width="{sw:.0f}"
    stroke-dasharray="{fill:.1f} {c-fill:.1f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>
  <text x="{cx}" y="{cy-4:.0f}" text-anchor="middle" font-size="{size*0.26:.0f}" font-weight="800" fill="{col}">{score}</text>
  <text x="{cx}" y="{cy+size*0.13:.0f}" text-anchor="middle" font-size="{size*0.09:.0f}" fill="#888">整体匹配度</text>
</svg>'''


def radar_svg(axes, size=220):
    """axes = [(label, score), ...]"""
    n = len(axes)
    cx = cy = size / 2
    r_max = size * 0.33
    def pt(i, r):
        a = (-90 + i * 360 / n) * math.pi / 180
        return cx + r * math.cos(a), cy + r * math.sin(a)
    data_pts = []
    label_objs = []
    for i, (label, sc) in enumerate(axes):
        x, y = pt(i, r_max * sc / 100)
        data_pts.append(f"{x:.1f},{y:.1f}")
        lx, ly = pt(i, r_max + 18)
        anchor = "middle"
        if lx < cx - 5: anchor = "end"
        elif lx > cx + 5: anchor = "start"
        label_objs.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-size="7" fill="#555">{label}</text>')
        label_objs.append(f'<text x="{lx:.1f}" y="{ly+9:.1f}" text-anchor="{anchor}" font-size="8" font-weight="700" fill="{score_color(sc)}">{sc}</text>')
    grids = []
    for pct in [0.25, 0.5, 0.75, 1.0]:
        gp = " ".join(f"{pt(i, r_max*pct)[0]:.1f},{pt(i, r_max*pct)[1]:.1f}" for i in range(n))
        grids.append(f'<polygon points="{gp}" fill="none" stroke="#e0e0e0" stroke-width="0.5"/>')
    spokes = ""
    for i in range(n):
        x, y = pt(i, r_max)
        spokes += f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="#e0e0e0" stroke-width="0.5"/>'
    data_poly = " ".join(data_pts)
    return f'''<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  {"".join(grids)}{spokes}
  <polygon points="{data_poly}" fill="rgba(26,26,26,.10)" stroke="#1a1a1a" stroke-width="1.5"/>
  {"".join(f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="2.5" fill="#1a1a1a"/>' for p in data_pts)}
  {"".join(label_objs)}
</svg>'''


def dim_bar_html(label, sc, weight):
    col = score_color(sc)
    return f'''<div class="dim">
  <span class="dim-l">{label}</span>
  <div class="dim-t"><div class="dim-f" style="width:{sc}%;background:{col}"></div></div>
  <span class="dim-s" style="color:{col}">{sc}</span>
  <span class="dim-w">×{int(weight*100)}%</span>
</div>'''


def proj_card_html(pid, proj, info):
    sc = info.get("score", 0)
    col = score_color(sc)
    bg = score_bg(sc)
    matched = info.get("matched", [])
    reason = info.get("reason", "")
    matched_html = "".join(f'<span class="cap">{m}</span>' for m in matched)
    return f'''<div class="pcard" style="border-left:4px solid {col}">
  <div class="pc-head">
    <span class="pc-title">{proj.get("title","")}</span>
    <span class="pc-score" style="background:{bg};color:{col}">{sc}</span>
  </div>
  <div class="pc-caps">{matched_html}</div>
  <div class="pc-reason">{reason}</div>
</div>'''


CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
@page{{size:A4;margin:10mm 12mm}}
body{{font-family:{FONTS};font-size:9pt;line-height:1.55;color:#2b2b2b;-webkit-print-color-adjust:exact;print-color-adjust:exact}}

.rpt-header{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #1a1a1a;padding-bottom:3mm;margin-bottom:5mm}}
.rpt-header h1{{font-size:16pt;color:#1a1a1a;font-weight:800}}
.rpt-header .sub{{font-size:8.5pt;color:#888;margin-top:1mm}}
.rpt-header .right{{text-align:right}}
.rpt-header .jd-name{{font-size:10pt;font-weight:600;color:#2b2b2b}}

.section{{margin-bottom:5mm;page-break-inside:avoid}}
.section h2{{font-size:10pt;font-weight:700;color:#1a1a1a;margin-bottom:3mm;padding-left:2mm;border-left:3px solid #1a1a1a}}

/* Overview */
.overview{{display:flex;gap:6mm;align-items:center;background:#f5f5f5;padding:4mm}}
.ov-donut{{flex-shrink:0}}
.ov-dims{{flex:1;display:flex;flex-direction:column;gap:2mm}}
.dim{{display:flex;align-items:center;gap:2mm}}
.dim-l{{font-size:8pt;color:#2b2b2b;width:18mm;flex-shrink:0;font-weight:600}}
.dim-t{{flex:1;height:4mm;background:#e0e0e0;overflow:hidden}}
.dim-f{{height:100%}}
.dim-s{{font-size:9pt;font-weight:800;width:7mm;text-align:right;color:#1a1a1a}}
.dim-w{{font-size:7pt;color:#888;width:10mm}}

/* Radar */
.radar-wrap{{display:flex;gap:6mm;align-items:center}}
.radar-side{{flex:1}}
.radar-side p{{font-size:8pt;color:#666;margin-bottom:2mm}}
.radar-side .note{{font-size:7.5pt;color:#888;margin-top:2mm;padding:2mm;background:#f5f5f5}}

/* Project cards */
.pcards{{display:grid;grid-template-columns:1fr 1fr;gap:3mm}}
.pcard{{background:#fff;border:1px solid #d0d0d0;padding:3mm;page-break-inside:avoid}}
.pc-head{{display:flex;justify-content:space-between;align-items:center;margin-bottom:1.5mm}}
.pc-title{{font-size:9pt;font-weight:700;color:#1a1a1a}}
.pc-score{{font-size:11pt;font-weight:800;padding:1mm 2.5mm}}
.pc-caps{{display:flex;flex-wrap:wrap;gap:1mm;margin-bottom:1.5mm}}
.cap{{font-size:6.5pt;background:#f5f5f5;color:#4a4a4a;padding:.3mm 1.2mm}}
.pc-reason{{font-size:7.5pt;color:#888;line-height:1.5}}

/* Keywords */
.kw-cloud{{display:flex;flex-wrap:wrap;gap:1.5mm;align-items:baseline}}
.kw-hit{{background:#1a1a1a;color:#fff;font-weight:600}}
.kw-miss{{background:#f5f5f5;color:#999;font-weight:600;border:1px solid #d0d0d0}}
.kw{{padding:.5mm 2mm;font-size:8pt}}
.kw-hit.lg{{font-size:10pt;padding:.8mm 3mm}}
.kw-miss.lg{{font-size:10pt;padding:.8mm 3mm}}

/* Gaps */
.gap-list{{display:flex;flex-direction:column;gap:2mm}}
.gap-item{{display:flex;align-items:flex-start;gap:2mm;padding:2mm 3mm;border-left:3px solid #1a1a1a;background:#f5f5f5}}
.gap-text{{font-size:8pt;color:#4a4a4a}}
.gap-text b{{color:#1a1a1a}}
"""


def generate_report(profile, projects, jd):
    overall = jd.get("overall_score", 0)
    dims = jd.get("dimensions", {})
    ps = jd.get("project_scores", {})
    pmap = {p["id"]: p for p in projects}
    kws = jd.get("keywords", {})
    hits = kws.get("hits", [])
    misses = kws.get("misses", [])

    dim_labels = {"required_skills": "必备技能", "responsibilities": "核心职责",
                  "bonus": "加分项", "soft_skills": "软技能"}
    dim_bars = "".join(
        dim_bar_html(dim_labels.get(k, k), d.get("score", 0), d.get("weight", 0))
        for k, d in dims.items())

    donut = donut_svg(overall, size=130)

    kw_coverage = round(len(hits) / max(len(hits) + len(misses), 1) * 100)
    radar_axes = [(dim_labels.get(k, k), d.get("score", 0)) for k, d in dims.items()]
    radar_axes.append(("关键词覆盖", kw_coverage))
    radar = radar_svg(radar_axes, size=200)

    proj_cards = "".join(
        proj_card_html(pid, pmap.get(pid, {}), info)
        for pid, info in sorted(ps.items(), key=lambda x: x[1].get("score", 0), reverse=True))

    kw_html = ""
    for i, kw in enumerate(hits):
        cls = "kw kw-hit lg" if i < 4 else "kw kw-hit"
        kw_html += f'<span class="{cls}">{kw} ✓</span>'
    for kw in misses:
        kw_html += f'<span class="kw kw-miss lg">{kw} ✗</span>'

    gaps_html = ""
    for kw in misses:
        gaps_html += f'<div class="gap-item"><div class="gap-text"><b>{kw}</b> — 简历未体现，建议补充相关描述或确认是否有对应经验</div></div>'

    cats = jd.get("categories", [])
    cat_html = ""
    if cats:
        cat_html = '<div class="section"><h2>项目分类与推荐顺序</h2><div class="pcards">'
        for cat in cats:
            pids = cat.get("project_ids", [])
            scores_str = " → ".join(f"{pmap[pid]['title'][:6]}…({ps.get(pid,{}).get('score',0)}%)" for pid in pids if pid in pmap)
            cat_html += f'<div class="pcard"><div class="pc-head"><span class="pc-title">{cat["title"]}</span></div><div class="pc-reason">{scores_str}</div></div>'
        cat_html += '</div></div>'

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{CSS}</style></head><body>

<div class="rpt-header">
  <div>
    <h1>岗位匹配分析报告</h1>
    <div class="sub">候选人：{profile.get("name","")} · {profile.get("title","")} · {profile.get("experience_years","")}年经验</div>
  </div>
  <div class="right">
    <div class="jd-name">{jd.get("company","")} · {jd.get("position","")} ({jd.get("level","")})</div>
    <div class="sub">分析日期：{jd.get("analyzed_at","")}</div>
  </div>
</div>

<div class="section">
  <h2>匹配度总览</h2>
  <div class="overview">
    <div class="ov-donut">{donut}</div>
    <div class="ov-dims">{dim_bars}</div>
  </div>
</div>

<div class="section">
  <h2>能力维度雷达</h2>
  <div class="radar-wrap">
    <div>{radar}</div>
    <div class="radar-side">
      <p>雷达图展示候选人在 JD 五个核心维度上的覆盖程度。多边形越接近外圈，匹配越充分。</p>
      <div class="note">关键词覆盖率：{len(hits)}/{len(hits)+len(misses)} = {kw_coverage}%<br>强项：{"、".join(dim_labels[k] for k,d in dims.items() if d.get("score",0)>=90) or "无"}<br>短板：{"、".join(dim_labels[k] for k,d in dims.items() if d.get("score",0)<70) or "无"}</div>
    </div>
  </div>
</div>

<div class="section">
  <h2>项目匹配评分</h2>
  <div class="pcards">{proj_cards}</div>
</div>

{cat_html}

<div class="section">
  <h2>关键词命中分析</h2>
  <div class="kw-cloud">{kw_html}</div>
</div>

<div class="section">
  <h2>差距与风险</h2>
  <div class="gap-list">{gaps_html or '<div class="gap-text">无明显差距</div>'}</div>
</div>

</body></html>'''


def main():
    ap = argparse.ArgumentParser(description="生成可视化匹配分析报告")
    ap.add_argument("--name", required=True)
    ap.add_argument("--data-dir", default="./data")
    ap.add_argument("--jd", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pdir = Path(a.data_dir) / "profiles" / a.name
    profile = json.loads((pdir / "profile.json").read_text("utf-8"))
    projects = json.loads((pdir / "projects.json").read_text("utf-8"))
    sf = pdir / "jd_scores" / f"{a.jd}.json"
    if not sf.exists():
        print(f"未找到 JD 评分：{a.jd}", file=sys.stderr)
        return 1
    jd = json.loads(sf.read_text("utf-8"))
    html = generate_report(profile, projects, jd)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html, "utf-8")
    print(f"已生成报告：{a.out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
