#!/usr/bin/env python3
"""用 LibreOffice 将 docx（或其它 office 文档）忠实渲染为 PDF，保持排版。

用法：
  python render_pdf.py <src.docx> [--outdir <dir>]

依赖 LibreOffice 的 soffice。脚本会自动探测常见安装路径（含 macOS
/Applications/LibreOffice.app）。输出 PDF 与源文件同名，放在 outdir
（默认与源文件同目录）。
"""
import argparse
import os
import shutil
import subprocess
import sys


def find_soffice():
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    candidates = [
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        "/usr/bin/soffice",
        "/usr/local/bin/soffice",
        "/opt/homebrew/bin/soffice",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--outdir")
    a = ap.parse_args()

    src = os.path.abspath(a.src)
    if not os.path.exists(src):
        print(f"源文件不存在: {src}", file=sys.stderr)
        return 1
    outdir = os.path.abspath(a.outdir) if a.outdir else os.path.dirname(src)
    os.makedirs(outdir, exist_ok=True)

    soffice = find_soffice()
    if not soffice:
        print("未找到 LibreOffice(soffice)。请先安装：brew install --cask libreoffice",
              file=sys.stderr)
        return 2

    cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, src]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"渲染失败:\n{r.stdout}\n{r.stderr}", file=sys.stderr)
        return r.returncode

    base = os.path.splitext(os.path.basename(src))[0]
    pdf = os.path.join(outdir, base + ".pdf")
    if os.path.exists(pdf):
        print(f"已生成 PDF: {pdf}")
        return 0
    print(f"命令执行成功但未找到输出 PDF，soffice 输出:\n{r.stdout}", file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main())
