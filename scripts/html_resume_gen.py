#!/usr/bin/env python3
"""从入库数据生成专业 A4 HTML 简历。

简历职责：美观、信息密集、排版专业。不含任何匹配度分析图表。
JD 优化体现在：项目按匹配度重排 + 分类归拢 + 描述增强（无形于表）。

用法：
  python html_resume_gen.py --name 李明 --data-dir ./data --out resume.html
  python html_resume_gen.py --name 李明 --data-dir ./data --jd <jd_id> --out resume.html
"""
import argparse
import json
import math
import sys
from pathlib import Path

FONTS = '"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei","WenQuanYi Micro Hei",sans-serif'


def skill_bar_html(sk):
    items = " · ".join(sk.get("items", []))
    level = sk.get("level", 75)
    return f'''<div class="skill">
  <span class="sk-name">{sk['category']}</span>
  <div class="sk-track"><div class="sk-fill" style="width:{level}%"></div></div>
  <span class="sk-items">{items}</span>
</div>'''


def project_html(proj):
    role = proj.get("role", "")
    role_html = f'<span class="p-role">{role}</span>' if role else ""
    star_map = [
        ("situation", "情境", "#333333"),
        ("task", "任务", "#333333"),
        ("action", "行动", "#333333"),
        ("result", "结果", "#333333"),
    ]
    stars = []
    for key, label, color in star_map:
        val = proj.get(key, "").strip()
        if val:
            stars.append(
                f'<div class="star"><span class="star-tag" style="background:{color}">{label}</span>'
                f'<span class="star-text">{val}</span></div>')
    tags = proj.get("tags", [])
    tag_html = ""
    if tags:
        tag_html = '<div class="p-tags">' + "".join(
            f'<span class="tag">{t}</span>' for t in tags[:8]) + '</div>'
    return f'''<div class="proj">
  <div class="p-head"><span class="p-title">{proj.get("title","")}</span>{role_html}</div>
  {"".join(stars)}
  {tag_html}
</div>'''


CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
@page{{size:A4;margin:0}}
body{{font-family:{FONTS};font-size:9pt;line-height:1.6;color:#2b2b2b;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.page{{display:flex;width:210mm;min-height:297mm}}

/* ---- Sidebar ---- */
.side{{width:64mm;background:#f5f5f5;padding:16mm 8mm 10mm;display:flex;flex-direction:column;gap:5mm;border-right:1px solid #e0e0e0}}
.side .id{{margin-bottom:4mm;padding-bottom:4mm;border-bottom:2px solid #2b2b2b}}
.side .id h1{{font-size:20pt;font-weight:800;color:#1a1a1a;letter-spacing:.5px;line-height:1.15}}
.side .id .pos{{font-size:9pt;color:#555;font-weight:600;margin-top:1.5mm}}
.side .id .meta{{font-size:7.5pt;color:#888;margin-top:2.5mm;line-height:1.8}}
.side .id .meta span{{display:block}}

.ss h2{{font-size:8pt;font-weight:700;color:#1a1a1a;text-transform:uppercase;letter-spacing:1.2px;margin-bottom:2.5mm;padding-bottom:1mm;border-bottom:1px solid #d0d0d0}}

.skill{{margin-bottom:2.8mm}}
.sk-name{{font-size:8pt;font-weight:600;color:#2b2b2b;display:flex;justify-content:space-between;margin-bottom:.8mm}}
.sk-track{{height:2.5mm;background:#e0e0e0;border-radius:0;overflow:hidden}}
.sk-fill{{height:100%;background:#2b2b2b;border-radius:0}}
.sk-items{{font-size:6.5pt;color:#888;display:block;margin-top:.4mm;line-height:1.4}}

.tl{{position:relative;padding-left:3.5mm}}
.tl::before{{content:'';position:absolute;left:.8mm;top:1mm;bottom:1mm;width:1px;background:#ccc}}
.tl-item{{position:relative;margin-bottom:2.5mm;padding-left:3mm}}
.tl-item::before{{content:'';position:absolute;left:-2mm;top:1.2mm;width:2mm;height:2mm;border-radius:0;background:#2b2b2b}}
.tl-period{{font-size:7pt;color:#888}}
.tl-org{{font-size:8pt;font-weight:600;color:#2b2b2b}}
.tl-detail{{font-size:7pt;color:#888}}

/* ---- Main ---- */
.main{{flex:1;padding:16mm 12mm 10mm;display:flex;flex-direction:column;gap:4.5mm}}
.ms h2{{font-size:10.5pt;font-weight:700;color:#1a1a1a;display:flex;align-items:center;gap:2mm;margin-bottom:3mm}}
.ms h2::before{{content:'';width:3px;height:5mm;background:#2b2b2b;display:inline-block}}
.summary{{font-size:8.5pt;color:#555;line-height:1.7;text-align:justify}}

.cat{{font-size:9pt;font-weight:700;color:#1a1a1a;margin:2mm 0 2.5mm;padding:1.2mm 0;border-bottom:1px solid #d0d0d0;page-break-after:avoid}}
.proj{{margin-bottom:3.5mm;padding-bottom:2.5mm;border-bottom:1px solid #eee;page-break-inside:avoid}}
.proj:last-child{{border-bottom:none;padding-bottom:0}}
.p-head{{display:flex;align-items:baseline;gap:2mm;margin-bottom:1.5mm}}
.p-title{{font-size:10pt;font-weight:700;color:#1a1a1a}}
.p-role{{font-size:8pt;color:#888}}
.star{{display:flex;align-items:flex-start;gap:1.5mm;margin-bottom:.8mm}}
.star-tag{{font-size:6.5pt;font-weight:700;color:#fff;padding:.4mm 1.5mm;border-radius:0;flex-shrink:0;margin-top:.4mm;letter-spacing:.3px}}
.star-text{{font-size:8pt;color:#555;line-height:1.55}}
.p-tags{{margin-top:1.5mm;display:flex;flex-wrap:wrap;gap:1mm}}
.tag{{font-size:6.5pt;color:#888;background:#f5f5f5;padding:.3mm 1.5mm;border-radius:0;border:1px solid #e0e0e0}}
"""


def generate_html(profile, projects, jd_scores=None):
    name = profile.get("name", "")
    title = profile.get("title", "")
    email = profile.get("email", "")
    phone = profile.get("phone", "")
    intention = profile.get("intention", "")
    exp = profile.get("experience_years", "")
    summary = profile.get("summary", "")

    # Skills: boost levels if JD keywords overlap
    skills = profile.get("skills", [])
    if jd_scores:
        kw_hits = set(k.lower() for k in jd_scores.get("keywords", {}).get("hits", []))
        for sk in skills:
            items_lower = set(i.lower() for i in sk.get("items", []))
            overlap = items_lower & kw_hits
            if overlap:
                sk["level"] = min(95, sk.get("level", 75) + 10)

    skills_html = "".join(skill_bar_html(sk) for sk in skills)

    edu_html = ""
    for edu in profile.get("education", []):
        edu_html += f'''<div class="tl-item">
          <div class="tl-period">{edu.get("period","")}</div>
          <div class="tl-org">{edu.get("company","")}</div>
          <div class="tl-detail">{edu.get("department","")} · {edu.get("title","")}</div>
        </div>'''

    work_html = ""
    for wh in profile.get("work_history", []):
        work_html += f'''<div class="tl-item">
          <div class="tl-period">{wh.get("period","")}</div>
          <div class="tl-org">{wh.get("company","")}</div>
          <div class="tl-detail">{wh.get("title","")}</div>
        </div>'''

    contact_html = ""
    if email: contact_html += f"<span>{email}</span>"
    if phone: contact_html += f"<span>{phone}</span>"
    if intention: contact_html += f"<span>意向：{intention}</span>"
    if exp: contact_html += f"<span>{exp}年经验</span>"

    # Projects: reorder if JD scores
    if jd_scores:
        cats = jd_scores.get("categories", [])
        ps = jd_scores.get("project_scores", {})
        pmap = {p["id"]: p for p in projects}
        proj_html = ""
        if cats:
            for cat in cats:
                proj_html += f'<div class="cat">{cat["title"]}</div>'
                for pid in cat.get("project_ids", []):
                    p = pmap.get(pid)
                    if p:
                        proj_html += project_html(p)
        else:
            ranked = sorted(projects, key=lambda p: ps.get(p["id"], {}).get("score", 0), reverse=True)
            proj_html = "".join(project_html(p) for p in ranked)
    else:
        proj_html = "".join(project_html(p) for p in projects)

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<style>{CSS}</style></head><body>
<div class="page">
  <div class="side">
    <div class="id">
      <h1>{name}</h1>
      <div class="pos">{title}</div>
      <div class="meta">{contact_html}</div>
    </div>
    <div class="ss"><h2>核心技能</h2>{skills_html}</div>
    <div class="ss"><h2>工作经历</h2><div class="tl">{work_html}</div></div>
    <div class="ss"><h2>教育经历</h2><div class="tl">{edu_html}</div></div>
  </div>
  <div class="main">
    <div class="ms"><h2>个人简介</h2><p class="summary">{summary}</p></div>
    <div class="ms"><h2>项目经历</h2>{proj_html}</div>
  </div>
</div>
</body></html>'''


def main():
    ap = argparse.ArgumentParser(description="生成专业 HTML 简历")
    ap.add_argument("--name", required=True)
    ap.add_argument("--data-dir", default="./data")
    ap.add_argument("--jd", help="JD评分ID（提供则按匹配度重排项目+分类）")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pdir = Path(a.data_dir) / "profiles" / a.name
    profile = json.loads((pdir / "profile.json").read_text("utf-8"))
    projects = json.loads((pdir / "projects.json").read_text("utf-8"))
    jd = None
    if a.jd:
        sf = pdir / "jd_scores" / f"{a.jd}.json"
        if sf.exists():
            jd = json.loads(sf.read_text("utf-8"))
    html = generate_html(profile, projects, jd)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html, "utf-8")
    print(f"已生成简历：{a.out}" + ("（JD优化版）" if jd else "（基础版）"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
