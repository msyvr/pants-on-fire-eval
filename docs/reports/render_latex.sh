#!/usr/bin/env bash
# Build the arXiv LaTeX source, its zip and the canonical PDF from the .md.
#   pandoc (.md body -> LaTeX, template arxiv.latex) -> pdflatex -> zip
# Outputs: submit/arxiv/src/{main.tex,figures/}, submit/arxiv/pof-e-arxiv-source.zip,
#          submit/arxiv/decomposition-pilot-arxiv.pdf and decomposition-pilot.pdf (same file).
# Requires: pandoc, pdflatex (TeX Live), perl, zip.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/TeX/texbin:$PATH"
SRC="decomposition-pilot.md"
META="decomposition-pilot.arxiv.meta.yaml"
OUT="submit/arxiv"
BUILD="$OUT/src"
rm -rf "$BUILD"
mkdir -p "$BUILD/figures"

abstract="$(awk '/^## Abstract$/{f=1;next} f&&/^---$/{exit} f{print}' "$SRC" | sed -e '/./,$!d')"
[[ -n "$abstract" ]] || { echo "error: no abstract found in $SRC" >&2; exit 1; }
grep -q '<!-- pdf:body -->' "$SRC" || { echo "error: pdf:body sentinel not found in $SRC" >&2; exit 1; }

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
# assemble: YAML metadata (title, author, abstract) + the .md body from the sentinel on, with
# citations, the figure, rules and captions rewritten for LaTeX. The .md itself is unchanged.
python3 - "$SRC" "$META" "$tmp" <<'PY'
import math, re, sys
src, meta, out = sys.argv[1:4]
text = open(src).read()
abstract = text.split("## Abstract\n", 1)[1].split("\n---", 1)[0].strip()
body = text.split("<!-- pdf:body -->", 1)[1].split("\n", 1)[1]
fields = open(meta).read().split("---\n")[1]

body = re.sub(r"<sup>(.*?)</sup>", r"`\\textsuperscript{\1}`{=latex}", body)
body = re.sub(r"(?m)^---[ \t]*$", "", body)
body = re.sub(r"(?m)^!\[[^\]]*\]\((figures/[^)]+)\)[ \t]*$",
              r"`\\begin{center}\\includegraphics[width=\\linewidth]{\1}\\end{center}`{=latex}", body)
# \noindent must open the paragraph of the reference list itself: followed by a blank line it ends an
# empty paragraph, and the list then takes a normal indent.
body = re.sub(r"(?m)^## References[ \t]*\n+", "## References\n\n`\\\\noindent`{=latex}", body)

paragraphs = re.split(r"\n{2,}", body)
for k, par in enumerate(paragraphs):
    if re.match(r"\*\*Table \d+\.\*\*", par):
        rows = 0
        if k + 1 < len(paragraphs) and paragraphs[k + 1].lstrip().startswith("|"):
            rows = len(paragraphs[k + 1].strip().splitlines()) - 1
        need = math.ceil(len(" ".join(par.split())) / 95) + rows + 3   # caption lines + rows + rules
        paragraphs[k] = "`\\needspace{%d\\baselineskip}\\medskip\\noindent`{=latex}" % need + par
    elif re.match(r"\*\*Figure \d+\.\*\*", par):
        paragraphs[k] = "`\\noindent`{=latex}" + par
body = "\n\n".join(paragraphs)

with open(out, "w") as f:
    f.write("---\n" + fields + "abstract: |\n" + "".join("  " + line + "\n" for line in abstract.splitlines())
            + "---\n\n" + body)
PY

pandoc -f gfm+raw_attribute+smart "$tmp" -t latex --shift-heading-level-by=-1 --wrap=preserve \
  --template=arxiv.latex -o "$BUILD/main.tex"
# let file paths set in typewriter type break after "/" and "_" (they are otherwise unbreakable)
python3 - "$BUILD/main.tex" <<'PY'
import re, sys
path = sys.argv[1]
tex = open(path).read()
def breakable(m):
    inner = m.group(1)
    if "/" in inner or re.search(r"\.(py|csv|md|json|sh)$", inner):
        inner = inner.replace("/", "/\\allowbreak{}").replace("\\_", "\\_\\allowbreak{}")
    return "\\texttt{" + inner + "}"
open(path, "w").write(re.sub(r"\\texttt\{((?:[^{}]|\{[^{}]*\})*)\}", breakable, tex))
PY
for f in $(grep -o 'figures/[A-Za-z0-9_.-]*' "$BUILD/main.tex" | sort -u); do cp "$f" "$BUILD/$f"; done

( cd "$BUILD" && pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null \
            && pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null ) \
  || { echo "error: pdflatex failed; see $BUILD/main.log" >&2; tail -30 "$BUILD/main.log" >&2; exit 1; }

cp "$BUILD/main.pdf" "$OUT/decomposition-pilot-arxiv.pdf"
cp "$BUILD/main.pdf" decomposition-pilot.pdf
rm -f "$OUT/pof-e-arxiv-source.zip"
( cd "$BUILD" && zip -q -r ../pof-e-arxiv-source.zip main.tex figures )
echo "wrote $OUT/pof-e-arxiv-source.zip, $OUT/decomposition-pilot-arxiv.pdf and decomposition-pilot.pdf"
