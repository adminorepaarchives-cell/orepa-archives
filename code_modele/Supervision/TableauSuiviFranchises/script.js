/* =========================================================
   TABLEAU DE SUIVI DES FRANCHISES — H2O-B
   Édition : mise en forme, couleurs ciblées, tableaux
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* ---------------------------------------------------------
     HELPERS TABLEAU / SÉLECTION
     --------------------------------------------------------- */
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

  /* ---------------------------------------------------------
     1. MISE EN FORME (gras, italique, souligné, alignement)
     --------------------------------------------------------- */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      document.execCommand(btn.dataset.cmd, false, null);
      doc.focus();
    });
  });

  /* ---------------------------------------------------------
     2. POLICE / TAILLE / COULEUR D'ÉCRITURE
     --------------------------------------------------------- */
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
      applyFontSize(size);
      doc.focus();
    });
  }

  /** Applique une taille de police à la sélection via <span style="font-size">.
      Fallback universel qui marche même si execCommand fontSize est capricieux. */
  function applyFontSize(px) {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;

    // Cas 1 : sélection non vide → on enveloppe
    if (!sel.isCollapsed) {
      const range = sel.getRangeAt(0);
      const span = document.createElement('span');
      span.style.fontSize = px + 'pt';
      try {
        range.surroundContents(span);
      } catch (e) {
        // Si surroundContents échoue (sélection multi-noeuds), on utilise execCommand
        document.execCommand('fontSize', false, '7');
        doc.querySelectorAll('font[size="7"]').forEach(f => {
          f.removeAttribute('size');
          f.style.fontSize = px + 'pt';
        });
      }
      return;
    }

    // Cas 2 : curseur seul → on mémorise la taille pour la prochaine saisie
    // (via execCommand fontSize=7 puis on convertit)
    document.execCommand('fontSize', false, '7');
    const fonts = doc.querySelectorAll('font[size="7"]');
    fonts.forEach(f => {
      f.removeAttribute('size');
      f.style.fontSize = px + 'pt';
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

  /* ---------------------------------------------------------
     3. COULEUR DE FOND : CELLULE / LIGNE / COLONNE
     --------------------------------------------------------- */
  const fillColorInput = document.getElementById('fillColor');

  function applyFill(targets) {
    const color = fillColorInput.value;
    targets.forEach(el => {
      // Si on efface : on retire le style
      if (color.toLowerCase() === '#ffffff') {
        el.style.backgroundColor = '';
      } else {
        el.style.backgroundColor = color;
      }
    });
  }

  document.getElementById('btnColorCell')?.addEventListener('click', () => {
    const cell = getClosestCell();
    if (!cell) return alert('Placez le curseur dans une cellule.');
    applyFill([cell]);
  });

  document.getElementById('btnColorRow')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Placez le curseur dans une cellule.');
    applyFill(Array.from(row.children));
  });

  document.getElementById('btnColorCol')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const idx = getCellIndex(cell);
    const cells = [];
    table.querySelectorAll('tr').forEach(tr => {
      const c = tr.children[idx];
      if (c) cells.push(c);
    });
    applyFill(cells);
  });

  document.getElementById('btnColorClear')?.addEventListener('click', () => {
    const cell = getClosestCell();
    if (!cell) return alert('Placez le curseur dans une cellule.');
    cell.style.backgroundColor = '';
  });

  /* ---------------------------------------------------------
     4. OPÉRATIONS SUR LE TABLEAU
     --------------------------------------------------------- */
  // Crée une cellule vide du bon type (th ou td)
  function makeCellLike(cell) {
    const tag = cell.tagName === 'TH' ? 'th' : 'td';
    const c = document.createElement(tag);
    c.innerHTML = '&nbsp;';
    return c;
  }

  // Crée une ligne vide avec le nombre de colonnes de la ligne de référence
  function makeRowLike(row) {
    const tr = document.createElement('tr');
    for (let i = 0; i < row.children.length; i++) {
      tr.appendChild(makeCellLike(row.children[i]));
    }
    return tr;
  }

  document.getElementById('btnAddRowAbove')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Placez le curseur dans une cellule.');
    row.parentNode.insertBefore(makeRowLike(row), row);
  });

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

  document.getElementById('btnAddColLeft')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Placez le curseur dans une cellule.');
    const idx = getCellIndex(cell);

    table.querySelectorAll('tr').forEach(tr => {
      // Ignore les lignes de section (cellules avec colspan)
      const ref = tr.children[idx];
      if (!ref) return;
      const tag = ref.tagName === 'TH' ? 'th' : 'td';
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      ref.insertAdjacentElement('beforebegin', newCell);
    });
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
    const rows = 3, cols = 4;
    const table = document.createElement('table');
    table.className = 'suivi tbl-editable';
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
    for (let r = 0; r < rows - 1; r++) {
      const tr = document.createElement('tr');
      for (let c = 0; c < cols; c++) {
        const td = document.createElement('td');
        td.innerHTML = '&nbsp;';
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);

    // Insère après le dernier tableau, ou à la fin du document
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

  /* ---------------------------------------------------------
     5. FUSIONNER / FRACTIONNER
     --------------------------------------------------------- */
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

    // Grille logique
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
    const rowIdx = Array.prototype.indexOf.call(table.rows, row);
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
        const filler = document.createElement('td');
        filler.innerHTML = '&nbsp;';
        newRow.appendChild(filler);
      }
      for (let j = 0; j < colspan; j++) {
        const nc = document.createElement('td');
        nc.innerHTML = '&nbsp;';
        newRow.appendChild(nc);
      }
      rowRef.insertAdjacentElement('afterend', newRow);
      rowRef = newRow;
    }
  });

  /** Construit une grille logique prenant en compte rowspan/colspan. */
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

  /* ---------------------------------------------------------
     6. SURBRILLANCE DE LA CELLULE COURANTE
     --------------------------------------------------------- */
  document.addEventListener('selectionchange', () => {
    doc.querySelectorAll('td.cell-selected, th.cell-selected').forEach(c =>
      c.classList.remove('cell-selected')
    );
    const cell = getClosestCell();
    if (cell && doc.contains(cell)) cell.classList.add('cell-selected');
  });

  /* ---------------------------------------------------------
     7. IMPRIMER / RÉINITIALISER
     --------------------------------------------------------- */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const act = btn.dataset.act;
      if (act === 'print') window.print();
      if (act === 'reset') {
        if (!confirm('Réinitialiser tout le document ? Les modifications non enregistrées seront perdues.')) return;
        doc.innerHTML = initialState;
      }
    });
  });

  /* ---------------------------------------------------------
     8. RACCOURCIS CLAVIER
     --------------------------------------------------------- */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* ---------------------------------------------------------
     9. COLLAGE EN TEXTE BRUT UNIQUEMENT
     --------------------------------------------------------- */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();