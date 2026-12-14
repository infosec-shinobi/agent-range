import type { Root, RootContent } from 'mdast';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import type { ManualShell } from './model';
type ManualSection = { sectionId: string; shell: ManualShell };

function shellLabel(node: RootContent, shell: ManualShell): boolean {
  if (node.type !== 'paragraph' || node.children.length !== 1) return false;
  const label = node.children[0];
  return label.type === 'strong' && label.children.length === 1 && label.children[0].type === 'text' &&
    label.children[0].value.toLowerCase().startsWith(shell);
}

function sectionContents({ sectionId, shell }: ManualSection) {
  return (tree: Root) => {
    const marker = `<!-- walkthrough:${sectionId} -->`;
    const anchors = tree.children.flatMap((node, index) =>
      node.type === 'html' && node.value.trim() === marker ? [index] : []);
    const [start] = anchors;
    const heading = start === undefined ? undefined : tree.children[start - 1];
    if (anchors.length === 1 && heading?.type === 'heading' && heading.depth === 3) {
      const end = tree.children.findIndex((node, index) =>
        index > start && node.type === 'heading' && node.depth <= heading.depth);
      const section = tree.children.slice(start + 1, end === -1 ? undefined : end);
      if (section.some(node => node.type === 'code' && node.lang === shell)) {
        tree.children = section.filter((node, index) => {
          if (node.type === 'code' && (node.lang === 'bash' || node.lang === 'powershell')) return node.lang === shell;
          const next = section[index + 1];
          return !(next?.type === 'code' && (next.lang === 'bash' || next.lang === 'powershell') &&
            shellLabel(node, next.lang));
        });
        return;
      }
    }

    tree.children = [{
      type: 'paragraph',
      children: [{ type: 'text', value: 'Instructions for this step and shell are unavailable. Open the full guide to review the lab.' }],
    }];
  };
}

export default function ManualMarkdown({ source, section }: { source: string; section?: ManualSection }) {
  return <div className={`manual-markdown${section ? ' walkthrough-instructions' : ''}`}>
    <Markdown
      remarkPlugins={section ? [remarkGfm, [sectionContents, section]] : [remarkGfm]}
      skipHtml
      components={{
        a: ({ children }) => <span>{children}</span>,
        img: () => null,
        pre: ({ children }) => <pre tabIndex={0}>{children}</pre>,
      }}
    >
      {source}
    </Markdown>
  </div>;
}
