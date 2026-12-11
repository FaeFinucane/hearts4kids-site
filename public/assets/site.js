(() => {
  const base = document.body.dataset.basePath || '';

  // GitHub Pages serves custom 404 HTML. Resolve known old media URLs in the browser.
  if (document.body.dataset.page === 'not-found') {
    fetch(`${base}/assets/legacy-redirects.json`)
      .then(response => response.ok ? response.json() : {})
      .then(redirects => {
        let path;
        try { path = decodeURIComponent(location.pathname); } catch { return; }
        if (base && path.startsWith(`${base}/`)) path = path.slice(base.length);
        const target = redirects[path];
        if (typeof target === 'string' && target.startsWith('/assets/')) {
          location.replace(`${base}${target}${location.hash}`);
        }
      })
      .catch(() => {});
  }

  const filters = document.querySelector('.document-filters');
  if (filters) {
    filters.hidden = false;
    filters.addEventListener('click', event => {
      const button = event.target.closest('[data-document-filter]');
      if (!button) return;
      const category = button.dataset.documentFilter;
      let count = 0;
      filters.querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      document.querySelectorAll('[data-document-kind]').forEach(card => {
        card.hidden = category !== 'all' && card.dataset.documentKind !== category;
        if (!card.hidden) count += 1;
      });
      document.querySelectorAll('[data-document-year]').forEach(group => {
        group.hidden = ![...group.querySelectorAll('[data-document-kind]')].some(card => !card.hidden);
      });
      document.querySelector('#document-count').textContent = `${count} document${count === 1 ? '' : 's'}`;
    });
  }

  document.querySelectorAll('.film[data-video-id]').forEach(film => {
    film.querySelector('a').addEventListener('click', event => {
      const id = film.dataset.videoId;
      if (!/^\d+$/.test(id)) return;
      event.preventDefault();
      const iframe = document.createElement('iframe');
      iframe.src = `https://player.vimeo.com/video/${id}?autoplay=1&dnt=1`;
      iframe.title = 'Hearts4Kids in Fiji';
      iframe.allow = 'autoplay; fullscreen; picture-in-picture';
      iframe.allowFullscreen = true;
      film.replaceChildren(iframe);
    });
  });

  const copy = document.querySelector('.copy-account');
  if (copy && navigator.clipboard) {
    copy.hidden = false;
    copy.addEventListener('click', async () => {
      const status = document.querySelector('.copy-status');
      try {
        await navigator.clipboard.writeText(document.querySelector('#account-number').textContent.trim());
        status.textContent = 'Account number copied.';
      } catch {
        status.textContent = 'Select the account number above to copy it.';
      }
    });
  }

  const field = document.querySelector('#query');
  if (!field) return;
  const status = document.querySelector('#search-status');
  const list = document.querySelector('#search-results');
  const query = new URLSearchParams(location.search).get('q') || '';
  field.value = query;
  if (!query.trim()) return;
  const words = query.toLocaleLowerCase().trim().split(/\s+/);
  status.textContent = 'Searching…';
  fetch(`${base}/search-index.json`)
    .then(response => {
      if (!response.ok) throw new Error('Search index unavailable');
      return response.json();
    })
    .then(pages => {
      const matches = pages.filter(page => words.every(word =>
        `${page.title} ${page.text}`.toLocaleLowerCase().includes(word)));
      status.textContent = matches.length ? `${matches.length} result${matches.length === 1 ? '' : 's'} for “${query}”` : `No results for “${query}”.`;
      for (const page of matches) {
        const item = document.createElement('li');
        const heading = document.createElement('h2');
        const link = document.createElement('a');
        link.href = page.url;
        link.textContent = page.title;
        heading.append(link);
        const description = document.createElement('p');
        const index = Math.max(0, page.text.toLocaleLowerCase().indexOf(words[0]) - 70);
        description.textContent = (index ? '…' : '') + page.text.slice(index, index + 220) + '…';
        item.append(heading, description);
        list.append(item);
      }
    })
    .catch(() => { status.textContent = 'Search is temporarily unavailable. Please use the page links above.'; });
})();
