/**
 * Banking Management — Dashboard UI behavior
 * Sidebar toggle (mobile), dismissible alerts
 * Animated stats, simple table filters, loading state, details modal
 */
(function () {
  'use strict';

  var sidebar = document.getElementById('sidebar');
  var sidebarToggle = document.getElementById('sidebarToggle');
  var sidebarOverlay = document.getElementById('sidebarOverlay');
  var loader = document.getElementById('appLoader');
  var topbarSearch = document.getElementById('topbarSearch');
  var detailsModalEl = document.getElementById('detailsModal');
  var detailsModalTitle = document.getElementById('detailsModalTitle');
  var detailsModalBody = document.getElementById('detailsModalBody');
  var detailsModal = null;
  if (detailsModalEl && window.bootstrap && window.bootstrap.Modal) {
    detailsModal = new window.bootstrap.Modal(detailsModalEl);
  }

  function openSidebar() {
    if (sidebar) sidebar.classList.add('show');
    if (sidebarOverlay) {
      sidebarOverlay.classList.add('show');
      sidebarOverlay.setAttribute('aria-hidden', 'false');
    }
    document.body.style.overflow = 'hidden';
  }

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove('show');
    if (sidebarOverlay) {
      sidebarOverlay.classList.remove('show');
      sidebarOverlay.setAttribute('aria-hidden', 'true');
    }
    document.body.style.overflow = '';
  }

  function toggleSidebar() {
    if (sidebar && sidebar.classList.contains('show')) {
      closeSidebar();
    } else {
      openSidebar();
    }
  }

  if (sidebarToggle) {
    sidebarToggle.addEventListener('click', toggleSidebar);
  }

  if (sidebarOverlay) {
    sidebarOverlay.addEventListener('click', closeSidebar);
  }

  // Close sidebar when pressing Escape
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && sidebar && sidebar.classList.contains('show')) {
      closeSidebar();
    }
  });

  function showLoader() {
    if (!loader) return;
    loader.classList.add('show');
    loader.setAttribute('aria-hidden', 'false');
  }

  function hideLoader() {
    if (!loader) return;
    loader.classList.remove('show');
    loader.setAttribute('aria-hidden', 'true');
  }

  // Show loader on form submit (pages with POST)
  document.querySelectorAll('form').forEach(function (form) {
    form.addEventListener('submit', function () {
      showLoader();
    });
  });

  // Show loader when navigating via sidebar/topbar links (not dropdown toggles)
  document.querySelectorAll('a[href]').forEach(function (a) {
    var href = a.getAttribute('href');
    if (!href || href === '#' || href.startsWith('javascript:')) return;
    if (a.hasAttribute('data-bs-toggle')) return;
    a.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      showLoader();
    });
  });

  // Hide loader once page is fully loaded
  window.addEventListener('load', function () {
    hideLoader();
  });

  // Animated statistic cards (enter + count-up)
  var statCards = document.querySelectorAll('.stat-card');
  statCards.forEach(function (card, index) {
    card.classList.add('stat-card-enter');
    setTimeout(function () {
      card.classList.add('stat-card-enter-active');
    }, 90 * index);

    var numberEl = card.querySelector('h2');
    if (!numberEl) return;
    var raw = (numberEl.textContent || '').trim();
    var target = parseFloat(raw.replace(/,/g, ''));
    if (!isFinite(target)) return;
    numberEl.textContent = '0';

    var duration = 800;
    var start = performance.now();
    function tick(now) {
      var t = Math.min(1, (now - start) / duration);
      var eased = 1 - Math.pow(1 - t, 3);
      var value = Math.round(target * eased);
      numberEl.textContent = String(value);
      if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });

  // Simple client-side filter for tables with data-table-filter attribute
  function wireTableFilter(input, table) {
    var rows = Array.from(table.querySelectorAll('tbody tr'));
    input.addEventListener('input', function () {
      var term = (input.value || '').toLowerCase();
      rows.forEach(function (row) {
        var text = (row.textContent || '').toLowerCase();
        row.style.display = term && text.indexOf(term) === -1 ? 'none' : '';
      });
    });
  }

  document.querySelectorAll('[data-table-filter]').forEach(function (input) {
    var selector = input.getAttribute('data-table-filter');
    var table = selector ? document.querySelector(selector) : null;
    if (table) wireTableFilter(input, table);
  });

  // Topbar search targets the first visible table with .interactive-table
  if (topbarSearch) {
    topbarSearch.addEventListener('input', function () {
      var term = (topbarSearch.value || '').toLowerCase();
      var table = document.querySelector('.interactive-table');
      if (!table) return;
      Array.from(table.querySelectorAll('tbody tr')).forEach(function (row) {
        var text = (row.textContent || '').toLowerCase();
        row.style.display = term && text.indexOf(term) === -1 ? 'none' : '';
      });
    });
  }

  // Modern details modal from table row data-details JSON
  function openDetailsModal(title, detailsObj) {
    if (!detailsModal || !detailsModalTitle || !detailsModalBody) return;
    detailsModalTitle.textContent = title || 'Details';

    var html = '<div class="row g-3">';
    Object.keys(detailsObj || {}).forEach(function (key) {
      var val = detailsObj[key];
      html +=
        '<div class="col-12 col-md-6">' +
        '<div class="p-3 rounded-3 border bg-light-subtle">' +
        '<div class="text-muted small mb-1">' + escapeHtml(key) + '</div>' +
        '<div class="fw-semibold">' + escapeHtml(String(val)) + '</div>' +
        '</div></div>';
    });
    html += '</div>';

    detailsModalBody.innerHTML = html;
    detailsModal.show();
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  document.querySelectorAll('tr.table-row-click[data-details]').forEach(function (row) {
    row.addEventListener('click', function (e) {
      // Ignore clicks on links/buttons inside the row
      var target = e.target;
      if (target && (target.closest('a') || target.closest('button'))) return;

      var table = row.closest('table');
      var title = table ? table.getAttribute('data-details-title') : 'Details';
      var json = row.getAttribute('data-details') || '{}';
      try {
        var details = JSON.parse(json);
        openDetailsModal(title, details);
      } catch (err) {
        // no-op
      }
    });
  });
})();
