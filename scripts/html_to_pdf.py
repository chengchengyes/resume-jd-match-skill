#!/usr/bin/env python3
"""将 HTML 文件转换为 PDF，优先使用 WeasyPrint（CSS 打印支持最佳）。

用法：
  python html_to_pdf.py <input.html> [--out <output.pdf>]

引擎优先级：WeasyPrint > Chromium(headless) > LibreOffice
"""
import argparse
import os
import shutil
import subprocess
import sys


def try_weasyprint(html_path, pdf_path):
    try:
        from weasyprint import HTML
        HTML(filename=html_path).write_pdf(pdf_path)
        return True
    except Exception as e:
        print(f"  WeasyPrint 失败：{e}", file=sys.stderr)
        return False


def try_chromium(html_path, pdf_path):
    for name in ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome"):
        p = shutil.which(name)
        if p:
            r = subprocess.run(
                [p, "--headless", "--disable-gpu", "--no-sandbox",
                 "--print-to-pdf=" + os.path.abspath(pdf_path),
                 "file://" + os.path.abspath(html_path)],
                capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and os.path.exists(pdf_path):
                return True
    for app in ("org.chromium.Chromium", "com.google.Chrome"):
        r = subprocess.run(
            ["flatpak", "run", "--filesystem=host", app,
             "--headless", "--disable-gpu", "--no-sandbox",
             "--print-to-pdf=" + os.path.abspath(pdf_path),
             "file://" + os.path.abspath(html_path)],
            capture_output=True, text=True, timeout=30)
        if r.returncode == 0 and os.path.exists(pdf_path):
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description="HTML → PDF 转换")
    ap.add_argument("html", help="HTML 文件路径")
    ap.add_argument("--out", help="输出 PDF 路径（默认同名 .pdf）")
    a = ap.parse_args()

    html_path = os.path.abspath(a.html)
    if not os.path.exists(html_path):
        print(f"HTML 文件不存在：{html_path}", file=sys.stderr)
        return 1
    pdf_path = os.path.abspath(a.out) if a.out else \
        os.path.splitext(html_path)[0] + ".pdf"
    os.makedirs(os.path.dirname(pdf_path) or ".", exist_ok=True)

    for engine_name, engine_fn in [("WeasyPrint", try_weasyprint),
                                    ("Chromium", try_chromium)]:
        print(f"尝试 {engine_name}...")
        if engine_fn(html_path, pdf_path):
            print(f"已生成 PDF：{pdf_path}")
            return 0

    print("所有引擎均失败。请安装 weasyprint (pip install weasyprint)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
