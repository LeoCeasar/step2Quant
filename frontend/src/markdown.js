import MarkdownIt from 'markdown-it'
import katex from 'katex'
import texmath from 'markdown-it-texmath'
import 'katex/dist/katex.min.css'
import 'markdown-it-texmath/css/texmath.css'

const md = new MarkdownIt().use(texmath, {
  delimiters: 'brackets',
  engine: katex,
  katexOptions: {
    throwOnError: false,
  },
})

export function renderMarkdown(source) {
  return md.render(source || '')
}
