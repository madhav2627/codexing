(function () {
  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function setCsrfToken(token) {
    if (!token) return;
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) meta.setAttribute('content', token);
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatDate(isoStr) {
    if (!isoStr) return '';
    var d = new Date(isoStr.endsWith('Z') ? isoStr : isoStr + 'Z');
    if (isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function formatRelative(isoStr) {
    if (!isoStr) return '';
    var d = new Date(isoStr.endsWith('Z') ? isoStr : isoStr + 'Z');
    var diff = Math.floor((Date.now() - d.getTime()) / 1000);
    if (diff < 60) return 'just now';
    if (diff < 3600) return Math.floor(diff / 60) + 'm ago';
    if (diff < 86400) return Math.floor(diff / 3600) + 'h ago';
    return Math.floor(diff / 86400) + 'd ago';
  }

  function animateNumber(el, target, suffix) {
    if (!el) return;
    suffix = suffix || '';
    var end = Number(target) || 0;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      el.textContent = end + suffix;
      return;
    }
    var duration = 420;
    var start = performance.now();
    function frame(now) {
      var progress = Math.min(1, (now - start) / duration);
      var eased = 1 - Math.pow(1 - progress, 3);
      var current = Math.round(end * eased);
      el.textContent = current + suffix;
      if (progress < 1) {
        requestAnimationFrame(frame);
      } else {
        el.textContent = end + suffix;
      }
    }
    requestAnimationFrame(frame);
  }

  function toast(message, type) {
    type = type || 'info';
    var container = document.getElementById('cc-toast-container');
    if (!container) return;

    var colors = {
      success: 'border-emerald-500/40 bg-surface text-ink',
      error: 'border-rose-500/40 bg-surface text-ink',
      info: 'border-line-strong bg-surface text-ink',
    };
    var dot = {
      success: 'bg-emerald-500',
      error: 'bg-rose-500',
      info: 'bg-accent',
    };

    var el = document.createElement('div');
    el.className = 'cc-toast-in pointer-events-auto flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm shadow-xl backdrop-blur-md transition-all duration-200 ' + (colors[type] || colors.info);
    el.innerHTML =
      '<span class="mt-1.5 h-2 w-2 rounded-full shrink-0 ' + (dot[type] || dot.info) + '"></span>' +
      '<span class="flex-1 leading-snug">' + escapeHtml(message) + '</span>';

    container.appendChild(el);
    setTimeout(function () {
      el.style.opacity = '0';
      el.style.transform = 'translateX(10px)';
      setTimeout(function () { el.remove(); }, 200);
    }, 3600);
  }

  function confirmDialog(opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var modal = document.getElementById('cc-confirm-modal');
      var titleEl = document.getElementById('cc-confirm-title');
      var msgEl = document.getElementById('cc-confirm-message');
      var okBtn = document.getElementById('cc-confirm-ok');
      var cancelBtn = document.getElementById('cc-confirm-cancel');
      if (!modal) return resolve(window.confirm(opts.message || 'Are you sure?'));

      titleEl.textContent = opts.title || 'Confirm Action';
      msgEl.textContent = opts.message || 'Are you sure you want to continue?';
      okBtn.textContent = opts.confirmLabel || 'Confirm';
      okBtn.className = opts.danger ? 'cc-btn-danger' : 'cc-btn-primary';

      modal.classList.remove('hidden');
      modal.classList.add('flex');
      var dialogBox = modal.firstElementChild;
      if (dialogBox) dialogBox.classList.add('cc-modal-in');

      function cleanup(result) {
        modal.classList.add('hidden');
        modal.classList.remove('flex');
        okBtn.removeEventListener('click', onOk);
        cancelBtn.removeEventListener('click', onCancel);
        resolve(result);
      }
      function onOk() { cleanup(true); }
      function onCancel() { cleanup(false); }

      okBtn.addEventListener('click', onOk);
      cancelBtn.addEventListener('click', onCancel);
    });
  }

  async function api(url, options) {
    options = options || {};
    var method = (options.method || 'GET').toUpperCase();
    var headers = Object.assign({}, options.headers || {});
    if (options.body && !(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }
    if (['POST', 'PUT', 'PATCH', 'DELETE'].indexOf(method) !== -1) {
      headers['X-CSRF-Token'] = getCsrfToken();
    }

    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timeoutMs = Number(options.timeoutMs || 145000);
    var timerId = (controller && timeoutMs > 0)
      ? setTimeout(function () { controller.abort(); }, timeoutMs)
      : null;

    var resp;
    try {
      resp = await fetch(url, {
        method: method,
        headers: headers,
        body: options.body && !(options.body instanceof FormData) && typeof options.body !== 'string'
          ? JSON.stringify(options.body)
          : options.body,
        credentials: 'same-origin',
        signal: controller ? controller.signal : undefined,
      });
    } catch (fetchErr) {
      if (timerId) clearTimeout(timerId);
      if (fetchErr && fetchErr.name === 'AbortError') {
        var timeoutErr = new Error('Frontend request timeout after ' + Math.round(timeoutMs / 1000) + 's waiting for server response.');
        timeoutErr.status = 408;
        throw timeoutErr;
      }
      throw fetchErr;
    }
    if (timerId) clearTimeout(timerId);

    var data = null;
    var ct = resp.headers.get('content-type') || '';
    if (ct.indexOf('application/json') !== -1) {
      data = await resp.json();
      if (data && data.csrf_token) {
        setCsrfToken(data.csrf_token);
      }
    } else {
      data = await resp.text();
    }

    if (!resp.ok) {
      var errMsg = (data && data.error) ? data.error : ('Request failed (' + resp.status + ')');
      var err = new Error(errMsg);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function difficultyBadge(diff) {
    var d = (diff || 'easy').toLowerCase();
    if (d === 'hard') return '<span class="cc-badge-hard">Hard</span>';
    if (d === 'medium') return '<span class="cc-badge-medium">Medium</span>';
    return '<span class="cc-badge-easy">Easy</span>';
  }

  function statusBadge(status) {
    var map = {
      accepted: ['bg-emerald-500/10 text-emerald-500 border-emerald-500/20', 'Accepted'],
      completed: ['bg-emerald-500/10 text-emerald-500 border-emerald-500/20', 'Completed'],
      wrong_answer: ['bg-rose-500/10 text-rose-500 border-rose-500/20', 'Wrong Answer'],
      compilation_error: ['bg-amber-500/10 text-amber-500 border-amber-500/20', 'Compile Error'],
      runtime_error: ['bg-rose-500/10 text-rose-500 border-rose-500/20', 'Runtime Error'],
      time_limit_exceeded: ['bg-amber-500/10 text-amber-500 border-amber-500/20', 'Time Limit Exceeded'],
      memory_limit_exceeded: ['bg-amber-500/10 text-amber-500 border-amber-500/20', 'Memory Limit Exceeded'],
      internal_error: ['bg-elevated text-ink-muted border-line', 'Engine Notice'],
    };
    var entry = map[status] || ['bg-elevated text-ink-muted border-line', status || 'Unknown'];
    return '<span class="cc-badge ' + entry[0] + '">' + escapeHtml(entry[1]) + '</span>';
  }

  function applyTheme(theme) {
    if (theme === 'light') {
      document.documentElement.classList.remove('dark');
    } else {
      document.documentElement.classList.add('dark');
    }
    localStorage.setItem('cc_theme', theme);
    window.dispatchEvent(new CustomEvent('cc:theme-changed', { detail: { theme: theme } }));
  }

  // Subtle pointer spotlight for .cc-spotlight surfaces
  document.addEventListener('pointermove', function (e) {
    var card = e.target && e.target.closest ? e.target.closest('.cc-spotlight') : null;
    if (!card) return;
    var rect = card.getBoundingClientRect();
    card.style.setProperty('--mx', (e.clientX - rect.left) + 'px');
    card.style.setProperty('--my', (e.clientY - rect.top) + 'px');
  }, { passive: true });

  document.addEventListener('DOMContentLoaded', function () {
    // Theme toggle
    var themeBtn = document.getElementById('cc-theme-toggle');
    if (themeBtn) {
      themeBtn.addEventListener('click', function () {
        var isDark = document.documentElement.classList.contains('dark');
        var next = isDark ? 'light' : 'dark';
        applyTheme(next);
        api('/api/settings', { method: 'PUT', body: { theme_preference: next } }).catch(function () {});
      });
    }

    // Collapsible desktop sidebar
    var sidebar = document.getElementById('cc-sidebar');
    var toggleBtn = document.getElementById('cc-sidebar-toggle');
    function setSidebarCollapsed(collapsed) {
      if (!sidebar) return;
      var texts = sidebar.querySelectorAll('.cc-sidebar-text');
      if (collapsed) {
        sidebar.classList.remove('w-60');
        sidebar.classList.add('w-16');
        texts.forEach(function (el) { el.classList.add('lg:hidden'); });
      } else {
        sidebar.classList.remove('w-16');
        sidebar.classList.add('w-60');
        texts.forEach(function (el) { el.classList.remove('lg:hidden'); });
      }
      localStorage.setItem('cc_sidebar_collapsed', collapsed ? '1' : '0');
    }
    if (sidebar && localStorage.getItem('cc_sidebar_collapsed') === '1') {
      setSidebarCollapsed(true);
    }
    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        var isCollapsed = sidebar.classList.contains('w-16');
        setSidebarCollapsed(!isCollapsed);
      });
    }

    // Mobile drawer
    var mobileOpen = document.getElementById('cc-mobile-open');
    var mobileClose = document.getElementById('cc-mobile-close');
    var mobileBackdrop = document.getElementById('cc-mobile-backdrop');
    function openMobileNav() {
      if (!sidebar) return;
      sidebar.classList.remove('-translate-x-full');
      if (mobileBackdrop) mobileBackdrop.classList.remove('hidden');
    }
    function closeMobileNav() {
      if (!sidebar) return;
      sidebar.classList.add('-translate-x-full');
      if (mobileBackdrop) mobileBackdrop.classList.add('hidden');
    }
    if (mobileOpen) mobileOpen.addEventListener('click', openMobileNav);
    if (mobileClose) mobileClose.addEventListener('click', closeMobileNav);
    if (mobileBackdrop) mobileBackdrop.addEventListener('click', closeMobileNav);

    // Logout
    var logoutBtn = document.getElementById('cc-logout-btn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', async function () {
        try {
          await api('/api/auth/logout', { method: 'POST' });
          window.location.href = '/login';
        } catch (err) {
          toast(err.message, 'error');
        }
      });
    }

    // Notifications dropdown
    var notifBtn = document.getElementById('cc-notif-btn');
    var notifDropdown = document.getElementById('cc-notif-dropdown');
    var notifBadge = document.getElementById('cc-notif-badge');
    var notifList = document.getElementById('cc-notif-list');
    var notifReadAll = document.getElementById('cc-notif-read-all');

    async function loadNotifications() {
      if (!notifBadge) return;
      try {
        var res = await api('/api/notifications');
        var unread = res.unread_count || 0;
        if (unread > 0) {
          notifBadge.textContent = unread > 9 ? '9+' : String(unread);
          notifBadge.classList.remove('hidden');
        } else {
          notifBadge.classList.add('hidden');
        }
        if (notifList) {
          var items = (res.notifications || []).slice(0, 8);
          if (!items.length) {
            notifList.innerHTML = '<div class="p-4 text-center text-ink-faint">You are all caught up.</div>';
          } else {
            notifList.innerHTML = items.map(function (n) {
              return (
                '<a href="' + escapeHtml(n.link || '/notifications') + '" data-notif-id="' + n.id + '" class="block px-3.5 py-2.5 hover:bg-elevated transition-colors ' + (n.is_read ? 'opacity-70' : '') + '">' +
                '<div class="flex items-center justify-between gap-2">' +
                '<span class="font-medium text-ink truncate">' + escapeHtml(n.title) + '</span>' +
                (!n.is_read ? '<span class="h-1.5 w-1.5 rounded-full bg-accent shrink-0"></span>' : '') +
                '</div>' +
                '<p class="mt-0.5 text-ink-muted line-clamp-2">' + escapeHtml(n.message) + '</p>' +
                '<p class="mt-1 text-[10px] text-ink-faint">' + formatRelative(n.created_at) + '</p>' +
                '</a>'
              );
            }).join('');
            notifList.querySelectorAll('[data-notif-id]').forEach(function (a) {
              a.addEventListener('click', function () {
                var nid = a.getAttribute('data-notif-id');
                api('/api/notifications/' + nid + '/read', { method: 'POST' }).catch(function () {});
              });
            });
          }
        }
      } catch (e) { /* Ignore if unauthenticated */ }
    }

    if (notifBtn && notifDropdown) {
      loadNotifications();
      notifBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        notifDropdown.classList.toggle('hidden');
        if (!notifDropdown.classList.contains('hidden')) {
          notifDropdown.classList.add('cc-modal-in');
          loadNotifications();
        }
      });
      document.addEventListener('click', function (e) {
        if (!notifDropdown.contains(e.target) && !notifBtn.contains(e.target)) {
          notifDropdown.classList.add('hidden');
        }
      });
    }
    if (notifReadAll) {
      notifReadAll.addEventListener('click', async function () {
        await api('/api/notifications/read-all', { method: 'POST' });
        loadNotifications();
      });
    }
  });

  window.CC = {
    api: api,
    toast: toast,
    confirm: confirmDialog,
    escapeHtml: escapeHtml,
    formatDate: formatDate,
    formatRelative: formatRelative,
    animateNumber: animateNumber,
    difficultyBadge: difficultyBadge,
    statusBadge: statusBadge,
    applyTheme: applyTheme,
  };
})();
