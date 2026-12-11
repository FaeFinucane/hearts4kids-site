"""Build the public static website using only the Python standard library."""
import argparse
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'site'


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plaintext(html):
    parser = PlainText()
    parser.feed(html)
    return ' '.join(' '.join(parser.parts).split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-path', default='', help='Optional GitHub Pages project path')
    args = parser.parse_args()
    base = '/' + args.base_path.strip('/') if args.base_path.strip('/') else ''
    if base and not re.fullmatch(r'(?:/[A-Za-z0-9_-]+)+', base):
        raise ValueError('Invalid base path')
    site = json.loads((ROOT / 'content/site.json').read_text())

    def local(path):
        return base + path if path.startswith('/') and not path.startswith('//') else path

    def icon(name):
        return f'<svg class="icon" aria-hidden="true"><use href="{local("/assets/icons.svg")}#{name}"></use></svg>'

    def content_paths(html):
        if not base:
            return html
        html = re.sub(r'\b(href|src|action|poster)=([\"\'])(/(?!/)[^\"\']*)\2',
                      lambda m: f'{m[1]}={m[2]}{local(m[3])}{m[2]}', html)
        def srcset(match):
            values = []
            for item in match[2].split(','):
                parts = item.split()
                if parts:
                    values.append(' '.join([local(parts[0]), *parts[1:]]))
            return 'srcset=' + match[1] + ', '.join(values) + match[1]
        return re.sub(r'srcset=([\"\'])(.*?)\1', srcset, html)

    def navigation(path):
        return ''.join(f'<a href="{escape(local(n["path"]))}"'
            + (' class="nav-donate"' if n['path'] == '/donate/' else '')
            + (' aria-current="page"' if n['path'] == path else '')
            + f'>{escape(n["label"])}</a>' for n in site['navigation'])

    def hero():
        data = site['hero']
        title = escape(data['title']).replace('the Pacific.', 'the <em>Pacific.</em>')
        return f'''<section class="hero"><div class="hero-inner">
<div class="hero-copy"><p class="eyebrow">{escape(data['eyebrow'])}</p><h1>{title}</h1>
<p class="hero-description">{escape(data['description'].rstrip('.'))}.</p>
<div class="hero-actions"><a class="button" href="{local(data['button_link'])}">{escape(data['button_label'])} {icon('arrow-right')}</a>
<a class="text-link" href="#team">Meet our team {icon('arrow-down')}</a></div>
<div class="hero-note">{icon('heart')}<span>New Zealand expertise.<br>Volunteer-led missions.</span></div></div>
<div class="hero-photo"><img src="{local(data['image'])}" alt="{escape(data['image_alt'])}" fetchpriority="high">
<span class="photo-note"><span class="note-dot"></span>Hearts4Kids · Fiji</span></div>
</div></section>'''

    def footer(path):
        return f'''<footer class="site-footer"><div class="footer-top">
<div><a class="footer-brand" href="{local('/')}">Hearts <span>4</span> Kids {icon('heart')}</a>
<p>Volunteer-led heart care.<br>From New Zealand, across the Pacific.</p></div>
<nav aria-label="Footer navigation">{navigation(path)}</nav>
<div class="footer-contact"><span class="eyebrow">Get in touch</span><a href="mailto:{site['contact']['email']}">{site['contact']['email']}</a></div>
</div><div class="footer-bottom"><span>Hearts4Kids Trust</span><span>Caring for hearts across the Pacific.</span></div></footer>'''

    def layout(title, path, content, *, home=False, metadata=None, page_type=''):
        metadata = metadata or {}
        canonical = 'https://' + site['domain'] + path
        name = escape(site['name'])
        links = navigation(path)
        description = metadata.get('description', site['hero']['description'])
        page_header = '' if home else f'''<header class="page-heading"><div>
<p class="eyebrow">{escape(metadata.get('eyebrow', 'Hearts4Kids'))}</p>
<h1>{escape(metadata.get('heading', title))}</h1><p>{escape(description)}</p></div></header>'''
        return f'''<!doctype html>
<html lang="en-NZ"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} — {name}</title><meta name="description" content="{escape(description)}">
<link rel="canonical" href="{escape(canonical)}"><meta property="og:title" content="{escape(title)} — {name}">
<meta property="og:type" content="website"><meta property="og:url" content="{escape(canonical)}">
<meta property="og:image" content="https://{site['domain']}{escape(site['hero']['image'])}">
<link rel="stylesheet" href="{local('/assets/site.css')}"><script src="{local('/assets/site.js')}" defer></script>
</head><body class="{'home' if home else 'inner-page'} page-{escape(page_type)}" data-page="{escape(page_type)}" data-base-path="{escape(base)}">
<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header"><div class="header-inner">
<a class="brand" href="{local('/')}"><img src="{local(site['logo'])}" alt="{name}" fetchpriority="high"></a>
<nav class="desktop-nav" aria-label="Main navigation">{links}<a class="search-link" href="{local('/search/')}" aria-label="Search this site">{icon('search')}</a></nav>
<details class="mobile-menu"><summary>Menu {icon('chevron-down')}</summary><nav aria-label="Mobile navigation">{links}<a href="{local('/search/')}">Search</a></nav></details>
</div></header>
<main id="main" tabindex="-1">{hero() if home else page_header}{content}</main>
{footer(path)}
</body></html>'''

    def home_sections():
        team = site['team']
        members = ''.join(f'<article class="team-card"><div class="team-photo"><img src="{escape(local(m["image"]))}" '
            f'alt="{escape(m["name"])}" loading="lazy"></div><div class="team-copy"><p class="eyebrow">{escape(m["role"])}</p><h3>{escape(m["name"])}</h3>'
            f'<p>{escape(m["description"])}</p></div></article>' for m in team['members'])
        quotes = ''.join(f'<figure class="quote"><blockquote>{escape(q["text"].strip(chr(34) + chr(8220) + chr(8221)))}</blockquote>'
            f'<figcaption>{escape(q["author"])}</figcaption></figure>' for q in site['quotes']['items'])
        partners = ''.join(f'<img src="{escape(local(p["image"]))}" alt="{escape(p["name"])}" loading="lazy">' for p in site['partners'])
        contact = site['contact']
        return f'''<section id="team" class="section team-section" aria-labelledby="team-heading">
<div class="section-heading"><div><p class="eyebrow">Our team</p><h2 id="team-heading">{escape(team['title'])}</h2></div>
<p>{escape(team['description'])}</p></div><div class="team-grid">{members}</div></section>
<section class="quotes-section" aria-labelledby="quotes-heading"><div class="section">
<p class="eyebrow">In their own words</p><h2 id="quotes-heading">{escape(site['quotes']['title'])}</h2><div class="quote-grid">{quotes}</div></div></section>
<section class="partners section" aria-label="Our partner organisations"><p class="eyebrow">Working alongside</p><div>{partners}</div><a class="text-link" href="{local('/sponsors/')}">Meet our supporters {icon('arrow-right')}</a></section>
<section id="contact" class="section contact-section"><div class="contact-copy"><p class="eyebrow">A conversation starts here</p><h2>{escape(contact['title'])}.</h2>
<p>{escape(contact['description'])}</p><a class="button" href="mailto:{contact['email']}">Email Hearts4Kids {icon('arrow-up-right')}</a></div>
<div class="contact-address">{content_paths(contact['address_html'])}<a href="mailto:{contact['email']}">{contact['email']}</a></div></section>'''

    def support_banner():
        return f'''<section class="section support-banner"><div><p class="eyebrow">Be part of the next chapter</p><h2>Help make heart surgery possible.</h2></div><a class="button" href="{local('/donate/')}">Make a donation {icon('arrow-right')}</a></section>'''

    if OUTPUT.is_symlink():
        raise ValueError('Refusing to replace a symlink at site/')
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(ROOT / 'public', OUTPUT)

    def write(path, value):
        target = OUTPUT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding='utf-8')

    search = []
    for page in site['pages']:
        original = (ROOT / 'content' / page['content']).read_text()
        body = content_paths(original)
        home = page['path'] == '/'
        if home:
            body += home_sections()
        elif page['path'] != '/donate/':
            body += support_banner()
        write(page['path'].strip('/') + '/index.html' if not home else 'index.html',
              layout(site['hero']['title'] if home else page['title'], page['path'], body,
                     home=home, metadata=page, page_type=page['path'].strip('/') or 'home'))
        search.append({'title': page['title'], 'url': local(page['path']),
                       'text': plaintext(original) + (' ' + plaintext(home_sections()) if home else '')})
    search_body = f'''<section class="section search-page"><form action="{local('/search/')}" method="get" role="search">
<label for="query">What would you like to find?</label><div class="search-controls"><input id="query" name="q" type="search" placeholder="Try ‘mission report’" required>
<button class="button" type="submit">Search {icon('search')}</button></div></form>
<p id="search-status" role="status">Search the pages of Hearts4Kids.</p><ul id="search-results"></ul>
<noscript><p>Search needs JavaScript. You can visit each page using the navigation above.</p></noscript></section>'''
    write('search/index.html', layout('Search', '/search/', search_body, page_type='search',
        metadata={'heading': 'Find your way.', 'description': 'Search our pages, mission reports and stories.'}))
    write('search-index.json', json.dumps(search, ensure_ascii=False))
    write('assets/legacy-redirects.json', (ROOT / 'content/legacy-urls.json').read_text())
    write('404.html', layout('Page not found', '/404.html',
        f'<section class="section error-page"><p>That page may have moved. You can return home or look for it in search.</p><div class="hero-actions"><a class="button" href="{local("/")}">Return home {icon("arrow-right")}</a><a class="text-link" href="{local("/search/")}">Search the site {icon("search")}</a></div></section>',
        page_type='not-found', metadata={'heading': 'Let’s get you back on track.', 'description': 'We couldn’t find that page.'}))
    write('home/index.html', f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={local("/")}"><link rel="canonical" href="https://{site["domain"]}/"><title>Home</title></head><body><a href="{local("/")}">Go to the homepage</a></body></html>')
    urls = ''.join(f'<url><loc>https://{site["domain"]}{escape(p["path"])}</loc><lastmod>{p["modified"]}</lastmod></url>' for p in site['pages'])
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>')
    write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: https://{site["domain"]}/sitemap.xml\n')
    write('.nojekyll', '')
    print(f"Built {len(site['pages'])} pages, search and legacy URL fallback into {OUTPUT}")


if __name__ == '__main__':
    main()
