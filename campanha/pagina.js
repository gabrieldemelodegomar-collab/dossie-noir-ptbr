"use strict";

const campaign = window.DOSSIE;

function httpsUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.href : "";
  } catch {
    return "";
  }
}

const donationUrl = httpsUrl(campaign.apoio);
if (donationUrl) {
  const donate = document.querySelector("#donate");
  donate.href = donationUrl;
  donate.hidden = false;
  document.querySelector("#donation-status").hidden = true;
}

const communityUrl = httpsUrl(campaign.comunidade);
if (communityUrl) {
  const community = document.querySelector("#community");
  community.href = communityUrl;
  community.hidden = false;
}

const publicUrl = httpsUrl(campaign.paginaPublica);
if (publicUrl) {
  const share = document.querySelector("#share");
  const status = document.querySelector("#share-status");
  share.hidden = false;
  share.addEventListener("click", async () => {
    try {
      if (navigator.share) {
        await navigator.share({ title: "Dossiê Noir PT-BR", url: publicUrl });
        return;
      }
      await navigator.clipboard.writeText(publicUrl);
      status.textContent = "Link copiado.";
    } catch (error) {
      if (error.name !== "AbortError") status.textContent = publicUrl;
    }
  });
}

const players = [...document.querySelectorAll("audio")];
for (const player of players) {
  player.addEventListener("play", () => {
    for (const other of players) {
      if (other !== player) other.pause();
    }
  });
}
