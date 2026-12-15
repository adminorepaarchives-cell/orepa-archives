/* =========================================================
   ATTESTATION DE SERVICE FAIT — OREPA OUEST — NOVEMBRE 2025
   Édition + signature (image / souris) + impression
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  const initialState = doc.innerHTML;

  /* --- Sélection --- */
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

  /* --- Alignement robuste --- */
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

  /* --- Boutons --- */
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

  /* --- Police --- */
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

  /* --- Taille --- */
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

  /* --- Signature --- */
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
    ctx.lineWidth = 1.6;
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

  /* --- Impression / Réinitialisation --- */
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

  /* --- Raccourcis --- */
  doc.addEventListener('keydown', e => {
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'b') { e.preventDefault(); document.execCommand('bold'); }
    if (k === 'i') { e.preventDefault(); document.execCommand('italic'); }
    if (k === 'u') { e.preventDefault(); document.execCommand('underline'); }
    if (k === 'j') { e.preventDefault(); applyAlign('justify'); }
    if (k === 's') { e.preventDefault(); window.print(); }
  });

  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();