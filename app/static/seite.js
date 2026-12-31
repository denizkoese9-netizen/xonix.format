"use strict";

// Der Server liefert die Zahlen getrennt nach Abschnitt und Herkunft.
// Hier wird nur noch zusammengezählt, was eingeschaltet ist.

const MASSE = ["woerter", "zeichen", "zeichen_ohne", "absaetze"];
const MAX_DATEI = 10 * 1024 * 1024;

const hol = (id) => document.getElementById(id);
const ablage = hol("ablage");
const eingabe = hol("datei");
const schalter = [...document.querySelectorAll("[data-herkunft]")];

let abschnitte = []; // je Abschnitt: Daten vom Server, "an" und die Elemente der Zeile
let laufend = null; // laufende Übertragung, damit eine neue Datei die alte ablöst

// 1234 -> 1’234
const zahl = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, "’");

// Einzahl und Mehrzahl. «Zeichen» ist in beiden Fällen gleich.
const nameWoerter = (n) => (n === 1 ? "Wort" : "Wörter");
const nameAbsaetze = (n) => (n === 1 ? "Absatz" : "Absätze");

// --- Datei annehmen --------------------------------------------------------

eingabe.addEventListener("change", () => {
  const datei = eingabe.files[0];
  if (datei) sende(datei);
});

// Die ganze Seite nimmt Dateien an. Sonst öffnet der Browser die Datei,
// wenn jemand das Feld knapp verfehlt.
let tiefe = 0;
const ziehtDatei = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");

addEventListener("dragenter", (e) => {
  if (!ziehtDatei(e)) return;
  e.preventDefault();
  tiefe += 1;
  ablage.classList.add("bereit");
});
addEventListener("dragover", (e) => {
  if (ziehtDatei(e)) e.preventDefault();
});
addEventListener("dragleave", (e) => {
  if (!ziehtDatei(e)) return;
  tiefe = Math.max(0, tiefe - 1);
  if (tiefe === 0) ablage.classList.remove("bereit");
});
addEventListener("drop", (e) => {
  if (!ziehtDatei(e)) return;
  e.preventDefault();
  tiefe = 0;
  ablage.classList.remove("bereit");
  if (e.dataTransfer.files.length > 1) {
    zeigeFehler("Bitte nur eine Datei aufs Mal.");
  } else if (e.dataTransfer.files.length === 1) {
    sende(e.dataTransfer.files[0]);
  }
});

async function sende(datei) {
  laufend?.abort();
  const auftrag = new AbortController();
  laufend = auftrag;
  zeigeFehler("");

  if (datei.size > MAX_DATEI) {
    laufend = null;
    ablage.classList.remove("arbeitet");
    zeigeFehler("Die Datei ist grösser als 10 MB. Tipp: In Word die Bilder komprimieren und neu speichern.");
    return;
  }

  ablage.classList.add("arbeitet");
  hol("ablage-titel").textContent = "Wird gezählt …";
  try {
    const formular = new FormData();
    formular.append("datei", datei);
    const antwort = await fetch("/api/zaehlen", { method: "POST", body: formular, signal: auftrag.signal });
    const daten = await antwort.json();
    if (laufend !== auftrag) return;
    if (antwort.ok) {
      zeigeErgebnis(daten);
      if (daten.gespeichert === false) {
        zeigeVerlaufFehler("Diese Zählung steht nicht im Verlauf, weil die Datenbank gerade nicht erreichbar ist.");
      } else {
        ladeVerlauf();
      }
    } else {
      zeigeFehler(daten.fehler);
    }
  } catch {
    if (laufend !== auftrag) return;
    zeigeFehler("Die Datei liess sich nicht übertragen. Prüfe die Verbindung und versuche es nochmals.");
  } finally {
    if (laufend === auftrag) {
      laufend = null;
      ablage.classList.remove("arbeitet");
      hol("ablage-titel").textContent = "Word-Datei hierher ziehen";
      eingabe.value = ""; // damit dieselbe Datei nochmals gewählt werden kann
    }
  }
}

function zeigeFehler(text) {
  hol("meldung").textContent = text;
  hol("meldung").hidden = !text;
  // Alte Zahlen verschwinden, sonst wirken sie wie das Ergebnis der neuen Datei.
  if (text) {
    hol("ergebnis").hidden = true;
    document.body.classList.remove("gezaehlt");
  }
}

// --- Ergebnis anzeigen -----------------------------------------------------

function element(art, klasse, text) {
  const neu = document.createElement(art);
  if (klasse) neu.className = klasse;
  // textContent zeigt immer reinen Text. HTML in einem Kapiteltitel wirkt nicht.
  if (text !== undefined) neu.textContent = text;
  return neu;
}

// Ohne «Überschrift 1» und ohne «Lead» gibt es nur einen Abschnitt.
function titelVon(abschnitt, einziger) {
  if (abschnitt.art === "vorspann") return einziger ? "Gesamter Text" : "Vor dem ersten Kapitel";
  return abschnitt.titel || "(ohne Titel)";
}

function baueZeile(daten, _, alle) {
  const abschnitt = { ...daten, an: true };
  const zeile = element("li");
  const beschriftung = element("label");
  const haken = element("input");
  haken.type = "checkbox";
  haken.addEventListener("change", () => {
    abschnitt.an = haken.checked;
    rechne();
  });
  const woerter = element("span", "kapitel-woerter");
  const balken = element("span", "balken");
  const fuellung = element("span");
  balken.append(fuellung);
  const rest = element("span", "kapitel-rest");
  beschriftung.append(haken, element("span", "kapitel-titel", titelVon(daten, alle.length === 1)), woerter, balken, rest);
  zeile.append(beschriftung);
  Object.assign(abschnitt, { zeile, haken, woerter, fuellung, rest });
  return abschnitt;
}

function zeigeErgebnis(daten) {
  abschnitte = daten.abschnitte.map(baueZeile);
  hol("kapitel").replaceChildren(...abschnitte.map((a) => a.zeile));
  hol("kapitel-bereich").hidden = abschnitte.length === 0;
  hol("titel-zahlen").textContent = daten.dateiname;

  const hatKapitel = abschnitte.some((a) => a.art === "kapitel");
  hol("hauptteil").disabled = !hatKapitel;
  hol("ohne-kapitel").hidden = hatKapitel;

  hol("ergebnis").hidden = false;
  document.body.classList.add("gezaehlt");
  waehle(ALLE);
}

function summe(abschnitt, herkuenfte) {
  return MASSE.map((m) => herkuenfte.reduce((s, h) => s + abschnitt.zahlen[h][m], 0));
}

function rechne() {
  const herkuenfte = ["text", ...schalter.filter((s) => s.checked).map((s) => s.dataset.herkunft)];
  const zeilen = abschnitte.map((a) => summe(a, herkuenfte));
  const groesste = Math.max(1, ...zeilen.map((z) => z[0]));
  const total = [0, 0, 0, 0];

  abschnitte.forEach((a, i) => {
    const [woerter, zeichen, ohne, absaetze] = zeilen[i];
    if (a.an) zeilen[i].forEach((wert, k) => { total[k] += wert; });
    a.zeile.classList.toggle("aus", !a.an);
    a.woerter.textContent = `${zahl(woerter)} ${nameWoerter(woerter)}`;
    a.fuellung.style.width = `${(woerter / groesste) * 100}%`;
    a.rest.textContent =
      `${zahl(zeichen)} Zeichen mit Leerzeichen, ${zahl(ohne)} ohne, ` +
      `${zahl(absaetze)} ${nameAbsaetze(absaetze)}`;
  });

  MASSE.forEach((m, k) => { hol(m).textContent = zahl(total[k]); });
  hol("woerter-name").textContent = nameWoerter(total[0]);
  hol("absaetze-name").textContent = nameAbsaetze(total[3]);
  hol("ansage").textContent = `${zahl(total[0])} ${nameWoerter(total[0])}, ${zahl(total[3])} ${nameAbsaetze(total[3])}`;
  hol("alle").setAttribute("aria-pressed", passt(ALLE));
  hol("hauptteil").setAttribute("aria-pressed", passt(HAUPTTEIL));
}

// --- Schnellwahl -----------------------------------------------------------

const ALLE = { herkunft: () => true, abschnitt: () => true };
const HAUPTTEIL = {
  herkunft: (h) => h !== "tabelle",
  abschnitt: (a) => a.art === "kapitel",
};

function waehle(wahl) {
  schalter.forEach((s) => { s.checked = wahl.herkunft(s.dataset.herkunft); });
  abschnitte.forEach((a) => {
    a.an = wahl.abschnitt(a);
    a.haken.checked = a.an;
  });
  rechne();
}

function passt(wahl) {
  return schalter.every((s) => s.checked === wahl.herkunft(s.dataset.herkunft)) &&
    abschnitte.every((a) => a.an === wahl.abschnitt(a));
}

schalter.forEach((s) => s.addEventListener("change", rechne));
hol("alle").addEventListener("click", () => waehle(ALLE));
hol("hauptteil").addEventListener("click", () => waehle(HAUPTTEIL));

// --- Verlauf ---------------------------------------------------------------

const VERLAUF_FEHLT = "Der Verlauf ist gerade nicht erreichbar.";
// Ohne Datenbank (lokale Entwicklung) fehlt der Bereich auf der Seite.
const hatVerlauf = hol("verlauf") !== null;

// 31.12.2026, 14:05 in der Zeitzone des Browsers
const zeitpunkt = new Intl.DateTimeFormat("de-CH", {
  day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit",
});

function zeigeVerlaufFehler(text) {
  hol("verlauf-meldung").textContent = text;
  hol("verlauf-meldung").hidden = !text;
}

function zeigeVerlauf(eintraege) {
  zeigeVerlaufFehler("");
  hol("verlauf-leer").hidden = eintraege.length > 0;
  hol("verlauf-leeren").hidden = eintraege.length === 0;
  hol("verlauf-liste").replaceChildren(...eintraege.map((e) => {
    const zeile = element("li");
    const zeit = element("time", "verlauf-zeit", zeitpunkt.format(new Date(e.zeitpunkt)));
    zeit.dateTime = e.zeitpunkt;
    const knopf = element("button", "", "Löschen");
    knopf.type = "button";
    knopf.setAttribute("aria-label", `${e.dateiname} aus dem Verlauf löschen`);
    knopf.addEventListener("click", () => loesche(`/api/verlauf/${e.id}`));
    zeile.append(
      element("span", "verlauf-name", e.dateiname),
      element("span", "verlauf-woerter", `${zahl(e.woerter)} ${nameWoerter(e.woerter)}`),
      knopf,
      zeit,
      element("span", "verlauf-rest",
        `${zahl(e.zeichen)} Zeichen mit Leerzeichen, ${zahl(e.zeichen_ohne)} ohne, ` +
        `${zahl(e.absaetze)} ${nameAbsaetze(e.absaetze)}`),
    );
    return zeile;
  }));
}

async function ladeVerlauf() {
  if (!hatVerlauf) return;
  try {
    const antwort = await fetch("/api/verlauf");
    if (!antwort.ok) throw new Error();
    zeigeVerlauf((await antwort.json()).eintraege);
  } catch {
    zeigeVerlaufFehler(VERLAUF_FEHLT);
  }
}

async function loesche(adresse) {
  try {
    const antwort = await fetch(adresse, { method: "DELETE" });
    if (!antwort.ok) throw new Error();
  } catch {
    zeigeVerlaufFehler("Das Löschen hat nicht geklappt. Versuche es nochmals.");
    return;
  }
  await ladeVerlauf();
  hol("titel-verlauf").focus(); // der gedrückte Knopf ist weg, die Tastatur braucht einen neuen Ort
}

if (hatVerlauf) {
  hol("verlauf-leeren").addEventListener("click", () => {
    if (confirm("Den ganzen Verlauf dieses Browsers löschen?")) loesche("/api/verlauf");
  });
  ladeVerlauf();
}
