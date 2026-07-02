#!/usr/bin/env python3
"""把匹配报告 Markdown 渲染为 PDF。

策略：pandoc 将 md 转为 docx，再用 LibreOffice(soffice) 将 docx 转 PDF。
这样中文友好、无需 LaTeX，且复用已装好的 LibreOffice。

用法：
  python render_report_pdf.py <report.md> [--outdir <dir>]

若安装了参考 docx 模板，可通过 --reference-doc 传入，让报告继承字体/样式；
不传则用 pandoc 默认样式。
"""
import argparse
import os
import shutil
import subprocess
import sys


def find_bin(names, extra_paths=()):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    for c in extra_paths:
        if os.path.exists(c):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--outdir")
    ap.add_argument("--reference-doc")
    a = ap.parse_args()

    md = os.path.abspath(a.md)
    if not os.path.exists(md):
        print(f"报告文件不存在: {md}", file=sys.stderr)
        return 1
    outdir = os.path.abspath(a.outdir) if a.outdir else os.path.dirname(md)
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(md))[0]

    pandoc = find_bin(["pandoc"], ["/opt/homebrew/bin/pandoc", "/usr/local/bin/pandoc"])
    if not pandoc:
        print("未找到 pandoc。请先安装：brew install pandoc", file=sys.stderr)
        return 2
    soffice = find_bin(
        ["soffice", "libreoffice"],
        ["/Applications/LibreOffice.app/Contents/MacOS/soffice",
         "/opt/homebrew/bin/soffice", "/usr/bin/soffice"],
    )
    if not soffice:
        print("未找到 LibreOffice(soffice)。请先安装：brew install --cask libreoffice",
              file=sys.stderr)
        return 3

    # 1) md -> docx
    tmp_docx = os.path.join(outdir, base + ".__tmp__.docx")
    cmd = [pandoc, md, "-o", tmp_docx]
    if a.reference_doc and os.path.exists(a.reference_doc):
        cmd += ["--reference-doc", a.reference_doc]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"pandoc 转 docx 失败:\n{r.stdout}\n{r.stderr}", file=sys.stderr)
        return r.returncode

    # 2) docx -> pdf
    r2 = subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, tmp_docx],
        capture_output=True, text=True,
    )
    tmp_pdf = os.path.join(outdir, base + ".__tmp__.pdf")
    final_pdf = os.path.join(outdir, base + ".pdf")
    ok = r2.returncode == 0 and os.path.exists(tmp_pdf)
    if ok:
        if os.path.exists(final_pdf):
            os.remove(final_pdf)
        os.rename(tmp_pdf, final_pdf)
    # 清理中间 docx
    if os.path.exists(tmp_docx):
        os.remove(tmp_docx)

    if ok:
        print(f"已生成报告 PDF: {final_pdf}")
        return 0
    print(f"docx 转 PDF 失败:\n{r2.stdout}\n{r2.stderr}", file=sys.stderr)
    return 4


if __name__ == "__main__":
    sys.exit(main())
