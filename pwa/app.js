'use strict';

const API = '/api';
const K_DEV = 'ffguard.device';
const K_FP = 'ffguard.fp';
const INTERVALO_MS = 10000;

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const jogadorParam = (params.get('jogador') || '').trim();

let estado = { tunel: false, ip: null, partida: null, jogador: null };
let temporizador = null;

function deviceId() {
  let d = localStorage.getItem(K_DEV);
  if (!d) {
    d = crypto.randomUUID
      ? crypto.randomUUID()
      : 'dev-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
    localStorage.setItem(K_DEV, d);
  }
  return d;
}

async function sha256Hex(texto) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function fingerprint() {
  const guardado = localStorage.getItem(K_FP);
  if (guardado) return guardado;
  const base = [
    navigator.userAgent,
    screen.width, screen.height, window.devicePixelRatio,
    navigator.language,
    Intl.DateTimeFormat().resolvedOptions().timeZone,
  ].join('|');
  const fp = (await sha256Hex(base)).slice(0, 32);
  localStorage.setItem(K_FP, fp);
  return fp;
}

async function post(rota, corpo, tipo = 'json') {
  const opcoes = { method: 'POST', headers: {} };
  if (tipo === 'json') {
    opcoes.headers['content-type'] = 'application/json';
    opcoes.body = JSON.stringify(corpo);
  } else {
    opcoes.body = corpo;
  }
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 12000);
  try {
    const res = await fetch(API + rota, { ...opcoes, signal: ctl.signal });
    const dados = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(dados.detail || 'falha ' + res.status);
    return dados;
  } finally {
    clearTimeout(t);
  }
}

function toast(msg, ms = 2600) {
  const el = $('toast');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, ms);
}

function pintar() {
  const selo = $('selo');
  const tunel = $('tunel');
  const botao = $('entrar');

  $('ip').textContent = estado.ip || '—';
  $('fp').textContent = (localStorage.getItem(K_FP) || '—').slice(0, 16);
  $('modelo').textContent = navigator.platform || '—';
  $('jogador').textContent = estado.jogador || (jogadorParam ? 'jogador ' + jogadorParam.slice(0, 8) : 'sem jogador');

  if (estado.partida) {
    $('partida').textContent = estado.partida;
  }

  if (estado.tunel) {
    selo.textContent = 'túnel ativo';
    selo.className = 'selo selo--ok';
    tunel.textContent = 'ativo';
    botao.disabled = false;
    $('aviso').textContent = 'Tudo pronto. O servidor decide o veredito da partida.';
  } else {
    selo.textContent = 'sem túnel';
    selo.className = 'selo selo--ruim';
    tunel.textContent = 'inativo';
    botao.disabled = true;
    $('aviso').textContent = 'O túnel não está ativo. Abra Ajustes → VPN e ligue o Guard FF.';
  }
}

async function heartbeat() {
  try {
    const dados = await post('/heartbeat', {
      device_id: deviceId(),
      player_id: jogadorParam || null,
      fp: await fingerprint(),
      modelo: navigator.platform || null,
      origem: 'pwa',
    });
    estado.tunel = !!dados.tunel;
    estado.ip = dados.ip || null;
    estado.jogador = dados.jogador || estado.jogador;
    if (dados.partida) estado.partida = dados.partida;
    $('hb').textContent = new Date().toLocaleTimeString('pt-BR');
    pintar();
  } catch (erro) {
    $('selo').textContent = 'servidor fora';
    $('selo').className = 'selo selo--alerta';
    $('aviso').textContent = 'Não consegui falar com o servidor. Verifique o túnel.';
  }
}

async function entrarNaFila() {
  const botao = $('entrar');
  botao.disabled = true;
  botao.textContent = 'ENTRANDO…';
  try {
    const dados = await post('/fila', {
      device_id: deviceId(),
      player_id: jogadorParam || null,
    });
    estado.partida = dados.estado || 'aguardando';
    toast('Na fila. Aguarde a partida.');
    $('aviso').textContent = 'Na fila — ' + estado.partida;
  } catch (erro) {
    toast(erro.message);
    $('aviso').textContent = erro.message;
  } finally {
    botao.textContent = 'ENTRAR NA FILA';
    pintar();
  }
}

async function enviarPrint(arquivo) {
  const dados = new FormData();
  dados.append('device_id', deviceId());
  dados.append('player_id', jogadorParam || '');
  dados.append('imagem', arquivo);
  try {
    await post('/print', dados, 'form');
    const ok = $('printOk');
    ok.textContent = 'Print recebido pelo servidor.';
    ok.hidden = false;
  } catch (erro) {
    toast(erro.message);
  }
}

function ligar() {
  $('btnPrint').addEventListener('click', () => $('print').click());
  $('print').addEventListener('change', (e) => {
    const f = e.target.files && e.target.files[0];
    if (f) enviarPrint(f);
    e.target.value = '';
  });
  $('entrar').addEventListener('click', entrarNaFila);

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) heartbeat();
  });

  heartbeat();
  temporizador = setInterval(heartbeat, INTERVALO_MS);

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
}

document.addEventListener('DOMContentLoaded', ligar);
