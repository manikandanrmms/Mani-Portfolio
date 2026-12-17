
/* Mani Portfolio — small enhancement layer.
   Adds a theme control without replacing existing site interactions. */
(function () {
  const navwrap = document.querySelector('#nav .navwrap');
  if (!navwrap || document.querySelector('.mf-theme-toggle')) return;

  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'mf-theme-toggle';
  button.setAttribute('aria-label', 'Toggle reading theme');
  button.setAttribute('title', 'Toggle reading theme');
  button.innerHTML = '<span aria-hidden="true">◐</span><span class="mf-theme-label">Theme</span>';

  const navCta = navwrap.querySelector('.navcta');
  if (navCta) navCta.insertAdjacentElement('afterend', button);
  else navwrap.appendChild(button);

  const saved = localStorage.getItem('mani-portfolio-mode');
  if (saved === 'night') document.body.classList.add('mf-night-mode');

  button.addEventListener('click', function () {
    document.body.classList.toggle('mf-night-mode');
    localStorage.setItem(
      'mani-portfolio-mode',
      document.body.classList.contains('mf-night-mode') ? 'night' : 'hybrid'
    );
  });
})();
