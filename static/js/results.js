const pendingOverridesA = {};  // { "Q1": 0|1 }
const pendingOverridesB = {};  // { "Q11": 7 }

function markChanged(input) {
  const q    = input.dataset.q;
  const part = input.dataset.part;   // "a" or "b"
  const max  = parseInt(input.dataset.max);
  let val    = parseInt(input.value);

  if (isNaN(val) || val < 0) val = 0;
  if (val > max) val = max;
  input.value = val;

  input.classList.add('changed');

  if (part === 'a') {
    pendingOverridesA[q] = val;
  } else {
    pendingOverridesB[q] = val;
  }

  document.getElementById('overrideBar').style.display = 'flex';
}

async function saveOverrides() {
  const hasA = Object.keys(pendingOverridesA).length > 0;
  const hasB = Object.keys(pendingOverridesB).length > 0;
  if (!hasA && !hasB) return;

  const bar = document.getElementById('overrideBar');
  bar.innerHTML = '<span>⏳ Saving overrides...</span>';

  try {
    const res = await fetch('/override', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: SESSION_ID,
        overrides_a: pendingOverridesA,
        overrides_b: pendingOverridesB
      })
    });
    const data = await res.json();

    if (data.success) {
      const t = data.totals;

      // Update score displays
      document.getElementById('partATotal').textContent     = t.part_a_total;
      document.getElementById('partBTotal').textContent     = t.part_b_total;
      document.getElementById('grandTotal').textContent     = t.grand_total;
      document.getElementById('partATotalLabel').textContent = t.part_a_total;
      document.getElementById('partBTotalLabel').textContent = t.part_b_total;
      document.getElementById('gradeDisplay').textContent   = t.grade;
      document.getElementById('pctDisplay').textContent     = t.percentage;

      // Mark inputs as saved
      document.querySelectorAll('.mark-input.changed').forEach(inp => {
        inp.classList.remove('changed');
        const wrapper = inp.parentElement;
        if (!wrapper.querySelector('.override-chip')) {
          const tag = document.createElement('span');
          tag.className = 'override-chip';
          tag.textContent = '✎';
          wrapper.appendChild(tag);
        }
      });

      // Clear pending
      Object.keys(pendingOverridesA).forEach(k => delete pendingOverridesA[k]);
      Object.keys(pendingOverridesB).forEach(k => delete pendingOverridesB[k]);

      bar.innerHTML = `
        <span style="color:var(--green)">✅ Saved! New total: <strong>${t.grand_total}/60</strong> (${t.percentage}%)</span>
        <button class="save-override-btn" onclick="window.location.href='/report/${SESSION_ID}'">
          ⬇ Download Report
        </button>`;
      bar.style.background = 'rgba(78,204,163,0.08)';
      bar.style.borderColor = 'rgba(78,204,163,0.3)';

    } else {
      bar.innerHTML = `<span>❌ ${data.error}</span>
        <button class="save-override-btn" onclick="saveOverrides()">Retry</button>`;
    }
  } catch (e) {
    bar.innerHTML = `<span>❌ ${e.message}</span>
      <button class="save-override-btn" onclick="saveOverrides()">Retry</button>`;
  }
}
