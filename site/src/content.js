import { readFileSync } from 'node:fs';
import MarkdownIt from 'markdown-it';

const markdown = new MarkdownIt({ html: false, linkify: false });
markdown.disable('image');

export const render = (value) => markdown.render(value);
export const site = process.env.WEBAPIS_SNAPSHOT
  ? JSON.parse(readFileSync(process.env.WEBAPIS_SNAPSHOT, 'utf8'))
  : { blog_id: 1, blog_name: 'Bitácora profesional', landing: null, posts: [] };
