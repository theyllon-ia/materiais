const progresso = document.querySelector('#progresso');
const concluidos = document.querySelector('#concluidos');
const marcadores = [...document.querySelectorAll('.concluir input')];
const chave = 'tb:escola:base';

let feitos = [];
try {
  const salvo = JSON.parse(localStorage.getItem(chave));
  if (Array.isArray(salvo)) feitos = salvo;
} catch {
  // A marcação segue disponível na sessão se o navegador bloquear o armazenamento.
}

function atualizarProgresso() {
  const marcados = marcadores.filter((campo) => campo.checked);
  progresso.value = marcados.length;
  concluidos.textContent = `${marcados.length} de ${marcadores.length} concluídos`;
  return marcados.map((campo) => campo.value);
}

for (const campo of marcadores) {
  campo.checked = feitos.includes(campo.value);
  campo.closest('.concluir').hidden = false;
  campo.addEventListener('change', () => {
    const marcados = atualizarProgresso();
    try {
      localStorage.setItem(chave, JSON.stringify(marcados));
    } catch {
      // O estado visível já foi atualizado.
    }
  });
}
atualizarProgresso();
progresso.closest('.progresso').hidden = false;

const avisos = new WeakMap();
for (const botao of document.querySelectorAll('.copiar')) {
  botao.hidden = false;
  botao.addEventListener('click', async () => {
    const pedido = botao.closest('.pedido').querySelector('p');
    let aviso = 'Copiado!';
    try {
      await navigator.clipboard.writeText(pedido.textContent.trim());
    } catch {
      const selecao = window.getSelection();
      const intervalo = document.createRange();
      intervalo.selectNodeContents(pedido);
      selecao.removeAllRanges();
      selecao.addRange(intervalo);
      aviso = 'Texto selecionado pra copiar';
    }
    window.clearTimeout(avisos.get(botao));
    botao.textContent = aviso;
    avisos.set(botao, window.setTimeout(() => {
      botao.textContent = 'Copiar pedido';
    }, 2200));
  });
}

for (const botao of document.querySelectorAll('.reproduzir')) {
  const video = botao.closest('.player').querySelector('video');
  video.controls = false;
  botao.hidden = false;
  botao.addEventListener('click', () => {
    video.controls = true;
    botao.hidden = true;
    video.focus();
    video.play().catch(() => {
      // Os controles nativos permitem tentar de novo ou abrir em tela cheia.
    });
  });
}
