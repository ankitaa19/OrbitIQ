'use client';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';

type Source = { chunk_id: string; source_url?: string; title?: string };
type Node = { type?: string; value?: string; children?: Node[]; url?: string; title?: string | null };

const citationPattern = /(?:\[([A-Za-z0-9][A-Za-z0-9_\-\u2010-\u2015\u2212]{1,119})\]|【([A-Za-z0-9][A-Za-z0-9_\-\u2010-\u2015\u2212]{1,119})】)/g;
const dashPattern = /[\u2010-\u2015\u2212]/g;
const codeSegments = /(`{3,}[\s\S]*?`{3,}|~{3,}[\s\S]*?~{3,}|`+[^`\n]*?`+)/g;

export function normalizeCitationId(value: string) {
  return value.trim().replace(dashPattern, '-');
}

function normalizeMathDelimiters(markdown: string) {
  return markdown.split(codeSegments).map((part, index) => {
    if (index % 2 === 1) return part;
    return part
      .replace(/\\\[([\s\S]+?)\\\]/g, (_match, expression: string) => `$$\n${expression}\n$$`)
      .replace(/\\\(([\s\S]+?)\\\)/g, (_match, expression: string) => `$${expression}$`)
      .replace(/\\begin\{(equation\*?|align\*?|gather\*?|multline\*?)\}([\s\S]*?)\\end\{\1\}/g, (_match, _environment: string, expression: string) => `$$\n${expression}\n$$`);
  }).join('');
}

function remarkVerifiedCitations(sourceMap: Map<string, Source>) {
  return () => (tree: Node) => {
    const walk = (node: Node) => {
      if (!node.children || node.type === 'link' || node.type === 'linkReference') return;
      const children: Node[] = [];
      for (const child of node.children) {
        if (child.type !== 'text' || typeof child.value !== 'string') {
          walk(child);
          children.push(child);
          continue;
        }
        citationPattern.lastIndex = 0;
        let lastIndex = 0;
        let match: RegExpExecArray | null;
        while ((match = citationPattern.exec(child.value)) !== null) {
          if (match.index > lastIndex) children.push({ type: 'text', value: child.value.slice(lastIndex, match.index) });
          const rawId = match[1] ?? match[2];
          const normalized = normalizeCitationId(rawId);
          const source = sourceMap.get(normalized);
          if (source) {
            const sourceUrl = source.source_url?.startsWith('http') ? source.source_url : source.source_url?.startsWith('docs/') ? `/${source.source_url}` : `#source-${normalized}`;
            children.push({ type: 'link', url: sourceUrl, title: `Verified source: ${source.title ?? normalized}`, children: [{ type: 'text', value: match[0] }] });
          } else {
            children.push({ type: 'text', value: `${match[0]} (unverified)` });
          }
          lastIndex = match.index + match[0].length;
        }
        if (lastIndex < child.value.length) children.push({ type: 'text', value: child.value.slice(lastIndex) });
        if (lastIndex === 0) children.push(child);
      }
      node.children = children;
    };
    walk(tree);
  };
}

function rehypeScientificSuperscripts() {
  return (tree: Node) => {
    const walk = (node: Node, protectedContent = false) => {
      const element = node as Node & { tagName?: string; properties?: { className?: string[] | string } };
      const classNames = Array.isArray(element.properties?.className) ? element.properties?.className : [element.properties?.className];
      const skip = protectedContent || element.tagName === 'a' || element.tagName === 'code' || classNames.some(name => typeof name === 'string' && (name.includes('katex') || name.includes('citation')));
      if (node.type === 'text' && typeof node.value === 'string' && !skip) {
        const parts: Node[] = [];
        const notation = /([A-Za-z0-9]+)(\^|_)(?:\{([^{}]+)\}|([A-Za-z0-9+-]+))/g;
        let lastIndex = 0;
        let match: RegExpExecArray | null;
        while ((match = notation.exec(node.value)) !== null) {
          if (match.index > lastIndex) parts.push({ type: 'text', value: node.value.slice(lastIndex, match.index) });
          const tagName = match[2] === '^' ? 'sup' : 'sub';
          parts.push({ type: 'element', tagName, properties: {}, children: [{ type: 'text', value: match[3] ?? match[4] }] } as Node);
          lastIndex = match.index + match[0].length;
        }
        if (!lastIndex) return;
        if (lastIndex < node.value.length) parts.push({ type: 'text', value: node.value.slice(lastIndex) });
        Object.assign(node, { type: 'root-fragment', children: parts });
        return;
      }
      if (node.children) {
        const result: Node[] = [];
        for (const child of node.children) {
          walk(child, skip);
          if (child.type === 'root-fragment' && child.children) result.push(...child.children);
          else result.push(child);
        }
        node.children = result;
      }
    };
    walk(tree);
  };
}

function citationCounts(markdown: string, allowedIds: Set<string>) {
  let visible = normalizeMathDelimiters(markdown).split(codeSegments).filter((_part, index) => index % 2 === 0).join('');
  visible = visible.replace(/\$\$[\s\S]*?\$\$/g, ' ').replace(/(?<!\\)\$[^$\n]+(?<!\\)\$/g, ' ');
  let valid = 0;
  let unverified = 0;
  citationPattern.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = citationPattern.exec(visible)) !== null) {
    if (allowedIds.has(normalizeCitationId(match[1] ?? match[2]))) valid += 1;
    else unverified += 1;
  }
  return { valid, unverified };
}

export default function MarkdownAnswer({ markdown, sources = [] }: { markdown: string; sources?: Source[] }) {
  const sourceMap = new Map(sources.map(source => [normalizeCitationId(source.chunk_id), source]));
  const allowedIds = new Set(sourceMap.keys());
  const counts = citationCounts(markdown, allowedIds);
  return <div className="answer-markdown">
        <div className="citation-status" role="note">
      {counts.valid > 0
        ? `${counts.valid} citation reference${counts.valid === 1 ? '' : 's'} link to retrieved evidence. A matching source ID does not by itself verify every claim.`
        : 'No inline citation IDs match the retrieved sources. Retrieved passages are shown below but do not establish that every answer claim is supported.'}
      {counts.unverified > 0 ? ` ${counts.unverified} unverified citation marker${counts.unverified === 1 ? ' is' : 's are'} left unlinked.` : ''}
    </div>
    <ReactMarkdown
      remarkPlugins={[remarkGfm, remarkMath, remarkVerifiedCitations(sourceMap)]}
      rehypePlugins={[[rehypeKatex, { trust: false, strict: 'warn', throwOnError: false }], rehypeScientificSuperscripts]}
      components={{
        a: ({ href = '', title, children, ...props }) => <a className={title?.startsWith('Verified source:') ? 'citation-link' : undefined} href={href} title={title} target={href.startsWith('#') ? undefined : '_blank'} rel={href.startsWith('#') ? undefined : 'noopener noreferrer'} {...props}>{children}</a>,
        table: ({ children, ...props }) => <div className="markdown-table-wrap"><table {...props}>{children}</table></div>,
        pre: ({ children, ...props }) => <pre className="markdown-code-block" {...props}>{children}</pre>,
        code: ({ children, className, ...props }) => <code className={className ? `markdown-code ${className}` : 'markdown-code'} {...props}>{children}</code>,
      }}
    >{normalizeMathDelimiters(markdown)}</ReactMarkdown>
  </div>;
}
