/* =========================================================
   RAPPORT DE CHANTIER — MARCHÉ J — OREPA OUEST
   Script : édition, tableaux, blocs image + légende
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* =========================================================
     1. GESTION DU CURSEUR
     ========================================================= */
  let savedRange = null;

  function saveRange() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    if (doc.contains(range.commonAncestorContainer)) {
      savedRange = range.cloneRange();
    }
  }

  ['keyup', 'mouseup', 'input', 'focus'].forEach(evt =>
    doc.addEventListener(evt, saveRange)
  );

  document.querySelectorAll(
    '.toolbar button, .toolbar .btn-file, .toolbar .tb-color, .toolbar .tb-inline'
  ).forEach(el => {
    el.addEventListener('mousedown', () => saveRange());
  });

  function restoreRange() {
    doc.focus();
    if (!savedRange) {
      const range = document.createRange();
      range.selectNodeContents(doc);
      range.collapse(false);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      savedRange = range.cloneRange();
      return;
    }
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(savedRange);
  }

  function insertNodeAtCursor(node) {
    restoreRange();
    if (savedRange) {
      savedRange.deleteContents();
      savedRange.insertNode(node);
      const newRange = document.createRange();
      newRange.setStartAfter(node);
      newRange.collapse(true);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(newRange);
      savedRange = newRange.cloneRange();
    } else {
      doc.appendChild(node);
    }
  }

  /* =========================================================
     2. HELPERS TABLEAU
     ========================================================= */
  function getClosestTable() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return null;
    let node = sel.getRangeAt(0).startContainer;
    if (node.nodeType === Node.TEXT_NODE) node = node.parentNode;
    while (node && node !== doc) {
      if (node.tagName === 'TABLE') return node;
      node = node.parentNode;
    }
    return null;
  }

  function getClosestCell() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return null;
    let node = sel.getRangeAt(0).startContainer;
    if (node.nodeType === Node.TEXT_NODE) node = node.parentNode;
    while (node && node !== doc) {
      if (node.tagName === 'TD' || node.tagName === 'TH') return node;
      node = node.parentNode;
    }
    return null;
  }

  function buildGrid(table) {
    const grid = [];
    const rows = Array.from(table.rows);
    for (let r = 0; r < rows.length; r++) {
      if (!grid[r]) grid[r] = [];
      let c = 0;
      for (const cell of rows[r].cells) {
        while (grid[r][c] !== undefined) c++;
        const colspan = cell.colSpan || 1;
        const rowspan = cell.rowSpan || 1;
        for (let i = 0; i < rowspan; i++) {
          if (!grid[r + i]) grid[r + i] = [];
          for (let j = 0; j < colspan; j++) {
            grid[r + i][c + j] = cell;
          }
        }
        c += colspan;
      }
    }
    return grid;
  }

  function findCellCoords(grid, target) {
    for (let r = 0; r < grid.length; r++) {
      for (let c = 0; c < grid[r].length; c++) {
        if (grid[r][c] === target) return { r, c };
      }
    }
    return null;
  }

  function mergeContent(target, source) {
    const t = target.textContent.trim();
    const s = source.textContent.trim();
    if (!s) return;
    if (t) target.innerHTML = target.innerHTML + ' ' + source.innerHTML;
    else target.innerHTML = source.innerHTML;
  }

  /* =========================================================
     3. COMMANDES DE MISE EN FORME
     ========================================================= */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      document.execCommand(btn.dataset.cmd, false, null);
      doc.focus();
    });
  });

  /* =========================================================
     4. COULEURS
     ========================================================= */
  const titleColorInput = document.getElementById('titleColor');
  if (titleColorInput) {
    titleColorInput.addEventListener('input', e => {
      doc.style.setProperty('--title-color', e.target.value);
    });
  }

  const textColorInput = document.getElementById('textColor');
  if (textColorInput) {
    textColorInput.addEventListener('mousedown', e => e.stopPropagation());
    textColorInput.addEventListener('input', e => {
      const sel = window.getSelection();
      if (sel && sel.rangeCount && !sel.isCollapsed) {
        document.execCommand('foreColor', false, e.target.value);
      }
    });
  }

  /* =========================================================
     5. IMAGE SIMPLE (sans légende)
     ========================================================= */
  const inlineImgInput = document.getElementById('inlineImgInput');
  if (inlineImgInput) {
    inlineImgInput.addEventListener('mousedown', e => e.stopPropagation());
    inlineImgInput.addEventListener('click', () => saveRange());
    inlineImgInput.addEventListener('change', e => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = ev => {
        const img = document.createElement('img');
        img.src = ev.target.result;
        img.className = 'inline-img';
        img.alt = '';
        insertNodeAtCursor(img);
        inlineImgInput.value = '';
      };
      reader.readAsDataURL(file);
    });
  }

  /* =========================================================
     6. CRÉATION D'UN BLOC IMAGE + LÉGENDE AU CURSEUR
     ========================================================= */
  function createFigBlock() {
    const block = document.createElement('div');
    block.className = 'fig-block';
    block.setAttribute('contenteditable', 'false');
    block.innerHTML = `
      <div class="fig-box">
        <label class="fig-pick no-print">
          Choisir une photo
          <input type="file" accept="image/*" data-fig-input>
        </label>
        <img alt="" hidden>
        <button type="button" class="fig-delete no-print" title="Supprimer ce bloc image" aria-label="Supprimer le bloc image">×</button>
      </div>
      <p class="fig-caption" contenteditable="true">Légende de la photo</p>
    `;
    return block;
  }

  const btnInsertFigBlock = document.getElementById('btnInsertFigBlock');
  if (btnInsertFigBlock) {
    btnInsertFigBlock.addEventListener('click', () => {
      const block = createFigBlock();
      insertNodeAtCursor(block);
      // Saut de ligne après pour continuer à écrire
      const p = document.createElement('p');
      p.innerHTML = '<br>';
      block.parentNode.insertBefore(p, block.nextSibling);
    });
  }

  /* =========================================================
     7. CRÉATION DE TABLEAU
     ========================================================= */
  const tblRowsInput = document.getElementById('tblRows');
  const tblColsInput = document.getElementById('tblCols');
  const btnCreateTable = document.getElementById('btnCreateTable');

  function buildTable(rows, cols) {
    const table = document.createElement('table');
    table.className = 'tbl';
    const thead = document.createElement('thead');
    const headRow = document.createElement('tr');
    for (let c = 0; c < cols; c++) {
      const th = document.createElement('th');
      th.textContent = 'Colonne ' + (c + 1);
      headRow.appendChild(th);
    }
    thead.appendChild(headRow);
    table.appendChild(thead);
    const tbody = document.createElement('tbody');
    const bodyRows = Math.max(1, rows - 1);
    for (let r = 0; r < bodyRows; r++) {
      const tr = document.createElement('tr');
      for (let c = 0; c < cols; c++) {
        const td = document.createElement('td');
        td.innerHTML = '&nbsp;';
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    return table;
  }

  if (btnCreateTable) {
    btnCreateTable.addEventListener('click', () => {
      const rows = Math.max(1, Math.min(40, parseInt(tblRowsInput.value, 10) || 1));
      const cols = Math.max(1, Math.min(15, parseInt(tblColsInput.value, 10) || 1));
      const table = buildTable(rows, cols);

      const parentTable = getClosestTable();
      if (parentTable) {
        parentTable.parentNode.insertBefore(table, parentTable.nextSibling);
      } else {
        insertNodeAtCursor(table);
      }
      const p = document.createElement('p');
      p.innerHTML = '<br>';
      table.parentNode.insertBefore(p, table.nextSibling);
    });
  }

  /* =========================================================
     8. SUPPRIMER TABLEAU
     ========================================================= */
  document.getElementById('btnDeleteTable')?.addEventListener('click', () => {
    const table = getClosestTable();
    if (!table) return alert("Placez d'abord le curseur à l'intérieur du tableau à supprimer.");
    if (!confirm('Supprimer ce tableau ?')) return;
    table.remove();
  });

  /* =========================================================
     9. AJOUTER LIGNE / COLONNE
     ========================================================= */
  document.getElementById('btnAddRowBelow')?.addEventListener('click', () => {
    const cell = getClosestCell();
    if (!cell) return alert('Placez le curseur dans une cellule.');
    const row = cell.parentNode;
    const cols = row.children.length;
    const newRow = document.createElement('tr');
    for (let c = 0; c < cols; c++) {
      const td = document.createElement('td');
      td.innerHTML = '&nbsp;';
      newRow.appendChild(td);
    }
    row.parentNode.insertBefore(newRow, row.nextSibling);
  });

  document.getElementById('btnAddColRight')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const colIndex = Array.prototype.indexOf.call(cell.parentNode.children, cell);

    const theadRow = table.querySelector('thead tr');
    if (theadRow) {
      const th = document.createElement('th');
      th.textContent = 'Colonne ' + (theadRow.children.length + 1);
      theadRow.insertBefore(th, theadRow.children[colIndex + 1] || null);
    }
    table.querySelectorAll('tbody tr').forEach(tr => {
      const td = document.createElement('td');
      td.innerHTML = '&nbsp;';
      tr.insertBefore(td, tr.children[colIndex + 1] || null);
    });
  });

  /* =========================================================
     10. SUPPRIMER LIGNE / COLONNE
     ========================================================= */
  document.getElementById('btnDelRow')?.addEventListener('click', () => {
    const cell = getClosestCell();
    if (!cell) return alert('Placez le curseur dans une cellule.');
    const row = cell.parentNode;
    const table = getClosestTable();
    if (table && row.parentNode.tagName === 'TBODY') {
      const bodyRows = row.parentNode.querySelectorAll('tr');
      if (bodyRows.length <= 1) return alert('Impossible de supprimer la dernière ligne du tableau.');
    }
    row.remove();
  });

  document.getElementById('btnDelCol')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const colIndex = Array.prototype.indexOf.call(cell.parentNode.children, cell);
    table.querySelectorAll('thead tr').forEach(tr => {
      if (tr.children[colIndex]) tr.children[colIndex].remove();
    });
    table.querySelectorAll('tbody tr').forEach(tr => {
      if (tr.children[colIndex]) tr.children[colIndex].remove();
    });
  });

  /* =========================================================
     11. FUSIONNER À DROITE
     ========================================================= */
  document.getElementById('btnMergeRight')?.addEventListener('click', () => {
    const cell = getClosestCell();
    if (!cell) return alert('Placez le curseur dans une cellule.');
    const row = cell.parentNode;
    const idx = Array.prototype.indexOf.call(row.children, cell);
    const next = row.children[idx + 1];
    if (!next) return alert("Aucune cellule à droite.");
    cell.colSpan = (cell.colSpan || 1) + (next.colSpan || 1);
    mergeContent(cell, next);
    next.remove();
  });

  /* =========================================================
     12. FUSIONNER EN BAS
     ========================================================= */
  document.getElementById('btnMergeDown')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const row = cell.parentNode;
    const rowIdx = Array.prototype.indexOf.call(table.rows, row);
    const nextRow = table.rows[rowIdx + 1];
    if (!nextRow) return alert("Aucune ligne en dessous.");
    const grid = buildGrid(table);
    const coords = findCellCoords(grid, cell);
    if (!coords) return;
    const below = grid[coords.r + 1] && grid[coords.r + 1][coords.c];
    if (!below || below === cell) return alert("Aucune cellule à fusionner en dessous.");
    if (below.parentNode !== nextRow) return alert("Structure trop complexe pour une fusion automatique.");
    cell.rowSpan = (cell.rowSpan || 1) + (below.rowSpan || 1);
    mergeContent(cell, below);
    below.remove();
  });

  /* =========================================================
     13. FUSIONNER LA SÉLECTION
     ========================================================= */
  document.getElementById('btnMergeSelection')?.addEventListener('click', () => {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return alert('Sélectionnez plusieurs cellules.');
    const range = sel.getRangeAt(0);
    const table = getClosestTable();
    if (!table) return alert('La sélection doit être dans un tableau.');
    const cells = Array.from(table.querySelectorAll('td,th')).filter(c => range.intersectsNode(c));
    if (cells.length < 2) return alert('Sélectionnez au moins deux cellules.');
    const grid = buildGrid(table);

    let minR = Infinity, minC = Infinity, maxR = -1, maxC = -1;
    for (let r = 0; r < grid.length; r++) {
      for (let c = 0; c < (grid[r] || []).length; c++) {
        if (cells.includes(grid[r][c])) {
          if (r < minR) minR = r;
          if (c < minC) minC = c;
          if (r > maxR) maxR = r;
          if (c > maxC) maxC = c;
        }
      }
    }
    if (minR === Infinity) return;

    const master = grid[minR][minC];
    if (!master) return alert("Impossible d'identifier la cellule maître.");

    const colspan = maxC - minC + 1;
    const rowspan = maxR - minR + 1;

    const toRemove = new Set();
    const texts = [];
    for (let r = minR; r <= maxR; r++) {
      for (let c = minC; c <= maxC; c++) {
        const cell = grid[r] && grid[r][c];
        if (cell && cell !== master && !toRemove.has(cell)) {
          toRemove.add(cell);
          const t = cell.textContent.trim();
          if (t) texts.push(t);
        }
      }
    }
    toRemove.forEach(c => c.remove());
    master.colSpan = colspan;
    master.rowSpan = rowspan;
    if (texts.length) {
      const baseText = master.textContent.trim();
      master.innerHTML = (baseText ? baseText + ' ' : '') + texts.join(' ');
    }
  });

  /* =========================================================
     14. FRACTIONNER UNE CELLULE
     ========================================================= */
  document.getElementById('btnSplitCell')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const colspan = cell.colSpan || 1;
    const rowspan = cell.rowSpan || 1;
    if (colspan === 1 && rowspan === 1) {
      return alert("Cette cellule n'est pas fusionnée.");
    }
    const row = cell.parentNode;
    const rowIdx = Array.prototype.indexOf.call(table.rows, row);
    const colIdx = Array.prototype.indexOf.call(row.children, cell);
    const tag = cell.tagName === 'TH' ? 'th' : 'td';
    const content = cell.innerHTML;

    cell.colSpan = 1;
    cell.rowSpan = 1;
    cell.innerHTML = content;

    let insertRef = cell;
    for (let i = 1; i < colspan; i++) {
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      insertRef.insertAdjacentElement('afterend', newCell);
      insertRef = newCell;
    }

    let insertRowRef = row;
    for (let i = 1; i < rowspan; i++) {
      const newRow = document.createElement('tr');
      for (let j = 0; j < colIdx; j++) {
        const filler = document.createElement('td');
        filler.innerHTML = '&nbsp;';
        newRow.appendChild(filler);
      }
      for (let j = 0; j < colspan; j++) {
        const newCell = document.createElement('td');
        newCell.innerHTML = '&nbsp;';
        newRow.appendChild(newCell);
      }
      insertRowRef.insertAdjacentElement('afterend', newRow);
      insertRowRef = newRow;
    }
  });

  /* =========================================================
     15. SUPPRESSION D'UN BLOC IMAGE (croix rouge)
     Utilise la phase de CAPTURE pour être sûr d'être exécuté
     avant tout autre gestionnaire de clic dans le doc.
     ========================================================= */
  function handleFigDelete(btn) {
    const block = btn.closest('.fig-block');
    if (!block) return;
    if (!confirm('Supprimer ce bloc image ?')) return;
    block.remove();
  }

  // Empêche tout effet secondaire lors de l'appui sur la croix
  doc.addEventListener('mousedown', e => {
    if (e.target.classList && e.target.classList.contains('fig-delete')) {
      e.preventDefault();
      e.stopPropagation();
    }
  }, true);

  // Détection du clic sur la croix rouge — phase de capture
  doc.addEventListener('click', e => {
    const target = e.target;
    if (target && target.classList && target.classList.contains('fig-delete')) {
      e.preventDefault();
      e.stopPropagation();
      handleFigDelete(target);
    }
  }, true);

  /* =========================================================
     16. SÉLECTION ET SUPPRESSION D'IMAGE SIMPLE
     ========================================================= */
  let lastClickedImg = null;

  doc.addEventListener('click', e => {
    if (e.target.tagName === 'IMG' && !e.target.classList.contains('logo')) {
      // Ignore les images dans un .fig-box (gérées par le bloc)
      if (e.target.closest('.fig-box')) return;
      e.preventDefault();
      e.stopPropagation();
      doc.querySelectorAll('img.img-selected').forEach(i => i.classList.remove('img-selected'));
      e.target.classList.add('img-selected');
      lastClickedImg = e.target;
    }
  }, true);

  document.getElementById('btnDeleteImg')?.addEventListener('click', () => {
    if (!lastClickedImg || !doc.contains(lastClickedImg)) {
      return alert("Cliquez d'abord sur une image pour la sélectionner, puis cliquez sur Supprimer.");
    }
    if (!confirm("Supprimer cette image ?")) return;
    lastClickedImg.remove();
    lastClickedImg = null;
  });

  /* =========================================================
     17. CHARGEMENT DES PHOTOS DANS LES BLOCS
     ========================================================= */
  doc.addEventListener('change', e => {
    if (e.target.matches('[data-fig-input]')) {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = ev => {
        const box = e.target.closest('.fig-box');
        const img = box.querySelector('img');
        img.src = ev.target.result;
        img.hidden = false;
        const label = box.querySelector('.fig-pick');
        if (label) label.style.display = 'none';
      };
      reader.readAsDataURL(file);
    }
  });

  /* =========================================================
     18. IMPRIMER / RÉINITIALISER
     ========================================================= */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const act = btn.dataset.act;
      if (act === 'print') window.print();
      if (act === 'reset') {
        if (!confirm('Réinitialiser tout le document ? Les modifications non enregistrées seront perdues.')) return;
        doc.innerHTML = initialState;
        doc.style.removeProperty('--title-color');
        if (titleColorInput) titleColorInput.value = '#1a3a6e';
        if (textColorInput)  textColorInput.value  = '#000000';
        savedRange = null;
        lastClickedImg = null;
      }
    });
  });

  /* =========================================================
     19. RACCOURCIS CLAVIER
     ========================================================= */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* =========================================================
     20. COLLAGE EN TEXTE BRUT UNIQUEMENT
     ========================================================= */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();