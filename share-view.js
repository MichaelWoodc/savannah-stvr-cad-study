/* Share the current filters and map view without requiring saved preferences. */
(() => {
  'use strict';
  const map = window.STVR_MAP;
  const button = document.getElementById('share-view');
  const status = document.getElementById('share-status');
  let restoring = false, timer;

  function snapshot() {
    const center = map.getCenter();
    return { version: 1, filters: window.ListingScreen.getPreferences(),
      center: [Number(center.lat.toFixed(6)), Number(center.lng.toFixed(6))],
      zoom: map.getZoom(), ui: window.StudyUI.getPreferences() };
  }
  function updateURL() {
    if (restoring) return;
    const url = new URL(location.href);
    url.searchParams.set('view', JSON.stringify(snapshot()));
    history.replaceState(history.state, '', url.href);
  }
  function queueUpdate() { if (!restoring) { clearTimeout(timer); timer = setTimeout(updateURL, 200); } }
  function restore() {
    const value = new URL(location.href).searchParams.get('view');
    if (!value) return;
    try {
      const saved = JSON.parse(value);
      if (saved?.version !== 1 || !saved.filters || typeof saved.filters !== 'object' || !Array.isArray(saved.center) || saved.center.length !== 2 || !saved.center.every(Number.isFinite) || Math.abs(saved.center[0]) > 85 || Math.abs(saved.center[1]) > 180 || !Number.isFinite(saved.zoom) || saved.zoom < 1 || saved.zoom > 20) return;
      restoring = true;
      window.ListingScreen.applyPreferences(saved.filters);
      if (saved.ui && typeof saved.ui === 'object') window.StudyUI.applyPreferences(saved.ui);
      map.setView(saved.center, saved.zoom, { animate: false });
    } catch (error) { console.warn('Could not restore shared view', error); }
    finally { restoring = false; }
  }
  restore();
  window.addEventListener('stvr-filters-changed', queueUpdate);
  window.addEventListener('stvr-ui-changed', queueUpdate);
  document.getElementById('search').addEventListener('input', queueUpdate);
  map.on('moveend zoomend', queueUpdate);
  window.addEventListener('popstate', restore);
  button.addEventListener('click', async () => {
    clearTimeout(timer);
    updateURL();
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(location.href);
      status.textContent = 'Link copied to clipboard.';
    } catch {
      status.textContent = 'Copy the link from your browser address bar.';
    }
  });
})();
