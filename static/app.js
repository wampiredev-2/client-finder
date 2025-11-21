// Client Finder Dashboard - Clean JavaScript

const socket = io();

// DOM Elements
const startBtn = document.getElementById('startBtn');
const stopBtn = document.getElementById('stopBtn');
const threadCount = document.getElementById('threadCount');
const statusBadge = document.getElementById('statusBadge');
const totalLeads = document.getElementById('totalLeads');
const videosChecked = document.getElementById('videosChecked');
const duplicatesSkipped = document.getElementById('duplicatesSkipped');
const totalInDB = document.getElementById('totalInDB');
const leadsBody = document.getElementById('leadsBody');
const searchInput = document.getElementById('searchInput');

// Modal elements
const settingsBtn = document.getElementById('settingsBtn');
const analyticsBtn = document.getElementById('analyticsBtn');
const exportBtn = document.getElementById('exportBtn');
const settingsModal = document.getElementById('settingsModal');
const analyticsModal = document.getElementById('analyticsModal');

let isRunning = false;

// Event Listeners
startBtn.addEventListener('click', startScraper);
stopBtn.addEventListener('click', stopScraper);
settingsBtn.addEventListener('click', () => openModal('settings'));
analyticsBtn.addEventListener('click', () => openModal('analytics'));
exportBtn.addEventListener('click', exportLeads);
searchInput.addEventListener('input', debounce(searchLeads, 500));

// Modal close buttons
document.querySelectorAll('.close').forEach(btn => {
    btn.addEventListener('click', closeModals);
});

window.onclick = function (event) {
    if (event.target.classList.contains('modal')) {
        closeModals();
    }
};

// WebSocket Events
socket.on('connect', () => {
    console.log('Connected to server');
    loadInitialData();
});

socket.on('new_lead', (data) => {
    addLeadToTable(data, true);
    updateStats();
});

socket.on('status', (data) => {
    if (data.running !== undefined) {
        updateUIStatus(data.running);
    }
});

// API Functions
async function startScraper() {
    const threads = parseInt(threadCount.value) || 5;

    try {
        const response = await fetch('/api/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ threads })
        });

        const result = await response.json();
        if (result.success) {
            updateUIStatus(true);
        } else {
            alert(result.message);
        }
    } catch (error) {
        console.error('Error starting scraper:', error);
        alert('Failed to start scraper');
    }
}

async function stopScraper() {
    try {
        const response = await fetch('/api/stop', { method: 'POST' });
        const result = await response.json();
        if (result.success) {
            updateUIStatus(false);
        }
    } catch (error) {
        console.error('Error stopping scraper:', error);
    }
}

async function loadInitialData() {
    await updateStats();
    await loadLeads();
    await loadSettings();
}

async function loadLeads() {
    try {
        const response = await fetch('/api/leads?limit=50');
        const leads = await response.json();

        leadsBody.innerHTML = '';

        if (leads.length === 0) {
            leadsBody.innerHTML = '<tr><td colspan="6" class="empty-state">No leads yet.</td></tr>';
        } else {
            leads.forEach(lead => addLeadToTable(lead, false));
        }
    } catch (error) {
        console.error('Error loading leads:', error);
    }
}

async function searchLeads() {
    const query = searchInput.value.trim();

    try {
        const url = query ? `/api/search?query=${encodeURIComponent(query)}` : '/api/leads?limit=50';
        const response = await fetch(url);
        const leads = await response.json();

        leadsBody.innerHTML = '';

        if (leads.length === 0) {
            leadsBody.innerHTML = '<tr><td colspan="6" class="empty-state">No results found.</td></tr>';
        } else {
            leads.forEach(lead => addLeadToTable(lead, false));
        }
    } catch (error) {
        console.error('Error searching leads:', error);
    }
}

async function updateStats() {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();

        updateUIStatus(data.running);

        if (data.running && data.stats) {
            totalLeads.textContent = data.stats.total_leads || 0;
            videosChecked.textContent = data.stats.videos_checked || 0;
            duplicatesSkipped.textContent = data.stats.duplicates_skipped || 0;
        }

        totalInDB.textContent = data.total_leads_db || 0;
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

async function loadSettings() {
    try {
        const response = await fetch('/api/settings');
        const data = await response.json();

        if (data.config) {
            document.getElementById('minSubs').value = data.config.min_subs || 100;
            document.getElementById('maxSubs').value = data.config.max_subs || 5000000;
            document.getElementById('skipDuplicates').checked = data.config.skip_duplicates !== false;
            document.getElementById('autoStopLeads').value = data.config.auto_stop_leads || 0;
            document.getElementById('autoStopHours').value = data.config.auto_stop_hours || 0;
        }
    } catch (error) {
        console.error('Error loading settings:', error);
    }
}

async function saveSettings() {
    const config = {
        min_subs: parseInt(document.getElementById('minSubs').value),
        max_subs: parseInt(document.getElementById('maxSubs').value),
        skip_duplicates: document.getElementById('skipDuplicates').checked,
        auto_stop_leads: parseInt(document.getElementById('autoStopLeads').value),
        auto_stop_hours: parseFloat(document.getElementById('autoStopHours').value)
    };

    try {
        const response = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ config })
        });

        const result = await response.json();
        if (result.success) {
            alert('Settings saved!');
            closeModals();
        }
    } catch (error) {
        console.error('Error saving settings:', error);
    }
}

async function loadAnalytics() {
    try {
        const response = await fetch('/api/analytics');
        const data = await response.json();

        renderNicheChart(data.by_niche);
        renderTimelineChart(data.timeline);
    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

function renderNicheChart(data) {
    const ctx = document.getElementById('nicheChart').getContext('2d');

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.map(d => d.niche),
            datasets: [{
                label: 'Leads',
                data: data.map(d => d.count),
                backgroundColor: 'rgba(108, 99, 255, 0.7)'
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false }
            }
        }
    });
}

function renderTimelineChart(data) {
    const ctx = document.getElementById('timelineChart').getContext('2d');

    new Chart(ctx, {
        type: 'line',
        data: {
            labels: data.map(d => d.date),
            datasets: [{
                label: 'Leads Found',
                data: data.map(d => d.count),
                borderColor: 'rgba(0, 212, 170, 1)',
                backgroundColor: 'rgba(0, 212, 170, 0.2)',
                fill: true
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false }
            }
        }
    });
}

async function exportLeads() {
    try {
        window.location.href = '/api/export';
    } catch (error) {
        console.error('Error exporting leads:', error);
    }
}

function openModal(type) {
    closeModals();

    if (type === 'settings') {
        settingsModal.style.display = 'block';
        loadSettings();
    } else if (type === 'analytics') {
        analyticsModal.style.display = 'block';
        loadAnalytics();
    }
}

function closeModals() {
    settingsModal.style.display = 'none';
    analyticsModal.style.display = 'none';
}

function updateUIStatus(running) {
    isRunning = running;

    if (running) {
        statusBadge.textContent = 'Running';
        statusBadge.classList.add('running');
        startBtn.disabled = true;
        stopBtn.disabled = false;
    } else {
        statusBadge.textContent = 'Stopped';
        statusBadge.classList.remove('running');
        startBtn.disabled = false;
        stopBtn.disabled = true;
    }
}

function addLeadToTable(lead, isNew) {
    const emptyState = leadsBody.querySelector('.empty-state');
    if (emptyState) {
        emptyState.parentElement.remove();
    }

    const row = document.createElement('tr');
    if (isNew) row.classList.add('new-lead');

    const socials = [];
    if (lead.instagram) socials.push(`<a href="https://instagram.com/${lead.instagram}" target="_blank" class="social-link">IG</a>`);
    if (lead.twitter) socials.push(`<a href="https://twitter.com/${lead.twitter}" target="_blank" class="social-link">TW</a>`);
    if (lead.linkedin) socials.push(`<a href="https://linkedin.com/in/${lead.linkedin}" target="_blank" class="social-link">LI</a>`);

    row.innerHTML = `
        <td>${lead.niche || 'N/A'}</td>
        <td>${lead.channel_name || 'Unknown'}</td>
        <td><a href="mailto:${lead.email}" style="color: var(--primary)">${lead.email}</a></td>
        <td>${formatNumber(lead.subscribers)}</td>
        <td><div class="social-links">${socials.join('') || 'None'}</div></td>
        <td><button class="action-btn" onclick="window.open('${lead.channel_url}', '_blank')">View</button></td>
    `;

    if (leadsBody.firstChild) {
        leadsBody.insertBefore(row, leadsBody.firstChild);
    } else {
        leadsBody.appendChild(row);
    }

    while (leadsBody.children.length > 100) {
        leadsBody.removeChild(leadsBody.lastChild);
    }
}

function formatNumber(num) {
    if (!num) return 'N/A';
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

function debounce(func, wait) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

// Settings button handler
document.getElementById('saveSettingsBtn').addEventListener('click', saveSettings);

// Auto-refresh
setInterval(() => {
    if (isRunning) {
        updateStats();
    }
}, 5000);
