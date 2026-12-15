/* =========================================================
   LETTRE BID — REQUÊTE 186 — TEMPO MARCHÉ J
   Édition + alignement robuste (paragraphe/bloc)
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* ---------------------------------------------------------
     Sauvegarde / restauration de la sélection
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

  /* =========================================================
     ALIGNEMENT ROBUSTE
     Applique l'alignement à tous les blocs (paragraphe, cellule,
     item de liste, titre...) touchés par la sélection.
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
    // 1) Restaure la sélection mémorisée
    restoreSelection();
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;

    const range = sel.getRangeAt(0);

    // 2) Trouve le bloc de début et de fin
    let startNode = range.startContainer;
    let endNode   = range.endContainer;
    if (startNode.nodeType === Node.TEXT_NODE) startNode = startNode.parentNode;
    if (endNode.nodeType   === Node.TEXT_NODE) endNode   = endNode.parentNode;

    const startBlock = getClosestBlock(startNode);
    const endBlock   = getClosestBlock(endNode);

    if (!startBlock) return;

    // 3) Si curseur seul ou sélection dans un seul bloc → un seul bloc
    if (!endBlock || startBlock === endBlock) {
      startBlock.style.textAlign = align;
    } else {
      // 4) Sélection sur plusieurs blocs → appliquer à tous les blocs
      //    qui intersectent la sélection
      let common = range.commonAncestorContainer;
      if (common.nodeType === Node.TEXT_NODE) common = common.parentNode;

      // Cherche tous les blocs frères ou descendants touchés
      const candidates = common.querySelectorAll
        ? common.querySelectorAll(BLOCK_TAGS.join(','))
        : [];

      let appliedAny = false;
      candidates.forEach(b => {
        try {
          if (range.intersectsNode(b)) {
            b.style.textAlign = align;
            appliedAny = true;
          }
        } catch (_) { /* ignore */ }
      });

      // Toujours couvrir le bloc de début et de fin
      startBlock.style.textAlign = align;
      endBlock.style.textAlign = align;
    }

    // 5) Replace la sélection sur la range d'origine
    sel.removeAllRanges();
    sel.addRange(range);
    saveSelection();
  }

  /* ---------------------------------------------------------
     Boutons d'alignement (data-cmd = justify*)
     On les intercepte AVANT execCommand.
     --------------------------------------------------------- */
  const alignMap = {
    justifyLeft:   'left',
    justifyCenter: 'center',
    justifyRight:  'right',
    justifyFull:   'justify'
  };

  /* ---------------------------------------------------------
     Boutons de mise en forme génériques
     --------------------------------------------------------- */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());

    btn.addEventListener('click', () => {
      const cmd = btn.dataset.cmd;

      // Interception de l'alignement → fonction dédiée
      if (alignMap[cmd]) {
        applyAlign(alignMap[cmd]);
        return;
      }

      // Autres commandes classiques (bold, italic, listes...)
      restoreSelection();
      document.execCommand(cmd, false, null);
      saveSelection();
    });
  });

  /* ---------------------------------------------------------
     Police
     --------------------------------------------------------- */
  const fontFamilySelect = document.getElementById('fontFamily');
  if (fontFamilySelect) {
    fontFamilySelect.addEventListener('mousedown', e => {
      e.stopPropagation();
      saveSelection();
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
      e.stopPropagation();
      saveSelection();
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

  /* ---------------------------------------------------------
     Impression / Réinitialisation
     --------------------------------------------------------- */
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

  /* ---------------------------------------------------------
     Raccourcis clavier
     --------------------------------------------------------- */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 'j') { e.preventDefault(); applyAlign('justify'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  /* ---------------------------------------------------------
     Collage en texte brut
     --------------------------------------------------------- */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();