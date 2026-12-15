/* =========================================================
   TABLEAU DE SUIVI DES BRANCHMENTS — PAP3
   Édition : mise en forme, police, tableau, impression
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* ---------- Sauvegarde de la sélection ---------- */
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
    doc.querySelectorAll('td.cell-selected').forEach(c => c.classList.remove('cell-selected'));
    const cell = getCell();
    if (cell && doc.contains(cell)) cell.classList.add('cell-selected');
  });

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

  /* ---------- Récupération cellule / ligne ---------- */
  function getCell() {
    let node = null;
    if (savedRange) node = savedRange.startContainer;
    if (!node) {
      const sel = window.getSelection();
      if (sel && sel.rangeCount) node = sel.getRangeAt(0).startContainer;
    }
    if (!node) return null;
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

  /* ---------- 1. Mise en forme ---------- */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      restoreSelection();
      document.execCommand(btn.dataset.cmd, false, null);
      saveSelection();
    });
  });

  /* ---------- 2. Police ---------- */
  const fontFamilySelect = document.getElementById('fontFamily');
  if (fontFamilySelect) {
    fontFamilySelect.addEventListener('mousedown', e => e.stopPropagation());
    fontFamilySelect.addEventListener('change', () => {
      const family = fontFamilySelect.value;
      if (!family) return;
      restoreSelection();
      document.execCommand('fontName', false, family);
      fontFamilySelect.value = '';
      doc.focus();
    });
  }

  /* ---------- 3. Taille ---------- */
  const fontSizeInput = document.getElementById('fontSize');
  if (fontSizeInput) {
    fontSizeInput.addEventListener('mousedown', e => e.stopPropagation());
    fontSizeInput.addEventListener('change', () => {
      const size = parseInt(fontSizeInput.value, 10);
      if (!size) return;
      restoreSelection();
      document.execCommand('fontSize', false, '7');
      doc.querySelectorAll('font[size="7"]').forEach(f => {
        f.removeAttribute('size');
        f.style.fontSize = size + 'pt';
      });
      doc.focus();
    });
  }

  /* ---------- 4. Ajouter / supprimer ligne ---------- */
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

  /* ---------- 5. Ajouter / supprimer colonne ---------- */
  document.getElementById('btnAddCol')?.addEventListener('click', () => {
    const cell = getCell();
    const table = cell ? cell.closest('table') : null;
    if (!cell || !table) return alert('Cliquez dans une cellule.');
    const idx = getColIndex(cell);

    const theadRow = table.querySelector('thead tr');
    if (theadRow) {
      const th = document.createElement('th');
      th.innerHTML = 'Nouvelle';
      const ref = theadRow.children[idx + 1];
      theadRow.insertBefore(th, ref || null);
    }
    table.querySelectorAll('tbody tr').forEach(tr => {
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

    const theadRow = table.querySelector('thead tr');
    if (theadRow && theadRow.children[idx]) theadRow.children[idx].remove();

    table.querySelectorAll('tbody tr').forEach(tr => {
      if (tr.children[idx]) tr.children[idx].remove();
    });
  });

  /* ---------- 6. Impression / Réinitialisation ---------- */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const act = btn.dataset.act;
      if (act === 'print') window.print();
      if (act === 'reset') {
        if (!confirm('Réinitialiser tout le document ? Les modifications seront perdues.')) return;
        doc.innerHTML = initialState;
        savedRange = null;
      }
    });
  });

  /* ---------- 7. Raccourcis clavier ---------- */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* ---------- 8. Collage en texte brut ---------- */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();