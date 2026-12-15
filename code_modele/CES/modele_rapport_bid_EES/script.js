/* ================================================================
   script.js — Logique du modèle de rapport BID
   - Auto-grow textareas
   - Boutons + Ajouter une ligne / ✕ Supprimer la dernière ligne
   - Numérotation auto (# dans GRM)
   - Pagination auto
   - Reset global
   - TOUT LE CONTENU .page rendu éditable (contenteditable="true")
   ================================================================ */

/* --------- Auto-grow textarea --------- */
function autoGrow(el) {
  el.style.height = "auto";
  el.style.height = (el.scrollHeight + 2) + "px";
}

document.addEventListener("input", function (e) {
  if (e.target && e.target.tagName === "TEXTAREA") {
    autoGrow(e.target);
  }
});

window.addEventListener("load", function () {
  document.querySelectorAll("textarea").forEach(autoGrow);
});

/* ================================================================
   BOUTONS + AJOUTER / ✕ SUPPRIMER
   ----------------------------------------------------------------
   Les boutons sont HORS des tables (dans .row-actions).
   - On écoute "mousedown" en capture pour empêcher le parent
     contenteditable de capturer le clic (sinon le bouton ne
     reçoit jamais son événement "click").
   - On écoute "click" en capture pour exécuter l'action.
   ================================================================ */

/* Empêche le contenteditable parent de voler le clic */
document.addEventListener("mousedown", function (e) {
  const btn = e.target.closest("[data-add], [data-del]");
  if (btn) {
    e.preventDefault();
  }
}, true);

document.addEventListener("click", function (e) {

  /* -------------------- + Ajouter une ligne -------------------- */
  const addBtn = e.target.closest("[data-add]");
  if (addBtn) {
    e.preventDefault();
    e.stopPropagation();

    const tid = addBtn.dataset.add;
    const table = document.getElementById(tid);
    if (!table) return;

    const dataRows = table.querySelectorAll("tr.data-row");
    if (!dataRows.length) return;

    const template = dataRows[dataRows.length - 1];
    const clone = template.cloneNode(true);

    /* Vider inputs / textareas du clone */
    clone.querySelectorAll("input, textarea").forEach(function (el) {
      if (el.tagName === "TEXTAREA") {
        el.value = "";
        setTimeout(function () { autoGrow(el); }, 0);
      } else {
        el.value = "";
      }
    });

    /* Vider le texte des cellules sans formulaire (préserve <br>, <small>…) */
    clone.querySelectorAll("td, th").forEach(function (cell) {
      if (cell.querySelector("input, textarea")) return;
      cell.childNodes.forEach(function (n) {
        if (n.nodeType === 3) n.textContent = "";
      });
    });

    /* Rénumérotation GRM */
    const firstCell = clone.cells[0];
    if (firstCell) {
      const inp = firstCell.querySelector("input");
      if (inp && table.id === "tbl_grm") {
        inp.value = dataRows.length + 1;
      } else if (inp) {
        inp.value = "";
      }
    }

    template.parentNode.insertBefore(clone, template.nextSibling);
    clone.querySelectorAll("textarea").forEach(autoGrow);
    clone.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }

  /* -------------------- ✕ Supprimer LA DERNIÈRE ligne -------------------- */
  const delBtn = e.target.closest("[data-del]");
  if (delBtn) {
    e.preventDefault();
    e.stopPropagation();

    const tid = delBtn.dataset.del;
    const table = document.getElementById(tid);
    if (!table) return;

    const dataRows = table.querySelectorAll("tr.data-row");
    if (dataRows.length <= 1) {
      alert("Impossible de supprimer : il faut garder au moins une ligne dans ce tableau.");
      return;
    }

    /* ▲▲ CORRECTION : le bouton n'est pas dans un <tr>,
       on cible explicitement la DERNIÈRE ligne de données. ▲▲ */
    const lastRow = dataRows[dataRows.length - 1];
    lastRow.parentNode.removeChild(lastRow);

    /* Rénumérotation GRM après suppression */
    if (tid === "tbl_grm") {
      table.querySelectorAll("tr.data-row").forEach(function (tr, i) {
        const inp = tr.cells[0] && tr.cells[0].querySelector("input");
        if (inp) inp.value = i + 1;
      });
    }
    return;
  }
}, true);

/* --------- Reset global --------- */
function resetAll() {
  if (!confirm("Réinitialiser tous les champs ?")) return;
  document.querySelectorAll('input[type="text"]').forEach(function (i) {
    if (!i.classList.contains("keep-opnum")) i.value = "";
  });
  document.querySelectorAll("textarea").forEach(function (t) {
    t.value = "";
    autoGrow(t);
  });
}

/* --------- Pagination automatique --------- */
document.addEventListener("DOMContentLoaded", function () {
  let n = 1;
  document.querySelectorAll(".page").forEach(function (p) {
    const pn = p.querySelector(".footer-page .pn");
    if (pn) pn.textContent = n++;
  });
});

/* --------- Éviter la coupure de ligne au PDF --------- */
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("tr").forEach(function (tr) {
    tr.style.pageBreakInside = "avoid";
  });
});

/* ================================================================
   RENDRE TOUT LE CONTENU .page ÉDITABLE
   ----------------------------------------------------------------
   - On pose contenteditable="true" sur chaque .page
   - On exclut : boutons, .btn-action, .row-actions, images
   - Les <input> et <textarea> restent natifs et fonctionnels
   ================================================================ */
function makePageEditable(root) {
  var scope = root || document;

  if (scope.classList && scope.classList.contains("page")) {
    scope.setAttribute("contenteditable", "true");
  }

  scope.querySelectorAll(".btn-action, button, img, .row-actions").forEach(function (el) {
    el.setAttribute("contenteditable", "false");
  });
  scope.querySelectorAll(".toolbar").forEach(function (el) {
    el.setAttribute("contenteditable", "false");
  });
}

document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll(".page").forEach(function (page) {
    page.setAttribute("contenteditable", "true");
  });
  makePageEditable(document);
});