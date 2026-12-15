// Stockage des définitions de couleurs
let colorDefinitions = [];

// Éléments du DOM
const legendForm = document.getElementById('legend-form');
const colorPicker = document.getElementById('color-picker');
const colorCodeInput = document.getElementById('color-code');
const colorLabelInput = document.getElementById('color-label');

const rowColorSelect = document.getElementById('row-color');
const complaintForm = document.getElementById('complaint-form');
const complaintsTableBody = document.querySelector('#complaints-table tbody');
const printLegendList = document.getElementById('print-legend-list');

if (legendForm && colorPicker && colorCodeInput && colorLabelInput) {
    legendForm.addEventListener('submit', function (e) {
        e.preventDefault();

        const hexColor = colorPicker.value;
        const code = colorCodeInput.value.trim().toUpperCase();
        const label = colorLabelInput.value.trim();

        if (colorDefinitions.some(c => c.code === code)) {
            alert('Ce code couleur existe déjà !');
            return;
        }

        colorDefinitions.push({ hexColor, code, label });

        updateColorSelectOptions();
        updatePrintLegendUI();

        colorCodeInput.value = '';
        colorLabelInput.value = '';
    });
}

// Mettre à jour le menu déroulant
function updateColorSelectOptions() {
    if (!rowColorSelect) return;
    rowColorSelect.innerHTML = '<option value="">-- Choix du Code Couleur --</option>';
    colorDefinitions.forEach(item => {
        const option = document.createElement('option');
        option.value = item.code;
        option.textContent = `[${item.code}] - ${item.label}`;
        rowColorSelect.appendChild(option);
    });
}

// Mettre à jour la légende explicative en pied de page
function updatePrintLegendUI() {
    if (!printLegendList) return;
    printLegendList.innerHTML = '';
    colorDefinitions.forEach(item => {
        const div = document.createElement('div');
        div.className = 'legend-item';
        div.innerHTML = `
            <span class="legend-color-box" style="background-color: ${item.hexColor} !important;"></span>
            <strong>${item.code}</strong> : ${item.label}
        `;
        printLegendList.appendChild(div);
    });
}

// 2. Ajouter une ligne au tableau
if (complaintForm && rowColorSelect && complaintsTableBody) {
    complaintForm.addEventListener('submit', function (e) {
        e.preventDefault();

        const selectedCode = rowColorSelect.value;
        const colorObj = colorDefinitions.find(c => c.code === selectedCode);

        if (!colorObj) {
            alert('Veuillez sélectionner un code couleur.');
            return;
        }

        const chantier = document.getElementById('chantier').value;
        const description = document.getElementById('description').value;
        const dateRecu = document.getElementById('date-recu').value;
        const emetteur = document.getElementById('emetteur').value;
        const statut = document.getElementById('statut').value;
        const dateTraite = document.getElementById('date-traite').value;
        const remarque = document.getElementById('remarque').value || '-';

        const textColor = getContrastYIQ(colorObj.hexColor);

        const tr = document.createElement('tr');
        tr.style.backgroundColor = colorObj.hexColor;
        tr.style.color = textColor;

        tr.innerHTML = `
            <td>${chantier}</td>
            <td>${description}</td>
            <td>${formatDate(dateRecu)}</td>
            <td>${emetteur}</td>
            <td>${statut}</td>
            <td>${dateTraite ? formatDate(dateTraite) : '-'}</td>
            <td>${remarque}</td>
            <td class="no-print">
                <button class="btn btn-delete" onclick="deleteRow(this)">X</button>
            </td>
        `;

        complaintsTableBody.appendChild(tr);
        complaintForm.reset();
    });
}

// Supprimer une ligne
function deleteRow(button) {
    const row = button.closest('tr');
    row.remove();
}

// Formatage de la date (YYYY-MM-DD vers JJ/MM/AAAA)
function formatDate(dateStr) {
    if (!dateStr) return '-';
    const parts = dateStr.split('-');
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

// Calcul de contraste texte (Noir ou Blanc)
function getContrastYIQ(hexcolor) {
    hexcolor = hexcolor.replace('#', '');
    const r = parseInt(hexcolor.substr(0, 2), 16);
    const g = parseInt(hexcolor.substr(2, 2), 16);
    const b = parseInt(hexcolor.substr(4, 2), 16);
    const yiq = ((r * 299) + (g * 587) + (b * 114)) / 1000;
    return (yiq >= 128) ? '#000000' : '#ffffff';
}