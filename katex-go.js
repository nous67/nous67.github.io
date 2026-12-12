/* Renders $…$ and $$…$$ on a post. The notes page has its own, larger script;
   this is the two-line version for pages that only need the rendering.

   Same options in both places on purpose: throwOnError false, so one bad
   formula does not blank the page, and textarea/pre/code left alone so a
   dollar sign in a code sample is a dollar sign. */
(function () {
  if (typeof window.renderMathInElement !== 'function') return;   // CDN blocked
  try {
    window.renderMathInElement(document.querySelector('main') || document.body, {
      delimiters: [
        { left: '$$', right: '$$', display: true },
        { left: '\\[', right: '\\]', display: true },
        { left: '$', right: '$', display: false },
        { left: '\\(', right: '\\)', display: false }
      ],
      throwOnError: false,
      ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code']
    });
  } catch (e) { /* leave the LaTeX source visible */ }
})();
