#!/usr/bin/env python3
"""简历数据管理中心：人员档案、项目经历、JD评分的持久化管理。

数据目录结构：
  data/
    profiles/
      {person_name}/
        profile.json        # 个人信息+技能+教育+工作经历
        projects.json       # 项目经历列表
        jd_scores/
          {jd_id}.json      # 单个JD的评分数据
    .git/                   # 版本管理（可选）

用法：
  python data_manager.py ingest --src resume.docx --name 李明 [--data-dir ./data]
  python data_manager.py show 李明 [--data-dir ./data]
  python data_manager.py save-scores --name 李明 --jd scores.json [--data-dir ./data]
  python data_manager.py show-scores --name 李明 --jd zhilian-aiaagent-p6 [--data-dir ./data]
  python data_manager.py list-jd --name 李明 [--data-dir ./data]
  python data_manager.py git-init [--data-dir ./data]
  python data_manager.py git-save "message" [--data-dir ./data]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from docx import Document

SECTION_PREFIXES = ("★", "##", "【", "█")
PROJECT_PREFIXES = ("▪", "▶", "●", "◆", "❖")
STAR_TAGS = ("情境", "任务", "行动", "结果")

TECH_KEYWORDS = [
    "AI Agent", "Agentic Workflow", "Function Calling", "RAG",
    "Prompt Engineering", "多轮对话", "大模型", "知识图谱",
    "SQL", "Python", "A/B测试", "数据可视化", "SaaS",
    "LangChain", "AutoGPT", "效果度量", "沙盒实验", "0-1",
    "GPT", "NLP", "机器学习", "深度学习", "数据驱动",
]


def person_dir(name, data_dir):
    return Path(data_dir) / "profiles" / name


def detect_section(text):
    t = text.strip()
    for pfx in SECTION_PREFIXES:
        if t.startswith(pfx):
            label = t.lstrip(pfx).strip().rstrip("】").strip()
            return label or None
    return None


def detect_project(text):
    t = text.strip()
    for pfx in PROJECT_PREFIXES:
        if t.startswith(pfx):
            return t.lstrip(pfx).strip()
    return None


def detect_star(text):
    for tag in STAR_TAGS:
        pfx = f"[{tag}]"
        if text.startswith(pfx):
            return tag, text[len(pfx):]
        pfx2 = f"【{tag}】"
        if text.startswith(pfx2):
            return tag, text[len(pfx2):]
    return None, text


def parse_header_line(text, profile, idx):
    if idx == 0 or "name" not in profile or not profile.get("name"):
        if not profile.get("name"):
            profile["name"] = re.sub(r"\s+", "", text)
            return
    if "@" in text:
        for part in re.split(r"[|│]", text):
            part = part.strip()
            if "@" in part:
                profile["email"] = part
            elif re.search(r"1[3-9]\d[\s-]?\d{4}[\s-]?\d{4}", part):
                profile["phone"] = part
            elif "意向" in part:
                m = re.split(r"[：:]", part, maxsplit=1)
                profile["intention"] = m[-1].strip() if len(m) > 1 else part
    elif "·" in text and idx <= 3:
        parts = [p.strip() for p in text.split("·")]
        if len(parts) >= 1 and not profile.get("company"):
            profile["company"] = parts[0]
        if len(parts) >= 2:
            profile["department"] = parts[1]
        if len(parts) >= 3:
            profile["title"] = parts[2]
    elif re.search(r"\d+年.*经验", text):
        m = re.search(r"(\d+)", text)
        if m:
            profile["experience_years"] = int(m.group(1))


def parse_skill_line(text):
    text = text.strip()
    for pfx in ("·", "•", "●", "-", "—"):
        if text.startswith(pfx):
            text = text[len(pfx):].strip()
    if not text:
        return None
    if "：" in text or ":" in text:
        parts = re.split(r"[：:]", text, maxsplit=1)
        category = parts[0].strip()
        items_str = parts[1].strip() if len(parts) > 1 else ""
        items = [i.strip() for i in re.split(r"[、，]", items_str) if i.strip()]
        return {"category": category, "items": items, "level": 80}
    return {"category": text, "items": [], "level": 80}


def parse_timeline_line(text):
    m = re.match(
        r"(\d{4}[.\-/]\d{1,2})\s*[–\-—~至]+\s*(\S+?)\s+(.+)", text.strip()
    )
    if not m:
        return None
    start, end, rest = m.group(1), m.group(2).strip(), m.group(3).strip()
    rest = re.sub(r"\s{2,}", "  ", rest)
    parts = [p.strip() for p in rest.split("  ") if p.strip()]
    if len(parts) == 1:
        parts = [p.strip() for p in re.split(r"\s+", rest) if p.strip()]
    result = {"period": f"{start} - {end}"}
    if len(parts) >= 1:
        result["company"] = parts[0]
    if len(parts) >= 2:
        result["department"] = parts[1] if not re.match(r"\d{4}", parts[1]) else parts[1]
    if len(parts) >= 3:
        result["title"] = parts[-1]
    return result


def extract_tags(project):
    tags = []
    full = " ".join([
        project.get("situation", ""),
        project.get("task", ""),
        project.get("action", ""),
        project.get("result", ""),
        project.get("title", ""),
    ])
    for kw in TECH_KEYWORDS:
        if kw.lower() in full.lower():
            tags.append(kw)
    return list(dict.fromkeys(tags))


def ingest_resume(docx_path, name, data_dir):
    doc = Document(docx_path)
    paras = [p.text.strip() for p in doc.paragraphs]

    profile = {
        "name": name,
        "source_file": os.path.basename(docx_path),
        "ingested_at": datetime.now().isoformat(timespec="seconds"),
        "skills": [],
        "work_history": [],
        "education": [],
    }
    projects = []
    current_section = None
    current_project = None
    header_done = False

    for i, text in enumerate(paras):
        if not text:
            continue
        section = detect_section(text)
        if section:
            current_section = section
            header_done = True
            if current_project:
                projects.append(current_project)
                current_project = None
            continue
        if not header_done:
            parse_header_line(text, profile, i)
            continue

        if current_section and "项目" in current_section:
            proj_title = detect_project(text)
            if proj_title:
                if current_project:
                    projects.append(current_project)
                title_parts = proj_title.split("·")
                current_project = {
                    "id": f"p{len(projects)+1:03d}",
                    "title": title_parts[0].strip(),
                    "role": title_parts[1].strip() if len(title_parts) > 1 else "",
                    "raw_header": proj_title,
                    "situation": "",
                    "task": "",
                    "action": "",
                    "result": "",
                    "tags": [],
                    "order": len(projects),
                }
            elif current_project:
                tag, content = detect_star(text)
                if tag:
                    key = {"情境": "situation", "任务": "task",
                           "行动": "action", "结果": "result"}[tag]
                    current_project[key] = content
        elif current_section and "技能" in current_section:
            sk = parse_skill_line(text)
            if sk:
                profile["skills"].append(sk)
        elif current_section and ("工作" in current_section or "职业" in current_section):
            wh = parse_timeline_line(text)
            if wh:
                profile["work_history"].append(wh)
        elif current_section and "教育" in current_section:
            edu = parse_timeline_line(text)
            if edu:
                profile["education"].append(edu)
        elif current_section and ("简介" in current_section or "概述" in current_section or "总结" in current_section):
            key = "summary"
            if profile.get(key):
                profile[key] += text
            else:
                profile[key] = text

    if current_project:
        projects.append(current_project)

    for proj in projects:
        proj["tags"] = extract_tags(proj)

    pdir = person_dir(name, data_dir)
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "jd_scores").mkdir(exist_ok=True)
    (pdir / "profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    (pdir / "projects.json").write_text(
        json.dumps(projects, ensure_ascii=False, indent=2), encoding="utf-8")

    return profile, projects


def show_profile(name, data_dir):
    pdir = person_dir(name, data_dir)
    pf = pdir / "profile.json"
    pj = pdir / "projects.json"
    if not pf.exists():
        print(f"未找到 {name} 的档案，请先 ingest。", file=sys.stderr)
        return 1
    profile = json.loads(pf.read_text(encoding="utf-8"))
    projects = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else []

    print(f"{'='*60}")
    print(f"  {profile.get('name','?')}  |  {profile.get('title','?')}")
    print(f"  {profile.get('company','?')} · {profile.get('department','?')}")
    print(f"  {profile.get('email','')}  |  {profile.get('phone','')}")
    print(f"  意向：{profile.get('intention','?')}  |  {profile.get('experience_years','?')}年经验")
    print(f"{'='*60}")

    if profile.get("summary"):
        print(f"\n【个人简介】\n  {profile['summary'][:200]}...")

    if profile.get("skills"):
        print(f"\n【核心技能】")
        for sk in profile["skills"]:
            items = "、".join(sk.get("items", []))
            print(f"  {sk['category']}：{items}")

    print(f"\n【项目经历】({len(projects)}个)")
    for p in projects:
        print(f"  [{p['id']}] {p['title']} ({p.get('role','')})")
        tags = ", ".join(p.get("tags", []))
        if tags:
            print(f"       标签：{tags}")
        result = p.get("result", "")
        if result:
            print(f"       结果：{result[:100]}...")

    if profile.get("work_history"):
        print(f"\n【工作经历】")
        for wh in profile["work_history"]:
            print(f"  {wh.get('period','?')}  {wh.get('company','?')}  {wh.get('title','?')}")

    if profile.get("education"):
        print(f"\n【教育经历】")
        for edu in profile["education"]:
            print(f"  {edu.get('period','?')}  {edu.get('company','?')}")

    jds = list((pdir / "jd_scores").glob("*.json"))
    if jds:
        print(f"\n【JD评分记录】({len(jds)}条)")
        for jf in sorted(jds):
            jd = json.loads(jf.read_text(encoding="utf-8"))
            print(f"  [{jd.get('jd_id','?')}] {jd.get('company','?')}-{jd.get('position','?')}  整体{jd.get('overall_score','?')}%")
    return 0


def save_scores(name, jd_json_path, data_dir):
    pdir = person_dir(name, data_dir)
    if not (pdir / "profile.json").exists():
        print(f"未找到 {name} 的档案", file=sys.stderr)
        return 1
    if jd_json_path == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(jd_json_path).read_text(encoding="utf-8")
    scores = json.loads(raw)
    jd_id = scores.get("jd_id", "unknown")
    (pdir / "jd_scores").mkdir(exist_ok=True)
    out = pdir / "jd_scores" / f"{jd_id}.json"
    out.write_text(json.dumps(scores, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已保存 JD 评分：{out}")
    print(f"  整体匹配度：{scores.get('overall_score','?')}%")
    ps = scores.get("project_scores", {})
    for pid, info in ps.items():
        print(f"  {pid}: {info.get('score','?')}% - {info.get('reason','')[:60]}")
    return 0


def show_scores(name, jd_id, data_dir):
    pdir = person_dir(name, data_dir)
    sf = pdir / "jd_scores" / f"{jd_id}.json"
    if not sf.exists():
        print(f"未找到 JD 评分：{jd_id}", file=sys.stderr)
        return 1
    scores = json.loads(sf.read_text(encoding="utf-8"))
    print(json.dumps(scores, ensure_ascii=False, indent=2))
    return 0


def list_jd(name, data_dir):
    pdir = person_dir(name, data_dir)
    jds = sorted((pdir / "jd_scores").glob("*.json"))
    if not jds:
        print(f"{name} 暂无 JD 评分记录")
        return 0
    print(f"{'JD ID':<35} {'公司':<12} {'岗位':<20} {'整体':>5}")
    print("-" * 80)
    for jf in jds:
        jd = json.loads(jf.read_text(encoding="utf-8"))
        print(f"{jd.get('jd_id','?'):<35} {jd.get('company','?'):<12} "
              f"{jd.get('position','?'):<20} {jd.get('overall_score','?'):>4}%")
    return 0


def git_init(data_dir):
    d = Path(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    gitdir = d / ".git"
    if gitdir.exists():
        print(f"git 仓库已存在：{d}")
        return 0
    r = subprocess.run(["git", "init"], cwd=str(d), capture_output=True, text=True)
    if r.returncode != 0:
        print(f"git init 失败：{r.stderr}", file=sys.stderr)
        return 1
    gitignore = d / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("__pycache__/\n*.pyc\n.DS_Store\n", encoding="utf-8")
    cfg = subprocess.run(["git", "config", "user.email"], cwd=str(d), capture_output=True, text=True)
    if not cfg.stdout.strip():
        subprocess.run(["git", "config", "user.email", "resume-skill@local"], cwd=str(d))
        subprocess.run(["git", "config", "user.name", "Resume Skill"], cwd=str(d))
    print(f"git 仓库已初始化：{d}")
    return 0


def git_save(message, data_dir):
    d = Path(data_dir)
    if not (d / ".git").exists():
        git_init(data_dir)
    subprocess.run(["git", "add", "-A"], cwd=str(d), capture_output=True)
    r = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=str(d), capture_output=True)
    if r.returncode == 0:
        print("无变更可提交")
        return 0
    r = subprocess.run(
        ["git", "commit", "-m", message],
        cwd=str(d), capture_output=True, text=True)
    if r.returncode == 0:
        hash_r = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(d), capture_output=True, text=True)
        print(f"已提交：{hash_r.stdout.strip()}  {message}")
    else:
        print(f"提交失败：{r.stderr}", file=sys.stderr)
    return r.returncode


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-dir", default="./data", help="数据根目录（默认 ./data）")
    ap = argparse.ArgumentParser(description="简历数据管理中心")
    sub = ap.add_subparsers(dest="cmd")

    p_ingest = sub.add_parser("ingest", parents=[common], help="从 docx 录入简历")
    p_ingest.add_argument("--src", required=True)
    p_ingest.add_argument("--name", required=True)

    p_show = sub.add_parser("show", parents=[common], help="查看档案")
    p_show.add_argument("name")

    p_save = sub.add_parser("save-scores", parents=[common], help="保存 JD 评分")
    p_save.add_argument("--name", required=True)
    p_save.add_argument("--jd", required=True, help="评分 JSON 文件路径（- 表示 stdin）")

    p_shows = sub.add_parser("show-scores", parents=[common], help="查看某 JD 评分")
    p_shows.add_argument("--name", required=True)
    p_shows.add_argument("--jd", required=True)

    p_list = sub.add_parser("list-jd", parents=[common], help="列出所有 JD 评分")
    p_list.add_argument("--name", required=True)

    p_ginit = sub.add_parser("git-init", parents=[common], help="初始化 git 版本管理")
    p_gitsave = sub.add_parser("git-save", parents=[common], help="提交变更")
    p_gitsave.add_argument("message")

    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return 1

    if a.cmd == "ingest":
        profile, projects = ingest_resume(a.src, a.name, a.data_dir)
        print(f"已录入：{a.name}")
        print(f"  技能：{len(profile['skills'])}类")
        print(f"  项目：{len(projects)}个")
        print(f"  工作：{len(profile['work_history'])}段")
        print(f"  教育：{len(profile['education'])}条")
        return 0
    elif a.cmd == "show":
        return show_profile(a.name, a.data_dir)
    elif a.cmd == "save-scores":
        return save_scores(a.name, a.jd, a.data_dir)
    elif a.cmd == "show-scores":
        return show_scores(a.name, a.jd, a.data_dir)
    elif a.cmd == "list-jd":
        return list_jd(a.name, a.data_dir)
    elif a.cmd == "git-init":
        return git_init(a.data_dir)
    elif a.cmd == "git-save":
        return git_save(a.message, a.data_dir)


if __name__ == "__main__":
    sys.exit(main())
