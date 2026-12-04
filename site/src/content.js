import { readFileSync } from 'node:fs';
import MarkdownIt from 'markdown-it';
import { contactLinks, landingSections } from './landing.js';

const markdown = new MarkdownIt({ html: false, linkify: false });
const articleMarkdown = new MarkdownIt({ html: false });
const renderImage = articleMarkdown.renderer.rules.image;
articleMarkdown.renderer.rules.image = (tokens, index, options, env, renderer) => {
  const token = tokens[index];
  const src = token.attrGet('src');
  if (/^media\/(?:perfil|\d+)\.webp$/.test(src ?? '')) {
    token.attrSet('src', '../../' + src);
  } else if (!/^https:\/\//i.test(src ?? '')) {
    return renderer.renderInlineAsText(token.children, options, env);
  }
  token.attrSet('loading', 'lazy');
  return renderImage(tokens, index, options, env, renderer);
};
markdown.disable('image');

export const render = (value) => markdown.render(value);
export const renderArticle = (value) => articleMarkdown.render(value);
export function excerpt(value) {
  const paragraph = markdown.parse(value, {}).find((token, index, tokens) =>
    token.type === 'inline' && tokens[index - 1]?.type === 'paragraph_open' && token.level === 1
  );
  const text = paragraph?.children?.filter(({ type }) => ['text', 'code_inline', 'softbreak'].includes(type))
    .map(({ content, type }) => type === 'softbreak' ? ' ' : content).join('').trim();
  if (!text || text.length <= 170) return text;
  return text.slice(0, 167).replace(/\s+\S*$/, '') + '…';
}
export const site = process.env.WEBAPIS_SNAPSHOT
  ? JSON.parse(readFileSync(process.env.WEBAPIS_SNAPSHOT, 'utf8'))
  : { blog_id: 1, blog_name: 'Bitácora profesional', landing: null, posts: [] };
export const sections = landingSections(site.landing);
export const portfolioSections = sections.filter(({ kind }) => !['contact', 'professional', 'personal'].includes(kind));
export const contacts = contactLinks(sections);
