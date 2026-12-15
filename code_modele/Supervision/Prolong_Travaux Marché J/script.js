/* =========================================================
   ORDRE DE SERVICE 010 — PROLONGATION DÉLAI
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  function getSelectionNode() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return null;
    let node = sel.getRangeAt(0).startContainer;
    if (node.nodeType === Node.TEXT_NODE) node = node.parentNode;
    return node;
  }

  function getClosestCell() {
    let node = getSelectionNode();
    while (node && node !== doc) {
      if (node.tagName === 'TD' || node.tagName === 'TH') return node;
      node = node.parentNode;
    }
    return null;
  }

  function getClosestTable() {
    let node = getSelectionNode();
    while (node && node !== doc) {
      if (node.tagName === 'TABLE') return node;
      node = node.parentNode;
    }
    return null;
  }

  function getClosestRow() {
    const cell = getClosestCell();
    return cell ? cell.parentNode : null;
  }

  function getCellIndex(cell) {
    return Array.prototype.indexOf.call(cell.parentNode.children, cell);
  }

  /* ---------- Mise en forme ---------- */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      document.execCommand(btn.dataset.cmd, false, null);
      doc.focus();
    });
  });

  /* ---------- Police / Taille ---------- */
  const fontFamilySelect = document.getElementById('fontFamily');
  if (fontFamilySelect) {
    fontFamilySelect.addEventListener('mousedown', e => e.stopPropagation());
    fontFamilySelect.addEventListener('change', () => {
      const family = fontFamilySelect.value;
      if (!family) return;
      document.execCommand('fontName', false, family);
      fontFamilySelect.value = '';
      doc.focus();
    });
  }

  const fontSizeInput = document.getElementById('fontSize');
  if (fontSizeInput) {
    fontSizeInput.addEventListener('mousedown', e => e.stopPropagation());
    fontSizeInput.addEventListener('change', () => {
      const size = parseInt(fontSizeInput.value, 10);
      if (!size) return;
      document.execCommand('fontSize', false, '7');
      doc.querySelectorAll('font[size="7"]').forEach(f => {
        f.removeAttribute('size');
        f.style.fontSize = size + 'pt';
      });
      doc.focus();
    });
  }

  /* ---------- Opérations tableau ---------- */
  function makeCellLike(cell) {
    const tag = cell.tagName === 'TH' ? 'th' : 'td';
    const c = document.createElement(tag);
    c.innerHTML = '&nbsp;';
    return c;
  }

  function makeRowLike(row) {
    const tr = document.createElement('tr');
    for (let i = 0; i < row.children.length; i++) {
      tr.appendChild(makeCellLike(row.children[i]));
    }
    return tr;
  }

  document.getElementById('btnAddRowBelow')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Placez le curseur dans une cellule.');
    row.parentNode.insertBefore(makeRowLike(row), row.nextSibling);
  });

  document.getElementById('btnDelRow')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Placez le curseur dans une cellule.');
    if (row.parentNode.tagName === 'TBODY') {
      const rows = row.parentNode.querySelectorAll('tr');
      if (rows.length <= 1) return alert('Impossible de supprimer la dernière ligne.');
    }
    row.remove();
  });

  document.getElementById('btnAddColRight')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const idx = getCellIndex(cell);
    table.querySelectorAll('tr').forEach(tr => {
      const ref = tr.children[idx];
      if (!ref) return;
      const tag = ref.tagName === 'TH' ? 'th' : 'td';
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      ref.insertAdjacentElement('afterend', newCell);
    });
  });

  document.getElementById('btnDelCol')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const idx = getCellIndex(cell);
    table.querySelectorAll('tr').forEach(tr => {
      if (tr.children[idx]) tr.children[idx].remove();
    });
  });

  document.getElementById('btnDeleteTable')?.addEventListener('click', () => {
    const table = getClosestTable();
    if (!table) return alert('Placez le curseur dans le tableau à supprimer.');
    if (!confirm('Supprimer ce tableau ?')) return;
    table.remove();
  });

  document.getElementById('btnNewTable')?.addEventListener('click', () => {
    const table = document.createElement('table');
    table.className = 'os-tbl';
    const tbody = document.createElement('tbody');
    tbody.innerHTML = `
      <tr class="header-row"><th colspan="2">Titre</th></tr>
      <tr><td class="half">&nbsp;</td><td class="half">&nbsp;</td></tr>
      <tr><td class="half">&nbsp;</td><td class="half">&nbsp;</td></tr>
    `;
    table.appendChild(tbody);

    const tables = doc.querySelectorAll('table');
    if (tables.length) {
      tables[tables.length - 1].insertAdjacentElement('afterend', table);
    } else {
      doc.appendChild(table);
    }
    const p = document.createElement('p');
    p.innerHTML = '<br>';
    table.insertAdjacentElement('afterend', p);
  });

  /* ---------- Fusionner / Fractionner ---------- */
  document.getElementById('btnMergeSelection')?.addEventListener('click', () => {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return alert('Sélectionnez plusieurs cellules.');
    const range = sel.getRangeAt(0);
    const table = getClosestTable();
    if (!table) return alert('La sélection doit être dans un tableau.');

    const cells = Array.from(table.querySelectorAll('td,th')).filter(c =>
      range.intersectsNode(c)
    );
    if (cells.length < 2) return alert('Sélectionnez au moins deux cellules à fusionner.');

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
    if (!master) return;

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
      const base = master.textContent.trim();
      master.innerHTML = (base ? base + ' ' : '') + texts.join(' ');
    }
  });

  document.getElementById('btnSplitCell')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');

    const colspan = cell.colSpan || 1;
    const rowspan = cell.rowSpan || 1;
    if (colspan === 1 && rowspan === 1) return alert("Cette cellule n'est pas fusionnée.");

    const row = cell.parentNode;
    const colIdx = Array.prototype.indexOf.call(row.children, cell);
    const tag = cell.tagName === 'TH' ? 'th' : 'td';
    const content = cell.innerHTML;

    cell.colSpan = 1;
    cell.rowSpan = 1;
    cell.innerHTML = content;

    let ref = cell;
    for (let i = 1; i < colspan; i++) {
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      ref.insertAdjacentElement('afterend', newCell);
      ref = newCell;
    }

    let rowRef = row;
    for (let i = 1; i < rowspan; i++) {
      const newRow = document.createElement('tr');
      for (let j = 0; j < colIdx; j++) {
        const filler = document.createElement(tag);
        filler.innerHTML = '&nbsp;';
        newRow.appendChild(filler);
      }
      for (let j = 0; j < colspan; j++) {
        const nc = document.createElement(tag);
        nc.innerHTML = '&nbsp;';
        newRow.appendChild(nc);
      }
      rowRef.insertAdjacentElement('afterend', newRow);
      rowRef = newRow;
    }
  });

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

  /* ---------- Surlignage cellule courante ---------- */
  document.addEventListener('selectionchange', () => {
    doc.querySelectorAll('td.cell-selected, th.cell-selected').forEach(c =>
      c.classList.remove('cell-selected')
    );
    const cell = getClosestCell();
    if (cell && doc.contains(cell)) cell.classList.add('cell-selected');
  });

  /* ---------- Imprimer / Réinitialiser ---------- */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const act = btn.dataset.act;
      if (act === 'print') window.print();
      if (act === 'reset') {
        if (!confirm('Réinitialiser tout le document ?')) return;
        doc.innerHTML = initialState;
      }
    });
  });

  /* ---------- Raccourcis ---------- */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* ---------- Collage en texte brut ---------- */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();