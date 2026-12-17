// Comportamentos comuns das páginas do direct: abrir pedido, copiar, checklist com progresso guardado no aparelho.
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// Trechos entre colchetes ficam em âmbar: é o que a pessoa troca.
document.querySelectorAll('.pedido pre').forEach((pre) => { pre.innerHTML = esc(pre.textContent.trim()).replace(/\[([^\]]+)\]/g, '<mark>[$1]</mark>'); });

document.addEventListener('click', async (ev) => {
  const ab = ev.target.closest('[data-abre]');
  if (ab) {
    const alvo = document.getElementById(ab.getAttribute('aria-controls'));
    const on = alvo.hidden; alvo.hidden = !on; ab.setAttribute('aria-expanded', on);
    return;
  }
  const cp = ev.target.closest('.copiar');
  if (cp) {
    const txt = cp.closest('.pedido').querySelector('pre').textContent;
    try { await navigator.clipboard.writeText(txt); } catch { const t = document.createElement('textarea'); t.value = txt; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); }
    cp.classList.add('ok'); cp.lastChild.textContent = ' Copiado';
    setTimeout(() => { cp.classList.remove('ok'); cp.lastChild.textContent = ' Copiar'; }, 1800);
  }
});

// Checklist: guarda o que foi marcado neste aparelho (nada sai daqui).
document.querySelectorAll('[data-checklist]').forEach((lista) => {
  const chave = 'check:' + lista.dataset.checklist;
  const caixas = [...lista.querySelectorAll('input[type=checkbox]')];
  const barra = document.querySelector(`[data-progresso="${lista.dataset.checklist}"]`);
  let salvo = {}; try { salvo = JSON.parse(localStorage.getItem(chave) || '{}'); } catch {}
  const contar = () => {
    if (!barra) return;
    const n = caixas.filter((c) => c.checked).length;
    barra.querySelector('i').style.width = (100 * n / caixas.length) + '%';
    barra.parentElement.querySelector('b').textContent = `${n} de ${caixas.length}`;
  };
  caixas.forEach((c, k) => {
    c.checked = !!salvo[k];
    c.addEventListener('change', () => { salvo[k] = c.checked; try { localStorage.setItem(chave, JSON.stringify(salvo)); } catch {} contar(); });
  });
  contar();
});
