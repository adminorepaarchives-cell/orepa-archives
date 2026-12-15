/* ================================================================
   Rapport de visite de chantier — script.js
   - Mise en forme (gras / italique / souligné / listes / alignement)
   - Tableau des constatations : ajout / suppression de lignes
   - Recommandations : ajout / suppression de puces
   - Signature : dessin à la souris ou image importée
   - Photos d'annexe : ajout / suppression
   - Sauvegarde automatique locale (localStorage)
   - Impression / génération du PDF
   ================================================================ */
(function () {
  "use strict";

  var STORAGE_KEY = "rapport_visite_chantier_v1";

  /* ============================================================
     1. Mise en forme du texte
     ============================================================ */
  function execCmd(cmd) {
    var doc = document.getElementById("doc");
    if (doc) doc.focus();
    document.execCommand(cmd, false, null);
    save();
  }

  /* ============================================================
     2. Éléments éditables : mémorisation / restauration
     ============================================================ */
  function serializeSignature() {
    var out = [];
    document.querySelectorAll(".sign-zone").forEach(function (zone) {
      var img = zone.querySelector(".sign-img");
      var cv = zone.querySelector(".sign-canvas");
      var data = "";
      if (img && img.getAttribute("src") && !img.hidden) {
        data = img.getAttribute("src");
      } else if (cv) {
        try { data = cv.toDataURL("image/png"); } catch (e) { data = ""; }
      }
      out.push(data);
    });
    return out;
  }

  function save() {
    var doc = document.getElementById("doc");
    if (!doc) return;
    var payload = {
      html: doc.innerHTML,
      signatures: serializeSignature()
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch (e) {
      /* quota dépassé (photos volumineuses) : on sauvegarde au moins le texte */
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ html: payload.html, signatures: [] }));
      } catch (e2) { /* abandon silencieux */ }
    }
  }

  function restore() {
    var raw;
    try { raw = localStorage.getItem(STORAGE_KEY); } catch (e) { return; }
    if (!raw) return;

    var data;
    try { data = JSON.parse(raw); } catch (e) { return; }
    if (!data || typeof data.html !== "string") return;

    var doc = document.getElementById("doc");
    if (!doc) return;
    doc.innerHTML = data.html;

    /* Redessiner les signatures sauvegardées */
    if (Array.isArray(data.signatures)) {
      var zones = doc.querySelectorAll(".sign-zone");
      data.signatures.forEach(function (src, i) {
        if (!src || !zones[i]) return;
        var img = zones[i].querySelector(".sign-img");
        if (img) {
          img.src = src;
          img.hidden = false;
        }
      });
    }
  }

  /* ============================================================
     3. Signature — dessin au pointeur / à la souris
     ============================================================ */
  function isDrawingSupported() {
    return true;
  }

  function prepareCanvas(canvas) {
    if (!canvas || canvas.dataset.ready === "1") return;
    canvas.dataset.ready = "1";

    var ctx = canvas.getContext("2d");
    ctx.lineWidth = 1.6;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#000";

    var drawing = false;
    var lastX = 0, lastY = 0;

    function pos(evt) {
      var r = canvas.getBoundingClientRect();
      var cx = (evt.touches && evt.touches[0]) ? evt.touches[0].clientX : evt.clientX;
      var cy = (evt.touches && evt.touches[0]) ? evt.touches[0].clientY : evt.clientY;
      /* Convertir les coordonnées écran vers la résolution interne du canvas */
      var sx = canvas.width / (r.width || 1);
      var sy = canvas.height / (r.height || 1);
      return { x: (cx - r.left) * sx, y: (cy - r.top) * sy };
    }

    function start(evt) {
      var zone = canvas.closest(".sign-zone");
      var img = zone ? zone.querySelector(".sign-img") : null;
      if (img && !img.hidden) {
        img.hidden = true;
        img.removeAttribute("src");
        ctx.clearRect(0, 0, canvas.width, canvas.height);
      }
      drawing = true;
      var p = pos(evt);
      lastX = p.x; lastY = p.y;
      evt.preventDefault();
    }

    function move(evt) {
      if (!drawing) return;
      var p = pos(evt);
      ctx.beginPath();
      ctx.moveTo(lastX, lastY);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
      lastX = p.x; lastY = p.y;
      evt.preventDefault();
    }

    function stop() {
      if (!drawing) return;
      drawing = false;
      save();
    }

    canvas.addEventListener("mousedown", start);
    canvas.addEventListener("mousemove", move);
    window.addEventListener("mouseup", stop);

    canvas.addEventListener("touchstart", start, { passive: false });
    canvas.addEventListener("touchmove", move, { passive: false });
    canvas.addEventListener("touchend", stop);
  }

  function prepareAllCanvases() {
    if (!isDrawingSupported()) return;
    var doc = document.getElementById("doc") || document;
    doc.querySelectorAll(".sign-canvas").forEach(prepareCanvas);
  }

  /* ============================================================
     4. Tableau des constatations
     ============================================================ */
  var COLUMNS = 4;

  function addRow(tableId) {
    var table = document.getElementById(tableId);
    if (!table) return;
    var tbody = table.tBodies[0];
    var rows = tbody.querySelectorAll("tr.data-row");
    var model = rows.length ? rows[rows.length - 1] : null;

    var tr = document.createElement("tr");
    tr.className = "data-row";
    for (var i = 0; i < COLUMNS; i++) {
      var td = document.createElement("td");
      if (model && model.cells[i]) {
        td.innerHTML = ""; /* nouvelle ligne vide, styles hérités du tableau */
      }
      td.appendChild(document.createElement("br"));
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
    save();
  }

  function delRow(tableId) {
    var table = document.getElementById(tableId);
    if (!table) return;
    var tbody = table.tBodies[0];
    var rows = tbody.querySelectorAll("tr.data-row");
    if (rows.length <= 1) {
      alert("Le tableau doit conserver au moins une ligne de constatation.");
      return;
    }
    rows[rows.length - 1].remove();
    save();
  }

  /* ============================================================
     5. Liste des recommandations
     ============================================================ */
  function addReco() {
    var list = document.getElementById("recoList");
    if (!list) return;
    var li = document.createElement("li");
    li.appendChild(document.createElement("br"));
    list.appendChild(li);
    save();
  }

  function delReco() {
    var list = document.getElementById("recoList");
    if (!list) return;
    var items = list.querySelectorAll("li");
    if (items.length <= 1) {
      alert("La liste doit conserver au moins une recommandation.");
      return;
    }
    items[items.length - 1].remove();
    save();
  }

  /* ============================================================
     6. Bloc signature supplémentaire
     ============================================================ */
  function addSignBlock() {
    var doc = document.getElementById("doc");
    if (!doc) return;
    var anchor = document.getElementById("signBlock");
    if (!anchor) return;

    var clone = anchor.cloneNode(true);
    clone.removeAttribute("id");
    clone.querySelectorAll("canvas").forEach(function (cv) {
      cv.dataset.ready = "0";
      cv.dataset.ready = "";
      delete cv.dataset.ready;
      var ctx = cv.getContext("2d");
      if (ctx) ctx.clearRect(0, 0, cv.width, cv.height);
    });
    clone.querySelectorAll(".sign-img").forEach(function (im) {
      im.hidden = true;
      im.removeAttribute("src");
    });
    clone.querySelectorAll("input[type=file]").forEach(function (inp) {
      inp.removeAttribute("data-bound");
    });
    anchor.parentNode.insertBefore(clone, anchor.nextSibling);
    prepareAllCanvases();
    save();
  }

  /* ============================================================
     7. Photos d'annexe
     ============================================================ */
  function makePhotoSlot() {
    var slot = document.createElement("div");
    slot.className = "photo-slot";
    slot.innerHTML =
      '<div class="photo-box" contenteditable="false">' +
        '<label class="photo-pick no-print">Choisir une photo' +
          '<input type="file" accept="image/*" data-photo-input>' +
        '</label>' +
        '<img alt="" hidden>' +
      '</div>' +
      '<p class="photo-caption">Légende de la photo</p>';
    return slot;
  }

  function addPhoto() {
    var list = document.getElementById("photoList");
    if (!list) return;
    list.appendChild(makePhotoSlot());
    save();
  }

  function delPhoto() {
    var list = document.getElementById("photoList");
    if (!list) return;
    var slots = list.querySelectorAll(".photo-slot");
    if (slots.length <= 1) {
      alert("La liste doit conserver au moins un emplacement de photo.");
      return;
    }
    slots[slots.length - 1].remove();
    save();
  }

  /* ============================================================
     8. Chargement des images (signature + photos)
     ============================================================ */
  function readFileAsDataURL(file, cb) {
    var fr = new FileReader();
    fr.onload = function (e) { cb(e.target.result); };
    fr.readAsDataURL(file);
  }

  function handleSignatureFile(input) {
    var file = input.files && input.files[0];
    if (!file) return;
    readFileAsDataURL(file, function (src) {
      var zone = input.closest(".sign-zone") || (input.closest(".sign-block") || {}).querySelector;
      if (!zone || typeof zone.querySelector !== "function") {
        zone = input.closest(".sign-block").querySelector(".sign-zone");
      }
      var img = zone.querySelector(".sign-img");
      var cv = zone.querySelector(".sign-canvas");
      if (cv) {
        var ctx = cv.getContext("2d");
        if (ctx) ctx.clearRect(0, 0, cv.width, cv.height);
      }
      img.src = src;
      img.hidden = false;
      save();
    });
    input.value = "";
  }

  function clearSignature(btn) {
    var block = btn.closest(".sign-block");
    if (!block) return;
    var zone = block.querySelector(".sign-zone");
    if (!zone) return;
    var img = zone.querySelector(".sign-img");
    var cv = zone.querySelector(".sign-canvas");
    if (img) { img.hidden = true; img.removeAttribute("src"); }
    if (cv) {
      var ctx = cv.getContext("2d");
      if (ctx) ctx.clearRect(0, 0, cv.width, cv.height);
    }
    save();
  }

  function handlePhotoFile(input) {
    var file = input.files && input.files[0];
    if (!file) return;
    readFileAsDataURL(file, function (src) {
      var box = input.closest(".photo-box");
      var img = box.querySelector("img");
      img.src = src;
      img.hidden = false;
      input.style.display = "none";
      save();
    });
    input.value = "";
  }

  /* ============================================================
     9. Réinitialisation
     ============================================================ */
  function resetAll() {
    if (!confirm("Effacer toutes les saisies et revenir au document d'origine ?")) return;
    try { localStorage.removeItem(STORAGE_KEY); } catch (e) {}
    location.reload();
  }

  /* ============================================================
     10. Écouteurs délégués (résistent à la restauration)
     ============================================================ */
  document.addEventListener("click", function (evt) {
    var t = evt.target;

    /* Boutons de commande de mise en forme */
    var cmdBtn = t.closest("[data-cmd]");
    if (cmdBtn) {
      execCmd(cmdBtn.getAttribute("data-cmd"));
      return;
    }

    /* Ajouter / supprimer une ligne du tableau */
    var addBtn = t.closest("[data-add]");
    if (addBtn) {
      addRow(addBtn.getAttribute("data-add"));
      return;
    }
    var delBtn = t.closest("[data-del]");
    if (delBtn) {
      delRow(delBtn.getAttribute("data-del"));
      return;
    }

    /* Actions nommées */
    var actBtn = t.closest("[data-act]");
    if (actBtn) {
      var act = actBtn.getAttribute("data-act");
      if (act === "add-row") addRow("tblConstatations");
      else if (act === "add-reco") addReco();
      else if (act === "del-reco") delReco();
      else if (act === "add-sign") addSignBlock();
      else if (act === "add-photo") addPhoto();
      else if (act === "del-photo") delPhoto();
      else if (act === "sig-clear") clearSignature(actBtn);
      else if (act === "reset") resetAll();
      else if (act === "print") { save(); window.print(); }
      return;
    }
  });

  /* Changement de fichier (signature / photo) */
  document.addEventListener("change", function (evt) {
    var t = evt.target;
    if (t.matches("[data-sig-input]")) handleSignatureFile(t);
    else if (t.matches("[data-photo-input]")) handlePhotoFile(t);
  });

  /* Sauvegarde automatique à la frappe */
  document.addEventListener("input", function (evt) {
    if (evt.target.closest && evt.target.closest("#doc")) {
      clearTimeout(save._t);
      save._t = setTimeout(save, 400);
    }
  });

  /* Raccourcis clavier */
  document.addEventListener("keydown", function (evt) {
    if (!(evt.ctrlKey || evt.metaKey)) return;
    var k = evt.key.toLowerCase();
    if (k === "b" || k === "i" || k === "u") {
      evt.preventDefault();
      execCmd(k === "b" ? "bold" : k === "i" ? "italic" : "underline");
    } else if (k === "p") {
      evt.preventDefault();
      save();
      window.print();
    } else if (k === "s") {
      evt.preventDefault();
      save();
    }
  });

  /* ============================================================
     11. Initialisation
     ============================================================ */
  function init() {
    restore();
    prepareAllCanvases();

    /* Sécuriser la zone de signature : elle ne doit pas être modifiable au clavier */
    document.querySelectorAll('.sign-zone').forEach(function (z) {
      z.setAttribute("contenteditable", "false");
    });

    /* Empêcher la perte de focus lors d'un clic sur les boutons de mise en forme */
    document.querySelectorAll(".toolbar button, .row-actions button, .sign-actions button")
      .forEach(function (b) {
        b.addEventListener("mousedown", function (e) { e.preventDefault(); });
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  /* Exposer les fonctions principales (utile pour les gestionnaires en ligne) */
  window.RapportVisite = {
    save: save,
    restore: restore,
    addRow: addRow,
    delRow: delRow,
    addReco: addReco,
    delReco: delReco,
    addSignBlock: addSignBlock,
    addPhoto: addPhoto,
    delPhoto: delPhoto,
    resetAll: resetAll
  };
})();
