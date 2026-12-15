/* =========================================================
   TABLEAU DE POSE DES BRANCHEMENTS — MARCHÉ L
   Couleur du texte : sauvegarde + restauration de la sélection
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  /* =========================================================
     1. SAUVEGARDE PERMANENTE DE LA SÉLECTION
     La sélection est mémorisée à chaque changement, ce qui
     permet de l'appliquer même après avoir cliqué ailleurs.
     ========================================================= */
  let savedRange = null;

  function saveSelection() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    if (doc.contains(range.commonAncestorContainer)) {
      savedRange = range.cloneRange();
    }
  }

  document.addEventListener('selectionchange', () => {
    saveSelection();

    // Surlignage de la cellule courante
    doc.querySelectorAll('td.cell-selected').forEach(c => c.classList.remove('cell-selected'));
    const cell = getCell();
    if (cell && doc.contains(cell)) cell.classList.add('cell-selected');
  });

  // Sauvegarde aussi à chaque interaction clavier / souris
  ['keyup', 'mouseup', 'input'].forEach(evt => {
    doc.addEventListener(evt, saveSelection);
  });

  function restoreSelection() {
    if (!savedRange) return false;
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(savedRange);
    return true;
  }

  /* =========================================================
     2. HELPERS CELLULE
     ========================================================= */
  function getCell() {
    let node = savedRange ? savedRange.startContainer : null;
    if (!node) {
      const sel = window.getSelection();
      if (!sel || sel.rangeCount === 0) return null;
      node = sel.getRangeAt(0).startContainer;
    }
    if (node.nodeType === Node.TEXT_NODE) node = node.parentNode;
    while (node && node !== doc) {
      if (node.tagName === 'TD' || node.tagName === 'TH') return node;
      node = node.parentNode;
    }
    return null;
  }

  function getRow() {
    const cell = getCell();
    return cell ? cell.parentNode : null;
  }

  function getColIndex(cell) {
    return Array.prototype.indexOf.call(cell.parentNode.children, cell);
  }

  /* =========================================================
     3. GRAS / ITALIQUE / SOULIGNÉ
     ========================================================= */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      restoreSelection();
      document.execCommand(btn.dataset.cmd, false, null);
      saveSelection();
    });
  });

  /* =========================================================
     4. COULEUR DU TEXTE SÉLECTIONNÉ
     — Sauvegarde la sélection AVANT d'ouvrir le sélecteur
     — Restaure-la puis applique la couleur
     ========================================================= */
  const textColorInput = document.getElementById('textColor');

  if (textColorInput) {
    // Empêche la perte de focus lors du clic sur l'input
    textColorInput.addEventListener('mousedown', e => {
      e.stopPropagation();
      saveSelection();     // sauvegarde AVANT le changement de focus
    });

    // À l'ouverture du sélecteur, on mémorise aussi
    textColorInput.addEventListener('click', e => {
      e.stopPropagation();
      saveSelection();
    });

    // Changement de couleur : on restaure puis on applique
    textColorInput.addEventListener('input', e => {
      const color = e.target.value;

      // 1) Restaure la sélection sauvegardée
      const restored = restoreSelection();

      // 2) Vérifie qu'on a bien une sélection non vide
      const sel = window.getSelection();
      if (!restored || !sel || sel.rangeCount === 0) return;

      if (sel.isCollapsed) {
        // Curseur seul : rien à colorer
        return;
      }

      // 3) Applique la couleur au texte sélectionné
      document.execCommand('styleWithCSS', false, true);
      document.execCommand('foreColor', false, color);

      // 4) Met à jour la sauvegarde
      saveSelection();
    });
  }

  /* =========================================================
     5. COULEUR DE FOND : CELLULE / LIGNE
     ========================================================= */
  const cellColorInput = document.getElementById('cellColor');
  const rowColorInput  = document.getElementById('rowColor');

  document.getElementById('btnCellBg')?.addEventListener('click', () => {
    const cell = getCell();
    if (!cell) return alert('Cliquez dans une cellule.');
    cell.style.backgroundColor = cellColorInput.value;
  });

  document.getElementById('btnRowBg')?.addEventListener('click', () => {
    const row = getRow();
    if (!row) return alert('Cliquez dans une cellule.');
    Array.from(row.children).forEach(c => {
      c.style.backgroundColor = rowColorInput.value;
    });
  });

  document.getElementById('btnClearBg')?.addEventListener('click', () => {
    const cell = getCell();
    if (!cell) return alert('Cliquez dans une cellule.');
    cell.style.backgroundColor = '';
  });

  /* =========================================================
     6. AJOUT / SUPPRESSION DE LIGNE
     ========================================================= */
  document.getElementById('btnAddRow')?.addEventListener('click', () => {
    const row = getRow();
    if (!row) return alert('Cliquez dans une cellule.');
    const cols = row.children.length;
    const newRow = document.createElement('tr');
    for (let i = 0; i < cols; i++) {
      const td = document.createElement('td');
      td.innerHTML = '&nbsp;';
      newRow.appendChild(td);
    }
    row.parentNode.insertBefore(newRow, row.nextSibling);
  });

  document.getElementById('btnDelRow')?.addEventListener('click', () => {
    const row = getRow();
    if (!row) return alert('Cliquez dans une cellule.');
    if (row.parentNode.tagName !== 'TBODY') return;
    const rows = row.parentNode.querySelectorAll('tr');
    if (rows.length <= 1) return alert('Impossible de supprimer la dernière ligne.');
    row.remove();
  });

  /* =========================================================
     7. AJOUT / SUPPRESSION DE COLONNE
     ========================================================= */
  document.getElementById('btnAddCol')?.addEventListener('click', () => {
    const cell = getCell();
    const table = cell ? cell.closest('table') : null;
    if (!cell || !table) return alert('Cliquez dans une cellule.');

    const idx = getColIndex(cell);

    table.querySelectorAll('tr').forEach(tr => {
      if (tr.children.length === 1 && tr.children[0].colSpan > 1) return;
      const td = document.createElement('td');
      td.innerHTML = '&nbsp;';
      const ref = tr.children[idx + 1];
      tr.insertBefore(td, ref || null);
    });
  });

  document.getElementById('btnDelCol')?.addEventListener('click', () => {
    const cell = getCell();
    const table = cell ? cell.closest('table') : null;
    if (!cell || !table) return alert('Cliquez dans une cellule.');
    const idx = getColIndex(cell);

    table.querySelectorAll('tr').forEach(tr => {
      if (tr.children.length === 1 && tr.children[0].colSpan > 1) return;
      if (tr.children[idx]) tr.children[idx].remove();
    });
  });

  /* =========================================================
     8. IMPRESSION
     ========================================================= */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      if (btn.dataset.act === 'print') window.print();
    });
  });

  /* =========================================================
     9. RACCOURCIS CLAVIER
     ========================================================= */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
  });

  /* =========================================================
     10. COLLAGE EN TEXTE BRUT
     ========================================================= */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();