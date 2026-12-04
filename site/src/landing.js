import MarkdownIt from 'markdown-it';

const markdown = new MarkdownIt({ html: false });

const sectionMarker = /^<!-- webapis:(about|education|learning|technologies|projects|interests|contact|professional|personal) -->\s*/;
const contactIcons = new Map([
  ['github.com', 'github'], ['linkedin.com', 'linkedin'], ['youtube.com', 'youtube'], ['instagram.com', 'instagram'],
]);

function slugFor(title) {
  return title.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

function sectionContent(source) {
  const lines = source.replace(/\r\n/g, '\n').split('\n');
  const starts = markdown.parse(source, {}).filter((token) => token.tag === 'h3'
    && token.type === 'heading_open' && token.level === 0);
  if (starts.length === 0) return { intro: source, modules: [] };
  return {
    intro: lines.slice(0, starts[0].map[0]).join('\n').trim(),
    modules: starts.map((token, index) => lines.slice(token.map[0], starts[index + 1]?.map[0]).join('\n').trim()),
  };
}

export function landingSections(landing) {
  const ids = new Set();
  return [...(landing?.sections ?? [])].sort((a, b) => a.order - b.order).map((section) => {
    const slug = slugFor(section.title);
    const base = slug === 'inicio' || slug === 'contenido' ? 'seccion-' + slug : slug || 'seccion';
    let id = base;
    for (let suffix = 2; ids.has(id); suffix++) id = base + '-' + suffix;
    ids.add(id);
    const kind = section.content.match(sectionMarker)?.[1] ?? 'section';
    const content = section.content.replace(sectionMarker, '');
    return { ...section, kind, content, id, ...sectionContent(content) };
  });
}

export function contactLinks(sections) {
  const seen = new Set();
  return sections.flatMap(({ content, kind }) => {
    if (kind !== 'professional' && kind !== 'personal') return [];
    return content.split('\n').flatMap((line) => {
      const match = /^- \[([^\]]+)\]\(([^)\s]+)\)(?:\s+—\s+(.+))?\s*$/.exec(line.trim());
      if (!match) return [];
      const [, label, href, description] = match;
      let url;
      try { url = new URL(href); } catch { return []; }
      const email = url.protocol === 'mailto:' && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(url.pathname)
        && !url.search && !url.hash;
      const external = url.protocol === 'https:' && !url.username && !url.password;
      if ((!email && !external) || seen.has(url.href)) return [];
      seen.add(url.href);
      const host = url.hostname.toLowerCase().replace(/^www\./, '');
      const icon = contactIcons.get(host) ?? (email ? 'mail' : 'link');
      return [{ label, href: url.href, description, icon, external, kind }];
    });
  });
}
