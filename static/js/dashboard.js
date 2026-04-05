/**
 * Dashboard — Chart.js (cash flow + accounts donut) + transaction filter
 */
(function () {
  'use strict';

  var dataEl = document.getElementById('dashboard-chart-data');
  if (!dataEl || !window.Chart) return;

  var payload;
  try {
    payload = JSON.parse(dataEl.textContent || '{}');
  } catch (e) {
    return;
  }

  var labels = payload.labels || [];
  var income = payload.income || [];
  var expense = payload.expense || [];
  var donutLabels = payload.donutLabels || [];
  var donutValues = payload.donutValues || [];
  var donutColors = payload.donutColors || [];

  var cashEl = document.getElementById('chartCashflow');
  if (cashEl) {
    new Chart(cashEl, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Income',
            data: income,
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.12)',
            tension: 0.35,
            fill: true,
            pointRadius: 3,
            pointHoverRadius: 5
          },
          {
            label: 'Expense',
            data: expense,
            borderColor: '#ef4444',
            backgroundColor: 'rgba(239, 68, 68, 0.08)',
            tension: 0.35,
            fill: true,
            pointRadius: 3,
            pointHoverRadius: 5
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { position: 'bottom', labels: { usePointStyle: true } },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var v = ctx.parsed.y;
                return ctx.dataset.label + ': $' + (v != null ? v.toFixed(2) : '0');
              }
            }
          }
        },
        scales: {
          x: { grid: { display: false } },
          y: {
            grid: { color: 'rgba(148, 163, 184, 0.2)' },
            ticks: {
              callback: function (value) {
                return '$' + value;
              }
            }
          }
        }
      }
    });
  }

  var donutEl = document.getElementById('chartAccountsDonut');
  if (donutEl) {
    new Chart(donutEl, {
      type: 'doughnut',
      data: {
        labels: donutLabels,
        datasets: [
          {
            data: donutValues,
            backgroundColor: donutColors,
            borderWidth: 0,
            hoverOffset: 6
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '62%',
        plugins: {
          legend: { position: 'bottom', labels: { usePointStyle: true, padding: 16 } },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var total = ctx.dataset.data.reduce(function (a, b) {
                  return a + b;
                }, 0);
                var val = ctx.parsed || 0;
                var pct = total ? ((val / total) * 100).toFixed(1) : '0';
                return ctx.label + ': $' + val.toFixed(2) + ' (' + pct + '%)';
              }
            }
          }
        }
      }
    });
  }

  var filterInput = document.getElementById('dashboardTxFilter');
  var rows = document.querySelectorAll('#dashboardTxTable tbody tr.dashboard-tx-row');
  if (filterInput && rows.length) {
    filterInput.addEventListener('input', function () {
      var term = (filterInput.value || '').toLowerCase();
      rows.forEach(function (row) {
        var text = (row.textContent || '').toLowerCase();
        row.style.display = !term || text.indexOf(term) !== -1 ? '' : 'none';
      });
    });
  }
})();
