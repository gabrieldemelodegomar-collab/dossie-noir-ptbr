"use strict";

const config = window.DOSSIE || {};
const https = (v) => { try { const u = new URL(v); return u.protocol === "https:" ? u.href : ""; } catch { return ""; } };

/* ---------- livro de andamento (dados da central em 7/12/2026) ---------- */
const DIVISOES = [
  ["Patrulha", 546, 558],
  ["Flashbacks da guerra", 247, 256],
  ["Trânsito", 2504, 2520],
  ["Homicídios", 3353, 3383],
  ["Narcóticos", 2997, 3287],
  ["Incêndios", 272, 2710],
  ["Crimes de rua", 0, 596],
  ["Falas gerais", 0, 380],
  ["Pedestres e figurantes", 0, 3385],
];
const fmt = new Intl.NumberFormat("pt-BR");
const corpo = document.querySelector("#livro-corpo");
for (const [nome, feito, total] of DIVISOES) {
  const p = Math.floor((feito / total) * 100);
  const [selo, classe] = p >= 95 ? ["Em revisão", "selo-revisao"] : p > 0 ? ["Em curso", "selo-curso"] : ["Na fila", "selo-fila"];
  const tr = document.createElement("tr");
  tr.innerHTML = `<th scope="row">${nome}</th>
    <td>${fmt.format(feito)} de ${fmt.format(total)}</td>
    <td><div class="barra" role="img" aria-label="${p}%"><i style="width:${p}%"></i></div></td>
    <td><span class="selo ${classe}">${selo}</span></td>`;
  corpo.append(tr);
}

/* ---------- fita: cena com transcrição sincronizada ---------- */
const CENA = [
  ["Detetive Moreira", "O porteiro jura que a senhora desceu às onze. O elevador diz meia-noite.", 0.0, 4.48],
  ["Sra. Albuquerque", "Elevadores não falam, detetive.", 5.18, 2.16],
  ["Detetive Moreira", "Este fala. Tem um ponteiro de bronze que trava quando alguém para entre os andares.", 8.24, 5.2],
  ["Parceiro Lino", "Travou no terceiro, chefe. Bem na altura do trezentos e doze.", 14.04, 3.76],
  ["Sra. Albuquerque", "Eu estava procurando a minha chave. Só isso.", 18.9, 2.84],
  ["Detetive Moreira", "A sua chave estava no bolso do morto.", 22.54, 2.36],
  ["Sra. Albuquerque", "Então alguém colocou ela lá.", 26.7, 2.08],
  ["Parceiro Lino", "Ou alguém esqueceu de tirar.", 29.68, 1.91],
];
const audio = document.querySelector("#cena-audio");
const tocar = document.querySelector("#tocar");
const trilho = document.querySelector("#trilho");
const feito = document.querySelector("#trilho-feito");
const atual = document.querySelector("#tempo-atual");
const total = document.querySelector("#tempo-total");
const gravador = document.querySelector(".gravador");
const lista = document.querySelector("#transcricao");
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

const itens = CENA.map(([quem, texto, inicio], i) => {
  const li = document.createElement("li");
  const b = document.createElement("button");
  b.type = "button";
  b.innerHTML = `<span class="quem">${quem}</span><span>${texto}</span>`;
  b.setAttribute("aria-label", `Ouvir a partir da fala ${i + 1}: ${quem}`);
  b.addEventListener("click", () => { audio.currentTime = inicio; audio.play(); });
  li.append(b); lista.append(li);
  return li;
});

audio.addEventListener("loadedmetadata", () => {
  total.textContent = mmss(audio.duration);
  trilho.setAttribute("aria-valuemax", Math.round(audio.duration));
});
audio.addEventListener("play", () => { tocar.textContent = "Pausar"; gravador.classList.add("tocando"); });
audio.addEventListener("pause", () => { tocar.textContent = "Tocar a fita"; gravador.classList.remove("tocando"); });
audio.addEventListener("ended", () => { audio.currentTime = 0; });
audio.addEventListener("timeupdate", () => {
  const t = audio.currentTime, d = audio.duration || 33;
  feito.style.width = `${(t / d) * 100}%`;
  atual.textContent = mmss(t);
  trilho.setAttribute("aria-valuenow", Math.round(t));
  trilho.setAttribute("aria-valuetext", `${Math.round(t)} segundos`);
  let ativo = -1;
  CENA.forEach(([, , ini, dur], i) => { if (t >= ini - 0.05 && t < ini + dur + 0.6) ativo = i; });
  itens.forEach((li, i) => li.classList.toggle("agora", i === ativo && !audio.paused));
});
tocar.addEventListener("click", () => (audio.paused ? audio.play() : audio.pause()));
trilho.addEventListener("click", (e) => {
  const r = trilho.getBoundingClientRect();
  audio.currentTime = ((e.clientX - r.left) / r.width) * (audio.duration || 33);
});
trilho.addEventListener("keydown", (e) => {
  const passo = { ArrowRight: 5, ArrowUp: 5, ArrowLeft: -5, ArrowDown: -5 }[e.key];
  if (passo) { e.preventDefault(); audio.currentTime = Math.max(0, audio.currentTime + passo); }
  if (e.key === " " || e.key === "Enter") { e.preventDefault(); tocar.click(); }
});

/* um áudio por vez */
const players = [...document.querySelectorAll("audio")];
players.forEach((p) => p.addEventListener("play", () => players.forEach((o) => o !== p && o.pause())));

/* ---------- links configuráveis ---------- */
const ligar = (sel, url) => {
  const el = document.querySelector(sel);
  if (!el) return false;
  if (!url) { if (el.tagName === "A" && el.classList.contains("botao")) el.hidden = true; return false; }
  el.href = url; el.hidden = false; el.target = "_blank"; el.rel = "noopener"; return true;
};
ligar("#link-voluntarios", https(config.voluntarios));
ligar("#link-repo", https(config.repositorio));
const algum = [ligar("#apoio-pix", https(config.pix)), ligar("#apoio-apoiase", https(config.apoiase)), ligar("#apoio-sponsors", https(config.sponsors))].some(Boolean);
document.querySelector("#apoio-em-breve").hidden = algum;
