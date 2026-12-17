/* Rellena los datos del responsable (config.js) en las páginas legales. */
{
  const o = (window.CESTA_CONFIG || {}).owner || {};
  const labels = {name: 'nombre del responsable', nif: 'NIF', address: 'dirección', email: 'correo de contacto'};
  document.querySelectorAll('[data-owner]').forEach(el => {
    const k = el.dataset.owner, v = String(o[k] || '').trim();
    if (v) {
      if (k === 'email') { const a = document.createElement('a'); a.href = 'mailto:' + v; a.textContent = v; el.replaceChildren(a); }
      else el.textContent = v;
    } else { el.textContent = 'Pendiente: ' + labels[k]; el.classList.add('missing'); }
  });
}
