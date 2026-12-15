/* =========================================================
   CERTIFICAT DE RÉCEPTION DÉFINITIVE DES BIENS
   Édition + tableau éditable + signature + impression
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* ---------------------------------------------------------
     Sélection / restauration
     --------------------------------------------------------- */
  let savedRange = null;

  function saveSelection() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    if (doc.contains(range.commonAncestorContainer)) {
      savedRange = range.cloneRange();
    }
  }

  ['keyup', 'mouseup', 'input', 'focus'].forEach(evt => {
    doc.addEventListener(evt, saveSelection);
  });

  function restoreSelection() {
    if (!savedRange) return false;
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(savedRange);
    return true;
  }

  /* ---------------------------------------------------------
     Helpers tableau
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

  function getColIndex(cell) {
    return Array.prototype.indexOf.call(cell.parentNode.children, cell);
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
          for (let j = 0; j < colspan; j++) grid[r + i][c + j] = cell;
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
     ALIGNEMENT ROBUSTE
     ========================================================= */
  const BLOCK_TAGS = ['P', 'DIV', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6',
                      'LI', 'BLOCKQUOTE', 'TD', 'TH'];

  function getClosestBlock(node) {
    while (node && node !== doc) {
      if (BLOCK_TAGS.includes(node.tagName)) return node;
      node = node.parentNode;
    }
    return null;
  }

  function applyAlign(align) {
    restoreSelection();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;

    const range = sel.getRangeAt(0);
    let startNode = range.startContainer;
    let endNode   = range.endContainer;
    if (startNode.nodeType === Node.TEXT_NODE) startNode = startNode.parentNode;
    if (endNode.nodeType   === Node.TEXT_NODE) endNode   = endNode.parentNode;

    const startBlock = getClosestBlock(startNode);
    const endBlock   = getClosestBlock(endNode);
    if (!startBlock) return;

    if (!endBlock || startBlock === endBlock) {
      startBlock.style.textAlign = align;
    } else {
      let common = range.commonAncestorContainer;
      if (common.nodeType === Node.TEXT_NODE) common = common.parentNode;
      const candidates = common.querySelectorAll
        ? common.querySelectorAll(BLOCK_TAGS.join(',')) : [];
      candidates.forEach(b => {
        try { if (range.intersectsNode(b)) b.style.textAlign = align; } catch (_) {}
      });
      startBlock.style.textAlign = align;
      endBlock.style.textAlign   = align;
    }
    sel.removeAllRanges();
    sel.addRange(range);
    saveSelection();
  }

  /* ---------------------------------------------------------
     Boutons de mise en forme
     --------------------------------------------------------- */
  const alignMap = {
    justifyLeft:   'left',
    justifyCenter: 'center',
    justifyRight:  'right',
    justifyFull:   'justify'
  };

  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const cmd = btn.dataset.cmd;
      if (alignMap[cmd]) { applyAlign(alignMap[cmd]); return; }
      restoreSelection();
      document.execCommand(cmd, false, null);
      saveSelection();
      doc.focus();
    });
  });

  /* ---------------------------------------------------------
     Police
     --------------------------------------------------------- */
  const fontFamilySelect = document.getElementById('fontFamily');
  if (fontFamilySelect) {
    fontFamilySelect.addEventListener('mousedown', e => {
      e.stopPropagation(); saveSelection();
    });
    fontFamilySelect.addEventListener('change', () => {
      const family = fontFamilySelect.value;
      if (!family) return;
      restoreSelection();
      document.execCommand('fontName', false, family);
      saveSelection();
      fontFamilySelect.value = '';
      doc.focus();
    });
  }

  /* ---------------------------------------------------------
     Taille
     --------------------------------------------------------- */
  const fontSizeInput = document.getElementById('fontSize');
  if (fontSizeInput) {
    fontSizeInput.addEventListener('mousedown', e => {
      e.stopPropagation(); saveSelection();
    });
    fontSizeInput.addEventListener('change', () => {
      const size = parseInt(fontSizeInput.value, 10);
      if (!size) return;
      restoreSelection();
      document.execCommand('fontSize', false, '7');
      doc.querySelectorAll('font[size="7"]').forEach(f => {
        f.removeAttribute('size');
        f.style.fontSize = size + 'pt';
      });
      saveSelection();
      doc.focus();
    });
  }

  /* =========================================================
     OPÉRATIONS SUR LE TABLEAU
     ========================================================= */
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

  // + Ligne au-dessus
  document.getElementById('btnAddRowAbove')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Cliquez dans une cellule du tableau.');
    row.parentNode.insertBefore(makeRowLike(row), row);
  });

  // + Ligne en dessous
  document.getElementById('btnAddRowBelow')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Cliquez dans une cellule du tableau.');
    row.parentNode.insertBefore(makeRowLike(row), row.nextSibling);
  });

  // − Ligne
  document.getElementById('btnDelRow')?.addEventListener('click', () => {
    const row = getClosestRow();
    if (!row) return alert('Cliquez dans une cellule du tableau.');
    if (row.parentNode.tagName === 'TBODY') {
      const rows = row.parentNode.querySelectorAll('tr');
      if (rows.length <= 1) return alert('Impossible de supprimer la dernière ligne.');
    }
    row.remove();
  });

  // + Colonne à gauche
  document.getElementById('btnAddColLeft')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Cliquez dans une cellule du tableau.');
    const idx = getColIndex(cell);
    table.querySelectorAll('tr').forEach(tr => {
      const ref = tr.children[idx];
      if (!ref) return;
      const tag = ref.tagName === 'TH' ? 'th' : 'td';
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      ref.insertAdjacentElement('beforebegin', newCell);
    });
  });

  // + Colonne à droite
  document.getElementById('btnAddColRight')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Cliquez dans une cellule du tableau.');
    const idx = getColIndex(cell);
    table.querySelectorAll('tr').forEach(tr => {
      const ref = tr.children[idx];
      if (!ref) return;
      const tag = ref.tagName === 'TH' ? 'th' : 'td';
      const newCell = document.createElement(tag);
      newCell.innerHTML = '&nbsp;';
      ref.insertAdjacentElement('afterend', newCell);
    });
  });

  // − Colonne
  document.getElementById('btnDelCol')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Cliquez dans une cellule du tableau.');
    const idx = getColIndex(cell);
    table.querySelectorAll('tr').forEach(tr => {
      if (tr.children[idx]) tr.children[idx].remove();
    });
  });

  // − Supprimer le tableau
  document.getElementById('btnDeleteTable')?.addEventListener('click', () => {
    const table = getClosestTable();
    if (!table) return alert('Cliquez dans le tableau à supprimer.');
    if (!confirm('Supprimer ce tableau ?')) return;
    table.remove();
  });

  // ▣ Fusionner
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

  // ▢ Fractionner
  document.getElementById('btnSplitCell')?.addEventListener('click', () => {
    const cell = getClosestCell();
    const table = getClosestTable();
    if (!cell || !table) return alert('Cliquez dans une cellule.');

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

  /* =========================================================
     Surlignage cellule courante
     ========================================================= */
  document.addEventListener('selectionchange', () => {
    doc.querySelectorAll('td.cell-selected, th.cell-selected')
       .forEach(c => c.classList.remove('cell-selected'));
    const cell = getClosestCell();
    if (cell && doc.contains(cell)) cell.classList.add('cell-selected');
  });

  /* =========================================================
     SIGNATURE — image / souris
     ========================================================= */
  const signZone    = document.getElementById('signZone');
  const signCanvas  = signZone ? signZone.querySelector('.sign-canvas') : null;
  const signImg     = signZone ? signZone.querySelector('.sign-img')    : null;
  const signInput   = document.getElementById('signInput');
  const btnSignPad  = document.getElementById('btnSignPad');
  const btnClearSign= document.getElementById('btnClearSign');

  if (signInput) {
    signInput.addEventListener('change', e => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = ev => {
        signImg.src = ev.target.result;
        signImg.hidden = false;
        signCanvas.hidden = true;
        clearCanvas();
        signZone.classList.add('filled');
      };
      reader.readAsDataURL(file);
      signInput.value = '';
    });
  }

  let drawing = false;
  let ctx = null;
  let last = null;

  function initCanvas() {
    if (!signCanvas) return;
    ctx = signCanvas.getContext('2d');
    ctx.strokeStyle = '#0b1a8a';
    ctx.lineWidth = 1.8;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
  }

  function clearCanvas() {
    if (!ctx || !signCanvas) return;
    ctx.clearRect(0, 0, signCanvas.width, signCanvas.height);
  }

  function getPos(e) {
    const rect = signCanvas.getBoundingClientRect();
    const scaleX = signCanvas.width  / rect.width;
    const scaleY = signCanvas.height / rect.height;
    const clientX = (e.touches ? e.touches[0].clientX : e.clientX);
    const clientY = (e.touches ? e.touches[0].clientY : e.clientY);
    return { x: (clientX - rect.left) * scaleX, y: (clientY - rect.top) * scaleY };
  }

  function startDraw(e) { e.preventDefault(); drawing = true; last = getPos(e); }
  function moveDraw(e) {
    if (!drawing) return;
    e.preventDefault();
    const p = getPos(e);
    ctx.beginPath(); ctx.moveTo(last.x, last.y); ctx.lineTo(p.x, p.y); ctx.stroke();
    last = p;
    signZone.classList.add('filled');
  }
  function endDraw() { drawing = false; }

  if (btnSignPad) {
    btnSignPad.addEventListener('click', () => {
      signCanvas.hidden = false;
      signImg.hidden = true;
      signZone.classList.add('filled');
      if (!ctx) initCanvas();
      if (!signCanvas.dataset.bound) {
        signCanvas.addEventListener('mousedown', startDraw);
        signCanvas.addEventListener('mousemove', moveDraw);
        signCanvas.addEventListener('mouseup', endDraw);
        signCanvas.addEventListener('mouseleave', endDraw);
        signCanvas.addEventListener('touchstart', startDraw, { passive: false });
        signCanvas.addEventListener('touchmove', moveDraw, { passive: false });
        signCanvas.addEventListener('touchend', endDraw);
        signCanvas.dataset.bound = '1';
      }
    });
  }

  if (btnClearSign) {
    btnClearSign.addEventListener('click', () => {
      if (!confirm('Effacer la signature ?')) return;
      clearCanvas();
      if (signImg) { signImg.src = ''; signImg.hidden = true; }
      if (signCanvas) signCanvas.hidden = true;
      signZone.classList.remove('filled');
    });
  }

  /* =========================================================
     Impression / Réinitialisation
     ========================================================= */
  document.querySelectorAll('.toolbar [data-act]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const act = btn.dataset.act;
      if (act === 'print') window.print();
      if (act === 'reset') {
        if (!confirm('Réinitialiser le document ? Les modifications seront perdues.')) return;
        doc.innerHTML = initialState;
        savedRange = null;
      }
    });
  });

  /* =========================================================
     Raccourcis clavier
     ========================================================= */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 'j') { e.preventDefault(); applyAlign('justify'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* =========================================================
     Collage en texte brut
     ========================================================= */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();