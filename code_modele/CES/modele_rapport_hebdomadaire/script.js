/* =========================================================
   RAPPORT HEBDOMADAIRE CES — OREPA-OUEST
   Script d'édition, d'insertion d'images et d'impression
   ========================================================= */

(function () {
  'use strict';

  const doc = document.getElementById('doc');
  if (!doc) return;

  /* ---------------------------------------------------------
     1. Sauvegarde de l'état initial (pour "Réinitialiser")
     --------------------------------------------------------- */
  const initialState = doc.innerHTML;

  /* ---------------------------------------------------------
     GESTION DU CURSEUR (Range sauvegardé)
     On mémorise en permanence la dernière position du curseur
     à l'intérieur du document, pour insérer images et encadrés
     exactement au bon endroit.
     --------------------------------------------------------- */
  let savedRange = null;

  function saveRange() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    if (doc.contains(range.commonAncestorContainer)) {
      savedRange = range.cloneRange();
    }
  }

  // On sauvegarde la position à chaque interaction dans le doc
  ['keyup', 'mouseup', 'input', 'focus'].forEach(evt => {
    doc.addEventListener(evt, saveRange);
  });

  // Et on sauvegarde aussi quand on clique sur un bouton de la toolbar
  // AVANT que le focus quitte le doc
  document.querySelectorAll('.toolbar button, .toolbar .btn-file, .toolbar .tb-color')
    .forEach(el => {
      el.addEventListener('mousedown', () => saveRange());
    });

  // Restaure la sélection sauvegardée et place le curseur à cet endroit
  function restoreRange() {
    doc.focus();
    if (!savedRange) {
      // À défaut, place le curseur à la fin du contenu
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

  // Insère un noeud à la position sauvegardée du curseur
  function insertNodeAtCursor(node) {
    restoreRange();
    if (savedRange) {
      savedRange.deleteContents();
      savedRange.insertNode(node);

      // Place le curseur après l'élément inséré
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

  /* ---------------------------------------------------------
     2. Commandes de mise en forme (gras, italique, listes...)
     --------------------------------------------------------- */
  document.querySelectorAll('.toolbar [data-cmd]').forEach(btn => {
    btn.addEventListener('mousedown', e => e.preventDefault());
    btn.addEventListener('click', () => {
      const cmd = btn.dataset.cmd;
      document.execCommand(cmd, false, null);
      doc.focus();
    });
  });

  /* ---------------------------------------------------------
     3. Couleur des grands titres (H1, H2, H3)
     --------------------------------------------------------- */
  const titleColorInput = document.getElementById('titleColor');
  if (titleColorInput) {
    titleColorInput.addEventListener('input', e => {
      doc.style.setProperty('--title-color', e.target.value);
    });
  }

  /* ---------------------------------------------------------
     4. Couleur du texte sélectionné
     --------------------------------------------------------- */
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
     5. Insertion d'une image simple à la position du curseur
     --------------------------------------------------------- */
  const inlineImgInput = document.getElementById('inlineImgInput');
  if (inlineImgInput) {
    // On empêche la perte de sélection à l'ouverture du sélecteur
    inlineImgInput.addEventListener('mousedown', e => e.stopPropagation());
    inlineImgInput.addEventListener('click', e => {
      // Mémorise la position AVANT que le navigateur change le focus
      saveRange();
    });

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

  /* ---------------------------------------------------------
     6. Bouton "Ajouter un encadré photo" — insertion au curseur
     --------------------------------------------------------- */
  const addPhotoBtn = document.querySelector('.toolbar [data-act="add-photo"]');
  if (addPhotoBtn) {
    addPhotoBtn.addEventListener('click', () => {
      const slot = document.createElement('div');
      slot.className = 'photo-slot';
      slot.setAttribute('contenteditable', 'false');
      slot.innerHTML = `
        <div class="photo-box">
          <label class="photo-pick no-print">
            Choisir une photo
            <input type="file" accept="image/*" data-photo-input>
          </label>
          <img alt="" hidden>
        </div>
        <p class="photo-caption" contenteditable="true">Légende de la photo</p>
      `;
      insertNodeAtCursor(slot);
    });
  }

  /* ---------------------------------------------------------
     7. Chargement d'une photo dans un encadré
     --------------------------------------------------------- */
  doc.addEventListener('change', e => {
    if (e.target.matches('[data-photo-input]')) {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = ev => {
        const box = e.target.closest('.photo-box');
        const img = box.querySelector('img');
        img.src = ev.target.result;
        img.hidden = false;
        const label = box.querySelector('.photo-pick');
        if (label) label.style.display = 'none';
      };
      reader.readAsDataURL(file);
    }
  });

  /* ---------------------------------------------------------
     8. Bouton Imprimer + Réinitialiser
     --------------------------------------------------------- */
  const printBtn = document.querySelector('.toolbar [data-act="print"]');
  if (printBtn) printBtn.addEventListener('click', () => window.print());

  const resetBtn = document.querySelector('.toolbar [data-act="reset"]');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      if (!confirm('Réinitialiser tout le document ? Les modifications non enregistrées seront perdues.')) {
        return;
      }
      doc.innerHTML = initialState;
      doc.style.removeProperty('--title-color');
      if (titleColorInput) titleColorInput.value = '#1a3a6e';
      if (textColorInput)  textColorInput.value  = '#000000';
      savedRange = null;
    });
  }

  /* ---------------------------------------------------------
     9. Raccourcis clavier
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
     10. Collage en texte brut uniquement (évite les styles lourds)
     --------------------------------------------------------- */
  doc.addEventListener('paste', e => {
    e.preventDefault();
    const text = (e.clipboardData || window.clipboardData).getData('text/plain');
    document.execCommand('insertText', false, text);
  });

})();