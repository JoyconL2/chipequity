<script>
/* Keep the active tab visible in the swipeable phone tab row. */
(function () {
  var nav = document.querySelector('nav.tabs');
  if (!nav) return;
  function centre(btn, smooth) {
    if (!btn || nav.scrollWidth <= nav.clientWidth) return;
    var left = btn.offsetLeft - (nav.clientWidth - btn.offsetWidth) / 2;
    try { nav.scrollTo({ left: left, behavior: smooth ? 'smooth' : 'auto' }); } catch (e) { nav.scrollLeft = left; }
  }
  nav.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button');
    if (b) centre(b, true);
  });
  new MutationObserver(function () {
    centre(nav.querySelector('button[aria-selected="true"]'), true);
  }).observe(nav, { subtree: true, attributes: true, attributeFilter: ['aria-selected'] });
  window.addEventListener('load', function () { centre(nav.querySelector('button[aria-selected="true"]'), false); });
})();

</script>
