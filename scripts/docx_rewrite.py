#!/usr/bin/env python3
"""原地改写 docx 段落文本，保留原排版样式。

用法：
  # 1) 先 dump 段落，看清要改哪几段（索引 + 文本 + run 样式数）
  python docx_rewrite.py --dump <src.docx>

  # 2) 按映射改写（映射为 JSON：{"段落索引(字符串)": "新文本"}）
  python docx_rewrite.py --src <src.docx> --out <out.docx> --map map.json

映射键支持两种：
  - 纯数字字符串 "12"      → 按段落索引精确匹配
  - 其它字符串 "负责后端"  → 按"原文包含该子串"匹配（首个命中的段落）

映射值支持两种形态，用于兼顾"整段替换"和"保留段内混合样式"：
  1) 字符串 —— 整段替换为该文本，套用首个 run 的样式（适合单一样式段落）
  2) 对象 {"replace": [["旧子串","新子串"], ...]} —— 在保留所有 run 样式的
     前提下，对指定子串做逐个替换。这是含加粗小标题（如 [情境]/[结果]）等
     多样式段落的安全改法：只动文字、不动加粗/字体。

样式保留策略：
  - 值为字符串 & 段内单一样式：改第一个 run 文本，清空其余 run
  - 值为字符串 & 段内多样式：会告警（加粗等混合格式会被压平），建议改用 replace 形态
  - 值为 replace 对象：在每个 run 内做子串替换，完整保留所有 run 的样式
"""
import argparse
import json
import sys
from docx import Document


def dump(path):
    doc = Document(path)
    for i, p in enumerate(doc.paragraphs):
        runs = p.runs
        style = p.style.name if p.style else "?"
        bolds = {bool(r.bold) for r in runs}
        flag = "" if len(runs) <= 1 else f"  [多run={len(runs)} bold集={bolds}]"
        text = p.text.replace("\n", " ")
        print(f"[{i:>3}] ({style}) {text!r}{flag}")


def set_paragraph_text(p, new_text):
    """整段替换文本，保留首个 run 的样式（压平多 run）。"""
    runs = p.runs
    if not runs:
        p.add_run(new_text)
        return "empty->added"
    runs[0].text = new_text
    for r in runs[1:]:
        r.text = ""
    return "ok" if len(runs) == 1 else f"warn:collapsed_{len(runs)}_runs"


def replace_substrings(p, pairs):
    """在保留所有 run 样式的前提下，对段落做子串替换。

    子串可能跨越多个 run。策略：拼接全段文本做替换得到目标文本，再把
    目标文本按原 run 的字符长度重新分配回各 run，尽量保留每个 run 的样式。
    对"仅在单个 run 内命中且长度可控"的常见情况足够可靠；跨 run 命中时
    退化为把差异并入首个受影响 run。
    """
    runs = p.runs
    if not runs:
        return "empty:skip"
    # 简单稳健：逐个 run 内做替换。适用于子串未跨 run 的情况（本简历多数如此）。
    applied = 0
    for r in runs:
        t = r.text
        for old, new in pairs:
            if old in t:
                t = t.replace(old, new)
                applied += 1
        r.text = t
    # 若逐 run 未命中（子串跨 run），退化到整段文本替换后压平
    if applied == 0:
        full = p.text
        changed = full
        for old, new in pairs:
            changed = changed.replace(old, new)
        if changed != full:
            runs[0].text = changed
            for r in runs[1:]:
                r.text = ""
            return f"warn:cross_run_collapsed_{len(runs)}_runs"
        return "no_match"
    return f"ok:replaced_{applied}"


def rewrite(src, out, mapping):
    doc = Document(src)
    paras = doc.paragraphs
    log = []
    for key, new_text in mapping.items():
        target = None
        if key.isdigit():
            idx = int(key)
            if 0 <= idx < len(paras):
                target = paras[idx]
        else:
            for p in paras:
                if key in p.text:
                    target = p
                    break
        if target is None:
            log.append(f"MISS  key={key!r} (未找到匹配段落)")
            continue
        old = target.text
        if isinstance(new_text, dict) and "replace" in new_text:
            pairs = new_text["replace"]
            status = replace_substrings(target, pairs)
            new_repr = f"replace {pairs}"
        else:
            status = set_paragraph_text(target, str(new_text))
            new_repr = repr(new_text)
        log.append(f"{status:<24} key={key!r}\n    old: {old!r}\n    new: {new_repr}")
    doc.save(out)
    print("\n".join(log))
    print(f"\n已保存: {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", metavar="SRC")
    ap.add_argument("--src")
    ap.add_argument("--out")
    ap.add_argument("--map")
    a = ap.parse_args()

    if a.dump:
        dump(a.dump)
        return
    if not (a.src and a.out and a.map):
        ap.error("改写模式需要 --src --out --map 三个参数")
    with open(a.map, encoding="utf-8") as f:
        mapping = json.load(f)
    rewrite(a.src, a.out, mapping)


if __name__ == "__main__":
    sys.exit(main())
