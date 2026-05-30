const API_BASE = '';

async function apiGet(url) {
    const res = await fetch(API_BASE + url);
    return await res.json();
}

async function apiPost(url, data) {
    const res = await fetch(API_BASE + url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    return await res.json();
}

document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(tab.dataset.tab).classList.add('active');
        
        if (tab.dataset.tab === 'reminders') loadReminders();
        if (tab.dataset.tab === 'pets') { loadOwners(); loadPets(); }
        if (tab.dataset.tab === 'services') { loadPetsForSelect(); loadServices(); }
    });
});

async function addOwner() {
    const name = document.getElementById('ownerName').value.trim();
    const phone = document.getElementById('ownerPhone').value.trim();
    if (!name || !phone) { alert('请填写完整信息'); return; }
    
    await apiPost('/api/owners', { name, phone });
    document.getElementById('ownerName').value = '';
    document.getElementById('ownerPhone').value = '';
    loadOwners();
}

async function loadOwners() {
    const owners = await apiGet('/api/owners');
    const tbody = document.querySelector('#ownersTable tbody');
    tbody.innerHTML = owners.map(o => `
        <tr>
            <td>${o.id}</td>
            <td>${o.name}</td>
            <td>${o.phone}</td>
        </tr>
    `).join('');
    
    const select = document.getElementById('petOwner');
    select.innerHTML = owners.map(o => `<option value="${o.id}">${o.name}</option>`).join('');
}

async function addPet() {
    const owner_id = document.getElementById('petOwner').value;
    const name = document.getElementById('petName').value.trim();
    const breed = document.getElementById('petBreed').value.trim();
    const size = document.getElementById('petSize').value;
    
    if (!owner_id || !name || !breed) { alert('请填写完整信息'); return; }
    
    await apiPost('/api/pets', { owner_id: parseInt(owner_id), name, breed, size });
    document.getElementById('petName').value = '';
    document.getElementById('petBreed').value = '';
    loadPets();
}

async function loadPets() {
    const pets = await apiGet('/api/pets');
    const tbody = document.querySelector('#petsTable tbody');
    tbody.innerHTML = pets.map(p => `
        <tr>
            <td>${p.id}</td>
            <td>${p.name}</td>
            <td>${p.breed}</td>
            <td>${p.size}</td>
            <td>${p.owner_name}</td>
        </tr>
    `).join('');
}

async function loadPetsForSelect() {
    const pets = await apiGet('/api/pets');
    const options = pets.map(p => `<option value="${p.id}">${p.name} (${p.owner_name})</option>`).join('');
    document.getElementById('servicePet').innerHTML = options;
    document.getElementById('filterPet').innerHTML = '<option value="">全部宠物</option>' + options;
}

async function addService() {
    const pet_id = document.getElementById('servicePet').value;
    const date = document.getElementById('serviceDate').value;
    const service_type = document.getElementById('serviceType').value;
    const groomer = document.getElementById('serviceGroomer').value.trim();
    const duration = parseInt(document.getElementById('serviceDuration').value) || 0;
    const fee = parseInt(document.getElementById('serviceFee').value) || 0;
    const notes = document.getElementById('serviceNotes').value.trim();
    
    if (!pet_id || !date || !groomer) { alert('请填写完整信息'); return; }
    if (!Number.isInteger(fee) || fee < 0) { alert('收费必须是非负整数'); return; }
    
    await apiPost('/api/services', { pet_id: parseInt(pet_id), date, service_type, duration, fee, groomer, notes });
    
    document.getElementById('serviceDuration').value = '';
    document.getElementById('serviceFee').value = '';
    document.getElementById('serviceNotes').value = '';
    document.getElementById('serviceGroomer').value = '';
    
    loadServices();
}

async function loadServices() {
    const petId = document.getElementById('filterPet').value;
    const url = petId ? `/api/services?pet_id=${petId}` : '/api/services';
    const services = await apiGet(url);
    
    const tbody = document.querySelector('#servicesTable tbody');
    tbody.innerHTML = services.map(s => `
        <tr>
            <td>${s.date}</td>
            <td>${s.pet_name}</td>
            <td>${s.owner_name}</td>
            <td>${s.service_type}</td>
            <td>${s.groomer}</td>
            <td>${s.duration}分钟</td>
            <td>¥${(s.fee / 100).toFixed(2)}</td>
            <td>${s.notes || '-'}</td>
        </tr>
    `).join('');
}

async function loadReminders() {
    const reminders = await apiGet('/api/reminders');
    const tbody = document.querySelector('#remindersTable tbody');
    
    tbody.innerHTML = reminders.map(r => {
        const days = r.reminder_status === '从未到店' ? 999 : parseInt(r.reminder_status) || 0;
        const badgeClass = days > 60 ? 'badge-danger' : 'badge-warning';
        
        return `
            <tr>
                <td>${r.pet_name}</td>
                <td>${r.breed}</td>
                <td>${r.size}</td>
                <td>${r.owner_name}</td>
                <td>${r.phone}</td>
                <td>${r.last_visit || '-'}</td>
                <td><span class="badge ${badgeClass}">${r.reminder_status}</span></td>
            </tr>
        `;
    }).join('');
}

async function loadStats() {
    const groomer = document.getElementById('statsGroomer').value.trim();
    const month = document.getElementById('statsMonth').value;
    
    if (!groomer || !month) { alert('请填写美容师姓名和月份'); return; }
    
    const stats = await apiGet(`/api/stats?groomer=${encodeURIComponent(groomer)}&month=${month}`);
    
    document.getElementById('statsCard').style.display = 'block';
    document.getElementById('statsCount').textContent = stats.service_count || 0;
    document.getElementById('statsIncome').textContent = '¥' + ((stats.total_income || 0) / 100).toFixed(2);
    document.getElementById('statsDuration').textContent = (stats.total_duration || 0) + '分钟';
}

function init() {
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('serviceDate').value = today;
    document.getElementById('statsMonth').value = today.substring(0, 7);
    
    loadOwners();
    loadPets();
    loadPetsForSelect();
    loadServices();
}

init();
