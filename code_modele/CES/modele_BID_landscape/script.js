/* ================================================================
   script.js — Logique du modèle de rapport BID (Format Landscape)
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

/* --------- Mise à jour des numéros GRM --------- */
function renumberGRM(table) {
  if (table.id === "tbl_grm") {
    table.querySelectorAll("tr.data-row").forEach(function (tr, i) {
      const inp = tr.cells[0] && tr.cells[0].querySelector("input");
      if (inp) inp.value = i + 1;
    });
  }
}

/* --------- Duplication propre d'une ligne --------- */
function createClonedRow(templateRow, isGRM) {
  const clone = templateRow.cloneNode(true);
  clone.querySelectorAll("input, textarea").forEach(function (el) {
    if (el.tagName === "TEXTAREA") {
      el.value = "";
      setTimeout(function () { autoGrow(el); }, 0);
    } else if (!el.classList.contains("keep-opnum")) {
      el.value = "";
    }
  });
  return clone;
}

/* --------- DÉLÉGATION D'ÉVÉNEMENTS CLIC --------- */
document.addEventListener("click", function (e) {

  /* 1. Ajouter une ligne à la fin du tableau */
  const addBtn = e.target.closest("[data-add]");
  if (addBtn) {
    const tid = addBtn.dataset.add;
    const table = document.getElementById(tid);
    if (!table) return;
    const dataRows = table.querySelectorAll("tr.data-row");
    if (!dataRows.length) return;

    const template = dataRows[dataRows.length - 1];
    const clone = createClonedRow(template, tid === "tbl_grm");

    template.parentNode.appendChild(clone);
    renumberGRM(table);
    clone.querySelectorAll("textarea").forEach(autoGrow);
    return;
  }

  /* 2. Insérer une ligne juste après la ligne courante */
  const insertBtn = e.target.closest("[data-insert-after]");
  if (insertBtn) {
    const currentRow = insertBtn.closest("tr.data-row");
    if (!currentRow) return;
    const table = currentRow.closest("table");
    
    const clone = createClonedRow(currentRow, table.id === "tbl_grm");
    currentRow.parentNode.insertBefore(clone, currentRow.nextSibling);
    renumberGRM(table);
    clone.querySelectorAll("textarea").forEach(autoGrow);
    return;
  }

  /* 3. Supprimer une ligne spécifique avec garantie d'en conserver au moins une */
  const delRowBtn = e.target.closest("[data-del-row]");
  if (delRowBtn) {
    const row = delRowBtn.closest("tr.data-row");
    if (!row) return;
    const table = row.closest("table");
    const dataRows = table.querySelectorAll("tr.data-row");

    if (dataRows.length <= 1) {
      alert("Impossible de supprimer : il doit rester au moins une ligne éditable dans ce tableau.");
      return;
    }

    row.remove();
    renumberGRM(table);
    return;
  }
});

/* --------- Reset global --------- */
function resetAll() {
  if (!confirm("Réinitialiser tous les champs éditables ?")) return;
  document.querySelectorAll('input[type="text"]').forEach(function (i) {
    if (!i.classList.contains("keep-opnum")) i.value = "";
  });
  document.querySelectorAll("textarea").forEach(function (t) {
    t.value = "";
    autoGrow(t);
  });
}

/* --------- Sub-région : éviter la coupure au PDF --------- */
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("tr").forEach(function (tr) {
    tr.style.pageBreakInside = "avoid";
  });
});