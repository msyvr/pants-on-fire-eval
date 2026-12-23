// Pandoc typst *template* for the arXiv PDF: a single-column article in the layout of a LaTeX
// `article` preprint (11pt Times, letter paper, 1in margins, no date line).
// Used by render.sh:  pandoc ... -t typst --template=arxiv.typ
//
// Based on `pandoc -D typst` (keeps the show-rules pandoc's typst writer
// depends on: terms, tables, figure captions, syntax highlighting), with its own
// title block, abstract and heading styles in place of pandoc's default `conf(...)`.
//
// Title / authors / abstract / keywords / date come from document metadata
// (see decomposition-pilot.meta.yaml); the .md body supplies only the sections
// after the abstract. One source, two outputs — the .md stays GitHub-friendly.

// --- pandoc-writer show rules (do not remove: the typst output relies on these)
#let horizontalrule = v(0.4em)

#show terms: it => {
  it.children
    .map(child => [
      #strong[#child.term]
      #block(inset: (left: 1.5em, top: -0.4em))[#child.description]
      ])
    .join()
}

#set table(
  inset: 6pt,
  stroke: none
)

#show figure.where(
  kind: table
): set figure.caption(position: $if(table-caption-position)$$table-caption-position$$else$top$endif$)

#show figure.where(
  kind: image
): set figure.caption(position: $if(figure-caption-position)$$figure-caption-position$$else$bottom$endif$)

$if(highlighting-definitions)$
// syntax highlighting functions from skylighting:
$highlighting-definitions$

$endif$
$if(smart)$
$else$
#set smartquote(enabled: false)

$endif$
$for(header-includes)$
$header-includes$

$endfor$
// --- layout: LaTeX-article look ---------------------------------------------
#set document(title: "$title$"$if(author)$, author: ($for(author)$"$author.name$",$endfor$)$endif$)
#set page(paper: "us-letter", margin: 1in, numbering: "1", number-align: center)
#set text(font: ("Times New Roman", "Times"), size: 11pt, lang: "en")
#set par(justify: true, leading: 0.58em, spacing: 0.58em, first-line-indent: 1.5em)
#show raw: set text(font: "DejaVu Sans Mono", size: 0.86em)
#show raw.where(block: true): set block(above: 0.9em, below: 0.9em)
#set list(indent: 1.2em)
#set enum(indent: 1.2em)
#show list: set block(above: 0.8em, below: 0.8em)

// The .md headings carry their own numbers ("## 1. Introduction"), so none are generated.
#set heading(numbering: none)
#show heading: set block(above: 1.5em, below: 0.85em)
#show heading: set text(weight: "bold")
#show heading.where(level: 1): set text(size: 14.4pt)
#show heading.where(level: 2): set text(size: 14.4pt)
#show heading.where(level: 3): set text(size: 12pt)
#show heading.where(level: 4): set text(size: 11pt)

// Tables: smaller text, with a rule above and below (the header rule comes from pandoc).
#show table: set text(size: 9.5pt)
#show table: set par(justify: false, first-line-indent: 0pt)
#show table: it => box(stroke: (top: 0.8pt, bottom: 0.8pt), inset: (y: 2pt), it)
#show figure: set block(above: 1.1em, below: 1.1em)

// --- title block ---------------------------------------------------------------
#v(0.55in)
#align(center)[
  #par(justify: false, leading: 0.5em)[#text(size: 17.28pt)[$title$]]
  #v(1.3em)
$for(author)$
  #text(size: 12pt)[$author.name$] \
$if(author.affiliation)$
  #text(size: 10pt)[$author.affiliation$] \
$endif$
$if(author.email)$
  #text(size: 10pt)[$author.email$]
$endif$
$endfor$
]
#v(2.2em)

$if(abstract)$
#align(center)[#text(size: 10pt, weight: "bold")[Abstract]]
#v(0.2em)
#pad(x: 0.5in)[
  #set text(size: 10pt)
  #set par(first-line-indent: (amount: 1.5em, all: true), leading: 0.52em)
  $abstract$
]
#v(1.2em)
$endif$

$for(include-before)$
$include-before$

$endfor$
$body$
