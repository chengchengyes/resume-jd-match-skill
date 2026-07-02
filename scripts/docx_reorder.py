#!/usr/bin/env python3
"""在项目经历区插入分类小标题，并按分类计划重排项目块。

一个"项目块"约定为：项目名行(以 ▪ 开头) + 其后连续的 [情境]/[任务]/[行动]/[结果]
等段落，直到下一个 ▪ 行或区块结束。以「★ 项目经历」为起点，「★ 教育经历」
（或其它 ★ 段）为终点界定项目区。

用法：
  # 1) 预览项目区块的切分结果
  python docx_reorder.py --inspect <src.docx>

  # 2) 按计划重排 + 插分类标题
  python docx_reorder.py --src <src.docx> --out <out.docx> --plan plan.json

plan.json 结构：
{
  "categories": [
    {"title": "一、AI Agent 与工作流构建",
     "projects": ["筑梦岛", "GEO SaaS"]},        # 值为项目名行的匹配子串
    {"title": "二、产品全流程与规模化交付",
     "projects": ["区域", "模辩"]}
  ]
}
未在任何分类里列到的项目块，按原相对顺序追加到最后一个分类之后。
"""
import argparse
import copy
import json
import sys
from docx import Document
from docx.text.paragraph import Paragraph


def is_project_header(text):
    return text.strip().startswith("▪")


def find_region(paras):
    """返回 (start_idx, end_idx)：项目区第一个项目块起始段、区块结束段(不含)。"""
    start = None
    for i, p in enumerate(paras):
        if p.text.strip().startswith("★ 项目经历"):
            start = i + 1
            break
    if start is None:
        return None, None
    end = len(paras)
    for j in range(start, len(paras)):
        if paras[j].text.strip().startswith("★") and not paras[j].text.strip().startswith("★ 项目经历"):
            end = j
            break
    return start, end


def split_blocks(paras, start, end):
    """把 [start,end) 区间切成若干项目块，每块是 (header_text, [para,...])。"""
    blocks = []
    cur = None
    for i in range(start, end):
        p = paras[i]
        if is_project_header(p.text):
            if cur:
                blocks.append(cur)
            cur = (p.text.strip(), [p])
        elif cur:
            cur[1].append(p)
    if cur:
        blocks.append(cur)
    return blocks


def inspect(path):
    doc = Document(path)
    paras = doc.paragraphs
    s, e = find_region(paras)
    if s is None:
        print("未找到「★ 项目经历」区")
        return
    blocks = split_blocks(paras, s, e)
    print(f"项目区: 段[{s}, {e})，共 {len(blocks)} 个项目块：")
    for k, (h, ps) in enumerate(blocks):
        print(f"  #{k} 段数={len(ps)}  标题: {h}")


def clone_header_style(template_para, text):
    """基于模板段落克隆一个新段落对象(尚未插入)，设置文本、加粗。"""
    new_p = copy.deepcopy(template_para._p)
    para = Paragraph(new_p, template_para._parent)
    # 清空 runs 文本，保留首个 run 样式
    runs = para.runs
    if runs:
        runs[0].text = text
        runs[0].bold = True
        for r in runs[1:]:
            r.text = ""
    else:
        r = para.add_run(text)
        r.bold = True
    return para


def reorder(src, out, plan):
    doc = Document(src)
    paras = doc.paragraphs
    s, e = find_region(paras)
    if s is None:
        print("未找到项目区，终止", file=sys.stderr)
        return 2
    blocks = split_blocks(paras, s, e)

    # 用一个项目名行做分类标题的样式模板
    header_template = blocks[0][1][0] if blocks else None

    # 匹配项目块到分类
    used = set()
    ordered = []  # [(category_title or None, block)]
    for cat in plan["categories"]:
        for key in cat["projects"]:
            for idx, (htext, ps) in enumerate(blocks):
                if idx in used:
                    continue
                if key in htext:
                    ordered.append((cat["title"], idx))
                    used.add(idx)
                    break
    # 未分类的块按原序追加(无新分类标题)
    for idx in range(len(blocks)):
        if idx not in used:
            ordered.append((None, idx))

    # 物理重排：先把所有项目区段落从文档移除，再按新顺序 + 分类标题重新插入
    body = header_template._p.getparent() if header_template is not None else None
    # 收集要移除的旧段落 XML 元素
    old_elems = []
    for _, ps in blocks:
        for p in ps:
            old_elems.append(p._p)
    # 记录锚点：项目区起始段的前一个元素（★ 项目经历 那一段）
    anchor = paras[s - 1]._p
    # 移除旧段落
    for el in old_elems:
        el.getparent().remove(el)

    # 依次插入：分类标题(遇到新分类时) + 该块所有段落
    insert_after = anchor
    last_cat = object()  # sentinel
    for cat_title, blk_idx in ordered:
        if cat_title is not None and cat_title != last_cat:
            hdr = clone_header_style(header_template, f"— {cat_title} —")
            insert_after.addnext(hdr._p)
            insert_after = hdr._p
            last_cat = cat_title
        for p in blocks[blk_idx][1]:
            insert_after.addnext(p._p)
            insert_after = p._p

    doc.save(out)
    print(f"已保存: {out}")
    print(f"分类数: {len(plan['categories'])}，项目块: {len(blocks)}，未分类块: {sum(1 for c,_ in ordered if c is None)}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", metavar="SRC")
    ap.add_argument("--src")
    ap.add_argument("--out")
    ap.add_argument("--plan")
    a = ap.parse_args()
    if a.inspect:
        inspect(a.inspect)
        return 0
    if not (a.src and a.out and a.plan):
        ap.error("重排模式需要 --src --out --plan")
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    return reorder(a.src, a.out, plan)


if __name__ == "__main__":
    sys.exit(main())
