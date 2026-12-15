/*
 * Commandes communes aux modèles intégrés.
 * Les modèles historiques ont chacun leur script; ce pont garantit que les
 * commandes de mise en forme gardent la sélection même lorsqu'un modèle est
 * affiché/rechargé dans un conteneur caché.
 */
(function () {
    'use strict';

    const SIGNATURE_PLACEHOLDER_SELECTOR = [
        '.sign-placeholder',
        '.sig-placeholder',
        '.signature-placeholder',
        '[data-signature-placeholder]'
    ].join(', ');

    function signatureHasContent(zone) {
        if (!zone) return false;
        if (zone.classList && zone.classList.contains('filled')) return true;

        const image = zone.querySelector('.sign-img, .sig-img, .signature-img');
        if (image && !image.hidden && image.getAttribute('src')) return true;

        const canvases = zone.querySelectorAll('canvas.sign-canvas, canvas.sig-canvas, canvas.signature-canvas');
        for (const canvas of canvases) {
            if (canvas.dataset && canvas.dataset.draftCanvas) return true;
            try {
                const context = canvas.getContext('2d');
                if (!context || !canvas.width || !canvas.height) continue;
                const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
                for (let index = 3; index < pixels.length; index += 4) {
                    if (pixels[index] > 0) return true;
                }
            } catch (error) {
                // A canvas tainted by a remote image is conservatively kept.
                return true;
            }
        }
        return false;
    }

    function prepareSignatureOutput(root) {
        if (!root || !root.querySelectorAll) return function () {};
        const changed = [];
        root.querySelectorAll(SIGNATURE_PLACEHOLDER_SELECTOR).forEach((element) => {
            changed.push([element, element.style.display, element.style.visibility]);
            element.style.display = 'none';
            element.style.visibility = 'hidden';
        });

        root.querySelectorAll('.sign-zone, .sig-zone, .signature-zone, .sig-mini').forEach((zone) => {
            if (signatureHasContent(zone)) return;
            changed.push([zone, zone.style.border, zone.style.borderBottom, zone.style.background, zone.style.boxShadow, zone.style.outline]);
            zone.style.border = 'none';
            zone.style.borderBottom = 'none';
            zone.style.background = 'transparent';
            zone.style.boxShadow = 'none';
            zone.style.outline = 'none';
            zone.querySelectorAll('canvas.sign-canvas, canvas.sig-canvas, canvas.signature-canvas').forEach((canvas) => {
                changed.push([canvas, canvas.hidden, canvas.style.display]);
                canvas.hidden = true;
                canvas.style.display = 'none';
            });
        });

        return function restoreSignatureOutput() {
            changed.reverse().forEach((entry) => {
                const element = entry[0];
                if (element.matches && element.matches('canvas.sign-canvas, canvas.sig-canvas, canvas.signature-canvas')) {
                    element.hidden = entry[1];
                    element.style.display = entry[2];
                } else if (entry.length === 3) {
                    element.style.display = entry[1];
                    element.style.visibility = entry[2];
                } else {
                    element.style.border = entry[1];
                    element.style.borderBottom = entry[2];
                    element.style.background = entry[3];
                    element.style.boxShadow = entry[4];
                    element.style.outline = entry[5];
                }
            });
        };
    }

    function cleanSignatureSnapshot(root) {
        if (!root || !root.querySelectorAll) return;
        root.querySelectorAll(SIGNATURE_PLACEHOLDER_SELECTOR).forEach((element) => element.remove());
        prepareSignatureOutput(root);
    }

    window.orepaPrepareSignatureOutput = prepareSignatureOutput;
    window.orepaCleanSignatureSnapshot = cleanSignatureSnapshot;

    let savedRange = null;
    let savedEditor = null;

    function editorFromNode(node) {
        const holder = node && node.closest ? node.closest('.model-holder-item') : null;
        if (!holder) return null;
        return holder.querySelector('[contenteditable="true"]') || holder.querySelector('#doc');
    }

    function rememberSelection(event) {
        const editor = editorFromNode(event.target);
        const selection = window.getSelection();
        if (!editor || !selection || !selection.rangeCount) return;
        const range = selection.getRangeAt(0);
        if (editor.contains(range.commonAncestorContainer)) {
            savedRange = range.cloneRange();
            savedEditor = editor;
        }
    }

    function restoreSelection(editor) {
        if (!savedRange || savedEditor !== editor) return false;
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(savedRange);
        return true;
    }

    function runCommand(button) {
        const editor = editorFromNode(button);
        if (!editor) return;
        restoreSelection(editor);
        const command = button.dataset.cmd;
        document.execCommand(command, false, null);
        editor.focus();
        const selection = window.getSelection();
        if (selection && selection.rangeCount) savedRange = selection.getRangeAt(0).cloneRange();
        editor.dispatchEvent(new Event('input', { bubbles: true }));
    }

    document.addEventListener('mousedown', rememberSelection, true);
    document.addEventListener('keyup', rememberSelection, true);
    document.addEventListener('mouseup', rememberSelection, true);
    document.addEventListener('click', function (event) {
        const button = event.target.closest && event.target.closest('.model-holder-item .toolbar [data-cmd]');
        if (!button) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        runCommand(button);
    }, true);

    document.addEventListener('keydown', function (event) {
        if (!(event.ctrlKey || event.metaKey) || !['b', 'i', 'u'].includes(event.key.toLowerCase())) return;
        const editor = editorFromNode(event.target);
        if (!editor) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        savedEditor = editor;
        const selection = window.getSelection();
        if (selection && selection.rangeCount) savedRange = selection.getRangeAt(0).cloneRange();
        document.execCommand({ b: 'bold', i: 'italic', u: 'underline' }[event.key.toLowerCase()], false, null);
    }, true);
})();
